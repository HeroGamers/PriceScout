"""Public Danish grocery shelf pages on Wolt, scoped to a single named branch.

Prices on Danish item records include bottle deposits. Check the net amount
against the displayed unit rate. Do not fetch a basket, account or address.
"""

import json
import re
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from products import measure, valid_gtin
from sources.cache import retry_after, save

CACHE = Path(__file__).resolve().parents[2] / "data/wolt"
ZONE = ZoneInfo("Europe/Copenhagen")
ORIGIN = "https://wolt.com"


@dataclass(frozen=True)
class Branch:
    area: str
    city: str
    name: str
    url_city: str
    slug: str
    chain: str = "wolt-market"

    @property
    def label(self):
        if self.chain == "wolt-market":
            return "Wolt Market " + self.city
        return self.name + " (Wolt)"


BRANCHES = {
    "kobenhavn": Branch(
        "kobenhavn",
        "København",
        "Roskildevej",
        "copenhagen",
        "wolt-market-kbh-roskildevej",
    ),
    "aarhus": Branch(
        "aarhus", "Aarhus", "Åbyhøj", "aarhus", "wolt-market-aarhus-aabyhoej"
    ),
    "aalborg": Branch(
        "aalborg", "Aalborg", "Vesterbro", "aalborg", "wolt-market-aalborg-vesterbro"
    ),
    "odense": Branch(
        "odense",
        "Odense",
        "Vestre Stationsvej",
        "odense",
        "wolt-market-odense-vestre-stationsvej",
    ),
    "superbrugsen-hammerum": Branch(
        "herning",
        "Herning",
        "SuperBrugsen Hammerum",
        "herning",
        "superbrugsen-hammerum",
        "superbrugsen",
    ),
    "brugsen-hom": Branch(
        "ringsted", "Ringsted", "Brugsen Høm", "ringsted", "daglibrugsen-hm", "brugsen"
    ),
    "meny-borups-alle": Branch(
        "kobenhavn",
        "København",
        "MENY Borups Allé",
        "copenhagen",
        "meny-borups-all",
        "meny",
    ),
    "spar-frederiksberg-alle": Branch(
        "kobenhavn",
        "København",
        "SPAR Frederiksberg Allé",
        "copenhagen",
        "spar-frederiksberg-all",
        "spar",
    ),
    "spar-risskov": Branch(
        "aarhus", "Aarhus", "SPAR Risskov", "aarhus", "spar-risskov", "spar"
    ),
    "spar-saltumvej": Branch(
        "aalborg", "Aalborg", "SPAR Saltumvej", "aalborg", "spar-saltumvej", "spar"
    ),
    "min-kobmand-daugard": Branch(
        "vejle",
        "Vejle",
        "Min Købmand Daugård",
        "vejle",
        "min-kbmand-daugrd",
        "minkobmand",
    ),
}
REGIONAL = {
    key: Branch(**details)
    for key, details in json.loads(
        (CACHE.parents[1] / "shared/dk-wolt-branches.json").read_bytes()
    ).items()
}
BRANCHES.update(REGIONAL)


def areas(stores):
    result = {}
    for location, branch in BRANCHES.items():
        key = "wolt-" + location
        if key in stores:
            area = result.setdefault(branch.area, {"name": branch.city, "branches": {}})
            area["branches"][key] = branch.name
    return dict(sorted(result.items(), key=lambda item: item[1]["name"]))


SHELVES = {
    "Sodavand": "soda",
    "Energi & sport": "energy",
    "Okse- & kalvekød": "beef",
    "Mælk": "milk",
    "Smør & fedtstof": "butter",
    "Æg & gær": "eggs",
    "Formalet kaffe": "coffee",
    "Pilsner": "beer",
    "Vodka & gin": "spirits",
    "Ugens skarpe": "specials",
    "Vand & sodavand": "water-soda",
    "Øl & RTD": "beer-cider",
    "Mejeri": "dairy",
    "Æg": "eggs-only",
    "Smør": "butter-only",
    "Kød": "meat",
    "Kød & fjerkræ": "meat-poultry",
    "Fjerkræ": "poultry",
    "Frugt": "fruit",
    "Grøntsager": "vegetables",
    "Kaffe, te & kakao": "coffee-tea",
    "Brød": "bread",
    "Konserves": "preserved",
    "Ris & pasta": "rice-pasta",
    "Spiritus": "spirits-all",
    "Vin": "wine",
    "Ost": "cheese",
    "Morgenmad": "breakfast",
}

