"""Small public online grocery catalogues. No user address, checkout or credentials."""

import json
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import httpx

from products import fold, measure, ore
from sources.cache import save

ZONE = ZoneInfo("Europe/Copenhagen")
CACHE = Path(__file__).resolve().parents[2] / "data/webshops"
HELSAM = "https://helsam.dk"
MOTATOS = "https://www.motatos.dk"
SPECIALISTS: dict[str, str] = json.loads(
    (CACHE.parents[1] / "shared/dk-webshops.json").read_bytes()
)
LOCAL = {
    "smau": ("aarhus", "Aarhus", "SMAU · Frederiksgade 60"),
    "skafte": ("kobenhavn", "København", "Skafte · Park Allé 352A, Brøndby"),
    "mxevent": (
        "kobenhavn",
        "København",
        "MX Eventudlejning · Malervangen 11, Glostrup",
    ),
    "fadoelslageret": (
        "grindsted",
        "Grindsted",
        "Fadøl’s Lageret · Bemsigvej 6, Grindsted",
    ),
}
SHELVES = [
    "drikke",
    "kaffe",
    "kolonial",
    "pasta-ris-madgryn",
    "konserves-og-madmix",
    "krydderi-og-smagsgivere",
    "sauce-dressing-olier",
    "korn-gryn-og-muesli",
    "mel-bagning-dessert",
    "marmelade-sylt",
    "torrede-frugter-og-fro",
    "brod-kiks-kager",
    "chokolade",
    "chips-snacks",
    "nodder-naturslik",
]


def today():
    return datetime.now(ZONE).date().isoformat()


def cached(path):
    return (
        path.exists()
        and datetime.fromtimestamp(path.stat().st_mtime, ZONE).date().isoformat()
        == today()
    )


def row(store, key, title, stamp, price, previous, link, image, qty, unit, source):
    return {
        "store": store,
        "id": store + "-" + str(key),
        "source": source,
        "sourceDay": stamp,
        "online": True,
        "price": price,
        "sale": previous > price,
        "codes": [],
        "qty": qty,
        "unit": unit,
        "link": link,
        "image": image,
        "name": title,
        "h": [[stamp.replace("-", ""), price]],
    }


def helsam_rows(entries, stamp):
    for product in entries:
        if product.get("product_type") not in {
            "Fødevarer",
            "Fødevare tilsætningsstof",
        } or not product.get("title"):
            continue
        if not re.fullmatch(r"[a-z0-9-]+", product["handle"]):
            continue
        pictures = [
            v["src"]
            for v in product.get("images", [])
            if v.get("src", "").startswith("https://cdn.shopify.com/")
        ]
        for variant in product["variants"]:
            price = ore(variant.get("price"))
            if not variant.get("available") or price <= 0 or not variant.get("id"):
                continue
            title = product["title"].replace(" | ", " · ")
            if variant.get("title") and variant["title"] != "Default Title":
                title += " · " + variant["title"]
            # Shopify grams is shipping weight, which includes the packaging.
            qty, unit = measure(title)
            link = (
                HELSAM
                + "/products/"
                + product["handle"]
                + "?variant="
                + str(variant["id"])
            )
            yield row(
                "helsam",
                variant["id"],
                title,
                stamp,
                price,
                ore(variant.get("compare_at_price")),
                link,
                pictures[0] if pictures else None,
                qty,
                unit,
                "shopify",
            )


def check_currency(html):
    return bool(
        re.search(r'Shopify\.currency\s*=\s*\{"active":"DKK"', html)
        and re.search(r'Shopify\.country\s*=\s*"DK"', html)
    )


def collect_helsam(client, cache=CACHE):
    dest = cache / "helsam.json"
    backoff = cache / "helsam-backoff.json"
    if cached(dest) or (
        backoff.exists() and json.loads(backoff.read_bytes()) > time.time()
    ):
        return
    try:
        html = client.get(HELSAM + "/").raise_for_status().text
        if not check_currency(html):
            raise ValueError("Unexpected Helsam currency")
        time.sleep(5)
        url = HELSAM + "/collections/mad-drikke/products.json?limit=250"
        block = client.get(url).raise_for_status().json()["products"]
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 429:
            retry = error.response.headers.get("Retry-After", "")
            save(
                backoff,
                time.time() + max(48 * 3600, int(retry) if retry.isdigit() else 0),
            )
        raise
    data = list(helsam_rows(block, today()))
    if data:
        save(dest, data)


def motatos_products(html):
    """Use only the products linked in the public category, never recommendations from another page."""
    paths = set(re.findall(r'href="(/produkt/[a-z0-9-]+)"', html))
    decoder = json.JSONDecoder()
    for part in re.finditer(
        r"<script[^>]*>self\.__next_f\.push\((.*?)\)</script>", html, re.DOTALL
    ):
        if "computed_variations" not in part[1]:
            continue
        data = json.loads(part[1])
        if len(data) != 2 or not isinstance(data[1], str):
            continue
        payload = data[1]
        for m in re.finditer(r'"attributes":(?=\{"computed_variations":)', payload):
            try:
                attrs, _ = decoder.raw_decode(payload[m.end() :])
            except ValueError:
                continue
            if (attrs.get("path") or {}).get("alias") in paths:
                yield attrs


