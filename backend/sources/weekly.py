"""Public Danish offers exposed by the Tilbudsugen chain pages' 'Indlæs alle' action."""

import json
import re
import time
from datetime import datetime
from decimal import Decimal
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

from paths import DATA, SHARED
from products import fold, ore

CACHE = DATA / "tilbudsugen"
ORIGIN = "https://www.tilbudsugen.dk"
STATIC = "https://static.tilbudsugen.dk/"
REVIEWS = {
    key: review
    for review in json.loads((SHARED / "dk-flyer-reviews.json").read_bytes())
    if review["source"] == "tilbudsugen"
    for key in review["images"]
}


def picture(item):
    # Use the same public <img src> as the chain page. The raw thumbnails
    # in the data feed aren't intended to be loaded directly in a browser.
    url = item.get("imageUrl") or ""
    if not url.startswith(STATIC):
        return None
    return f"{ORIGIN}/_next/image?url={quote(url, safe='')}&w=640&q=75"


def apply_review(row, item):
    """Keep pictured flavour hints tied to a specific dated ad, never a GTIN."""
    review = REVIEWS.get(row["id"])
    if (
        not review
        or review["variant"] != (item.get("productVariant") or {}).get("id")
        or review["images"][row["id"]] != (item.get("imageUrl") or "").split("/")[-1]
        or not row["image"]
        or review["name"] != row["name"].split(" · ")[0]
        or (review["starts"], review["ends"]) != (row["starts"], row["ends"])
        or item.get("unitType") != "ds."
        or review["cans"] != row.get("packCount")
        or row["unit"] != "ml"
        or row["qty"] != review["cans"] * review["ml"]
    ):
        return
    label = review["pictured"]
    row.update(
        picturedVariant=label,
        aliases=label,
        family=fold(label),
        variants=True,
    )
    if review.get("plusPant") and 0 < review["ml"] < 1000:
        row.update(deposit=100 * review["cans"], depositSource="pant-a")


CHAINS = {
    218: ("superbrugsen", "SuperBrugsen"),
    130: ("kvickly", "Kvickly"),
    54: ("brugsen", "Brugsen"),
    328: ("365discount", "365discount"),
    147: ("lovbjerg", "Løvbjerg"),
    6: ("abc", "ABC Lavpris"),
    138: ("letkob", "Letkøb"),
    162: ("netto", "Netto"),
    93: ("fotex", "Føtex"),
    24: ("bilka", "Bilka"),
    184: ("rema1000", "REMA 1000"),
    139: ("lidl", "Lidl"),
    151: ("meny", "MENY"),
    157: ("minkobmand", "Min Købmand"),
    207: ("spar", "SPAR"),
    338: ("bigdollar", "BigDollar"),
}
ZONE = ZoneInfo("Europe/Copenhagen")


def collect(client, cache=CACHE, *, skip_stores=()):
    cache.mkdir(parents=True, exist_ok=True)
    pending = []
    for chain, (key, _) in CHAINS.items():
        if key in skip_stores:
            continue
        dest = cache / (key + ".json")
        if dest.exists() and dest.stat().st_mtime > time.time() - 16 * 3600:
            continue
        pending.append((chain, key, dest))
    if not pending:
        return
    ref = client.get(ORIGIN + "/partner/superbrugsen-122?tfsf=1").raise_for_status()
    block = re.search(
        r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', ref.text, re.DOTALL
    )
    if not block:
        raise ValueError("Missing partner list")
    result = json.loads(block[1])["props"]["pageProps"]["searchResult"]
    totals = {row["id"]: row["count"] for row in result["optionsForFilters"]["chains"]}
    for chain, key, dest in pending:
        count = totals.get(chain, 0)
        if count <= 0 or count > 2500:
            continue
        params = {
            "chain[]": chain,
            "page": 1,
            "numberPerPage": count,
            "useProductNameParentCategories": 1,
            "triggeredFromSearchField": 1,
            "sortBy": "productCategory",
            "sortDirection": "ASC",
        }
        time.sleep(2.5)
        r = client.get(
            ORIGIN + "/api/api/product-offers-search/dk", params=params
        ).raise_for_status()
        page = r.json()["pageOfOrganicProductOffers"]
        rows = page["items"]
        if (
            not rows
            or len(rows) < page["totalNumberOfItems"]
            or any(i["chain"]["id"] != chain for i in rows)
        ):
            print(
                "Incomplete weekly catalogue",
                key,
                len(rows),
                page["totalNumberOfItems"],
                flush=True,
            )
            continue
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(page, ensure_ascii=False))
        tmp.replace(dest)
        print(key, len(rows), flush=True)


