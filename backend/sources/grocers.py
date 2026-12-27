"""Public product cards for Danish food webshops. No postcode or checkout."""

import re
import time
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from products import fold, measure, ore
from sources.cache import save
from sources.webshops import CACHE, cached, row, today

AAR = "https://www.aarstiderne.com"
ORGANIC = "https://www.okologisk-supermarked.dk"
DEPARTMENTS = [
    "frugt",
    "groent",
    "koed-fisk",
    "broed",
    "mejeri",
    "mejeri/smor-aeg-haevemidler",
    "mejeri/ost",
    "mejeri/syrnede-produkter",
    "kolonial",
    "snacks-soede-sager",
    "plantebaseret",
    "storkoeb",
    "nye-varer",
]
PANTRY = [
    "foedevarer-tilbud-7344c1",
    "boenner-512c1",
    "ris-184c1",
    "kaffe-2712c1",
    "gryn-og-flager-528c1",
    "pasta-nudler-183c1",
    "broed-521c1",
    "linser-511c1",
    "mel-527c1",
    "sukker-og-soedemidler-518c1",
    "noedder-530c1",
    "olier-515c1",
    "morgenmads-produkter-180c1",
]


def text(element):
    return " ".join(element.get_text(" ", strip=True).split()) if element else ""


def dkk(raw):
    m = re.fullmatch(r"((?:\d{1,3}\.)*\d{1,3}|\d+)(,\d{1,2})?(?: (?:DKK|kr\.?))?", raw)
    return ore(m[1].replace(".", "") + (m[2] or "").replace(",", ".")) if m else 0


def price(box):
    if not box or not box.select_one('meta[itemprop="priceCurrency"][content="DKK"]'):
        return 0
    return dkk(text(box.select_one('span[itemprop="price"]')))


def aar_rows(html, stamp):
    doc = BeautifulSoup(html, "html.parser")
    for item in doc.select("a.js-product-item[data-item-no][href]"):
        sku = str(item["data-item-no"])
        url = str(item["href"])
        if not re.fullmatch(r"\d{3,12}", sku) or not re.fullmatch(
            r"/dagligvarer/[a-z0-9/-]+", url
        ):
            continue
        if not item.select_one('button[data-action="addToBasket"]:not([disabled])'):
            continue
        heading = text(item.select_one(".product-list__title"))
        details = text(item.select_one(".product-list__short-description"))
        size, _, desc = details.partition("|")
        size = size.strip()
        regular = price(
            item.select_one('.product-list__price[data-prop="PriceDetails.Price"]')
        )
        if (
            not regular
            or not heading
            or re.search(
                "udsolgt|ikke tilgængelig|pant|måltidskasse", text(item), re.IGNORECASE
            )
        ):
            continue
        qty, unit = measure(size)
        if re.search(r"\b(?:ca|min|mindst|maks|max|cirka)\b", size, re.IGNORECASE):
            qty, unit = 0, ""
        rate_box = item.select_one(".product-list__price-pr-unit")
        rate = price(rate_box)
        if rate and qty:
            basis = {"g": "/kg", "ml": "/l"}[unit]
            if (
                not text(rate_box).endswith(basis)
                or abs(regular * 1000 / qty - rate) > 2
            ):
                qty, unit = 0, ""
        img = item.select_one(
            'img[itemprop=image][src^="https://assetsv4.aarstiderne.com/"]'
        )
        name = heading + (" · " + size if size else "")
        data = row(
            "aarstiderne",
            sku,
            name,
            stamp,
            regular,
            0,
            AAR + url,
            str(img["src"]) if img else None,
            qty,
            unit,
            "direct",
        )
        # A description can distinguish e.g. a house brand of skimmed milk.
        # Only add a specific milk type, never index recipe or serving text.
        if (
            match := re.match(
                r"(minimælk|letmælk|skummetmælk|sødmælk)\b", desc.strip(), re.IGNORECASE
            )
        ) and match[1].casefold() not in fold(heading):
            data["name"] += " · " + match[1]
        yield data
        offer = item.select_one(".product-list__price--member")
        member = price(offer)
        if 0 < member < regular and text(offer).startswith("Medlemspris"):
            yield {
                **data,
                "id": data["id"] + "-member",
                "member": True,
                "price": member,
                "h": [[stamp.replace("-", ""), member]],
            }


def organic_rows(html, stamp):
    for card in BeautifulSoup(html, "html.parser").select(".prodWrapper"):
        a = card.select_one(".prodName a[href]")
        if (
            not a
            or not card.select_one(
                'input[type="submit"][value="Læg i indkøbsvogn"]:not([disabled])'
            )
            or not card.select_one('input[name="AMOUNT"][value="1"]')
        ):
            continue
        m = re.fullmatch(r"/shop/[a-z0-9-]+-(\d+)p\.html", str(a["href"]))
        title = text(a)
        prices = text(card.select_one(".prodPrice"))
        if (
            not m
            or not title
            or not prices.endswith(" DKK")
            or re.search("udsolgt|ved køb|ekskl|fra-pris|pant", title, re.IGNORECASE)
        ):
            continue
        p = dkk(prices)
        if not p:
            continue
        image = card.select_one('.prodImg a img[src^="/images/"]')
        img = urljoin(ORGANIC, str(image["src"])) if image else None
        qty, unit = measure(title)
        offer = row(
            "oekologisk-supermarked",
            m[1],
            title,
            stamp,
            p,
            0,
            ORGANIC + str(a["href"]),
            img,
            qty,
            unit,
            "direct",
        )
        offer["sale"] = bool(card.select_one(".bp_relatedproductsSavingBadge"))
        yield offer


def collect_pages(client, shop, paths, parser, cache, *, delay=4):
    pause = cache / shop / "pause-until"
    if pause.exists() and float(pause.read_text()) > time.time():
        return
    for key, url in paths:
        path = cache / shop / (key.replace("/", "-") + ".json")
        if cached(path):
            continue
        time.sleep(delay)
        res = client.get(url)
        if res.status_code in {403, 429}:
            save(pause, str(time.time() + 48 * 3600))
        if res.status_code == 404:
            continue
        res.raise_for_status()
        rows = list(parser(res.content, today()))
        if rows:
            save(path, rows)
        print(shop, key, len(rows), flush=True)


def collect_aar(client, cache=CACHE):
    collect_pages(
        client,
        "aarstiderne",
        [(key, AAR + "/dagligvarer/" + key) for key in DEPARTMENTS],
        aar_rows,
        cache,
    )


def collect_organic(client, cache=CACHE):
    collect_pages(
        client,
        "oekologisk-supermarked",
        [(key, ORGANIC + "/shop/" + key + ".html") for key in PANTRY],
        organic_rows,
        cache,
    )


if __name__ == "__main__":
    with httpx.Client(timeout=40, follow_redirects=True) as client:
        collect_aar(client)
        collect_organic(client)
