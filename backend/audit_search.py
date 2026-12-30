"""Offline search benchmark against the snapshot day. See research/README.md for sources."""

import argparse
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

from flyer_replay import replay
from market import Market, Scope, distinct
from paths import DATA
from pricing import evidence
from product_groups import group_rows
from source_health import AGGREGATORS

# Independent expectations, not derived from the query parser.
COOP = {
    "bananer": ("banana", r"smoothie|grød|yoghurt|mos\b"),
    "øl": ("beer", r"ginger beer|pølser"),
    "æbler": ("apple", r"juice|most|mos\b|grød"),
    "pærer": ("pear", r"\bled\b|watt|lyspære|juice|sirup"),
    "minimælk": ("milk", r"kakao|yoghurt"),
    "tomater": ("tomato", r"hakkede|flåede|dåse|makrel"),
    "agurker": ("cucumber", r"syltede|maske|eddike"),
    "letmælk": ("milk", r"kakao|yoghurt"),
    "sødmælk": ("milk", r"kakao|yoghurt"),
    "avocado": ("avocado", r"tern|olie|guacamole|shampoo"),
}


def inferred_conflicts(market):
    failures = []
    for key, group in market.products.items():
        if not any(r.get("nameMatch") and not r.get("flyer") for r in group):
            continue
        for field in ("kind", "form", "container", "abv", "flavour"):
            values = {r[field] for r in group if r.get(field) is not None}
            if len(values) > 1:
                failures.append(f"Conflicting {field} in {key}: {values}")
    return failures


ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "research/dk-queries.json"


def cases(suite):
    for section, entries in suite.items():
        for key, values in entries.items():
            if isinstance(values, list):
                for q in values:
                    yield section, q, key
            else:
                yield section, key, values


def matches_pack(row, pack):
    count, _, size = pack.rpartition("x")
    pieces = row.get("pieces") or row.get("packCount") or 1
    if pack.endswith("stk"):
        return pieces == int(pack[:-3])
    amount = int(size.rstrip("gml"))
    return (
        not row.get("sizeConflict")
        and row["unit"] == size.lstrip("0123456789")
        and row["qty"] == amount * int(count or 1)
        and (not count or pieces == int(count))
    )


def represented(ad, rows):
    # A shelf price or another flyer may have replaced duplicate evidence.
    for r in rows:
        if ad["id"] == r["id"]:
            return True
        family = ad.get("family") or ad.get("offerKey")
        if (
            family
            and ad["qty"]
            and family == (r.get("family") or r.get("offerKey"))
            and all(ad[k] == r[k] for k in ("store", "qty", "unit", "price"))
            and all(bool(ad.get(k)) == bool(r.get(k)) for k in ("fromPrice", "member"))
        ):
            return True
    return False


def source_impact(candidates):
    scenarios = {
        "all": set(),
        "without_aggregators": AGGREGATORS,
        **{f"without_{key}": {key} for key in sorted(AGGREGATORS)},
    }
    report = {}
    for key, excluded in scenarios.items():
        counts = {
            q: len({r["store"] for r in rows if evidence(r) not in excluded})
            for q, rows in candidates.items()
        }
        report[key] = {
            "found": sum(n > 0 for n in counts.values()),
            "multi_store": sum(n >= 2 for n in counts.values()),
            "empty": [q for q, n in counts.items() if not n],
        }
    return report


