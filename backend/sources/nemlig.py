"""Public Nemlig shelf pages. Read each food shelf at most once in a day."""

import json
import re
import time
from pathlib import Path

import httpx

from sources.cache import retry_after, save

DATA = Path(__file__).resolve().parents[2] / "data"
ROOT = "https://www.nemlig.com"
PACE = 10.1  # https://www.nemlig.com/robots.txt
FRESH = 20 * 3600
AISLES = (
    "drikkevarer",
    "mejeri-og-aeg",
    "koed",
    "vin-og-spiritus",
    "ris-pasta-konserves",
    "frugt-og-groent",
    "morgenmad-og-musli",
    "bagning",
    "broed-kiks-og-kager",
    "fisk-og-skaldyr",
    "chips-slik-og-snacks",
    "frost",
    "paalaeg",
    "faerdig-mad",
    "plantebaseret",
)

# Some grocery pages stop after 76 products, sometimes before an entire
# subcategory. Use linked food shelves only. All levels share the same
# 60-page rotation and rate limit. Never page through the search API.
FOCUS = {
    "drikkevarer/sodavand": (
        "sports-og-limesodavand",
        "tonic-og-mixers",
        "vand-med-smag",
    ),
    "drikkevarer/oel": (
        "pilsner-og-lager",
        "moerk-brown-ale",
        "porter-og-stout",
        "lyse-ale-ipa",
    ),
    "drikkevarer/kaffe": ("instant-kaffe", "kapsler-og-puder"),
    "drikkevarer/juice-frugtdrikke-og-most": (
        "baerjuice",
        "groentsagsjuice",
        "juicebrikker",
    ),
    "koed/grisekoed": ("roegvarer-og-bacon",),
    "mejeri-og-aeg/ost": (
        "revet-ost",
        "salat-og-friskost",
        "smoere-og-floedeost",
        "specialost",
    ),
    "mejeri-og-aeg/yoghurt-og-syrnet": (
        "graesk-yoghurt",
        "creme-fraiche",
        "syrnet-yoghurt",
    ),
    "ris-pasta-konserves/konserves": (
        "groentkonserves",
        "frugtkonserves",
        "koed-og-fisk",
        "survarer",
    ),
    "ris-pasta-konserves/pasta-og-nudler": ("nudler", "toerret-pasta"),
    "ris-pasta-konserves/ris-gryn-og-baelgfrugter": ("linser", "gryn-froe-og-kerner"),
    "ris-pasta-konserves/sauce-dip-og-smagsgivere": (
        "soya-og-woksauce",
        "pesto",
        "chilisauce",
    ),
    "ris-pasta-konserves/krydderi-og-bouillon": (
        "bouillon-og-fond",
        "krydderiblandinger",
    ),
    "ris-pasta-konserves/verdensmad": ("indisk-inspireret", "mexikansk-inspireret"),
    "frugt-og-groent/frugt": ("bananer", "aebler", "paerer"),
    "frugt-og-groent/groentsager": (
        "kartofler",
        "loeg-og-hvidloeg",
        "guleroedder-og-rodfrugter",
        "kaal-og-broccoli",
        "svampe",
        "peberfrugt-og-chili",
    ),
    "broed-kiks-og-kager/mad-og-specialbroed": (
        "tortilla-og-tacoskaller",
        "pizzabunde-og-dej",
        "tarteletter",
    ),
    "frost/middagsretter-og-tilbehoer": ("pizza-og-taerter",),
    "paalaeg/koedpaalaeg-i-skiver": ("skinke-og-hamburgerryg",),
    "chips-slik-og-snacks/chips-snacks-og-noedder": (
        "snacks-og-noedder",
        "popcorn-og-saltstaenger",
    ),
    "chips-slik-og-snacks/chokolade": ("chokoladebar", "chokoladeplader"),
    "vin-og-spiritus/spiritus": (
        "vodka",
        "likoer-og-bitter",
        "tequila-og-shots",
        "brandy-og-cognac",
        "vermouth-og-aperitif",
    ),
}


def recent(path):
    return path.exists() and path.stat().st_mtime >= time.time() - FRESH


def paused(folder):
    path = folder / "nemlig-throttle.json"
    return (
        path.is_file()
        and json.loads(path.read_bytes()).get("pause_until", 0) > time.time()
    )


