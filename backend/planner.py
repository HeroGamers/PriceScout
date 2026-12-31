"""Quantity-aware candidate lists and complete shopping plans for local clients."""

from collections import Counter, deque
from itertools import combinations
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

import basket_history
from market import Market, Scope
from pricing import cost, units, unrestricted
from query import parse
from references import basket_path, store_link
from sources import spar, webshops, wolt

AREA_IDS = sorted(
    {""}
    | {branch.area for branch in wolt.BRANCHES.values()}
    | {branch["area"] for branch in spar.BRANCHES.values()}
    | {location[0] for location in webshops.LOCAL.values()}
)


class Request(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Filters(Request):
    stores: list[str] = Field(default_factory=list, max_length=128)
    channel: Literal["all", "store", "online"] = "all"
    member: bool = False
    only_offers: bool = False
    area: str = Field(
        default="",
        json_schema_extra={"enum": AREA_IDS},
        description="Include local listings in this area alongside nationwide prices. Empty means nationwide listings only.",
    )

    @field_validator("area")
    @classmethod
    def valid_area(cls, area: str) -> str:
        if area not in AREA_IDS:
            raise ValueError("Unknown area. See /api/v1/stores for available branches.")
        return area

    def scope(self):
        return Scope(
            tuple(dict.fromkeys(self.stores)),
            self.channel,
            self.member,
            self.only_offers,
            self.area,
        )


class Line(Request):
    id: str = Field(
        min_length=1, max_length=60, description="Unique caller-supplied line ID"
    )
    query: str | None = Field(default=None, min_length=2, max_length=100)
    item_id: str | None = Field(default=None, min_length=1, max_length=100)
    amount: float = Field(default=1.0, gt=0, le=1_000_000)
    unit: Literal["pack", "piece", "can", "bottle", "kg", "g", "l", "ml"] = "pack"
    max_fat_percent: int = Field(default=0, ge=0, le=100)

    @model_validator(mode="after")
    def check_line(self) -> Self:
        if bool(self.item_id) == bool(self.query):
            raise ValueError("Supply either item_id or query")
        if (
            self.unit in {"can", "bottle", "pack", "piece"}
            and not self.amount.is_integer()
        ):
            raise ValueError("Counted units must be whole numbers")
        if self.query and not parse(self.query):
            raise ValueError("A query must identify a product")
        return self


class Batch(Filters):
    market: Literal["DK"] = "DK"
    lines: list[Line] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_lines(self) -> Self:
        if len({i.id for i in self.lines}) != len(self.lines):
            raise ValueError("Line IDs must be unique")
        return self


StoreID = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")]
Fee = Annotated[int, Field(strict=True, ge=0, le=9_999_999)]


class Basket(Batch):
    max_stores: Literal[1, 2] | None = None
    history_days: Literal[30, 60, 120, 365] | None = Field(
        default=None,
        description="Compare the best complete quote's packs with recorded price changes. Historical amounts exclude quantity terms, fees and pant.",
    )
    store_fees: dict[StoreID, Fee] = Field(
        default_factory=dict,
        max_length=128,
        description="Estimated extra cost in integer øre, charged once per selected seller. Unlisted sellers add zero.",
    )


def candidates(index: Market, line: Line, scope: Scope):
    if line.item_id:
        row = index.rows.get(line.item_id)
        if not row:
            return []
        rows = index.exact(row, scope)
    else:
        text = line.query or ""
        spec = parse(text, line.max_fat_percent)
        if spec and spec.code:
            rows = index.barcode(spec.code, scope)
        else:
            rows = index.search(
                text, scope, max_fat=line.max_fat_percent, for_list=True
            )
    results = [c for row in rows if (c := price_line(index, line, row))]
    return sorted(
        results,
        key=lambda c: (
            c["total"] is None,
            c["status"] == "stale",
            c["total"] or 0,
            bool(c["row"].get("groupOffer")),
            c["row"]["price"],
        ),
    )


def price_line(index: Market, line: Line, row):
    if line.max_fat_percent and not 0 < row.get("fatMax", 0) <= line.max_fat_percent:
        return None
    n = units(row, line.amount, line.unit)
    total = cost(row, n) if n else None
    status = "matched"
    if index.stale(row):
        status = "stale"
    elif (
        not n
        or row.get("fromPrice")
        or (row.get("sizeConflict") and line.item_id != row["id"])
        or row.get("strengthConflict")
        or row.get("variantConflict")
        or row.get("variants")
        or row.get("variableWeight")
        or (
            row.get("machineRead")
            and not row.get("checkedRate")
            and not row.get("bundle")
        )
    ):
        status = "ambiguous"
    elif total is None:
        status = "limit"
    if status != "matched":
        total = None
    return {
        "row": row,
        "packs": n,
        "total": total,
        "status": status,
        "known_deposit": row["deposit"] * n
        if n and row.get("deposit") is not None
        else None,
    }


def render_choice(index, c):
    return {**index.render(c["row"]), **{k: v for k, v in c.items() if k != "row"}}


def batch(index: Market, request: Batch):
    scope = request.scope()
    lines = []
    for line in request.lines:
        options = candidates(index, line, scope)
        lines.append(
            {
                "id": line.id,
                "status": options[0]["status"] if options else "no_match",
                "total_candidates": len(options),
                "items": [render_choice(index, c) for c in options[:10]],
            }
        )
    return {**index.metadata(), "lines": lines}


def assign(options, sellers, fees, blocked=frozenset()):
    picked = []
    used = set()
    for line_id, offers in options.items():
        choices = (
            (offers[s] for s in sellers if s in offers)
            if sellers
            else (c for s, c in offers.items() if s not in blocked)
        )
        choice = min(choices, key=lambda c: c["total"], default=None)
        if not choice:
            return None
        row = choice["row"]
        keys = {(row["store"], key) for key in unrestricted(row) | {row["id"]}}
        if used.intersection(keys):
            # Two independent line prices might reuse one promotion or quantity
            # limit. Require an explicit merged quantity before quoting them.
            return None
        used.update(keys)
        picked.append((line_id, choice))
    if not picked:
        return None
    used_stores = sorted({c["row"]["store"] for _, c in picked})
    charges = {s: fees[s] for s in used_stores if fees.get(s)}
    subtotal = sum(c["total"] for _, c in picked)
    total = subtotal + sum(charges.values())
    deposit = sum(c["known_deposit"] or 0 for _, c in picked)
    return {
        "stores": used_stores,
        "subtotal": subtotal,
        "store_fees": charges,
        "fee_total": sum(charges.values()),
        "total": total,
        "known_deposit": deposit,
        "with_known_deposit": total + deposit,
        "picked": picked,
    }


def plan_rank(plan):
    return plan["total"], len(plan["stores"])


def removable_stores(options, plan, excluded, stop_limit):
    """Which shops can we drop without paying more for any line?"""
    matches = [
        {
            s
            for s, other in options[line].items()
            if s not in excluded and other["total"] == choice["total"]
        }
        for line, choice in plan["picked"]
    ]
    removable = set(plan["stores"])
    # Lines with disjoint sets of cheapest sellers require separate stops.
    seen = set()
    stops = 0
    for shops in sorted(matches, key=len):
        if len(shops) == 1:
            removable.difference_update(shops)
        if shops.isdisjoint(seen):
            seen.update(shops)
            stops += 1
            if stops >= stop_limit:
                return []
    return sorted(removable)


def split_plan(options, fees, budget=256):
    """Minimise total cost, breaking ties in favour of fewer stops.

    With independent lines, a cheaper total must avoid at least one of the
    currently charged sellers. With the same fees, a shorter trip at the same
    total must move every item at a dropped shop to an equal-priced offer.
    Try price reductions before breaking ties. Bound the number of allocations
    for adversarial requests and report when comparisons were cut short.
    """
    pending = deque([frozenset()])
    ties = deque()
    seen = set(pending)
    best = None
    limited = False
    while (pending or ties) and budget:
        budget -= 1
        excluded = (pending or ties).popleft()
        plan = assign(options, (), fees, excluded)
        if not plan:
            # A collision between two lines can hide other assignments.
            if all(any(s not in excluded for s in rows) for rows in options.values()):
                limited = True
            continue
        if not best or plan_rank(plan) < plan_rank(best):
            best = plan
        if plan["subtotal"] < best["total"]:
            for seller in plan["store_fees"]:
                skip = excluded | {seller}
                if skip not in seen:
                    pending.append(skip)
                    seen.add(skip)
        stops = len(best["stores"])
        if stops > 1 and best["total"] in (plan["total"], plan["subtotal"]):
            for seller in removable_stores(options, plan, excluded, stops):
                skip = excluded | {seller}
                if skip not in seen:
                    ties.append(skip)
                    seen.add(skip)
    return best, bool(pending or ties) or limited


def quote_basket(index: Market, request: Basket):
    scope = request.scope()
    fees = request.store_fees
    missing = []
    options = {}
    coverage = Counter()
    for line in request.lines:
        all_rows = candidates(index, line, scope)
        sellers = {}
        for candidate in all_rows:
            if candidate["status"] == "matched":
                sellers.setdefault(candidate["row"]["store"], candidate)
        if not sellers:
            missing.append(
                {
                    "line": line.id,
                    "status": all_rows[0]["status"] if all_rows else "no_match",
                }
            )
        options[line.id] = sellers
        coverage.update(sellers.keys())
    result: dict = {
        **index.metadata(),
        "complete": False,
        "missing": missing,
        "single_store": [],
        "two_stores": None,
        "split": None,
        "split_limited": False,
        "best": None,
        "store_coverage": dict(coverage),
        "excludes": ["deposit", "minimum_order", "stock", "unlisted_costs"]
        if any(fees.values())
        else ["deposit", "delivery", "minimum_order", "stock", "travel"],
    }
    if missing:
        return result
    one = [
        plan
        for store, n in coverage.items()
        if n == len(options) and (plan := assign(options, (store,), fees))
    ]
    one.sort(key=lambda plan: plan["total"])
    result["single_store"] = one
    if request.max_stores != 1:
        result["two_stores"] = min(
            (
                plan
                for pair in combinations(sorted(coverage), 2)
                if (plan := assign(options, pair, fees)) and len(plan["stores"]) == 2
            ),
            key=lambda plan: plan["total"],
            default=None,
        )
    if request.max_stores is None:
        result["split"], result["split_limited"] = split_plan(options, fees)
    plans: list[dict] = list(one)
    for key in ("two_stores", "split"):
        if plan := result[key]:
            plans.append(plan)
    result["best"] = min(plans, key=plan_rank, default=None)
    result["complete"] = bool(plans)
    for plan in plans:
        plan["assignments"] = [
            {"line": line_id, **render_choice(index, c)}
            for line_id, c in plan.pop("picked")
        ]
        if link := store_link((r, r["packs"]) for r in plan["assignments"]):
            plan["store_link"] = link
        plan["basket_path"] = basket_path(
            (r["id"], r["packs"]) for r in plan["assignments"]
        )
    if not plans:
        result["reason"] = "store_limit_or_overlapping_products"
    if request.history_days and result["best"]:
        result["history"] = basket_history.compare(
            index, result["best"], request.history_days, scope
        )
    return result
