"""Small, evidence-labelled answers for shopping tools."""

from collections import Counter
from datetime import date, timedelta
from statistics import median
from typing import Annotated

from pydantic import Field

import shelves
from planner import Filters
from pricing import describe, period, unrestricted
from timing import specific


class CompareBatch(Filters):
    item_ids: list[
        Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,119}$")]
    ] = Field(min_length=1, max_length=20)
    days: int = Field(default=90, ge=1, le=365)


def summary(index, row):
    item = index.render(row)
    return {
        k: item[k]
        for k in (
            "id",
            "store",
            "store_name",
            "name",
            "qty",
            "unit",
            "price",
            "unit_price",
            "unit_basis",
            "product_path",
            "sourceDay",
            "source",
            "stock",
            "member",
            "starts",
            "ends",
            "limit",
            "deposit",
            "limited",
            "bundle",
            "sale",
            "badges",
            "label_evidence",
            "stale",
            "channel",
        )
        if k in item
    }


def frequency(row, day, price):
    end = (date.fromisoformat(day) - date(1970, 1, 1)).days
    values = {
        d: p
        for a, b, p in row.get("dailyRuns", [])
        for d in range(max(a, end - 90), min(b + 1, end))
    }
    if len(values) < 5:
        return None
    return {
        "days_observed": len(values),
        "at_or_below": sum(v <= price for v in values.values()),
        "window_days": 90,
    }


def evaluate(index, row, days, price=None):
    value = price if price is not None else row["price"]
    good = specific(row) and not index.stale(row) and not row.get("upcoming")
    points = (
        [p for p in period(row, index.day, days + 1) if p[0] < index.day]
        if good
        else []
    )
    stats = describe(points, value)
    return {
        "as_of": index.day,
        "minor_unit": "øre",
        "item": summary(index, row),
        "evaluated_price": value,
        "window_days": days,
        "confidence": "ambiguous_or_inactive"
        if not good
        else "insufficient_history"
        if len(points) < 5
        else "recorded_changes",
        "prior_changes": stats,
        "below_median_percent": round(
            100 * (stats["median"] - value) / stats["median"], 1
        )
        if len(points) >= 5 and stats["median"] > 0
        else None,
        "observed_frequency": frequency(row, index.day, value) if good else None,
        "historical_pattern": row.get("drops")
        if good and (row.get("drops") or {}).get("window_365_ends") == index.day
        else None,
    }


def comparisons(index, request):
    scope = request.scope()
    results = []
    for uid in request.item_ids:
        row = index.rows.get(uid)
        if not row:
            results.append({"id": uid, "status": "unknown_or_expired"})
            continue
        options = [
            r for r in index.exact(row, scope) if specific(r) and not index.stale(r)
        ]
        results.append(
            {
                "id": uid,
                "status": "matched" if options else "no_eligible_listing",
                "listing_count": len(options),
                "offers": [evaluate(index, r, request.days) for r in options[:5]],
            }
        )
    return {**index.metadata(), "items": results}


def category(row):
    return row.get("kind") or row.get("category")


def browse(index, scope, kind, limit, offset, *, department="", label=""):
    rows = [
        row
        for row in index.current
        if (category(row) or department or label)
        and scope.includes(row)
        and not index.stale(row)
        and specific(row)
    ]
    listings = bool(kind or department or label)
    if not listings:
        counts = Counter(category(row) for row in rows)
        values = [{"category": name, "count": n} for name, n in counts.most_common()]
    else:
        values = sorted(
            (
                r
                for r in shelves.select(rows, department, label)
                if not kind or category(r) == kind
            ),
            key=lambda r: r["price"],
        )
    page = values[offset : offset + limit]
    return {
        **index.metadata(),
        "total": len(values),
        "next_offset": offset + limit if len(values) > offset + limit else None,
        "departments": {k: v["title"] for k, v in shelves.DEPARTMENTS.items()},
        "labels": {k: v["title"] for k, v in shelves.LABELS.items()},
        "items": [summary(index, r) for r in page] if listings else page,
    }


def can_feature(row, day):
    """Keep the same BilkaToGo stock requirement as both front-page feeds."""
    stock = row.get("stock")
    if not stock:
        return not (row["store"] == "bilkatogo" and row.get("source") == "madpris")
    return (
        0 < stock["inStock"] <= stock["checked"]
        and stock["day"] >= row.get("sourceDay", "")
        and 0 <= (date.fromisoformat(day) - date.fromisoformat(stock["day"])).days <= 1
    )


def deals(index, scope, q, kind, days, percent, limit, offset):
    rows = index.search(q, scope) if q else index.current
    ranked = []
    cutoff = (date.fromisoformat(index.day) - timedelta(days=days)).strftime("%Y%m%d")
    today = index.day.replace("-", "")
    for row in rows:
        if (
            (kind and category(row) != kind)
            or not scope.includes(row)
            or not can_feature(row, index.day)
            or not specific(row)
            or index.stale(row)
        ):
            continue
        prices = [p for d, p in row.get("h", ()) if cutoff <= d < today]
        if "h" not in row:
            prices = [
                int(point[9:])
                for point in row.get("series", "").split("|")
                if cutoff <= point[:8] < today
            ]
        if len(prices) < 5 or min(prices) <= 0:
            continue
        typical = median(prices)
        drop = 100 * (typical - row["price"]) / typical
        if drop >= percent and drop > 0:
            ranked.append((drop, row))
    ranked.sort(key=lambda pair: -pair[0])
    seen = set()
    hits = []
    for _, row in ranked:
        keys = unrestricted(row)
        if keys & seen:
            continue
        hits.append(row)
        seen.update(keys)
    return {
        **index.metadata(),
        "total": len(hits),
        "next_offset": offset + limit if len(hits) > offset + limit else None,
        "items": [evaluate(index, r, days) for r in hits[offset : offset + limit]],
    }