def parse(item, stamp):
    if (
        item.get("countryCode") != "DK"
        or item.get("isBorderShop")
        or item.get("currency") != "DKK"
        or item["chain"]["id"] not in CHAINS
    ):
        return None
    store, _ = CHAINS[item["chain"]["id"]]
    brand = item.get("brand") or {}
    name = item["productName"]["productName"]
    price = ore(item["price"])
    if not name or price <= 0:
        return None
    for part in (brand.get("name"), brand.get("parentName")):
        if part and fold(part) not in fold(name):
            name = f"{part} {name}"
    units = int(item["units"] or 1)
    value = Decimal(item.get("quantity") or "0")
    unit = {"LTR": "ml", "KGM": "g"}.get(item.get("quantityUnitCode"), "")
    qty = float(value * 1000 * units) if unit else 0
    per = item.get("pricePerFullUnitOfQuantityType")
    # Reject unit price discrepancies rather than passing on a misleading bargain.
    if qty <= 0 or qty > 25000 or (per and abs(price * 1000 / qty - ore(per)) > 2):
        unit = ""
        qty = 0
    # Føtex, 27–31 Dec 2026, p. 26. The 50–150 cl spirits ad includes
    # Punch Club bag-in-box. Its upper bound cannot size individual bottles.
    uncertain_size = (
        store == "fotex"
        and item["startDate"] == "2026-12-27"
        and item["endDate"] == "2026-12-31"
        and price == 8900
        and (str(item["id"]), name)
        in {("11458569", "Bacardi Rom"), ("11458571", "Baileys Original Likør")}
        and qty == 1500
        and unit == "ml"
    )
    if uncertain_size:
        qty, unit = 0, ""
    details = []
    if value > 0 and not uncertain_size:
        size = format(value.normalize(), "f").replace(".", ",")
        details.append(
            (str(units) + " × " if units > 1 else "")
            + size
            + " "
            + item["quantityType"].rstrip(".")
        )
    tags = [d["value"] for d in item.get("definedDescription") or [] if d.get("value")]
    tags.extend(n["name"] for n in item.get("specificNote") or [] if n.get("name"))
    details.extend(tags)
    if details:
        name += " · " + " / ".join(details)
    url = f"{ORIGIN}/single/{item['id']}"
    row = {
        "store": store,
        "id": f"{store}-tu-{item['id']}",
        "name": name,
        "price": price,
        "unit": unit,
        "qty": qty,
        "codes": [],
        "h": [],
        "category": ((item.get("productVariant") or {}).get("category") or {}).get(
            "name"
        ),
        "source": "tilbudsugen",
        "sourceDay": stamp,
        "image": picture(item),
        "link": url,
        "starts": item["startDate"],
        "ends": item["endDate"],
        "sale": True,
        **({"fromPrice": True} if "Fra" in tags else {}),
        "flyer": True,
        "groupOffer": True,
        **({"member": True} if any("medlem" in s.lower() for s in tags) else {}),
        **({"variants": True} if "fl. var." in tags else {}),
        **({"online": True} if "Webshop" in tags or "Online" in tags else {}),
        **({"packCount": units} if units > 1 else {}),
    }
    if uncertain_size:
        row.update(sizeConflict=True, variants=True)
    apply_review(row, item)
    return row


def offers(day, cache=CACHE):
    seen = set()
    for chain, (key, label) in CHAINS.items():
        file = cache / (key + ".json")
        if not file.exists():
            continue
        stamp = datetime.fromtimestamp(file.stat().st_mtime, ZONE).date().isoformat()
        for item in json.loads(file.read_bytes())["items"]:
            if item["chain"]["id"] != chain or item["endDate"] < day:
                continue
            row = parse(item, stamp)
            if not row:
                continue
            fingerprint = (key, row["name"], row["price"], row["starts"], row["ends"])
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            yield label, row


if __name__ == "__main__":
    with httpx.Client(timeout=40, follow_redirects=True) as session:
        collect(session)
