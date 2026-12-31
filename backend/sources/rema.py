"""REMA 1000 public catalogue and exact barcode search."""

import time

from products import global_code, measure, ore
from shelves import retailer_labels
from sources import madpris

SEARCH = "https://api.digital.rema1000.dk/api/search/products"


def rema_terms(price):
    return {
        "deposit": ore(price["deposit"]),
        "limit": price["max_quantity"],
        "over": ore(price["price_over_max_quantity"]),
        "sale": price["is_campaign"],
        "ends": price["ending_at"][:10] if price["ending_at"] else None,
        "rate": price["compare_unit_price"]
        if price["compare_unit"] in ["kg", "ltr"]
        else None,
        "basis": price["compare_unit"],
    }


def rema_listing(i, day, prior):
    if i["department"]["slug"] == "kiosk" and i["category"]["name"] not in (
        "Spiritus",
        "Shots",
    ):
        return None
    rows = sorted(i["prices"], key=lambda x: x["starting_at"] or "")
    active = [
        r
        for r in rows
        if (r["starting_at"] or "")[:10] <= day <= (r["ending_at"] or "9999-12-31")[:10]
    ]
    if not active:
        return None
    r = active[-1]
    p = ore(r["price"])
    if p <= 0:
        return None
    sku = str(i["id"])
    name = i["name"].capitalize() + " · " + i["underline"].strip(" /")
    q, u = measure(name)
    h, w, t = prior.get(sku, ([], 0, ""))
    if w != q or t != u:
        h = []
    if not h or h[0][1] != p:
        h.insert(0, [day.replace("-", ""), p])
    future = [
        {
            "day": x["starting_at"][:10],
            "price": ore(x["price"]),
            "terms": rema_terms(x),
        }
        for x in rows
        if (x["starting_at"] or "")[:10] > day and x["price"]
    ]
    badges = retailer_labels(i.get("labels"))
    return {
        "id": "rema1000-" + sku,
        **({"badges": badges} if badges else {}),
        "store": "rema1000",
        "link": f"https://shop.rema1000.dk/varer/{sku}",
        "sourceDay": day,
        "name": name,
        "price": p,
        "qty": q,
        "unit": u,
        "h": h,
        "codes": i["barcodes"],
        "image": (i["images"] or [{}])[0].get("small"),
        **rema_terms(r),
        "future": future,
        "limited": not i["is_available_in_all_stores"],
        **(
            {"frozen": True}
            if (i.get("temperature_zone") or "").startswith("frozen")
            else {}
        ),
        "category": i["category"]["name"],
    }


def by_barcode(client, code, day, cache):
    key = global_code(code)
    if not key:
        return None
    # Separate database and cooldown, same cross-process budget as the other adapter.
    quota = cache / "rema"
    time.sleep(madpris.reserve(quota, "barcode", time.time(), 2.0))
    response = client.get(
        SEARCH, params={"query": code, "page": 1, "per_page": 5}, follow_redirects=False
    )
    if response.status_code == 429:
        madpris.pause(quota, response)
        raise madpris.QuotaReached("rema")
    matches = [
        item
        for item in response.raise_for_status().json()["data"]
        if any(global_code(c) == key for c in item["barcodes"])
    ]
    if len(matches) != 1 or matches[0].get("is_weight_item"):
        return None
    row = rema_listing(matches[0], day, {})
    if row:
        row.update(codes=[code], codeSource="checked", source="rema1000")
    return row