def page(client, url, folder):
    """Share robots pacing and upstream backoff across all three import passes.

    The collector holds the catalogue lock throughout the run. Persist state
    before the HTTP call so a crash or a restart won't allow an immediate retry.
    """
    path = folder / "nemlig-throttle.json"
    status = json.loads(path.read_bytes()) if path.exists() else {}
    now = time.time()
    if status.get("pause_until", 0) > now:
        raise ValueError("Nemlig collection paused")
    if (delay := status.get("next", 0) - now) > 0:
        time.sleep(min(PACE, delay))
    save(path, {"next": time.time() + PACE})
    response = client.get(url, follow_redirects=False)
    if response.status_code in {403, 429, 503}:
        save(path, {"pause_until": retry_after(response)})
        response.raise_for_status()
    return response


def state(html):
    match = re.search(
        r'<script\b[^>]*\bid="ng-state"[^>]*>(.*?)</script>', html, re.DOTALL
    )
    return json.loads(match[1]) if match else None


def comparison_weight(item):
    """Use a smaller labelled weight only if Nemlig's price/kg confirms it."""
    basis = item.get("pricePerUnit") or {}
    source_rate = basis.get("value")
    if basis.get("unitType") != "Weight" or not source_rate or not item.get("price"):
        return {}
    pair = re.match(
        r"^\s*(\d{1,5})\s*g\s*/\s*(\d{1,5})\s*g\s*(?:/|$)",
        item.get("description") or "",
        re.IGNORECASE,
    )
    if not pair:
        return {}
    total, comparison = map(int, pair.groups())
    if not 0 < comparison < total <= 25000:
        return {}
    if abs(item["price"] * 1000 / comparison - source_rate) > 1:
        return {}
    return {
        "qty": comparison,
        "unit": "g",
        "totalWeightG": total,
        "weightBasis": "retailer",
        "sizeSource": "unit-price",
    }


def requested(doc, key):
    branch = (doc or {}).get("category-page-data:" + key) or {}
    section = branch.get("requestedCategory") or {}
    if section.get("categoryPath") != key.rsplit("/", 1)[-1] or not isinstance(
        section.get("items"), list
    ):
        return None
    return section


def focus_shelves(folder):
    for parent, options in FOCUS.items():
        src = folder / ("nemlig-" + parent.replace("/", "--") + ".html")
        if not src.is_file():
            continue
        html = src.read_text()
        shelf = requested(state(html), parent)
        if not shelf or (shelf.get("totalCount") or 0) < 76:
            continue
        for choice in options:
            sub = parent + "/" + choice
            path = folder / ("nemlig-" + sub.replace("/", "--") + ".html")
            if not recent(path) and f'href="/kategori/{sub}"' in html:
                yield path, "/kategori/" + sub


def shelf_targets(folder):
    targets = {}
    for aisle in AISLES:
        parent = folder / f"nemlig-{aisle}.html"
        if not parent.exists():
            continue
        for match in re.finditer(
            r'href="(/kategori/' + aisle + r'/([a-z0-9-]+))"', parent.read_text()
        ):
            if match[2] == "energidrikke":
                continue  # fetched in the main category pass
            path = folder / f"nemlig-{aisle}--{match[2]}.html"
            if not recent(path):
                targets[path] = match[1]
    targets.update(focus_shelves(folder))
    return targets


def collect_shelves(client, folder=DATA, limit=60):
    if paused(folder):
        return
    targets = shelf_targets(folder)
    # Rotate through public subcategories. No pagination or per-product crawl.
    for path in sorted(targets, key=lambda p: p.stat().st_mtime if p.exists() else 0)[
        :limit
    ]:
        response = page(client, ROOT + targets[path], folder)
        if not response.is_success:
            print("Stopping Nemlig shelf update", response.status_code)
            break
        if not requested(
            state(response.text), targets[path].removeprefix("/kategori/")
        ):
            print("Missing expected Nemlig category", path.name)
            break
        save(path, response.text)
        print(path.name, flush=True)


if __name__ == "__main__":
    with httpx.Client(timeout=30, follow_redirects=True) as session:
        collect_shelves(session)
