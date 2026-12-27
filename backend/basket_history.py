"""Compare the exact packs in one quote using dated records, never interpolation."""

from datetime import date, timedelta

from pricing import period
from timing import specific


def observations(index, row, line, packs, days, scope=None):
    """One lowest available point per line and date. A tie prefers the chosen listing."""
    points = {}
    if row.get("flyer") or not specific(row):
        return points
    rows = (row,) if scope is None else index.exact(row, scope)
    for other in rows:
        if other.get("flyer") or not specific(other) or index.stale(other):
            continue
        for stamp, price in period(other, index.day, days):
            if price <= 0:
                continue
            key = (price, other["id"] != row["id"], other["id"])
            old = points.get(stamp)
            if (
                old
                and (old["price"], old["item_id"] != row["id"], old["item_id"]) <= key
            ):
                continue
            points[stamp] = {
                "line": line,
                "item_id": other["id"],
                "store": other["store"],
                "day": stamp,
                "price": price,
                "packs": packs,
                "total": price * packs,
            }
    return points


def aggregate(index, chosen, days, scope=None):
    lines = {
        a["line"]: observations(
            index, index.rows[a["id"]], a["line"], a["packs"], days, scope
        )
        for a in chosen
    }
    missing = [line for line, points in lines.items() if not points]
    result: dict = {
        "missing": missing,
        "independent_low": None,
        "same_day_low": None,
        "shared_days": 0,
    }
    if missing or not lines:
        return result
    lows = [
        min((by_day[d] for d in sorted(by_day, reverse=True)), key=lambda a: a["total"])
        for by_day in lines.values()
    ]
    result["independent_low"] = {"total": sum(a["total"] for a in lows), "lines": lows}
    dates = set.intersection(*(set(points) for points in lines.values()))
    result["shared_days"] = len(dates)
    if dates:
        # A tie on total is reported at its most recent occurrence.
        total, stamp = min(
            (
                (sum(by_day[d]["total"] for by_day in lines.values()), d)
                for d in sorted(dates, reverse=True)
            ),
            key=lambda row: row[0],
        )
        result["same_day_low"] = {
            "day": stamp,
            "total": total,
            "lines": [by_day[stamp] for by_day in lines.values()],
        }
    return result


def compare(index, plan, days, scope):
    selected = plan["assignments"]
    return {
        "days": days,
        "start": (date.fromisoformat(index.day) - timedelta(days=days - 1)).isoformat(),
        "end": index.day,
        "current_subtotal": plan["subtotal"],
        "basis": "recorded_pack_price_times_quantity",
        "excludes": [
            "deposit",
            "fees",
            "quantity_limits",
            "bundles",
            "stock",
            "assumed_pack_sizes",
            "maximum_stores",
        ],
        "chosen": aggregate(index, selected, days),
        "same_code": aggregate(index, selected, days, scope),
    }
