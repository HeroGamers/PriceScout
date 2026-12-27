"""Exact-count pack comparisons. Do not mix brands, variants or sellers."""

from collections import defaultdict
from math import inf
from urllib.parse import quote

from market import Market, Scope, distinct
from pricing import cost
from references import basket_path
from softdrinks import BRANDS


def identified(row):
    if row.get("kind") in BRANDS:
        return bool(row.get("drinkName"))
    if row.get("kind") == "monster":
        return row.get("flavour") not in {None, "", "Ikke angivet", "Flere varianter"}
    return True


def eligible(row, family, ml):
    return (
        row.get("family") == family
        and identified(row)
        and row.get("pieceSize") == ml
        and row.get("pieces", 0) > 0
        and row.get("unit") == "ml"
        and row.get("qty") == row["pieces"] * ml
        and not any(
            row.get(k)
            for k in (
                "sizeConflict",
                "strengthConflict",
                "variantConflict",
                "machineRead",
                "groupOffer",
                "variants",
                "fromPrice",
                "variableWeight",
                "upcoming",
                "barcodeListing",
            )
        )
    )


def rank(plan):
    return (
        plan["total"],
        plan["deposit"] if plan["deposit"] is not None else inf,
        len(plan["parts"]),
        plan["packs"],
    )


def extend(plan, offer):
    old = plan["deposit"]
    added = offer["deposit"]
    return {
        "store": offer["store"],
        "total": plan["total"] + offer["total"],
        "packs": plan["packs"] + offer["packs"],
        "deposit": None if old is None or added is None else old + added,
        "parts": [*plan["parts"], offer],
    }


def options(rows, pieces):
    """Minimum exact price per store plus standalone size alternatives.

    Each pack size is considered once. Enumerating all quantities at that
    size accounts for non-linear campaign prices, including quantity caps.
    """
    if not 1 <= pieces <= 48:
        raise ValueError("Expected 1 to 48 pieces")
    shops = defaultdict(lambda: defaultdict(list))
    for row in rows:
        shops[row["store"]][row["pieces"]].append(row)
    result = []
    for sizes in shops.values():
        dp: dict[int, dict] = {0: {"total": 0, "parts": [], "deposit": 0, "packs": 0}}
        standalone = []
        for size in sorted(sizes, reverse=True):
            progress = dp.copy()
            for n in range(1, pieces // size + 1):
                best = None
                for item in sizes[size]:
                    total = cost(item, n)
                    deposit = (
                        item["deposit"] * n if item.get("deposit") is not None else None
                    )
                    if (
                        total is None
                        or best
                        and (
                            best["total"],
                            best["deposit"] if best["deposit"] is not None else inf,
                        )
                        <= (total, deposit if deposit is not None else inf)
                    ):
                        continue
                    best = {
                        "item_id": item["id"],
                        "name": item["name"],
                        "store": item["store"],
                        "packs": n,
                        "pieces_per_pack": size,
                        "total": total,
                        "deposit": deposit,
                        "member": bool(item.get("member")),
                        "limited": bool(item.get("limited")),
                        "container": item.get("container"),
                        "preorder": bool(item.get("preorder")),
                        "minimum_units": item.get("minimumUnits"),
                        "deposit_source": item.get("depositSource"),
                        "expected_deposit": item["expectedDeposit"] * n
                        if item.get("expectedDeposit")
                        else None,
                        "source_day": item.get("sourceDay"),
                        "ends": item.get("ends"),
                    }
                if best is None:
                    continue
                if n * size == pieces:
                    standalone.append(extend(dp[0], best))
                for done, previous in dp.items():
                    target = done + size * n
                    if target > pieces:
                        continue
                    plan = extend(previous, best)
                    if target not in progress or rank(plan) < rank(progress[target]):
                        progress[target] = plan
            dp = progress
        if pieces in dp and len(dp[pieces]["parts"]) > 1:
            result.append(dp[pieces])
        result.extend(standalone)
    return sorted(result, key=rank)


def comparison(index: Market, row, pieces: int, scope: Scope, *, container="any"):
    family = row.get("family")
    size = row.get("pieceSize")
    if (
        not family
        or not identified(row)
        or not size
        or row["unit"] != "ml"
        or row.get("sizeConflict")
        or row.get("variantConflict")
        or row.get("strengthConflict")
        or row.get("variants")
    ):
        return None
    rows = [
        i
        for i in index.families[family]
        if eligible(i, family, size)
        and scope.includes(i)
        and not index.stale(i)
        and (container == "any" or i.get("container") == container)
    ]
    plans = options(rows, pieces)
    for plan in plans:
        plan["with_deposit"] = (
            plan["total"] + plan["deposit"] if plan["deposit"] is not None else None
        )
        plan["basket_path"] = basket_path(
            (r["item_id"], r["packs"]) for r in plan["parts"]
        )
    # A flyer can be useful even when it cannot guarantee a flavour. Never
    # mix these advertisements into the priced plans, even for one pack.
    flyers = distinct(
        sorted(
            (
                i
                for i in index.families[family]
                if i.get("groupOffer")
                and (container == "any" or i.get("container") == container)
                and i.get("flyer")
                and i.get("pieces") == pieces
                and i.get("pieceSize") == size
                and i.get("qty") == size * pieces
                and i.get("unit") == "ml"
                and not any(
                    i.get(k)
                    for k in ("sizeConflict", "fromPrice", "variableWeight", "upcoming")
                )
                and scope.includes(i)
                and not index.stale(i)
            ),
            key=lambda i: i["price"],
        )
    )
    # Only open an individual-piece comparison in the UI for a recognised
    # flavour. A generic product label is insufficient for this shortcut.
    path = None
    if (
        (row.get("kind") in {"pepsi-max", "monster"} or row.get("drinkName"))
        and row.get("flavour") not in {None, "", "Ikke angivet", "Flere varianter"}
        and eligible(row, family, size)
        and not index.stale(row)
    ):
        path = "/?item=" + quote(row["id"], safe="") + "&pieces=" + str(pieces)
        if container != "any":
            path += "&container=" + container
    return {
        **index.metadata(),
        "item_id": row["id"],
        "product_path": path,
        "family": family,
        "pieces": pieces,
        "piece_ml": size,
        "container": container,
        "basis": "same_variant_and_piece_size",
        "includes_delivery": False,
        "includes_deposit": False,
        "plans": plans,
        "flyers_check_variant": [index.render(i) for i in flyers],
    }