COOP_SHELVES = {
    "Pålægsalat": "sandwich-salads",
    "Delikatesse": "deli",
    "Desserter": "desserts",
    "Ketchup, senned & ristede løg": "condiments",
    "Morgenmadspålæg": "breakfast-spreads",
    "Kolonial dessert": "pantry-desserts",
    "Børnemad": "baby-food",
    "Husholdningspapir": "paper",
    "Vaskemidler": "laundry",
    "Rengøring": "cleaning",
    "Juice": "juice",
    "Saft": "cordial",
    "Knækbrød": "crispbread",
    "Kager & kiks": "biscuits",
    "Fisk": "fish",
    "Røget fisk & konserves": "preserved-fish",
    "Pålæg & pølser": "cold-cuts",
    "Middagsretter": "meals",
    "Chips & snacks": "snacks",
    "Slik & chokolade": "chocolate",
    "Is": "icecream",
    "Frost": "frozen",
    "Bagning": "baking",
    "Dressing, saucer & fond": "sauces",
    "Olie & eddiker": "oil-vinegar",
    "Krydderier": "spices",
    "Udenlandsk mad": "world",
}
MARKET_SHELVES = {
    "Pasta": "pasta",
    "Ris": "rice",
    "Grøntkonserves": "canned-vegetables",
    "Tomatkonserves": "canned-tomatoes",
    "Mel": "flour",
    "Rugbrød": "rye",
    "Banan": "banana",
    "Agurk & tomat": "cucumber-tomato",
    "Kartofler": "potatoes",
    "Lager & Classic": "lager",
    "IPA & Pale Ale": "ipa",
    "Alkoholfri øl & RTD": "zero-beer",
    "Rom, cognac & whiskey": "dark-spirits",
}

# Keep additional partner shops to a short list of ordinary grocery shelves.
# They name the beef, energy drink and beer categories differently from Wolt Market.
PARTNER_SHELVES = {
    "Sodavand": "soda",
    "Energidrikke": "energy-drinks",
    "Okse": "beef-only",
    "Mælk": "milk",
    "Smør": "butter-only",
    "Æg & gær": "eggs",
    "Frisk & let": "light-beer",
    "Alkoholfri øl": "alcohol-free-beer",
    "Rugbrød": "rye",
    "Ris": "rice",
    "Pasta": "pasta",
    "Konserves": "preserved",
    "Formalet kaffe": "coffee",
}
LETKOB_SHELVES = {
    "🥤De Store Favoritter (1.5L - 2L)": "soda-large",
    "🥤Sodavand (0,5L)": "soda-small",
    "⚡Energi & Booster": "energy-drinks",
    "🧊Kolde Dåser & Vand": "cold-drinks",
}
HASLE_SHELVES = {
    "Mejeriprodukter": "dairy",
    "Frø, linser og bønner": "legumes",
    "Grønt": "vegetables",
    "Frugt": "fruit",
    "Pasta & Nudler": "pasta-noodles",
    "Drikkevarer": "beverages",
    "Kødprodukter": "meat",
    "Te & Kaffe": "coffee-tea",
    "Brød": "bread",
    "Konserves": "preserved",
    "Ris": "rice",
    "Olie & Eddike": "oil-vinegar",
}


def shelves(location):
    chain = BRANCHES[location].chain
    if chain in {"superbrugsen", "brugsen"}:
        return SHELVES | COOP_SHELVES
    if chain == "wolt-market":
        return SHELVES | MARKET_SHELVES
    if chain == "hasle":
        return HASLE_SHELVES
    if chain == "letkob":
        return PARTNER_SHELVES | LETKOB_SHELVES
    if location in REGIONAL:
        return PARTNER_SHELVES
    return SHELVES | PARTNER_SHELVES


def venue_path(location):
    branch = BRANCHES[location]
    return f"/da/dnk/{branch.url_city}/venue/{branch.slug}"


def queries(html, location):
    for match in re.finditer(
        r'<script[^>]+type="application/json"[^>]*>(.*?)</script>', html, re.DOTALL
    ):
        if '"queries":' not in match[1]:
            continue
        data = json.loads(match[1])["queries"]
        slug = BRANCHES[location].slug
        venue = next(
            (
                v["state"]["data"]["venue"]
                for v in data
                if v.get("queryKey", [])[:3] == ["venue", "static", slug]
            ),
            {},
        )
        if (
            venue.get("country") != "DNK"
            or venue.get("currency") != "DKK"
            or venue.get("slug") != slug
            or (venue.get("city") or "").strip("\u202a\u202c")
            != BRANCHES[location].city
        ):
            raise ValueError("Wrong Wolt branch or currency")
        return data
    raise ValueError("Missing public shop state")


