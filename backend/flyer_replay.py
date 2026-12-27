"""Offline evaluation only. Historical Hverdag records never enter the shopping index."""

from collections import defaultdict
from datetime import date

import extra
import product_groups
from market import Market, Scope
from products import enrich


def cohorts(archive, cutoff):
    """Replay each offer once on its first day, using the normal Hverdag adapter."""
    batches = defaultdict(lambda: defaultdict(list))
    cutoff_day = date.fromisoformat(cutoff)
    for uid, (chain, name, price, rate, unit, start, end) in enumerate(archive["recs"]):
        if date.fromisoformat(end) >= cutoff_day:
            continue
        if start > end or chain < 0 or name < 0:
            raise ValueError(f"Bad archived offer {uid}")
        title, _, desc = archive["names"][name].partition(" | ")
        batches[start][archive["chains"][chain]].append(
            [title, desc, price, rate, unit, start, end, uid]
        )
    for day, by_chain in sorted(batches.items()):
        docs = [
            {
                "chain": chain,
                "updated": day,
                "fields": [
                    "navn",
                    "beskrivelse",
                    "pris",
                    "enhedspris",
                    "enhed",
                    "fra",
                    "til",
                    "tilbudId",
                ],
                "items": values,
            }
            for chain, values in by_chain.items()
        ]
        rows = list(extra.flyers(docs, day))
        enrich(rows)
        product_groups.assign(rows)
        stores = {extra.FLYERS[c]: c for c in by_chain}
        # Keep the denominator independent of adapter filtering and enrichment.
        originals = [
            (extra.FLYERS[c], r[0].strip().casefold())
            for c, records in by_chain.items()
            for r in records
        ]
        yield (
            originals,
            Market(
                {
                    "items": rows,
                    "day": day,
                    "stores": stores,
                    "dates": dict.fromkeys(stores, day),
                }
            ),
        )


def replay(archive, cutoff, recurring):
    """One vote per chain and ISO start week per title, across repeated imports."""
    found = defaultdict(set)
    counts = defaultdict(set)
    records = 0
    days = []
    for originals, index in cohorts(archive, cutoff):
        days.append(index.day)
        records += len(originals)
        week = date.fromisoformat(index.day).strftime("%G-W%V")
        present = set()
        for store, title in originals:
            counts[title].add((store, week))
            present.add(title)
        for q, title in recurring.items():
            if title not in present:
                continue
            for hit in index.search(q, Scope(channel="store")):
                if hit["name"].partition(" · ")[0].strip().casefold() == title:
                    found[q].add((hit["store"], week))
    if not days:
        raise ValueError("No expired offers in the supplied archive")
    return {
        "records": records,
        "first_start": days[0],
        "last_start": days[-1],
        "titles": dict(
            sorted(
                (
                    (title, len(keys))
                    for title, keys in counts.items()
                    if len(keys) >= 2
                ),
                key=lambda pair: (-pair[1], pair[0]),
            )
        ),
        "queries": {
            q: {
                "expected": len(counts[title]),
                "found": len(found[q]),
                "missing": sorted(counts[title] - found[q]),
            }
            for q, title in recurring.items()
        },
    }
