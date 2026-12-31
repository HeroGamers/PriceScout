"""Plan purchases from observed shelf prices and explicitly dated offers."""

import re
from collections import defaultdict
from datetime import date, timedelta
from itertools import combinations
from typing import Annotated, Self

from pydantic import Field, model_validator

from market import Market, Scope
from planner import Fee, Filters, Line, StoreID, price_line
from pricing import MEASURES, active_on, calendar_status, same_code, unrestricted
from query import key as query_key
from query import parse
from references import basket_path, store_link
from timing import specific

CHOICE = re.compile(
    r"\b(?:eller|varianter|vælg|sortiment|assortere[td]e?|frit valg|flere slags|"
    r"bland selv|priser fra|hhv)\b",
    re.IGNORECASE,
)


def single_ad(row):
    """A dated pack may be priced without assuming a barcode or a shelf identity."""
    title = row["name"].split("·", 1)[0].strip()
    return (
        row.get("source") == "etilbudsavis"
        and row.get("flyer")
        and row.get("sale")
        and row.get("starts")
        and row.get("ends")
        and not row.get("codes")
        and not row.get("bundle")
        and not row.get("minimumUnits")
        and ((row.get("qty") and row["unit"] in ("g", "ml")) or row.get("packCount"))
        and title
        and "/" not in title
        and not CHOICE.search(row["name"])
        and specific({**row, "groupOffer": False})
    )


class Need(Line):
    id: str = Field(default="", max_length=60)
    alternatives: list[Annotated[str, Field(min_length=2, max_length=100)]] = Field(
        default_factory=list, max_length=4
    )
    earliest: date | None = None
    latest: date | None = None
    allow_frozen: bool = True

    @model_validator(mode="after")
    def check_options(self) -> Self:
        if self.item_id and self.alternatives:
            raise ValueError("Pinned listings cannot have query alternatives")
        if any(not parse(q) for q in self.alternatives):
            raise ValueError("Each alternative must identify a product")
        if self.earliest and self.latest and self.latest < self.earliest:
            raise ValueError("Invalid purchase window")
        return self


class Shopping(Filters):
    start: date | None = Field(default=None, alias="from")
    deadline: date | None = None
    items: list[Need] = Field(min_length=1, max_length=50)
    max_stores: int = Field(default=2, ge=1, le=3)
    max_trips: int = Field(default=2, ge=1, le=3)
    minimum_trip_saving: Fee = 0
    budget: Fee | None = None
    store_fees: dict[StoreID, Fee] = Field(default_factory=dict, max_length=128)

    @model_validator(mode="after")
    def check_ids(self) -> Self:
        for i, line in enumerate(self.items, 1):
            if not line.id:
                line.id = str(i)
        if len({line.id for line in self.items}) != len(self.items):
            raise ValueError("Duplicate item IDs")
        return self


def matches(index, line, scope):
    # Apply membership and sale filters again on each date, since terms change.
    broad = Scope(scope.stores, scope.channel, True, False, scope.area)
    if line.item_id:
        base = index.rows.get(line.item_id)
        if base:
            if broad.includes(base):
                yield base, None
            for code in unrestricted(base):
                for row in index.codes[code]:
                    if broad.includes(row) and same_code(base, row):
                        yield row, None
        return
    for q in [line.query, *line.alternatives]:
        spec = parse(q, line.max_fat_percent)
        if not spec:
            continue
        if spec.code:
            for row in index.codes.get(spec.code, ()):
                if broad.includes(row) and spec.code in unrestricted(row):
                    yield row, q
        else:
            for future in (False, True):
                for row in index.search(
                    q,
                    broad,
                    upcoming=future,
                    max_fat=line.max_fat_percent,
                    collapse=False,
                    for_list=True,
                ):
                    if row.get("flyer") and not spec.kinds:
                        # A product mentioned only in serving suggestions or
                        # purchase conditions isn't the advertised product.
                        title = query_key(
                            {"name": row["name"].split("·", 1)[0]}, search=True
                        )
                        if not all(word in title.split() for word in spec.words):
                            continue
                    yield row, q


def confirmed(row, day, today):
    if calendar_status(row, day) != "current":
        return False
    return (
        day == today
        or row.get("starts") == day
        or bool(row.get("ends") and row["ends"] < "2099")
    )


def surplus(row, n, line):
    if line.unit in MEASURES:
        dim, factor = MEASURES[line.unit]
        return {"unit": dim, "amount": round(n * row["qty"] - line.amount * factor, 6)}
    count = 1 if line.unit == "pack" else row.get("pieces") or row.get("packCount") or 1
    return {"unit": line.unit, "amount": int(n * count - line.amount)}


