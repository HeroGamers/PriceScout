"""Replay completed price falls chronologically against a local compact snapshot.

Run from the root with PYTHONPATH=backend backend/.venv/bin/python research/price_patterns.py.
The reference evaluation counts at most one forecast after each observed recovery.
"""

import gzip
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median

import patterns
from snapshot import changes


def replay(items, stamp):
    end = date.fromisoformat(stamp).toordinal()
    totals = defaultdict(list)
    for row in items:
        if (
            row.get("sizeConflict")
            or row.get("flyer")
            or row.get("groupOffer")
            or row.get("upcoming")
        ):
            continue
        prices = changes(row)
        if len(prices) < 15:
            continue
        # The horizon is bounded by the seller's latest observed date.
        observed_to = min(end, date.fromisoformat(row["sourceDay"]).toordinal())
        events, _ = patterns.episodes(prices, observed_to)
        for j, recovery in enumerate(events):
            if j < 6:
                continue
            t = recovery["end"]
            past = patterns.completed_in_year(events[: j + 1], t)
            candidate = patterns.cadence(past)
            if not candidate or candidate + 3 + patterns.MAX_SPELL > observed_to:
                continue
            if recovery["base"] <= median(y["low"] for y in past):
                continue
            outcome = events[j + 1]["start"] if j + 1 < len(events) else None
            success = bool(outcome and abs(outcome - candidate) <= 3)
            baseline = past[-1]["start"] * 2 - past[-2]["start"]
            totals[date.fromordinal(t).year].append(
                (
                    success,
                    bool(outcome and abs(outcome - baseline) <= 3),
                    row["id"],
                    row["store"],
                )
            )
    return totals


if __name__ == "__main__":
    with gzip.open(Path(__file__).resolve().parents[1] / "data/dk.mobile.gz") as stream:
        snapshot = json.load(stream)
    print("Snapshot", snapshot["day"])
    for year, samples in sorted(replay(snapshot["items"], snapshot["day"]).items()):
        print(
            year, len(samples), "forecasts on", len({x[2] for x in samples}), "listings"
        )
        print(
            "Within 3 days:",
            sum(x[0] for x in samples),
            "last interval:",
            sum(x[1] for x in samples),
        )
