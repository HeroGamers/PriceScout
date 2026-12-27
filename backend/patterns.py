"""Descriptive price-drop episodes from dated changes, not retailer campaign flags."""

from datetime import date, timedelta
from itertools import pairwise
from statistics import median
from typing import TypedDict

MAX_SPELL = 35
YEAR = 365


class ObservationMonth(TypedDict):
    month: str
    records: int
    starts: list[dict[str, str | int]]


def episodes(changes, as_of, *, since=None):
    """Return completed drops only, in start order, from newest-first change points.

    A fall of at least 15% followed by recovery to at least 95% of the prior
    price within 35 days counts once. Keep the lowest recorded price. An open
    fall or a multi-month gap is insufficient evidence of an earlier promotion.
    """
    result = []
    prev = 0
    before = 0
    active = None
    start = as_of - 2 * YEAR if since is None else since
    for stamp, price in reversed(changes):
        stamp = date.fromisoformat(stamp).toordinal()
        if not start <= stamp <= as_of or price <= 0:
            continue
        if active and stamp - active["start"] > MAX_SPELL:
            active = None
        if active:
            if price * 100 >= active["base"] * 95:
                result.append({**active, "end": stamp})
                active = None
            else:
                active["low"] = min(active["low"], price)
        elif prev and 0 < stamp - before <= 60 and price * 100 <= prev * 85:
            active = {"start": stamp, "base": prev, "low": price}
        prev = price
        before = stamp
    return result, active


def cadence(events):
    if len(events) < 7:
        return None
    recent = events[-9:]
    intervals = [b["start"] - a["start"] for a, b in pairwise(recent)]
    typical = round(median(intervals))
    deviations = [abs(i - typical) for i in intervals]
    if not 7 <= typical <= 42 or sum(d > 3 for d in deviations) > 1:
        return None
    expected = recent[-1]["start"] + typical
    if expected - 3 <= recent[-1]["end"]:
        return None
    return expected


def iso(day):
    return date.fromordinal(day).isoformat()


def completed_in_year(events, today):
    return [e for e in events if today - YEAR < e["start"] and e["end"] <= today]


def monthly_drops(row, day):
    """Two comparable 12-month periods for this listing, read on demand.

    Every month gets the full recovery window. Sparse change points can
    establish that a fall occurred, never the number of days it was on sale.
    """
    from snapshot import changes

    if any(row.get(k) for k in ("sizeConflict", "flyer", "groupOffer", "upcoming")):
        return None
    points = changes(row)
    if len(points) < 12:
        return None
    today = date.fromisoformat(day)
    # First excluded month. The preceding month ended at least 35 days ago.
    until = (today - timedelta(days=MAX_SPELL - 1)).replace(day=1)
    first = until.replace(year=until.year - 2)
    end = until.year * 12 + until.month - 1
    months: dict[str, ObservationMonth] = {}
    for offset in range(end - 24, end):
        y, m = divmod(offset, 12)
        name = f"{y:04d}-{m + 1:02d}"
        months[name] = {"month": name, "records": 0, "starts": []}
    for stamp, price in points:
        key = stamp[:4] + "-" + stamp[4:6]
        if key in months and price > 0:
            months[key]["records"] += 1
    series = list(months.values())
    if any(
        sum(m["records"] > 0 for m in year) < 6 for year in (series[:12], series[12:])
    ):
        return None
    events, _ = episodes(
        points, today.toordinal(), since=first.toordinal() - MAX_SPELL - 60
    )
    for event in events:
        start = iso(event["start"])
        if month := months.get(start[:7]):
            month["starts"].append({"day": start, "low": event["low"]})
    totals = [
        sum(len(m["starts"]) for m in year) for year in (series[:12], series[12:])
    ]
    if min(totals) < 2 or sum(totals) < 6:
        return None
    repeated = sorted(
        int(a["month"][-2:])
        for a, b in zip(series[:12], series[12:], strict=True)
        if a["starts"] and b["starts"]
    )
    return {
        "from": series[0]["month"],
        "through": series[-1]["month"],
        "recovery_days": MAX_SPELL,
        "count": sum(totals),
        "repeated_months": repeated,
        "months": series,
    }


def insights(row, day, *, details=False):
    """Fixed one-year view independent of the graph's zoom level."""
    from snapshot import changes

    if (
        row.get("sizeConflict")
        or row.get("flyer")
        or row.get("upcoming")
        or row.get("groupOffer")
    ):
        return None
    points = changes(row)
    if len(points) < 11:
        return None
    today = date.fromisoformat(day).toordinal()
    finished, active = episodes(points, today)
    completed = completed_in_year(finished, today)
    if len(completed) < 5:
        return None
    typical = median(e["low"] for e in completed)
    gaps = [b["start"] - a["start"] for a, b in pairwise(completed)]
    out: dict = {
        "count": len(completed),
        "typical_low": typical,
        "last_start": iso(completed[-1]["start"]),
        "median_interval_days": median(gaps),
        "window_365_ends": day,
    }
    expected = cadence(completed)
    if (
        expected is not None
        and not active
        and expected - 3 > today
        and not row.get("sale")
        and not row.get("future")
        and row["price"] > typical
        and row.get("sourceDay", "") >= iso(today - 3)
    ):
        out["estimate"] = {
            "from": iso(expected - 3),
            "through": iso(expected + 3),
            "method": "recent_intervals_v1",
        }
    if details:
        out["episodes"] = [
            {
                "drop": iso(r["start"]),
                "recovery": iso(r["end"]),
                "before": r["base"],
                "low": r["low"],
            }
            for r in reversed(completed)
        ]
    return out


def attach(items, day):
    for row in items:
        if result := insights(row, day):
            row["drops"] = result
