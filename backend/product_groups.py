"""Browsing groups are separate from exact barcode matches and basket substitution."""

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from flyer_matches import label, proposals
from pricing import channel
from products import fold, global_code

REVIEWED = json.loads(
    (Path(__file__).resolve().parents[1] / "shared/dk-product-links.json").read_bytes()
)
GTINS = {global_code(r["gtin"]): r for r in REVIEWED}
LABELS = {fold(label): r for r in REVIEWED for label in r["labels"]}
EXCLUDE = (
    "sizeConflict",
    "variantConflict",
    "strengthConflict",
    "fromPrice",
    "variableWeight",
    "machineRead",
    "preorder",
    "minimumUnits",
)


def candidate(row):
    if (
        not row.get("qty")
        or row["unit"] not in {"ml", "g"}
        or any(row.get(k) for k in EXCLUDE)
    ):
        return None
    size = row["qty"]
    count = row.get("pieces") or row.get("packCount") or 1
    codes = {global_code(c) for c in row["codes"] if c not in row.get("localCodes", ())}
    if row["codes"]:
        if (
            len(codes) != 1
            or None in codes
            or row.get("groupOffer")
            or row.get("variants")
        ):
            return None
        code = next(iter(codes))
        rule = GTINS.get(code)
        if not rule:
            metric = str(size).removesuffix(".0")
            return f"{code}-{metric}{row['unit']}-{count}", None
    elif row.get("flyer"):
        label = row.get("listedVariant") or row["name"].split(" · ")[0]
        rule = LABELS.get(fold(label))
        if not rule or (row.get("variants") and not row.get("listedVariant")):
            return None
    else:
        return None
    if count != 1 or size != rule["qty"] or row["unit"] != rule["unit"]:
        return None
    return rule["key"], rule


def pack_label(row):
    """Compare the full label, allowing a trailing retailer brand field."""
    text = re.sub(
        r"\b\d+(?:[.,]\d+)?\s*(?:kg|g|gr|ml|cl|ltr|l)\b",
        "",
        row["name"],
        flags=re.IGNORECASE,
    )
    if row.get("kind") == "spirits" and row.get("abv"):
        text = re.sub(r"\b\d+(?:[.,]\d+)?\s*%", "", text)
    title, sep, brand = text.partition(" / ")
    return label(f"{brand} {title}" if sep else title)


def link_supported_codes(rows):
    """Use only independent, single-code shelf evidence for browsing matches."""
    anchors = defaultdict(list)
    candidates = []
    for row in rows:
        if (
            row.get("flyer")
            or row.get("groupOffer")
            or row.get("variants")
            or row.get("localCodes")
            or row.get("upcoming")
            or not row.get("qty")
            or row["unit"] not in {"ml", "g"}
            or (row.get("pieces") or row.get("packCount") or 1) != 1
            or any(row.get(k) for k in EXCLUDE)
        ):
            continue
        if len(row["codes"]) == 1 and row.get("productKey"):
            anchors[global_code(row["codes"][0])].append(row)
        elif len(row["codes"]) > 1 or (
            not row["codes"] and len(row.get("possibleCodes", [])) == 1
        ):
            candidates.append(row)

    for row in candidates:
        codes = {global_code(c) for c in row["codes"] or row["possibleCodes"]}
        if None in codes:
            continue
        peers = [r for code in codes for r in anchors.get(code, ())]
        if len({r["productKey"] for r in peers}) != 1:
            continue
        if any(
            (row["qty"], row["unit"]) != (r["qty"], r["unit"])
            or any(
                row.get(k) is not None and r.get(k) not in (None, row[k])
                for k in ("kind", "form", "container", "abv", "flavour")
            )
            for r in peers
        ):
            continue
        name = pack_label(row)
        if len(name.split()) < 2:
            continue
        independent = [r for r in peers if r["store"] != row["store"]]
        if not independent:
            continue
        if not row["codes"]:
            # Suggestions require the same shop's coded label plus another seller.
            if not any(
                r["store"] == row["store"] and pack_label(r) == name for r in peers
            ):
                continue
        elif not any(
            pack_label(r) == name or label(r.get("productName", "")) == name
            for r in independent
        ):
            continue
        row.update(productKey=peers[0]["productKey"], nameMatch=True)
        if peers[0].get("productName"):
            row["productName"] = peers[0]["productName"]