def collect(index, request, days):
    scope = request.scope()
    slots = defaultdict(dict)
    missing = []
    limited = False
    for line in request.items:
        review: dict[str, dict] = {}
        reasons = set()
        seen = set()
        found = False
        for base, q in matches(index, line, scope):
            if base["id"] in seen:
                continue
            seen.add(base["id"])
            if len(seen) > 1500:
                limited = True
                break
            if index.stale(base):
                reasons.add("stale")
                continue
            eligible = single_ad(base) if base.get("flyer") else specific(base)
            if not eligible or base.get("preorder"):
                reasons.add("ambiguous")
                continue
            if not line.allow_frozen and (
                base.get("frozen")
                or "frost" in base["name"].lower()
                or "fross" in base["name"].lower()
            ):
                reasons.add("frozen")
                continue
            for day in days:
                if (line.earliest and day < line.earliest.isoformat()) or (
                    line.latest and day > line.latest.isoformat()
                ):
                    continue
                row = active_on(base, day) if base.get("future") else base
                if not confirmed(row, day, index.day) or not scope.includes(row):
                    continue
                choice = price_line(index, line, row)
                if (
                    choice
                    and not choice["packs"]
                    and line.unit in ("can", "bottle")
                    and row["unit"] == "ml"
                    and not row.get("container")
                    and row.get("qty")
                ):
                    reasons.add("unconfirmed_container")
                    if len(review) < 3:
                        review[row["id"]] = {
                            "item_id": row["id"],
                            "store": row["store"],
                            "day": day,
                            "name": row["name"],
                            "ml": row["qty"],
                        }
                    continue
                if not choice or not choice["total"] or choice["packs"] > 999:
                    reasons.add(
                        choice["status"]
                        if choice and choice["total"] is None
                        else "quantity_or_filter"
                    )
                    continue
                found = True
                trip = slots[day, row["store"]]
                old = trip.get(line.id)
                if not old or (choice["total"], bool(row.get("flyer"))) < (
                    old["total"],
                    bool(old["row"].get("flyer")),
                ):
                    trip[line.id] = {**choice, "query": q, "day": day, "line": line}
        if not found:
            missing.append(
                {
                    "id": line.id,
                    "review_only": list(review.values()),
                    "reasons": sorted(reasons)
                    or ["no_confirmed_offer" if seen else "no_match"],
                }
            )
    return slots, missing, limited


def optimise(slots, request, today, limit=60000):
    """Enumerate shop/date combinations. Keep earlier equivalent visits."""
    unique: dict[tuple, tuple[str, str]] = {}
    for key, options in sorted(slots.items()):
        signature = (
            key[1],
            tuple(
                (i, c["row"]["id"], c["total"], c["known_deposit"])
                for i, c in options.items()
            ),
        )
        unique.setdefault(signature, key)
    keys = sorted(unique.values(), key=lambda k: (-len(slots[k]), k))
    by_count = {}
    now = None
    limited = False
    ids = {i for slot in slots.values() for i in slot}
    for size in range(1, request.max_trips + 1):
        for trips in combinations(keys, size):
            limit -= 1
            if limit < 0:
                return by_count, now, True
            if len({s for _, s in trips}) > request.max_stores:
                continue
            picked = {}
            for key in trips:
                for i, c in slots[key].items():
                    if i not in picked or (c["total"], c["day"]) < (
                        picked[i]["total"],
                        picked[i]["day"],
                    ):
                        picked[i] = c
            if (
                len(picked) != len(ids)
                or len({(c["day"], c["row"]["store"]) for c in picked.values()}) != size
            ):
                continue
            used = set()
            for c in picked.values():
                row = c["row"]
                tokens = {
                    (row["store"], code) for code in unrestricted(row) | {row["id"]}
                }
                if row.get("publicOffer"):
                    tokens.add((row["store"], row["publicOffer"]["id"]))
                if used & tokens:
                    limited = True
                    break
                used.update(tokens)
            else:
                total = sum(c["total"] for c in picked.values()) + sum(
                    request.store_fees.get(s, 0) for _, s in trips
                )
                rank = (total, size, sorted(trips))
                if size not in by_count or rank < by_count[size][0]:
                    by_count[size] = (rank, picked)
                if all(d == today for d, _ in trips) and (not now or rank < now[0]):
                    now = (rank, picked)
    return by_count, now, limited


