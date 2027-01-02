"""One read-only in-memory Danish market index per snapshot and calendar day."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from math import inf
from urllib.parse import quote

import patterns
import query
import references
import spelling
from pricing import (
    active_on,
    calendar_status,
    channel,
    describe,
    evidence,
    money_rate,
    period,
    price_age,
    same_code,
    unrestricted,
)
from snapshot import changes


@dataclass(frozen=True)
class Scope:
    stores: tuple[str, ...] = ()
    channel: str = "all"
    member: bool = False
    only_offers: bool = False
    area: str = ""

    def includes(self, row):
        return (
            (not self.stores or row["store"] in self.stores)
            and (not row.get("area") or row["area"] == self.area)
            and (self.channel == "all" or channel(row) == self.channel)
            and (self.member or not row.get("member"))
            and (not self.only_offers or row.get("sale"))
        )


def distinct(records, *, stale=None):
    """Collapse overlapping flyer evidence without assigning a GTIN to a flyer."""
    result = []
    flyers = {}
    seen = set()
    for row in records:
        family = row.get("family") or row.get("offerKey")
        if not family or not row["qty"]:
            result.append(row)
            continue
        key = (
            row["store"],
            family,
            row["qty"],
            row["unit"],
            row["price"],
            stale(row) if stale else bool(row.get("stale")),
            bool(row.get("member")),
            channel(row),
            row.get("starts") if row.get("upcoming") else "",
            bool(row.get("fromPrice")),
        )
        if not row.get("groupOffer"):
            if key in flyers:
                result[flyers[key]] = None
            seen.add(key)
            result.append(row)
        elif key not in seen:
            if key not in flyers:
                flyers[key] = len(result)
                result.append(row)
            elif row.get("limit") and not (result[flyers[key]] or {}).get("limit"):
                result[flyers[key]] = row
    ids = {i["id"] for i in result if i and i.get("suggestedListing")}
    return [i for i in result if i and i.get("barcodeListing") not in ids]


class Market:
    def __init__(self, data, day=None, *, previous=None):
        self.day = day or data["day"]
        self.snapshot_day = data["day"]
        self.stores = data["stores"]
        self.areas = data.get("areas", {})
        self.directory = data.get("directory")
        self.dates = data["dates"]
        self.sold_out = data.get("soldOut", {})
        self.rows = {}
        self.expired = {}
        self.aged_out = Counter()
        self.keys = {}
        self.search_keys = {}
        self.current = []
        self.upcoming = []
        self.codes = defaultdict(list)
        self.possible = defaultdict(list)
        self.kinds = defaultdict(list)
        self.products = defaultdict(list)
        self.families = defaultdict(list)
        self.counts = Counter()
        self.future_counts = Counter()
        self.history_counts = Counter()
        self.code_counts = Counter()
        self.channels = defaultdict(set)
        for group in (data["items"], data.get("upcoming", [])):
            for source in group:
                row = active_on(source, self.day) if source.get("future") else source
                status = calendar_status(row, self.day)
                if (
                    status != "expired"
                    and price_age(row, self.day, self.dates) == "hidden"
                ):
                    self.aged_out[row["store"], evidence(row)] += 1
                    status = "expired"
                if status == "expired":
                    self.expired[row["id"]] = references.reference(
                        row, self.stores, self.dates
                    )
                    continue
                upcoming = status == "upcoming"
                if bool(row.get("upcoming")) != upcoming:
                    row = {**row, "upcoming": upcoming}
                # Only identical immutable rows can reuse their search keys.
                # A verified replacement may keep the ID and change the name.
                if previous is not None and previous.rows.get(row["id"]) is row:
                    key = previous.keys[row["id"]]
                    self.search_keys[row["id"]] = previous.search_keys[row["id"]]
                else:
                    key = query.key(row)
                    self.search_keys[row["id"]] = spelling.searchable(
                        query.key(row, search=True)
                    )
                self.keys[row["id"]] = key
                self.rows[row["id"]] = row
                if row.get("productKey"):
                    self.products[row["productKey"]].append(row)
                store = row["store"]
                self.channels[store].add(channel(row))
                if upcoming:
                    self.upcoming.append(row)
                    self.future_counts[store] += 1
                else:
                    self.current.append(row)
                    self.counts[store] += 1
                    if row["codes"]:
                        self.code_counts[store] += 1
                    if (
                        row.get("series", "").find("|") >= 0
                        or len(row.get("h", ())) > 1
                    ):
                        self.history_counts[store] += 1
                if row.get("kind"):
                    self.kinds[row["kind"]].append(row)
                self.families[row.get("family") or key].append(row)
                for c in row["codes"]:
                    self.codes[c.zfill(14)].append(row)
                for c in row.get("possibleCodes", ()):
                    self.possible[c.zfill(14)].append(row)
        self.upcoming.sort(key=lambda i: (i["starts"], i["price"]))

    def with_discoveries(self, data, offset):
        """Index just the appended prices. Never mutate a previous reader's buckets."""
        extra = Market(
            {**data, "items": data["items"][offset:], "upcoming": []}, self.day
        )
        if (
            extra.expired
            or extra.upcoming
            or not extra.rows.keys().isdisjoint(self.rows)
        ):
            return Market(data, self.day, previous=self)
        # A full build visits the upcoming feed last, including offers that
        # became active since publication. Preserve that order for price ties.
        later = {row["id"] for row in data.get("upcoming", ())}

        def append_prices(existing, added):
            position = len(existing)
            while position and existing[position - 1]["id"] in later:
                position -= 1
            return existing[:position] + added + existing[position:]

        extra.current = append_prices(self.current, extra.current)
        extra.expired = self.expired
        extra.aged_out = self.aged_out
        extra.upcoming = self.upcoming
        extra.future_counts = self.future_counts
        extra.rows = self.rows | extra.rows
        extra.keys = self.keys | extra.keys
        extra.search_keys = self.search_keys | extra.search_keys
        extra.counts = self.counts + extra.counts
        extra.history_counts = self.history_counts + extra.history_counts
        extra.code_counts = self.code_counts + extra.code_counts
        channels = self.channels.copy()
        for shop, kinds in extra.channels.items():
            channels[shop] = channels.get(shop, set()) | kinds
        extra.channels = channels
        for name in ("codes", "possible", "kinds", "products", "families"):
            merged = getattr(self, name).copy()
            for key, rows in getattr(extra, name).items():
                merged[key] = append_prices(merged.get(key, []), rows)
            setattr(extra, name, merged)
        return extra

    def metadata(self):
        return {
            "market": "DK",
            "currency": "DKK",
            "minor_unit": "øre",
            "day": self.day,
            "snapshot_day": self.snapshot_day,
            "dates": self.dates,
        }

    def stamp(self, row):
        return row.get("sourceDay") or self.dates[row["store"]]

    def stale(self, row):
        return price_age(row, self.day, self.dates) != "fresh"

    def price_order(self, row):
        return self.stale(row), row["price"]

    def render(self, row, *, history=False):
        result = row.copy()
        result.pop("series", None)
        if result.get("drops", {}).get("window_365_ends", self.day) != self.day:
            result.pop("drops", None)
        if history:
            result["h"] = changes(row)
        else:
            result.pop("h", None)
            result.pop("legacyHistory", None)
        rate = money_rate(row)
        return {
            **result,
            "source": evidence(row),
            "store_name": self.stores[row["store"]],
            "sourceDay": self.stamp(row),
            "channel": channel(row),
            "stale": self.stale(row),
            "product_path": "/?item=" + quote(row["id"], safe=""),
            "unit_price": None if rate == inf else round(rate, 2),
            "unit_basis": None
            if rate == inf
            else "stk"
            if row.get("kind") == "egg"
            else ("l" if row["unit"] == "ml" or row.get("basis") == "ltr" else "kg"),
        }

    def listings(self, scope=Scope(), *, upcoming=False):
        return [
            r
            for r in (self.upcoming if upcoming else self.current)
            if scope.includes(r)
        ]

    def search(
        self,
        text,
        scope=Scope(),
        *,
        sort="best",
        max_fat=0,
        upcoming=False,
        flavour="",
        qty=0,
        unit="",
        collapse=True,
        for_list=False,
    ):
        spec = query.parse(text, max_fat)
        if not spec:
            return []
        variant = query.normalize(flavour)
        if spec.code:
            source = self.codes.get(spec.code, []) + self.possible.get(spec.code, [])
        elif spec.kinds:
            source = [i for k in spec.kinds for i in self.kinds.get(k, ())]
        elif upcoming:
            source = self.upcoming
        else:
            source = self.current
        matches = []
        first = spec.words[0] if spec.words and not spec.code else ""
        for row in source:
            key = self.search_keys[row["id"]]
            if first and first not in key:
                continue
            if (
                bool(row.get("upcoming")) != upcoming
                or not scope.includes(row)
                or (qty and (row.get("sizeConflict") or row["qty"] != qty))
                or (unit and row["unit"] != unit)
                or (
                    variant
                    and variant
                    != query.normalize(row.get("flavour") or row.get("form") or "")
                )
                or not spec.accepts(row, key, for_list=for_list)
            ):
                continue
            matches.append(row)

        def score(row):
            rank = spec.score(row, self.keys[row["id"]])
            return (
                rank if spec.code else 0,
                self.stale(row),
                bool(row.get("fromPrice")),
                rank if sort == "best" else 0,
                money_rate(row) if sort in {"best", "unit"} else 0,
                row["price"],
                bool(row.get("member")),
                bool(row.get("groupOffer")),
            )

        matches.sort(key=score)
        return distinct(matches, stale=self.stale) if collapse else matches

    def grouped(self, rows):
        """One representative for repeated, confidently identified search hits.

        Group only the visible subset. Never bridge two GTINs via a retailer
        that lists multiple codes. Preserve individually priced variants,
        terms and ambiguous packages as ordinary listings.
        """
        buckets = defaultdict(list)
        for row in rows:
            if (
                not row.get("qty")
                or self.stale(row)
                or any(
                    row.get(k)
                    for k in (
                        "sizeConflict",
                        "strengthConflict",
                        "variantConflict",
                        "upcoming",
                        "fromPrice",
                        "variableWeight",
                        "groupOffer",
                        "variants",
                        "machineRead",
                        "member",
                    )
                )
            ):
                continue
            codes = unrestricted(row)
            if len(codes) == 1:
                buckets[(next(iter(codes)), row["qty"], row["unit"])].append(row)
        chosen = {}
        hidden = set()
        for group in buckets.values():
            if len(group) < 2 or len({r["store"] for r in group}) != len(group):
                continue
            counts = {r.get("pieces") or r.get("packCount") for r in group}
            if (
                len(counts) > 1
                or len({r["container"] for r in group if r.get("container")}) > 1
            ):
                continue
            prices = sorted(group, key=lambda r: (r["price"], channel(r) == "online"))
            chosen[group[0]["id"]] = {
                **prices[0],
                "pack_group": {
                    "stores": [r["store"] for r in prices],
                    "listing_ids": [r["id"] for r in prices],
                    "highest_price": prices[-1]["price"],
                },
            }
            hidden.update(r["id"] for r in group[1:])
        return [chosen.get(r["id"], r) for r in rows if r["id"] not in hidden]

    def barcode(self, code, scope=Scope(), *, possible=False):
        src = self.possible if possible else self.codes
        return sorted(
            (
                row
                for row in src.get(code.zfill(14), ())
                if not row.get("upcoming") and scope.includes(row)
            ),
            key=self.price_order,
        )

    def barcode_flyers(self, code, scope=Scope()):
        """A pictured or listed choice is evidence for an ad, never a scan."""
        originals = [
            r
            for r in self.codes.get(code.zfill(14), ())
            if not r.get("upcoming")
            and code.zfill(14) in unrestricted(r)
            and len(unrestricted(r)) == 1
            and not any(
                r.get(k)
                for k in (
                    "sizeConflict",
                    "variantConflict",
                    "strengthConflict",
                    "groupOffer",
                    "variants",
                )
            )
            and r.get("family")
            and r.get("pieces")
            and r.get("qty")
        ]
        keys = {(r["family"], r["qty"], r["unit"], r["pieces"]) for r in originals}
        if len(keys) != 1:
            return []
        family, qty, unit, pieces = keys.pop()
        return sorted(
            (
                row
                for row in self.families[family]
                if scope.includes(row)
                and row.get("flyer")
                and (row.get("listedVariant") or row.get("picturedVariant"))
                and not row.get("upcoming")
                and not self.stale(row)
                and row.get("qty") == qty
                and row["unit"] == unit
                and row.get("pieces") == pieces
                and all(
                    not r.get("container") or r["container"] == row.get("container")
                    for r in originals
                )
            ),
            key=lambda r: r["price"],
        )

    def exact(self, row, scope=Scope()):
        options = {}
        if not row.get("upcoming") and scope.includes(row):
            options[row["id"]] = row
        for code in unrestricted(row):
            for other in self.barcode(code, scope):
                if same_code(row, other):
                    options[other["id"]] = other
        return sorted(options.values(), key=self.price_order)

    def alternatives(self, row, scope=Scope(), *, upcoming=False):
        same = []
        conflicts = []
        related = []
        packs = []
        family = row.get("family") or self.keys[row["id"]]
        candidates = list(self.families.get(family, ())) if family else []
        for code in unrestricted(row):
            candidates.extend(self.codes.get(code, ()))
            candidates.extend(self.possible.get(code, ()))
        for code in row.get("possibleCodes", ()):
            candidates.extend(self.codes.get(code.zfill(14), ()))
        seen = {row["id"]}
        for other in candidates:
            if (
                other["id"] in seen
                or other.get("fromPrice")
                or bool(other.get("upcoming")) != upcoming
                or not scope.includes(other)
            ):
                continue
            seen.add(other["id"])
            if same_code(row, other):
                same.append(other)
            elif unrestricted(row) & unrestricted(other):
                conflicts.append(other)
            elif (
                row.get("sizeConflict")
                or other.get("sizeConflict")
                or row.get("strengthConflict")
                or row.get("variantConflict")
                or other.get("strengthConflict")
                or other.get("variantConflict")
            ):
                continue
            elif row["qty"] and other["qty"] and row["unit"] == other["unit"]:
                if other["qty"] == row["qty"]:
                    related.append(other)
                else:
                    packs.append(other)
        same.sort(key=self.price_order)
        related.sort(key=self.price_order)
        packs.sort(key=lambda i: (self.stale(i), money_rate(i)))
        verified = {x["id"] for x in same} | {row["id"]}
        visible = distinct([row, *same, *related], stale=self.stale)
        return {
            "same_code": same,
            "pack_conflicts": sorted(conflicts, key=lambda i: (i["store"], i["id"])),
            "name_and_size": [i for i in visible if i["id"] not in verified],
            "other_sizes": distinct(packs, stale=self.stale),
        }

    def price_leads(self, row, groups, scope=Scope()):
        """A lower same-shop observation whose barcode is still a hypothesis."""
        leads = []
        for observed in [row, *groups["same_code"]]:
            codes = unrestricted(observed)
            if (
                len(codes) != 1
                or not scope.includes(observed)
                or observed.get("upcoming")
                or self.stale(observed)
                or observed.get("sizeConflict")
                or observed.get("strengthConflict")
                or observed.get("variantConflict")
                or not observed["qty"]
            ):
                continue
            for candidate in groups["name_and_size"]:
                if (
                    candidate["store"] != observed["store"]
                    or channel(candidate) != channel(observed)
                    or bool(candidate.get("member")) != bool(observed.get("member"))
                    or candidate.get("codes")
                    or candidate.get("groupOffer")
                    or candidate.get("variants")
                    or candidate.get("variableWeight")
                    or candidate.get("machineRead")
                    or len(candidate.get("possibleCodes", [])) != 1
                    or candidate["possibleCodes"][0].zfill(14) not in codes
                    or self.stale(candidate)
                    or self.stamp(candidate) < self.stamp(observed)
                    or candidate["price"] >= observed["price"]
                    or candidate["qty"] != observed["qty"]
                    or candidate["unit"] != observed["unit"]
                    or (candidate.get("pieces") or candidate.get("packCount") or 1)
                    != (observed.get("pieces") or observed.get("packCount") or 1)
                ):
                    continue
                leads.append(
                    {
                        **self.render(candidate),
                        "barcode_listing_id": observed["id"],
                        "barcode_price": observed["price"],
                        "barcode_day": self.stamp(observed),
                        "barcode_source": evidence(observed),
                    }
                )
                break
        return sorted(leads, key=lambda x: x["price"])

    def history(self, row, days):
        points = period(row, self.day, days)
        assumed = period({"h": row.get("legacyHistory", [])}, self.day, days)
        return {
            "id": row["id"],
            "store": row["store"],
            "source": evidence(row),
            "sourceDay": self.stamp(row),
            "stale": self.stale(row),
            "current": row["price"],
            "summary": describe(points, row["price"]),
            "price_drops_365": patterns.insights(row, self.day, details=True),
            "monthly_price_drops": patterns.monthly_drops(row, self.day),
            "changes": [{"day": d, "price": p} for d, p in points],
            "archives": [
                {
                    "source": entry["name"],
                    "first": date.fromisoformat(entry["first"]).isoformat(),
                    "last": date.fromisoformat(entry["last"]).isoformat(),
                    "count": entry["count"],
                }
                for entry in row.get("historySources", [])
            ],
            "older_assumed_size": [
                {
                    "day": d,
                    "price": p,
                    "source": "madpris",
                    "size_provenance": "assumed_current",
                }
                for d, p in assumed
            ],
        }