def spirit_identity(row):
    """Recognize reversed brand and type fields in store and barcode feeds."""
    if (
        row.get("kind") != "spirits"
        or row.get("unit") != "ml"
        or not row.get("qty")
        or not row.get("family")
        or not row.get("form")
        or row.get("flyer")
        or row.get("variants")
        or row.get("groupOffer")
        or row.get("upcoming")
        or any(row.get(k) for k in EXCLUDE)
        or (row.get("pieces") or row.get("packCount") or 1) != 1
    ):
        return None
    name = re.sub(
        r"\b\d+(?:[.,]\d+)?\s*(?:ml|cl|ltr|l)\b", "", row["name"], flags=re.IGNORECASE
    )
    words = tuple(sorted(label(name).split()))
    if len(words) < 2 or words != tuple(sorted(label(row["family"]).split())):
        return None
    return (
        row["store"],
        words,
        row["qty"],
        row["form"],
        row.get("abv"),
        row.get("flavour"),
        row.get("container"),
    )


def link_store_feeds(rows):
    names = {}
    by_identity = defaultdict(list)
    for row in rows:
        if key := spirit_identity(row):
            by_identity[key].append(row)
    for group in by_identity.values():
        if len(group) != 2:
            continue
        coded, local = sorted(group, key=lambda r: not r["codes"])
        if (
            coded.get("productKey")
            and coded["codes"]
            and not local["codes"]
            and not local.get("possibleCodes")
            and not local.get("source")
            and coded.get("source") == "madpris"
            and coded["price"] == local["price"]
            and all(
                coded.get(k) == local.get(k)
                for k in ("limit", "deposit", "bundle", "area")
            )
            and not any(r.get("member") or r.get("sale") for r in group)
        ):
            local["productKey"] = coded["productKey"]
            names[coded["productKey"]] = coded["name"].split(" · ")[0]
            local["storeMatch"] = coded["id"]
    for row in rows:
        if row.get("productKey") in names:
            row.setdefault("productName", names[row["productKey"]])


def link_produce_ads(rows):
    """Collapse duplicate current ad evidence without creating a product identity."""
    offers = defaultdict(list)
    organic = re.compile(r"\bøko(?:logisk[et]?)?\b")
    for row in rows:
        if (
            not row.get("flyer")
            or not row.get("groupOffer")
            or row.get("upcoming")
            or row.get("kind")
            not in {
                "banana",
                "apple",
                "pear",
                "avocado",
                "tomato",
                "cucumber",
                "potato",
                "carrot",
                "onion",
            }
            or row.get("family")
            or row.get("productKey")
            or row.get("variants")
            or not row.get("qty")
            or row["unit"] != "g"
            or not row.get("starts")
            or not row.get("ends")
            or row.get("bundle")
            or any(row.get(k) for k in EXCLUDE)
        ):
            continue
        title, _, detail = row["name"].partition(" · ")
        name = label(organic.sub(" ", title.casefold()))
        if len(name.split()) < 2 or re.search(
            r"\b(eller|flere|varianter)\b", label(detail)
        ):
            continue
        key = (
            name,
            bool(organic.search(label(row["name"]))),
            row["kind"],
            row["store"],
            row["price"],
            row["qty"],
            row.get("packCount"),
            row.get("limit"),
            row.get("over"),
            bool(row.get("member")),
            channel(row),
            row["ends"],
        )
        offers[key].append(row)
    for pair in offers.values():
        if len(pair) != 2:
            continue
        a, b = pair
        if (
            a.get("source") != b.get("source")
            and abs(
                (date.fromisoformat(a["starts"]) - date.fromisoformat(b["starts"])).days
            )
            <= 1
        ):
            a["offerKey"] = b["offerKey"] = "ad:" + a["id"]


