"""Small reusable functions for observed prices, evidence and offer terms."""

import json
import re
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from math import ceil, inf
from statistics import median, quantiles

from paths import SHARED
from products import MONSTER_WHITE, ore
from snapshot import changes
from sources.webshops import SPECIALISTS

ONLINE = {
    "bilkatogo",
    "nemlig",
    "simplychocolate",
    "summerbird",
    "bodylab",
    "easis",
    "nupo",
    "purepower",
    "rawbite",
    *SPECIALISTS,
}
MEASURES = {"kg": ("g", 1000), "g": ("g", 1), "l": ("ml", 1000), "ml": ("ml", 1)}
PRICE_AGE = json.loads((SHARED / "dk-price-age.json").read_bytes())


def channel(row):
    return "online" if row.get("online") or row["store"] in ONLINE else "store"


def flyer_limits(items, day):
    """Avoid extrapolating one shelf price past a published purchase limit.

    Only bound a single, matching drink listing. The ad remains independent
    evidence. Never give the ad a product code or infer a price above the cap.
    """
    ads = defaultdict(list)
    labels = defaultdict(list)
    for row in items:
        if (
            row.get("kind") not in {"pepsi-max", "monster"}
            or not row.get("family")
            or not row["qty"]
            or row["unit"] != "ml"
            or row.get("sizeConflict")
            or row.get("fromPrice")
            or row.get("area")
            or row.get("member")
            or row.get("future")
            or row.get("bundle")
            or channel(row) != "store"
            or calendar_status(row, day) != "current"
        ):
            continue
        key = (row["store"], row["family"], row["qty"], row["price"])
        if row.get("flyer"):
            if row.get("limit") and row.get("starts") and row.get("ends"):
                ads[key].append(row)
        elif not row.get("variants") and not row.get("groupOffer"):
            labels[key].append(row)
    for key, candidates in ads.items():
        if len(candidates) != 1 or len(labels[key]) != 1:
            continue
        ad = candidates[0]
        item = labels[key][0]
        if (
            item.get("limit")
            or item.get("over")
            or not ad["starts"] <= (item.get("sourceDay") or "") <= ad["ends"]
            or (
                ad.get("pieces")
                and item.get("pieces")
                and ad["pieces"] != item["pieces"]
            )
        ):
            continue
        item["limit"] = ad["limit"]
        item["limitEvidence"] = {"id": ad["id"], "through": ad["ends"]}


def money_rate(row):
    """Price per kg, litre or egg in øre. Unknowns come last."""
    if row.get("sizeConflict"):
        return inf
    if row.get("kind") == "egg":
        count = row.get("packCount")
        return row["price"] / count if count else inf
    if row.get("rate") and row.get("basis") in {"kg", "ltr"}:
        return ore(row["rate"])
    if row.get("qty") and row.get("unit") in {"g", "ml"}:
        return row["price"] * 1000 / row["qty"]
    return inf


def units(row, amount, unit):
    """The number of whole packs a single listing would require, if known."""
    if unit == "pack":
        return int(amount)
    if row.get("sizeConflict"):
        return None
    if unit in MEASURES:
        dim, factor = MEASURES[unit]
        if row.get("unit") == dim and row.get("qty"):
            return ceil(round(amount * factor / row["qty"], 10))
        return None
    pieces = row.get("pieces") or row.get("packCount")
    if unit in {"can", "bottle"}:
        if row.get("container"):
            if row["container"] != unit:
                return None
        elif unit == "bottle" or not (
            any(c in MONSTER_WHITE for c in row["codes"])
            or re.search(r"\b(?:dåse(?:r)?|ds)\b", row["name"], re.IGNORECASE)
        ):
            return None
        if not pieces and re.search(
            r"\d+\s*(?:[x×]|[- ]?pak|[- ]?pk)", row["name"], re.IGNORECASE
        ):
            return None
        pieces = pieces or 1
    if unit in {"piece", "can", "bottle"} and pieces:
        return ceil(amount / pieces)
    return None