def render(index, request, plan, slots):
    rank, picked = plan
    trips: list[dict] = []
    for day, store in rank[2]:
        lines: list[dict] = []
        for i, c in picked.items():
            row = c["row"]
            if (c["day"], row["store"]) != (day, store):
                continue
            other_days = sorted(
                d
                for (d, s), options in slots.items()
                if s == store
                and d != day
                and i in options
                and options[i]["row"]["id"] == row["id"]
                and options[i]["total"] == c["total"]
            )
            current = slots.get((index.day, store), {}).get(i)
            lines.append(
                {
                    "id": i,
                    "matched_query": c["query"],
                    "item_id": row["id"],
                    "name": row["name"],
                    "qty": row["qty"],
                    **{
                        k: row[k]
                        for k in (
                            "kind",
                            "pieces",
                            "pieceSize",
                            "packCount",
                            "flavour",
                            "listedVariant",
                            "memberProgram",
                            "starts",
                            "source",
                        )
                        if row.get(k)
                    },
                    "unit": row["unit"],
                    "packs": c["packs"],
                    "total": c["total"],
                    "deposit": c["known_deposit"],
                    "leftover": surplus(row, c["packs"], c["line"]),
                    "member": bool(row.get("member")),
                    "ends": row.get("ends"),
                    "source_day": index.stamp(row),
                    "price_evidence": "current" if day == index.day else "announced",
                    "decision": "flexible"
                    if other_days and (day == index.day or index.day in other_days)
                    else "wait"
                    if day > index.day
                    else "buy_now",
                    "same_price_dates": other_days,
                    "saving_vs_store_today": current["total"] - c["total"]
                    if current
                    else None,
                    "confidence": "flyer"
                    if row.get("flyer")
                    else "query"
                    if c["query"]
                    else "listing"
                    if row["id"] == c["line"].item_id
                    else "barcode",
                    **{
                        k: row[k]
                        for k in ("limit", "over", "bundle", "limited", "frozen")
                        if row.get(k)
                    },
                }
            )
        fee = request.store_fees.get(store, 0)
        trips.append(
            {
                "day": day,
                "store": store,
                "store_name": index.stores[store],
                "lines": lines,
                "fee": fee,
                "total": fee + sum(r["total"] for r in lines),
                "known_deposit": sum(r["deposit"] or 0 for r in lines),
                "basket_path": basket_path((r["item_id"], r["packs"]) for r in lines),
            }
        )
        if day == index.day and (
            link := store_link((index.rows[r["item_id"]], r["packs"]) for r in lines)
        ):
            trips[-1]["store_link"] = link
    return {
        "total": rank[0],
        "known_deposit": sum(t["known_deposit"] for t in trips),
        "fee_total": sum(t["fee"] for t in trips),
        "trips": trips,
    }


def plan_shopping(index: Market, request: Shopping):
    today = date.fromisoformat(index.day)
    start = request.start or today
    last = today + timedelta(days=13)
    if not today <= start <= last:
        raise ValueError("Start must be within the next 14 days including today")
    end = request.deadline or min(start + timedelta(days=6), last)
    if not start <= end <= last:
        raise ValueError("Choose dates within the next 14 days including today")
    if (set(request.stores) | set(request.store_fees)) - index.stores.keys():
        raise ValueError("Unknown shop. See list_stores.")
    days = [
        (start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)
    ]
    slots, missing, truncated = collect(index, request, days)
    plans, now, limited = optimise(slots, request, index.day)
    complete = bool(plans) and not missing
    result: dict = {
        **index.metadata(),
        "from": days[0],
        "deadline": days[-1],
        "complete": complete,
        "missing": missing,
        "search_limited": limited or truncated,
        "plans": [],
        "recommended": None,
        "today": None,
        "fewest_trips": None,
        "cheapest": None,
        "saving_vs_today": None,
        "within_budget": None,
    }
    if not plans:
        result["reason"] = "no_feasible_combination" if slots else "no_matches"
        return result
    winners = list(plans.values())
    cheapest = min(winners, key=lambda p: p[0])
    feasible = [
        p for p in winners if request.budget is None or p[0][0] <= request.budget
    ]
    if request.budget is not None and complete:
        result["within_budget"] = (
            True if feasible else None if result["search_limited"] else False
        )
        result["over_budget_by"] = max(0, cheapest[0][0] - request.budget)
    recommended = min(
        feasible or [cheapest],
        key=lambda p: (
            p[0][0] + request.minimum_trip_saving * (p[0][1] - 1),
            p[0][1],
            p[0][2],
        ),
    )
    for key, plan in (
        ("recommended", recommended),
        ("today", now),
        ("fewest_trips", winners[0]),
        ("cheapest", cheapest),
    ):
        if plan:
            rendered = render(index, request, plan, slots)
            if rendered not in result["plans"]:
                result["plans"].append(rendered)
            result[key] = result["plans"].index(rendered)
    if complete and now and not result["search_limited"]:
        result["saving_vs_today"] = max(0, now[0][0] - recommended[0][0])
    return result