def benchmark(index, suite):
    scope = Scope(channel="store")
    titles = defaultdict(list)
    for r in index.current:
        if r.get("source") == "tilbudsugen" and scope.includes(r):
            titles[r["name"].partition(" · ")[0].strip()].append(r)
    results = {}
    failures = []
    coverage = []
    cache = {}
    candidates = {}

    def search(q):
        if q not in cache:
            candidates[q] = index.search(q, scope, collapse=False)
            cache[q] = distinct(candidates[q])
        return cache[q]

    for section, q, target in cases(suite):
        if q in results:
            raise ValueError(f"Duplicate query {q}")
        rows = search(q)
        cards = group_rows(index, rows, q, scope)
        stores = {r["store"] for r in rows}
        info = {
            "section": section,
            "offers": len(rows),
            "results": len(cards),
            "stores": sorted(stores),
            "top": [r["id"] for r in cards[:5]],
        }
        results[q] = info
        if not rows:
            coverage.append(q)
        if any(not scope.includes(r) or r["price"] <= 0 for r in rows):
            failures.append(f"{q} invalid price or out of scope")
        if section == "coop":
            if len(stores) < 2:
                failures.append(f"{q} has fewer than two chains")
            for r in rows:
                if (
                    r.get("kind") != target
                    or re.search(COOP[q][1], r["name"], re.IGNORECASE)
                    or (
                        target == "milk" and q not in r["name"].lower().replace(" ", "")
                    )
                ):
                    failures.append(f"{q} check {r['id']} {r['name']}")
            for card in cards[:3]:
                print(
                    f"{q} {card['store']} {card['price'] / 100:.2f} kr {card['name'][:65]}"
                )
        elif section == "categories":
            wrong = [r["id"] for r in rows if r.get("kind") not in target.split("|")]
            if wrong:
                failures.append(f"{q} wrong category {wrong[:3]}")
        elif section == "packs":
            if any(not matches_pack(r, target) for r in rows):
                failures.append(f"{q} incorrect pack")
        elif section == "aliases":
            expected = {r["id"] for r in search(target)}
            missing = expected - {r["id"] for r in rows}
            if missing:
                failures.append(f"{q} misses {len(missing)} offers for {target}")
        elif section == "flyers":
            ads = titles[target]
            info["advertised"] = sorted({ad["store"] for ad in ads})
            missing_ads = [ad["id"] for ad in ads if not represented(ad, rows)]
            if missing_ads:
                failures.append(f"{q} missing flyer offers {missing_ads}")
        elif section == "groups":
            matches = [r for r in cards if r.get("productKey") == target]
            if (
                any(
                    scope.includes(r) and not r.get("upcoming") and not index.stale(r)
                    for r in index.products.get(target, ())
                )
                and len(matches) != 1
            ):
                failures.append(f"{q} expected one {target} group")
        for card in cards:
            group = card.get("product_group")
            if group:
                offers = [index.rows[uid] for uid in group["listing_ids"]]
                if (
                    card["price"] != min(r["price"] for r in offers)
                    or set(group["stores"]) != {r["store"] for r in offers}
                    or len(
                        {
                            (
                                r["qty"],
                                r["unit"],
                                r.get("pieces") or r.get("packCount") or 1,
                            )
                            for r in offers
                        }
                    )
                    != 1
                ):
                    failures.append(f"{q} inconsistent group {group['path']}")
    return {
        "day": index.day,
        "queries": results,
        "source_impact": source_impact({q: candidates[q] for q in results}),
        "empty": coverage,
        "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--history", type=Path, help="Local Hverdag tilbud-YYYY.json archive"
    )
    parser.add_argument("--report", type=Path, help="Save machine-readable results")
    parser.add_argument(
        "--baseline", type=Path, help="Compare against a previous JSON report"
    )
    args = parser.parse_args()
    with gzip.open(DATA / "dk.mobile.gz") as stream:
        index = Market(json.load(stream))
    suite = json.loads(SUITE.read_bytes())
    suite["coop"] = {q: kind for q, (kind, _) in COOP.items()}
    report = benchmark(index, suite)
    for scenario, result in report["source_impact"].items():
        print(scenario, result["found"], "found,", result["multi_store"], "multi-store")
    report["failures"].extend(inferred_conflicts(index))
    for section in suite:
        queries = [v for v in report["queries"].values() if v["section"] == section]
        print(
            section,
            sum(bool(v["offers"]) for v in queries),
            "/",
            len(queries),
            "with results",
        )
    if args.history:
        history = replay(
            json.loads(args.history.read_bytes()), index.day, suite["recurring"]
        )
        report["history"] = history
        print(
            "Archived records",
            history["records"],
            "starting",
            history["first_start"],
            "through",
            history["last_start"],
        )
        print(
            "Historical chain-weeks",
            sum(v["found"] for v in history["queries"].values()),
            "/",
            sum(v["expected"] for v in history["queries"].values()),
        )
        for q, record in history["queries"].items():
            if record["missing"]:
                report["failures"].append(
                    f"{q} missed {len(record['missing'])} archived chain-weeks"
                )
    if args.baseline:
        previous = json.loads(args.baseline.read_bytes())["queries"]
        lost = [q for q in report["empty"] if previous.get(q, {}).get("offers")]
        changed = [
            q
            for q, info in report["queries"].items()
            if q in previous and info["top"] != previous[q]["top"]
        ]
        report["comparison"] = {"newly_empty": lost, "changed_top_five": changed}
        print("Top five changed:", len(changed))
        report["failures"].extend(f"{q} lost all results" for q in lost)
    if args.report:
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print("No current results:", report["empty"])
    if report["failures"]:
        raise SystemExit("\n".join(report["failures"]))


if __name__ == "__main__":
    main()