def menus(html, location, *, folder=None):
    result = {}
    allowed = shelves(location)
    for query in queries(html, location):
        if query["queryKey"][:3] != [
            "venue-assortment",
            "category-listing",
            BRANCHES[location].slug,
        ]:
            continue
        state = query["state"]
        data = state["data"]
        full = folder is not None and data.get("loading_strategy") == "full"
        products = {p["id"]: p for p in data["items"]} if full else {}
        if full and (not products or len(products) != len(data["items"])):
            raise ValueError("Incomplete Wolt menu")
        for parent in data["categories"]:
            # Clearance and limited-time shelves reuse the names of ordinary
            # categories. A marked-down near-expiry item can disappear quickly.
            if parent["name"].casefold().startswith("stop madspild"):
                continue
            for cat in parent.get("subcategories") or [parent]:
                if parent["name"] == "Tilbud" and cat["name"] != "Ugens skarpe":
                    continue
                name = cat["name"].strip()
                if name in allowed and re.fullmatch(r"[a-z0-9-]+", cat["slug"]):
                    result[name] = cat["slug"]
                    if full and folder is not None:
                        save_menu_shelf(
                            folder / (allowed[name] + ".json"),
                            html,
                            location,
                            state,
                            parent,
                            cat,
                            products,
                        )
    if not result:
        raise ValueError("Missing grocery categories")
    return result


def save_menu_shelf(path, html, location, state, parent, cat, products):
    """Some small shops embed the full menu, with no separate item pages.

    Only import the products explicitly assigned to this allowlisted category.
    Link to the actual visible shelf (sometimes its parent) in the venue menu.
    """
    prefix = venue_path(location) + "/items/"
    for slug in (cat["slug"], parent.get("slug", "")):
        if re.fullmatch(r"[a-z0-9-]+", slug) and f'href="{prefix}{slug}"' in html:
            break
    else:
        return
    name = cat["name"].strip()
    link = ORIGIN + prefix + slug
    stamp = (
        datetime.fromtimestamp(state["dataUpdatedAt"] / 1000, ZONE).date().isoformat()
    )
    rows = []
    for key in dict.fromkeys(cat["item_ids"]):
        if key not in products:
            continue
        row = normalized(products[key], location, stamp, link, name)
        if row:
            row["shelfLink"] = True
            rows.append(row)
    if rows or not path.exists():
        save(path, rows)


WEIGHT_FIELD = re.compile(
    r"\b(netto|drænet)\s*vægt\s*:\s*(\d{1,5})\s*g(?:ram)?\b", re.IGNORECASE
)


def label_weights(description, qty, unit):
    """Keep only an explicit pair of weights printed for the whole item."""
    if not description or unit != "g" or not qty:
        return None
    fields = WEIGHT_FIELD.findall(description.casefold())
    if len(fields) != 2 or {k for k, _ in fields} != {"netto", "drænet"}:
        return None
    values = {k: int(v) for k, v in fields}
    total, drained = values["netto"], values["drænet"]
    if not 0 < drained < total or qty not in {drained, total}:
        return None
    return {"total": total, "drained": drained}


def normalized(raw, location, stamp, link, category):
    # Some partner grocers publish enabled items without tracking a finite balance.
    # An explicit zero or an absent inventory field is never an active listing.
    balance = raw.get("purchasable_balance")
    uncounted = (
        "purchasable_balance" in raw
        and balance is None
        and raw.get("should_display_purchasable_balance") is False
    )
    if (
        raw.get("disabled_info")
        or raw.get("is_wolt_plus_only")
        or raw.get("sell_by_weight_config")
        or raw.get("options")
        or raw.get("variant")
        or (not uncounted and (type(balance) is not int or balance <= 0))
        or (raw.get("min_quantity_per_purchase") or 1) > 1
        or not re.fullmatch("[a-f0-9]{24}", raw.get("id", ""))
    ):
        return None
    price = raw["price"]
    deposit = (raw.get("deposit") or {}).get("amount", 0)
    if type(price) is not int or type(deposit) is not int or not 0 <= deposit < price:
        return None
    net = price - deposit
    title = raw["name"].lstrip("🧊 ").strip()
    if not title:
        return None
    info = raw.get("unit_info") or ""
    amount, unit = measure(info)
    qty, u = measure(title, amount, unit)
    rate = raw.get("unit_price") or {}
    basis = {"litre": "ml", "kilogram": "g"}.get(rate.get("unit"))
    if (
        basis
        and rate.get("price")
        and qty
        and (
            u != basis
            or abs(rate["price"] - net * 1000 * (rate.get("base") or 1) / qty) > 2
        )
    ):
        return None
    if deposit and not (basis and qty and rate.get("price")):
        return None
    code = raw.get("barcode_gtin")
    # Use EAN-13 representation for a zero-padded GTIN. GTIN-8 also appears.
    if valid_gtin(code) and len(code) == 14 and code.startswith("0"):
        code = code[-8:] if code.startswith("000000") else code[-13:]
    image = next(
        (
            z["url"]
            for z in raw.get("images", [])
            if (z.get("url") or "").startswith("https://imageproxy.wolt.com/")
        ),
        None,
    )
    cap = raw.get("max_quantity_per_purchase")
    row = {
        "id": "wolt-" + location + "-" + raw["id"],
        "store": "wolt-" + location,
        "area": BRANCHES[location].area,
        "branch": BRANCHES[location].name,
        "source": "wolt",
        "sourceDay": stamp,
        "online": True,
        "category": category,
        "name": title,
        "codes": [code] if valid_gtin(code) else [],
        "price": net,
        "qty": qty,
        "unit": u,
        "link": link,
        "image": image,
        "sale": (raw.get("original_price") or 0) > price,
        "h": [[stamp.replace("-", ""), net]],
    }
    if cap and isinstance(cap, int) and cap > 0:
        row["limit"] = cap
    if deposit:
        row["deposit"] = deposit
    if weights := label_weights(raw.get("description"), qty, u):
        row["declaredWeights"] = weights
    return row