def motatos_rows(product, stamp):
    if product.get("out_of_stock") or not product.get("path"):
        return
    for v in product["computed_variations"]:
        if (
            not v.get("stock")
            or v["stock"] < 1
            or (v.get("multipack_quantity") or 1) > 1
        ):
            continue
        sku = v["sku"]
        details = v["prices"]
        amount = details["price"]
        price = amount["amount"]
        if (
            amount.get("currency_code") != "DKK"
            or not isinstance(price, int)
            or price <= 0
            or not re.fullmatch("[A-Za-z0-9_-]+", sku)
        ):
            continue
        title = v["title"].strip()
        brand = (product.get("computed_brand") or {}).get("name")
        if brand and fold(brand) not in fold(title):
            title = brand + " " + title
        size = (v.get("size") or "").strip()
        size = re.sub(
            r"^(\d+(?:[.,]\d+)?\s*(?:kg|g|l|ml|cl))\s*[x×]\s*(\d{1,2})$",
            r"\2 × \1",
            size,
            flags=re.IGNORECASE,
        )
        qty, unit = measure(size)
        if not size:
            qty, unit = measure(title)
        if size and fold(size) not in fold(title):
            title += " · " + size
        per = re.fullmatch(
            r"([0-9.,]+)\s*kr\./(kg|l)",
            details.get("comparison_price") or "",
            re.IGNORECASE,
        )
        if per and qty:
            value = ore(per[1].replace(".", "").replace(",", "."))
            if (per[2].lower() == "kg") != (unit == "g") or abs(
                price * 1000 / qty - value
            ) > 2:
                qty, unit = 0, ""
        img = next(
            (
                x["uri"]
                for x in v.get("computed_images", ())
                if urlparse(x.get("uri", "")).netloc == "productimages.motatos.com"
                and x["uri"].startswith("https:")
            ),
            None,
        )
        link = MOTATOS + product["path"]["alias"]
        result = row(
            "motatos",
            sku,
            title,
            stamp,
            price,
            (details.get("old_price") or {}).get("amount", 0),
            link,
            img,
            qty,
            unit,
            "direct",
        )
        if v.get("max_purchase"):
            result["limit"] = v["max_purchase"]
        if v.get("best_before"):
            result["bestBefore"] = date.fromisoformat(v["best_before"]).isoformat()
        if (table := details.get("price_table")) and table.get("min_qty", 0) > 1:
            result["discountThreshold"] = table["min_qty"]
        yield result


def motatos_page(html, day):
    return [r for p in motatos_products(html) for r in motatos_rows(p, day)]


def collect_motatos(client, cache=CACHE):
    for category in SHELVES:
        path = cache / "motatos" / (category + ".json")
        if cached(path):
            continue
        time.sleep(4)
        r = client.get(MOTATOS + "/kategori/" + category).raise_for_status()
        data = motatos_page(r.text, today())
        print("Motatos", category, len(data), flush=True)
        if data:
            save(path, data)


def attach(items, stores, dates, day, cache=CACHE, *, areas=None):
    cutoff = (date.fromisoformat(day) - timedelta(days=2)).isoformat()
    rows = {}
    files = [cache / "helsam.json"]
    for store in SPECIALISTS:
        files.extend(sorted((cache / store).glob("*.json")))
    conflicts = set()
    for path in files:
        if not path.exists():
            continue
        for record in json.loads(path.read_bytes()):
            if not cutoff <= record["sourceDay"] <= day:
                continue
            previous = rows.get(record["id"])
            if not previous or previous["sourceDay"] < record["sourceDay"]:
                rows[record["id"]] = record
                conflicts.discard(record["id"])
            elif previous["sourceDay"] == record["sourceDay"] and (
                previous["price"],
                previous["qty"],
                previous["unit"],
            ) != (record["price"], record["qty"], record["unit"]):
                conflicts.add(record["id"])
    for record in rows.values():
        if record["id"] in conflicts:
            continue
        key = record["store"]
        if key in LOCAL:
            if areas is None:
                continue
            area, city, branch = LOCAL[key]
            record.update(area=area, branch=branch)
            location = areas.setdefault(area, {"name": city, "branches": {}})
            location["branches"][key] = branch
        stores[key] = SPECIALISTS[key]
        dates[key] = max(dates.get(key, ""), record["sourceDay"])
        items.append(record)


if __name__ == "__main__":
    with httpx.Client(timeout=40, follow_redirects=True) as client:
        collect_helsam(client)
        collect_motatos(client)
