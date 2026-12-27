"""Offline smoke test against the snapshot day. See research/README.md for sources."""

import gzip
import json
import re
from collections import Counter
from pathlib import Path

from market import Market, Scope
from product_groups import group_rows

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


def audit(market):
    scope = Scope(channel="store")
    failures = []
    for query, (kind, exclude) in COOP.items():
        rows = market.search(query, scope)
        cards = group_rows(market, rows, query, scope)
        stores = {r["store"] for r in rows}
        if len(stores) < 2:
            failures.append(f"{query} has fewer than two chains")
        print(
            f"{query:12} {len(rows):4} offers {len(cards):4} results {len(stores):2} chains"
        )
        for r in rows:
            if (
                r.get("kind") != kind
                or re.search(exclude, r["name"], re.IGNORECASE)
                or r["price"] <= 0
                or not scope.includes(r)
                or (kind == "milk" and query not in r["name"].lower().replace(" ", ""))
            ):
                failures.append(f"{query} check {r['id']} {r['name']}")
        for card in cards[:3]:
            print(f"  {card['store']} {card['price'] / 100:.2f} kr {card['name'][:65]}")
        for card in cards:
            if group := card.get("product_group"):
                offers = [market.rows[uid] for uid in group["listing_ids"]]
                if (
                    card["price"] != min(r["price"] for r in offers)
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
                    or not set(group["stores"]) <= stores
                ):
                    failures.append(f"{query} check group {group['path']}")
    for key, group in market.products.items():
        if not any(r.get("nameMatch") and not r.get("flyer") for r in group):
            continue
        for field in ("kind", "form", "container", "abv", "flavour"):
            values = {r[field] for r in group if r.get(field) is not None}
            if len(values) > 1:
                failures.append(f"Conflicting {field} in {key}: {values}")
    return failures


if __name__ == "__main__":
    with gzip.open(Path(__file__).resolve().parents[1] / "data/dk.mobile.gz") as stream:
        index = Market(json.load(stream))
    print(index.day, "in-store, no member offers")
    print(
        "Inferred shelf links",
        Counter(
            "multi" if r["codes"] else "suggested"
            for r in index.current
            if r.get("nameMatch") and not r.get("flyer")
        ),
    )
    problems = audit(index)
    if problems:
        raise SystemExit("\n".join(problems))
