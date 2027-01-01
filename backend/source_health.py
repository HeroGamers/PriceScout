"""Price provenance, distinct from barcode enrichment and historical backfills."""

import json
from collections import Counter, defaultdict

from market import Scope
from pricing import PRICE_AGE, evidence

AGGREGATORS = {
    "etilbudsavis",
    "hverdag",
    "minetilbud",
    "tilbudsugen",
    "madpris",
    "dagligepriser",
}


def coverage(index):
    def empty_counts():
        return Counter(current=0, upcoming=0, stale=0, aged_out=0)

    feeds = defaultdict(empty_counts)
    stores = defaultdict(empty_counts)
    totals = empty_counts()
    for (store, source), count in index.aged_out.items():
        feeds[source]["aged_out"] += count
        stores[store]["aged_out"] += count
        totals["aged_out"] += count
    scope = Scope(channel="store")
    for rows, window in ((index.current, "current"), (index.upcoming, "upcoming")):
        for row in rows:
            source = evidence(row)
            values = Counter({window: 1})
            if window == "current":
                values.update(
                    {
                        "stale": int(index.stale(row)),
                        "flyers": int(bool(row.get("flyer"))),
                        "print_verified": int(
                            bool(row.get("printEvidence")) or source == "print-flyer"
                        ),
                        "barcodes": int(bool(row.get("codes"))),
                        "aggregated": int(source in AGGREGATORS),
                    }
                )
                if scope.includes(row):
                    values["in_store"] = 1
                    values["in_store_aggregated"] = int(source in AGGREGATORS)
            feeds[source].update(values)
            stores[row["store"]].update(values)
            totals.update(values)
    return {
        "day": index.day,
        "snapshot_day": index.snapshot_day,
        "freshness": PRICE_AGE,
        "totals": totals,
        "feeds": sorted(
            [
                {"source": key, "aggregator": key in AGGREGATORS, **counts}
                for key, counts in feeds.items()
            ],
            key=lambda x: -x.get("current", 0),
        ),
        "stores": [
            {
                "store": key,
                "name": index.stores[key],
                "date": index.dates.get(key),
                **counts,
            }
            for key, counts in sorted(stores.items())
        ],
    }


def collection(path):
    if not path.exists():
        return None
    status = json.loads(path.read_bytes())
    return {
        "day": status["day"],
        "status": status["status"],
        "failures": [tag for tag, state in status["attempts"].items() if state != "ok"],
    }


def changes(previous, items):
    """Review candidates only. A recycled SKU or an expiring promotion can explain a change."""
    before = Counter(evidence(row) for row in previous["items"])
    after = Counter(evidence(row) for row in items)
    losses = [
        {"source": key, "before": count, "after": after[key]}
        for key, count in before.items()
        if count >= 50 and after[key] * 2 < count
    ]
    current = {r["id"]: r for r in items if not r.get("flyer")}
    flags = []
    for old in previous["items"]:
        row = current.get(old["id"])
        if (
            not row
            or old.get("flyer")
            or row["store"] != old["store"]
            or old["name"] != row["name"]
            or evidence(row) != evidence(old)
        ):
            continue
        size = (
            old["qty"]
            and row["qty"]
            and row["unit"] == old["unit"]
            and row["qty"] != old["qty"]
        )
        jump = min(row["price"], old["price"]) * 3 <= max(row["price"], old["price"])
        if size or jump:
            flags.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "store": row["store"],
                    "reason": "pack" if size else "price",
                    "unit": row["unit"],
                    "before": [old["qty"], old["price"]],
                    "after": [row["qty"], row["price"]],
                }
            )
    return {
        "previous_day": previous["day"],
        "coverage_losses": losses,
        "flagged": len(flags),
        "examples": flags[:50],
    }
