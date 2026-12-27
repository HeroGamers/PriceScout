"""Price whole packs of a known listing now and on announced dates."""

from itertools import combinations

from pricing import active_on, channel, cost, same_code, unrestricted
from references import basket_path

UNSUPPORTED = (
    "sizeConflict",
    "strengthConflict",
    "variantConflict",
    "fromPrice",
    "variableWeight",
    "variants",
    "groupOffer",
    "machineRead",
)


def specific(row):
    return not any(row.get(k) for k in UNSUPPORTED)


def price(row, packs, fees):
    subtotal = cost(row, packs)
    if subtotal is None or subtotal <= 0:
        return None
    fee = fees.get(row["store"], 0)
    total = subtotal + fee
    deposit = None if row.get("deposit") is None else row["deposit"] * packs
    return {
        "item_id": row["id"],
        "store": row["store"],
        "packs": packs,
        "channel": channel(row),
        "member": bool(row.get("member")),
        "subtotal": subtotal,
        "fee_total": fee,
        "total": total,
        "deposit": deposit,
        "with_deposit": None if deposit is None else total + deposit,
        "deposit_source": row.get("depositSource"),
        "expected_deposit": row["expectedDeposit"] * packs
        if row.get("expectedDeposit")
        else None,
        "packs_over_limit": max(0, packs - row["limit"]) if row.get("limit") else 0,
        "ends": row.get("ends"),
    }


def two_stores(selected, rows, packs, fees, single):
    """Split one quantity between two distinct sellers only if it helps.

    With fixed unit prices and non-negative fees, a split cannot beat buying
    everything from one seller. A cap or a multibuy can change that result.
    """
    if packs < 2 or len(rows) < 2:
        return None
    codes = unrestricted(selected)
    if not codes:
        return None
    variable = {
        r["id"] for r in rows if r.get("bundle") or 0 < (r.get("limit") or 0) < packs
    }
    if not variable:
        return None
    costs = {}

    def totals(row):
        if row["id"] not in costs:
            costs[row["id"]] = [cost(row, n) for n in range(1, packs)]
        return costs[row["id"]]

    best = None
    choice = None
    for a, b in combinations(sorted(rows, key=lambda r: r["id"]), 2):
        if (
            a["store"] == b["store"]
            or (a["id"] not in variable and b["id"] not in variable)
            or not same_code(a, b)
            or not (codes & unrestricted(a) & unrestricted(b))
        ):
            continue
        fee = fees.get(a["store"], 0) + fees.get(b["store"], 0)
        members = int(bool(a.get("member"))) + int(bool(b.get("member")))
        online = int(channel(a) == "online") + int(channel(b) == "online")
        for n, (x, y) in enumerate(
            zip(totals(a), reversed(totals(b)), strict=True), start=1
        ):
            if not x or not y or x <= 0 or y <= 0:
                continue
            total = x + y + fee
            if single is not None and total >= single:
                continue
            rank = total, members, online, a["id"], b["id"], -n
            if best is None or rank < best:
                best = rank
                choice = (a, n, b, packs - n)
    if choice is None:
        return None
    a, n, b, m = choice
    first, second = price(a, n, fees), price(b, m, fees)
    assert first and second
    lines = sorted([first, second], key=lambda q: (-q["packs"], q["item_id"]))
    total = first["total"] + second["total"]
    deposit = (
        None
        if first["deposit"] is None or second["deposit"] is None
        else first["deposit"] + second["deposit"]
    )
    return {
        "lines": lines,
        "subtotal": first["subtotal"] + second["subtotal"],
        "fee_total": first["fee_total"] + second["fee_total"],
        "total": total,
        "deposit": deposit,
        "with_deposit": None if deposit is None else total + deposit,
        "savings_vs_single": None if single is None else single - total,
        "basket_path": basket_path((q["item_id"], q["packs"]) for q in lines),
    }


def compare(index, selected, scope, packs, future, fees=None):
    """Match only the same listing or exact barcode. Never extend today's
    price into an unknown date or treat past patterns as future offers.
    """
    now = []
    eligible = []
    announced = []
    fees = fees or {}
    if specific(selected):
        for row in index.exact(selected, scope):
            if index.stale(row) or not specific(row):
                continue
            eligible.append(row)
            current = price(row, packs, fees)
            if current:
                now.append(current)
            for start in sorted(
                {
                    p["day"]
                    for p in row.get("future", ())
                    if p["day"] > index.day and p.get("terms")
                }
            ):
                at = active_on(row, start)
                if (
                    at.get("starts") != start
                    or not at.get("scheduled")
                    or not scope.includes(at)
                    or not specific(at)
                ):
                    continue
                if quote := price(at, packs, fees):
                    announced.append({**quote, "starts": start})
        for row in [selected, *future]:
            if (
                not row.get("upcoming")
                or not scope.includes(row)
                or index.stale(row)
                or not specific(row)
            ):
                continue
            if quote := price(row, packs, fees):
                announced.append({**quote, "starts": row["starts"]})

    def rank(quote):
        return (
            quote["total"],
            quote["member"],
            quote["channel"] == "online",
            quote["item_id"],
        )

    now.sort(key=rank)
    best = now[0]["total"] if now else None
    split = two_stores(selected, eligible, packs, fees, best)
    if split:
        best = split["total"]
    announced.sort(key=lambda quote: (quote["starts"], *rank(quote)))
    current_totals = {q["item_id"]: q["total"] for q in now}
    first_saving = None
    for quote in announced:
        previous = current_totals.get(quote["item_id"])
        quote["change_from_same_listing"] = (
            None if previous is None else quote["total"] - previous
        )
        quote["change_from_cheapest_now"] = (
            None if best is None else quote["total"] - best
        )
        if first_saving is None and best is not None and quote["total"] < best:
            first_saving = quote
    return {
        "packs": packs,
        "basis": "same_listing_or_barcode",
        "includes_deposit": False,
        "includes_delivery": False,
        "includes_store_fees": any(fees.values()),
        "now": now,
        "two_stores": split,
        "announced": announced,
        "first_lower": first_saving,
    }
