"""Public Danish drink prices with explicit pack quantities and pant.

The allowlist contains product pages and two small JustMore shelves. No cart
URLs, discovery crawl, prices excluding VAT or guessed single-can barcodes.
All prices stored in PriceScout are for one purchasable lot before pant.
"""

import json
import re
import time
from html import unescape

from bs4 import BeautifulSoup

from paths import SHARED
from products import global_code, measure, ore
from sources.cache import retry_after, save
from sources.grocers import dkk, text
from sources.retail import attr
from sources.webshops import CACHE, cached, check_currency, row, today

ORIGIN = {
    "skafte": "https://skafte.dk",
    "justmore": "https://justmore.dk",
    "fadoelslageret": "https://www.fadoelslageret.dk",
    "koebogspar": "https://koebogspar.dk",
    "bodyman": "https://www.bodyman.dk",
    "mxevent": "https://mxeventudlejning.dk",
}
PAGES: dict[str, list[str]] = json.loads((SHARED / "dk-drink-pages.json").read_bytes())


def product_nodes(doc):
    for node in doc.select('script[type="application/ld+json"]'):
        try:
            records = json.loads(node.string or "")
        except ValueError:
            continue
        if isinstance(records, dict):
            records = records.get("@graph", [records])
        if isinstance(records, list):
            for record in records:
                if isinstance(record, dict) and record.get("@type") in (
                    "Product",
                    "ProductGroup",
                ):
                    yield record


def single_offer(product, stamp):
    """Require one current DKK offer per SKU. Reject ranges and ex-VAT metadata."""
    offers = product.get("offers")
    if isinstance(offers, list) and len(offers) == 1:
        offers = offers[0]
    if (
        not isinstance(offers, dict)
        or offers.get("@type") != "Offer"
        or offers.get("priceCurrency") != "DKK"
        or offers.get("availability")
        not in {"https://schema.org/InStock", "http://schema.org/InStock"}
        or not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,2})?", str(offers.get("price")))
        or ore(offers["price"]) <= 0
        or str(offers.get("priceValidUntil", stamp))[:10] < stamp
        or str(offers.get("validFrom", stamp))[:10] > stamp
        or offers.get("valueAddedTaxIncluded", True) is not True
    ):
        return
    specs = offers.get("priceSpecification", [])
    if isinstance(specs, dict):
        specs = [specs]
    if not isinstance(specs, list) or any(
        not isinstance(part, dict)
        or part.get("valueAddedTaxIncluded", True) is not True
        for part in specs
    ):
        return
    return offers


def article(shop, key, name, stamp, price, link, image, count, ml, pant, **terms):
    if not (1 <= count <= 48 and 150 <= ml <= 2000 and price >= count * 100 and name):
        return
    if isinstance(image, list):
        image = next(iter(image), None)
    if isinstance(image, dict):
        image = image.get("url")
    origin = "https://img.justmore.dk" if shop == "justmore" else ORIGIN[shop]
    if not isinstance(image, str) or not image.startswith(origin + "/"):
        image = None
    item = row(
        shop, key, name, stamp, price, 0, link, image, count * ml, "ml", "direct"
    )
    item.update(pieces=count, pieceSize=ml, **terms)
    if pant is not None:
        item.update(deposit=pant, depositSource="retailer" if pant else "no-dk-pant")
    yield item


def justmore(doc, stamp):
    for card in doc.select(".product-container"):
        line = text(card)
        title, _, conditions = line.partition(" Bemærk at prisen er inkl. pant på ")
        match = re.match(
            r"(\d+(?:,\d{1,2})?) kr\. inkl moms Min.{0,12}køb: (\d{1,2}) (dåser|flasker|stk) á (\d+,\d\d) "
            r"\(inkl\. moms\) Min\. køb: \2 \3 á \4 På lager: .{0,85}?Varenr\.: ([A-Z]*\d+)\b",
            conditions,
        )
        link = attr(card, "a.product-container-image[href]", "href")
        if not match or not re.fullmatch(r"https://justmore\.dk/[a-zA-Z0-9-]+", link):
            continue
        name = title.removesuffix(" - pris inkl pant")
        volume, unit = measure(name)
        count = int(match[2])
        deposit, each = dkk(match[1]), dkk(match[4])
        if unit != "ml" or not deposit or count < 2 or not each:
            continue
        yield from article(
            "justmore",
            match[5],
            name,
            stamp,
            (each - deposit) * count,
            link,
            attr(card, "img", "src"),
            count,
            volume,
            deposit * count,
            minimumUnits=count,
            container="can"
            if match[3] == "dåser"
            else "bottle"
            if match[3] == "flasker" or "flaske" in name
            else None,
            listedUnitPrice=each,
            depositIncluded=True,
        )


