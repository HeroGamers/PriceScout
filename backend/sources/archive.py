"""One-way historical imports. Never resurrect an unavailable listing as a price."""

import json
import re
from collections import defaultdict
from datetime import date, timedelta
from urllib.parse import urlparse

import httpx

from products import fold, measure, ore
from sources import madpris

NEMLIG = "https://dagligepriser.dk/data/latest-canonical.nemlig.compressed.json"
FOCUS = (
    "pepsi max",
    "monster",
    "hakket oksekød",
    "asparges",
    "smør",
    "kaffe",
    "vodka",
    "øl",
    "mælk",
)
CACHE = madpris.CACHE / "archive"


def record(row, points, source):
    # Store only real change points from prior, unambiguous days.
    old = row["h"]
    if not old:
        return
    before = min(t for t, _ in old)
    added = {}
    for stamp, price in points:
        if stamp < before and price > 0:
            added[stamp] = price
    if not added:
        return
    result = []
    for stamp, price in sorted(added.items()):
        if not result or result[-1][1] != price:
            result.append([stamp, price])
    row["h"] = [*old, *reversed(result)]
    row.setdefault("historySources", []).append(
        {"name": source, "count": len(result), "first": min(added), "last": max(added)}
    )


def attach_daglige(items, entries, path):
    if not path.exists():
        return
    feed = json.loads(path.read_bytes())
    by_id = {
        row["id"]: row
        for row in items
        if row["store"] == "nemlig" and not row.get("flyer") and row["qty"]
    }
    for sku, name, h in entries(feed, include_missing=True):
        row = by_id.get("nemlig-" + sku)
        if not row or fold(row["name"]) != fold(name):
            continue
        if (row["qty"], row["unit"]) != (h[0][2], h[0][3]):
            continue
        record(
            row,
            (
                (t, ore(p))
                for t, p, q, u in h
                if (q, u) == (row["qty"], row["unit"]) and p
            ),
            "dagligepriser",
        )


def get_key(row):
    """Treat only exact retailer product URLs as foreign keys."""
    parsed = urlparse(row.get("url") or "")
    store = row.get("store")
    if (
        store == "Nemlig"
        and parsed.hostname == "www.nemlig.com"
        and (m := re.search(r"-(\d{5,10})/?$", parsed.path))
    ):
        return "nemlig-" + m[1]
    return None


def collect_history(client, day, cache=CACHE):
    """Optional one-time seed of the most requested Danish searches."""
    cache.mkdir(parents=True, exist_ok=True)
    records = {}
    for term in FOCUS:
        path = cache / (fold(term).replace(" ", "-") + "-scoped.json")
        if not path.exists():
            block = madpris.get(
                client, "products", {"q": term, "stores": "Nemlig", "sort": "store"}
            )
            if not isinstance(block.get("products"), list):
                continue
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(block, ensure_ascii=False))
            tmp.replace(path)
        for product in json.loads(path.read_bytes())["products"]:
            if get_key(product) and product.get("product_id"):
                records[product["product_id"]] = product
    ids = sorted(records)
    for start in range(0, len(ids), 100):
        batch = ids[start : start + 100]
        path = cache / f"history-{start}.json"
        if path.exists():
            continue
        end = date.fromisoformat(day)
        request = {
            "product_ids": batch,
            "from": (end - timedelta(days=365)).isoformat(),
            "to": day,
        }
        raw = madpris.get(client, "products/price-history/batch", request)
        out = []
        for product in raw.get("products", []):
            if product["product_id"] in batch and product.get("observations"):
                out.append(
                    {
                        "record": records[product["product_id"]],
                        "observations": product["observations"],
                    }
                )
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, ensure_ascii=False))
        tmp.replace(path)
        print(path.name, len(out), sum(len(o["observations"]) for o in out), flush=True)


def attach_observations(items, cache=CACHE):
    by_key = {i["id"]: i for i in items if i["store"] == "nemlig" and i["qty"]}
    recorded = defaultdict(list)
    legacy = defaultdict(dict)
    for path in sorted(cache.glob("history-*.json")):
        for record_set in json.loads(path.read_bytes()):
            product = record_set["record"]
            key = get_key(product)
            if not key or key not in by_key:
                continue
            item = by_key[key]
            if fold(product["name"]) != fold(item["name"].split(" · ")[0]) or measure(
                product.get("size") or ""
            ) != (item["qty"], item["unit"]):
                continue
            for point in record_set["observations"]:
                if (
                    point["store"] != product["store"]
                    or not point.get("canonical_amount")
                    or not point.get("price_dkk")
                ):
                    continue
                if (float(point["canonical_amount"]), point["canonical_unit"]) != (
                    item["qty"],
                    item["unit"],
                ):
                    continue
                stamp = date.fromisoformat(point["recorded_at"]).strftime("%Y%m%d")
                value = ore(point["price_dkk"])
                if value <= 0 or stamp >= item["h"][0][0]:
                    continue
                if (
                    point.get("price_status") == "observed"
                    and point.get("observation_confidence") == "direct_observed"
                    and point.get("size_provenance") == "observed"
                ):
                    recorded[key].append((stamp, value))
                elif (
                    point.get("observation_confidence") == "legacy_daily_snapshot"
                    and point.get("size_provenance") == "assumed_current"
                    and point.get("price_status") in (None, "observed")
                ):
                    legacy[key][stamp] = value
    for key, points in recorded.items():
        record(by_key[key], points, "madpris")
    for key, older in legacy.items():
        row = by_key[key]
        dates = {t for t, _ in row["h"]}
        possible = [
            [t, p] for t, p in sorted(older.items(), reverse=True) if t not in dates
        ]
        if possible:
            row["legacyHistory"] = possible


if __name__ == "__main__":
    with httpx.Client(timeout=50) as session:
        collect_history(session, date.today().isoformat())
