"""Read saved Danish Coop section responses offline. Never execute embedded requests."""

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pricescout_collectors.dk import coop

from products import fold
from sources.cache import save
from sources.leaflets import price_terms

CACHE = Path(__file__).resolve().parents[2] / "data/incito"
LABEL = re.compile(r"(.+), DKK (\d{1,5}(?:[.,]\d{1,2})?)")
ZONE = ZoneInfo("Europe/Copenhagen")


def nodes(view):
    yield view
    for child in view.get("child_views", []):
        if child.get("role") != "offer":
            yield from nodes(child)


def offers(root):
    for child in root.get("child_views", []):
        if child.get("role") == "offer":
            if not child.get("accessibility_hidden"):
                yield child
        else:
            yield from offers(child)


def clean(text):
    return " ".join(text.split())


def parse_offer(view):
    label = LABEL.fullmatch(clean(view.get("accessibility_label", "")))
    if not label or not view.get("id"):
        return None
    title, amount = label.groups()
    text = [
        clean(n["text"])
        for n in nodes(view)
        if n.get("view_name") == "TextView" and n.get("text")
    ]
    # Whole-kroner labels and superscript øre render differently. Treat the
    # last text node as a cross-check, never as the authoritative price.
    if len(text) != 3 or text[0] != title:
        return None
    terms = price_terms(
        "incito",
        {"title": title, "price": amount.replace(",", "."), "description": text[1]},
    )
    if not terms:
        return None
    price, qty, unit, _, extra = terms
    major, minor = divmod(price, 100)
    expected = {f"{major},{minor:02}", f"{major}.{minor:02}"}
    if minor:
        expected.add(str(price))
    else:
        expected.update({f"{major},-", f"{major}.-", str(major)})
    if text[2].replace(" ", "") not in expected:
        return None
    return {
        "id": view["id"],
        "title": title,
        "description": text[1],
        "price": price,
        "qty": qty,
        "unit": unit,
        **extra,
    }


def parse(catalog, sections):
    edition = catalog["id"]
    store = next(
        (
            k
            for k in coop.CHAINS
            if coop.home(k).rstrip("/") == catalog["dealer_url"].rstrip("/")
        ),
        None,
    )
    if (
        not store
        or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", edition)
        or "incito" not in catalog["types"]
        or catalog.get("all_stores") is not True
    ):
        raise ValueError("Expected a nationwide Coop Incito edition")
    dates = []
    for field in ("run_from", "run_till"):
        stamp = datetime.fromisoformat(catalog[field])
        if stamp.tzinfo is None:
            raise ValueError("Missing UTC offset")
        dates.append(stamp.astimezone(ZONE).date().isoformat())
    if dates[0] > dates[1]:
        raise ValueError("Reversed dates")
    rows = {}
    skipped = 0
    for section in sections:
        for view in offers(section):
            row = parse_offer(view)
            if row is None:
                skipped += 1
                continue
            if rows.setdefault(row["id"], row) != row:
                raise ValueError("Conflicting offer ID")
    if not rows:
        raise ValueError("No supported offer cards in section responses")
    return {
        "store": store,
        "edition": edition,
        "starts": dates[0],
        "ends": dates[1],
        "skipped": skipped,
        "offers": list(rows.values()),
    }


def key(name):
    return fold(name.partition(" · ")[0].replace("’", "'"))


def attach(items, upcoming, day, cache=CACHE):
    matches = defaultdict(list)
    for path in cache.glob("*.json"):
        book = json.loads(path.read_bytes())
        if book["ends"] < day:
            continue
        for ad in book["offers"]:
            matches[
                book["store"],
                book["starts"],
                book["ends"],
                key(ad["title"]),
                ad["price"],
                bool(ad.get("member")),
            ].append((book["edition"], ad))
    if not matches:
        return
    for row in items + upcoming:
        if not row.get("flyer") or row.get("fromPrice"):
            continue
        choices = matches[
            row["store"],
            row.get("starts"),
            row.get("ends"),
            key(row["name"]),
            row["price"],
            bool(row.get("member")),
        ]
        if len(choices) != 1:
            continue
        edition, ad = choices[0]
        if row["qty"] and (row["qty"], row["unit"]) != (ad["qty"], ad["unit"]):
            continue
        if any(
            row.get(k) and ad.get(k) and row[k] != ad[k] for k in ("limit", "packCount")
        ):
            continue
        row["incitoEvidence"] = {"edition": edition, "offer": ad["id"]}
        if ad.get("checkedRate"):
            row.update(qty=ad["qty"], unit=ad["unit"])
        for field in ("limit", "variableWeight", "packCount", "limited"):
            if ad.get(field):
                row[field] = ad[field]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("sections", type=Path, nargs="+")
    parser.add_argument(
        "--save", action="store_true", help="Replace local evidence for this edition"
    )
    args = parser.parse_args()
    book = parse(
        json.loads(args.catalog.read_bytes()),
        (json.loads(p.read_bytes()) for p in args.sections),
    )
    if args.save:
        save(CACHE / f"{book['store']}-{book['edition']}.json", book)
    print(json.dumps(book, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