def bodyman(doc, records, stamp):
    if len(records) != 1:
        return
    group = records[0]
    products = group.get("hasVariant") if group["@type"] == "ProductGroup" else [group]
    if not isinstance(products, list):
        return
    pant = 0 if "har ikke dansk pant" in text(doc).lower() else None
    for p in products:
        if (
            not isinstance(p, dict)
            or p.get("@type") != "Product"
            or not (offer := single_offer(p, stamp))
        ):
            continue
        sku = str(p.get("sku", ""))
        name = unescape(str(p.get("name", "")))
        target = str(offer.get("url", ""))
        if (
            not re.fullmatch("FP[0-9]+-[0-9]+", sku)
            or offer.get("sku") != sku
            or not re.fullmatch(
                r"https://www\.bodyman\.dk/24-x-monster-[a-z0-9-]+/" + sku + r"\.html",
                target,
            )
            or not re.match(r"24 x Monster\b", name, re.IGNORECASE)
        ):
            continue
        # The printed volume applies to a single can even if it is in the
        # middle of the name ("24 x Monster Energy Ultra, 50 cl, White").
        name = name.removeprefix("24 x ")
        if measure(name) != (500, "ml"):
            continue
        name = re.sub(
            r",?\s*(?:500\s*ml|50\s*cl)\b,?", "", name, flags=re.IGNORECASE
        ).strip()
        yield from article(
            "bodyman",
            sku,
            name,
            stamp,
            ore(offer["price"]),
            target,
            p.get("image"),
            24,
            500,
            pant,
            container="can"
            if re.search(r"\bdåse(?:r)?\b", text(doc), re.IGNORECASE)
            else None,
        )