def shelf(html, location, slug):
    items = {}
    allowed = shelves(location)
    prefix = venue_path(location) + "/"
    links = {
        i: ORIGIN + path
        for path, i in re.findall(
            r'href="(' + re.escape(prefix) + r'[a-z0-9%-]+-itemid-([a-f0-9]{24}))"',
            html,
            re.IGNORECASE,
        )
    }
    for q in queries(html, location):
        if q["queryKey"][:3] != [
            "venue-assortment",
            "category",
            BRANCHES[location].slug,
        ]:
            continue
        stamp = (
            datetime.fromtimestamp(q["state"]["dataUpdatedAt"] / 1000, ZONE)
            .date()
            .isoformat()
        )
        for block in q["state"]["data"]["pages"]:
            cat = block["category"]
            if cat["slug"] != slug or cat["name"].strip() not in allowed:
                continue
            for raw in block["items"]:
                if raw["id"] not in links:
                    continue
                row = normalized(
                    raw, location, stamp, links[raw["id"]], cat["name"].strip()
                )
                if row:
                    items[row["id"]] = row
    return list(items.values())


def collect(client, cache=CACHE, *, locations=None):
    pause = cache / "pause-until"
    if pause.exists() and float(pause.read_text()) > time.time():
        return

    def get(path):
        time.sleep(10)
        response = client.get(ORIGIN + path, follow_redirects=False)
        if response.status_code in {403, 429, 503}:
            save(pause, str(retry_after(response)))
        return response.raise_for_status().text

    locations = BRANCHES if locations is None else locations
    for location in sorted(locations, key=lambda k: BRANCHES[k].chain == "wolt-market"):
        folder = cache / location
        page = folder / "shelves.json"
        if not page.exists() or time.time() - page.stat().st_mtime > 20 * 3600:
            try:
                save(page, menus(get(venue_path(location)), location, folder=folder))
            except ValueError as exc:
                print(location, exc)
                continue
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (403, 429, 503):
                    raise
                print(location, exc.response.status_code)
                continue
        menu = json.loads(page.read_bytes())
        for name, key in shelves(location).items():
            dest = folder / (key + ".json")
            if (
                dest.exists() and time.time() - dest.stat().st_mtime < 20 * 3600
            ) or name not in menu:
                continue
            slug = menu[name]
            if not re.fullmatch(r"[a-z0-9-]+", slug):
                continue
            path = venue_path(location) + "/items/" + slug
            try:
                rows = shelf(get(path), location, slug)
            except ValueError as exc:
                print(location, name, exc)
                continue
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (403, 429, 503):
                    raise
                print(location, name, exc.response.status_code)
                continue
            if rows or not dest.exists():
                save(dest, rows)
            print(location, name, len(rows), flush=True)


def attach(items, stores, dates, day, cache=CACHE):
    cutoff = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    for location, branch in BRANCHES.items():
        key = "wolt-" + location
        listing = {}
        for tag in shelves(location).values():
            path = cache / location / (tag + ".json")
            if not path.exists():
                continue
            for row in json.loads(path.read_bytes()):
                if (
                    row["area"] != branch.area
                    or row.get("store") != key
                    or not cutoff <= row["sourceDay"] <= day
                ):
                    continue
                prev = listing.get(row["id"])
                if not prev or prev["sourceDay"] < row["sourceDay"]:
                    listing[row["id"]] = row
        if listing:
            stores[key] = branch.label
            dates[key] = max(i["sourceDay"] for i in listing.values())
            items.extend(listing.values())


if __name__ == "__main__":
    with httpx.Client(timeout=40, follow_redirects=True) as client:
        collect(client)
