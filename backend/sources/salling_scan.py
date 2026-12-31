"""On-demand anonymous Salling product scans, scoped to the requested shop.

A reference store's shelf price is neither a chain price nor an online offer.
These checks never create catalogue rows or schedule background requests.
"""

import time
from decimal import Decimal

from products import global_code, ore
from sources import madpris

PRODUCT = "https://p-club.dsgapps.dk/api/cp/v2/productinfo"
# These are the two verified public request pairs. Never forward a client URL,
# store number, location, user agent, app key or customer credentials.
BRANCHES = {
    "salling-5253": {"store": "bilka", "branchId": "5253", "branch": "Bilka · 5253"},
    "salling-7339": {"store": "netto", "branchId": "7339", "branch": "Netto · 7339"},
}
SIZES = {
    "l": (1000, "ml"),
    "cl": (10, "ml"),
    "ml": (1, "ml"),
    "kg": (1000, "g"),
    "g": (1, "g"),
    "stk": (1, "pcs"),
}


def amount(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    d = Decimal(str(value))
    return d if d.is_finite() and 0 < d <= 1_000_000 else None


def parse(payload, code, source, day):
    branch = BRANCHES[source]
    if not isinstance(payload, dict) or not isinstance(payload.get("instore"), dict):
        return None
    item = payload["instore"]
    key = global_code(code)
    if not key or global_code(item.get("ean")) != key:
        return None
    for data in (payload, item):
        if str(data.get("storeId", branch["branchId"])) != branch["branchId"]:
            return None
    # Only the simple in-store price has verified semantics. In particular
    # never substitute a personal, loyalty or online price, or a price per kg.
    if any(
        item.get(k)
        for k in (
            "memberOnly",
            "requiresMembership",
            "isWeightItem",
            "isPersonal",
            "maxQuantity",
            "minQuantity",
            "quantityLimit",
        )
    ):
        return None
    price = amount(item.get("price"))
    if price is None or ore(price) <= 0 or price * 100 != ore(price):
        return None
    name = " ".join(
        dict.fromkeys(
            " ".join(field.split())
            for field in (item.get("description"), item.get("name"))
            if isinstance(field, str) and field.strip()
        )
    )
    if not name or len(name) > 250:
        return None
    row = {
        **branch,
        "source": source,
        "sourceDay": day,
        "codes": [item["ean"]],
        "name": name,
        "price": ore(price),
        "depositRequired": bool(item.get("deposit")),
        "deposit": None,
    }
    unit = str(item.get("contentsUnit") or "").lower().rstrip(".")
    size = amount(item.get("contents"))
    if size and unit in SIZES:
        multiplier, target = SIZES[unit]
        qty = size * multiplier
        if qty == int(qty):
            row.update(qty=int(qty), unit=target)
    return row


def by_barcode(client, code, day, cache, source):
    branch = BRANCHES[source]
    if not global_code(code):
        return None
    quota = cache / "salling"
    time.sleep(madpris.reserve(quota, "barcode", time.time(), 1.0))
    response = client.get(
        PRODUCT,
        params={"articleId": code, "storeId": branch["branchId"]},
        follow_redirects=False,
    )
    if response.status_code in {404, 204}:
        return None
    if response.status_code in {403, 429} or (
        response.is_error and "retry-after" in response.headers
    ):
        madpris.pause(quota, response)
        raise madpris.QuotaReached("salling")
    return parse(response.raise_for_status().json(), code, source, day)