def rows(html, stamp, shop, path):
    doc = BeautifulSoup(html, "html.parser")
    if shop == "justmore":
        yield from justmore(doc, stamp)
        return
    link = ORIGIN[shop] + path
    if attr(doc, 'link[rel="canonical"]', "href") != link:
        return
    records = list(product_nodes(doc))
    if shop == "bodyman":
        yield from bodyman(doc, records, stamp)
        return
    if not records or any(r["@type"] != "Product" for r in records):
        return
    # Some Shopify templates duplicate the JSON-LD. They must agree on
    # identity, status and price. Only the first block supplies the SKU.
    offers = [single_offer(r, stamp) for r in records]
    if (
        any(o is None for o in offers)
        or len(
            {
                (o.get("url"), ore(o["price"]), unescape(r.get("name", "")))
                for r, o in zip(records, offers)
                if o
            }
        )
        != 1
    ):
        return
    product, offer = records[0], offers[0]
    assert offer is not None
    price = ore(offer["price"])
    url = offer["url"]
    name = unescape(product.get("name", "")).strip()
    image = product.get("image")
    sku = str(product.get("sku", "")).strip()
    if shop == "koebogspar":
        sku = str(offer.get("sku", ""))
        if (
            not re.fullmatch("[0-9]{8,18}", sku)
            or url != link + "?variant=" + sku
            or name != text(doc.select_one("h1"))
            or not check_currency(str(doc))
            or not re.search(r"\(inkl\. pant\)$", name, re.IGNORECASE)
            or not re.search(
                r"\bpris(?:en)? er inklusive 1 kr\. pant", text(doc), re.IGNORECASE
            )
            or not (
                m := re.search(
                    r"\b(\d+,\d\d) kr\b", text(doc.select_one(".product__price"))
                )
            )
            or dkk(m[1]) != price
        ):
            return
        qty, unit = measure(name)
        if (
            unit != "ml"
            or qty not in {250, 330, 500}
            or re.search(r"\d\s*[x×]", name, re.IGNORECASE)
        ):
            return
        code = offer.get("gtin13")
        for item in article(
            shop,
            sku,
            re.sub(r"\s*\(inkl\. pant\)$", "", name, flags=re.IGNORECASE),
            stamp,
            price - 100,
            url,
            image,
            1,
            qty,
            100,
            depositIncluded=True,
            container="can"
            if re.search(r"\bdåse\b", text(doc), re.IGNORECASE)
            else None,
        ):
            if global_code(code) and len(code) == 13:
                item["codes"] = [code]
            yield item
        return
    if url != link:
        return
    if shop == "skafte":
        details = text(doc)
        size = re.search(
            r"\b(\d{1,2})\s*x\s*(\d{1,3})\s*cl\b",
            text(doc.select_one("h1")),
            re.IGNORECASE,
        )
        info = re.search(
            r"Varenr: (\d+) Antal: (\d+) stk\. Indhold liter i alt: ([0-9,]+) l\b",
            details,
        )
        amount = re.search(
            r"Pris pr\. (?:papkasse|kasse|ramme) med moms: (\d+,\d\d) kr", details
        )
        deposit = re.search(r"Pant i alt med moms: (\d+,\d\d) kr", details)
        if (
            not size
            or not info
            or sku != info[1]
            or size[1] != info[2]
            or not amount
            or dkk(amount[1]) != price
            or not deposit
            or "emballageafgift" in details.lower()
            or not text(doc.select_one("h1")).startswith(name)
        ):
            return
        count, ml = int(size[1]), 10 * int(size[2])
        if count * ml != dkk(info[3]) * 10:
            return
        if "Pant pr. flaske med moms:" in details and "flaske" not in name.lower():
            name += " · Flaske"
        yield from article(
            shop, sku, name, stamp, price, link, image, count, ml, dkk(deposit[1])
        )
        return
    summary = doc.select_one(".summary")
    if not summary:
        return
    label = text(summary)
    display = text(summary.select_one(".price"))
    cost = re.match(r"(\d+,\d\d) kr\.", display, re.IGNORECASE)
    if not cost or dkk(cost[1]) != price:
        return
    if shop == "fadoelslageret":
        size = re.search(
            r"Indhold: (\d+(?:,\d)?) cl\.? pr\. (?:dåse|flaske) Antal: (\d+) stk", label
        )
        deposit = re.search(
            r"vare tillægges pant på (\d+,\d\d)\.- DKK", label, re.IGNORECASE
        )
        if (
            not size
            or not deposit
            or not re.fullmatch("[0-9]+", sku)
            or name != text(doc.select_one("h1"))
            or "ekskl. moms" not in display
        ):
            return
        yield from article(
            shop,
            sku,
            name,
            stamp,
            price,
            link,
            image,
            int(size[2]),
            dkk(size[1]) // 10,
            dkk(deposit[1]),
            preorder="BESTILLINGSVARE" in label,
            container="can" if "pr. dåse" in size[0] else "bottle",
        )
    elif shop == "mxevent":
        title = text(doc.select_one("h1"))
        pack = re.fullmatch(r"(.+) \((\d+)x(\d+)cl\) \+ pant", title, re.IGNORECASE)
        deposit = re.search(
            r"Pant tillæg pr\. ramme (\d+(?:,\d\d)?) kr\. inkl\. moms",
            label,
            re.IGNORECASE,
        )
        if (
            not pack
            or not deposit
            or name != title + " - MX Eventudlejning"
            or "inkl. moms" not in display
            or f"{pack[2]} stk. x {pack[3]} cl" not in label
        ):
            return
        yield from article(
            shop,
            path.strip("/"),
            pack[1],
            stamp,
            price,
            link,
            image,
            int(pack[2]),
            int(pack[3]) * 10,
            dkk(deposit[1]),
            preorder=True,
            container="can" if "Dåse Sodavand" in label else None,
        )


def destination(cache, shop, path):
    return cache / shop / (path.strip("/").replace("/", "-") + ".json")


def collect(client, shop, cache=CACHE):
    pause = cache / (shop + "-backoff.json")
    if pause.exists() and float(pause.read_text()) > time.time():
        return
    for path in PAGES[shop]:
        if not re.fullmatch(r"/[0-9A-Za-z/-]+(?:\.html)?", path):
            raise ValueError("Invalid product path")
        dest = destination(cache, shop, path)
        if (
            cached(dest)
            or dest.exists()
            and dest.stat().st_mtime > time.time() - 20 * 3600
        ):
            continue
        time.sleep(13)
        reply = client.get(ORIGIN[shop] + path, follow_redirects=False)
        if reply.status_code in {404, 410}:
            save(dest, [])
            continue
        if reply.status_code != 200:
            save(pause, retry_after(reply))
            reply.raise_for_status()
            return
        products = list(rows(reply.text, today(), shop, path))
        save(dest, products)
        print(shop, path, len(products), flush=True)