def cost(row, count):
    """Total øre before deposit. None means a required term is unknown."""
    if not count or count < 0 or row.get("fromPrice"):
        return None
    cap = min(count, row.get("limit") or count)
    if count > cap and not row.get("over"):
        return None
    price = row["price"]
    total = price * cap
    block = row.get("bundle")
    if block and block["count"] > 1 and 0 < block["price"] < price * block["count"]:
        groups, singles = divmod(cap, block["count"])
        total = groups * block["price"] + singles * price
    return total + (count - cap) * (row.get("over") or 0)


def same_code(a, b):
    if (
        a.get("sizeConflict")
        or b.get("sizeConflict")
        or a.get("strengthConflict")
        or a.get("variantConflict")
        or b.get("strengthConflict")
        or b.get("variantConflict")
        or (
            a.get("container")
            and b.get("container")
            and a["container"] != b["container"]
        )
    ):
        return False
    if (a["qty"] and b["qty"] and (a["qty"], a["unit"]) != (b["qty"], b["unit"])) or (
        a.get("pieces") and b.get("pieces") and a["pieces"] != b["pieces"]
    ):
        return False
    if (
        a.get("kind") == b.get("kind") == "egg"
        and a.get("packCount")
        and b.get("packCount")
        and a["packCount"] != b["packCount"]
    ):
        return False
    return bool(unrestricted(a) & unrestricted(b))


def unrestricted(row):
    return {c.zfill(14) for c in row["codes"] if c not in row.get("localCodes", ())}


def evidence(row):
    if row.get("source"):
        return row["source"]
    if row.get("flyer"):
        return "hverdag"
    if row["store"] in {"netto", "fotex", "bilkatogo", "meny", "spar", "minkobmand"}:
        return "dagligepriser"
    return row["store"]


def period(row, day, days):
    """Price points only, without turning a gap into an observed day."""
    cutoff = (
        (date.fromisoformat(day) - timedelta(days=days - 1)).strftime("%Y%m%d")
        if days
        else ""
    )
    end = day.replace("-", "")
    return [
        (date.fromisoformat(d).isoformat(), p)
        for d, p in changes(row)
        if cutoff <= d <= end
    ]


def describe(points, current):
    prices = [p for _, p in points]
    if not prices:
        return {"count": 0}
    out = {
        "count": len(prices),
        "low": min(prices),
        "high": max(prices),
        "median": median(prices),
    }
    if len(prices) >= 5:
        q1, _, q3 = quantiles(prices, n=4, method="inclusive")
        out["q1"] = q1
        out["q3"] = q3
        out["position"] = (
            "low" if current < q1 else "high" if current > q3 else "normal"
        )
    return out


@lru_cache(maxsize=32)
def _cutoffs(day):
    today = date.fromisoformat(day)
    return (
        (today - timedelta(days=PRICE_AGE["freshDays"])).isoformat(),
        (today - timedelta(days=PRICE_AGE["visibleDays"])).isoformat(),
    )


def price_age(row, day, dates):
    """Age the last observation, independently of price changes and publication."""
    # A finite advertised window has its own calendar. Some feeds use 2099
    # for open-ended shelf prices, which still need regular observations.
    if row.get("starts") and row.get("ends") and row["ends"] < "2099":
        return "fresh"
    stamp = row.get("sourceDay") or dates[row["store"]]
    fresh, visible = _cutoffs(day)
    if stamp < visible:
        return "hidden"
    return "stale" if stamp < fresh else "fresh"


def calendar_status(row, day):
    if (row.get("ends") and row["ends"] < day) or (
        row.get("limitEvidence") and row["limitEvidence"]["through"] < day
    ):
        return "expired"
    if row.get("starts") and row["starts"] > day:
        return "upcoming"
    return "current"


def active_on(row, day):
    changes = [
        offer
        for offer in row.get("future", ())
        if offer.get("terms")
        and offer["day"] <= day
        and (not offer["terms"].get("ends") or offer["terms"]["ends"] >= day)
    ]
    if changes:
        replacement = changes[-1]
        row = {
            **row,
            **replacement["terms"],
            "price": replacement["price"],
            "starts": replacement["day"],
            "scheduled": True,
            "future": [offer for offer in row["future"] if offer["day"] > day],
        }
    return row