def assign(rows):
    groups = defaultdict(list)
    mentions = defaultdict(list)
    for row in rows:
        result = candidate(row)
        if not result:
            continue
        key, rule = result
        groups[key].append(row)
        if rule:
            row["productName"] = rule["name"]
            if rule.get("mention") and row.get("flyer") and row.get("starts"):
                mentions[row["store"], row["price"], row.get("ends")].append(
                    (row, rule)
                )
    for key, group in groups.items():
        # Keep shared product links usable when only one seller remains.
        if any(
            len({r[k] for r in group if r.get(k) is not None}) > 1
            for k in ("container", "abv", "flavour")
        ):
            continue
        for row in group:
            row["productKey"] = key

    link_store_feeds(rows)

    for row, target in proposals(rows):
        if target and not any(row.get(k) for k in EXCLUDE):
            row["productKey"] = target
            row["nameMatch"] = True

    link_supported_codes(rows)
    link_produce_ads(rows)

    # A range ad remains searchable for its other products. It can only be
    # collapsed for the named product in a query with a corroborating offer.
    for row in rows:
        if not (row.get("flyer") and row.get("variants") and row.get("starts")):
            continue
        for other, rule in mentions.get(
            (row["store"], row["price"], row.get("ends")), ()
        ):
            token = fold(rule["mention"])
            if (
                other.get("productKey")
                and other is not row
                and bool(row.get("member")) == bool(other.get("member"))
                and (
                    not row["qty"]
                    or (row["qty"], row["unit"]) == (other["qty"], other["unit"])
                )
                and (
                    date.fromisoformat(other["starts"])
                    - date.fromisoformat(row["starts"])
                ).days
                in (0, 1)
                and f" {token} " in " " + fold(row["name"]) + " "
            ):
                row.setdefault("productMentions", {})[token] = other["id"]


def order(r):
    return (
        r["price"],
        bool(r.get("member")),
        bool(r.get("flyer")),
        channel(r) == "online",
        r["id"],
    )


def saving(rows, scheduled, scope, day):
    if not rows:
        return None
    price = min(r["price"] for r in rows)
    choices = []

    def add(row, start, value):
        if start and start > day and 0 < value < price:
            choices.append(
                {
                    "day": start,
                    "price": value,
                    "saving": price - value,
                    "store": row["store"],
                    "listing_id": row["id"],
                    "member": bool(row.get("member")),
                }
            )

    for row in rows:
        for f in row.get("future", ()):
            if not f.get("terms"):
                continue
            offer = {**row, **f["terms"]}
            if scope.includes(offer) and (
                not f["terms"].get("ends") or f["terms"]["ends"] >= f["day"]
            ):
                add(offer, f["day"], f["price"])
    for row in scheduled:
        if scope.includes(row):
            add(row, row.get("starts"), row["price"])
    return min(
        choices, key=lambda o: (o["price"], o["day"], o["listing_id"]), default=None
    )


def group_rows(index, rows, text, scope):
    groups = defaultdict(list)
    tokens = set(fold(text).split())
    visible = set()
    for row in rows:
        if row.get("productKey") and not index.stale(row):
            groups[row["productKey"]].append(row)
            visible.add(row["id"])
    found = set()
    out = []
    for row in rows:
        if any(
            token in tokens and target in visible
            for token, target in row.get("productMentions", {}).items()
        ):
            continue
        key = row.get("productKey")
        if not key or index.stale(row):
            out.append(row)
            continue
        if key in found:
            continue
        found.add(key)
        group = sorted(groups[key], key=order)
        projection = {
            "path": "/?produkt=" + key,
            "stores": list(dict.fromkeys(r["store"] for r in group)),
            "listing_ids": [r["id"] for r in group],
            "upcoming_saving": saving(
                group,
                [r for r in index.products[key] if r.get("upcoming")],
                scope,
                index.day,
            ),
        }
        out.append({**group[0], "product_group": projection})
    return out


def prior_lows(rows, day):
    """Minimum observed changes over completed days. Ignore today's price and guessed sizes."""
    from datetime import timedelta

    from pricing import period

    yesterday = date.fromisoformat(day) - timedelta(days=1)
    records = [
        (price, stamp, row["store"], row["id"])
        for row in rows
        if not row.get("flyer") and not row.get("upcoming")
        for stamp, price in period(row, yesterday.isoformat(), 365)
        if price > 0
    ]
    result = []
    for days in (30, 60, 120, 365):
        cutoff = (yesterday - timedelta(days=days - 1)).isoformat()
        window = [r for r in records if r[1] >= cutoff]
        if window:
            price, stamp, store, uid = min(
                window,
                key=lambda r: (r[0], -date.fromisoformat(r[1]).toordinal(), r[2], r[3]),
            )
            result.append(
                {
                    "days": days,
                    "price": price,
                    "day": stamp,
                    "store": store,
                    "listing_id": uid,
                    "observed_dates": len({r[1] for r in window}),
                }
            )
    return result
