"""Private sharing links and old product labels, kept separate from quotes."""

import gzip
import json
import re
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

from paths import DATA
from products import global_code
from snapshot import lite

KEEP_DAYS = 180
PHONE = DATA / "phone-ip"
PRIVATE_RANGES = tuple(
    IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
LINE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,87}")


def store_link(lines):
    """Build a review link only for a complete set of same-store online packs."""
    seller = None
    parts = []
    used = set()
    for row, count in lines:
        match = re.fullmatch(r"(nemlig|bilkatogo)-([0-9]{1,13})", row["id"])
        if (
            not match
            or match[1] != row["store"]
            or seller not in (None, row["store"])
            or row["id"] in used
            or type(count) is not int
            or not 1 <= count <= 999
            or len(parts) >= 50
            or (row.get("limit") and not row.get("over") and count > row["limit"])
            or any(
                row.get(flag)
                for flag in (
                    "stale",
                    "upcoming",
                    "sizeConflict",
                    "strengthConflict",
                    "variantConflict",
                    "fromPrice",
                    "variableWeight",
                    "variants",
                    "groupOffer",
                    "machineRead",
                )
            )
        ):
            return None
        seller = row["store"]
        used.add(row["id"])
        parts.append(f"{match[2]}-{count}" if seller == "nemlig" else match[2])
    if not parts:
        return None
    prefix = (
        "https://www.nemlig.com/kurv?topup=1&skus="
        if seller == "nemlig"
        else "https://www.bilkatogo.dk/s?pl=id%20"
    )
    return prefix + ",".join(parts)


def basket_path(lines):
    """Same fragment as frontend/src/shareBasket.js. Never truncate a plan.

    Only pass the IDs and quantities chosen by the local catalogue. Shopper
    queries, line names, targets, prices and preferences stay out of links.
    """
    parts = []
    used = set()
    for item_id, count in lines:
        if (
            not isinstance(item_id, str)
            or not LINE.fullmatch(item_id)
            or item_id
            in {
                "constructor",
                "hasOwnProperty",
                "isPrototypeOf",
                "propertyIsEnumerable",
                "toLocaleString",
                "toString",
                "valueOf",
            }
            or item_id in used
            or not isinstance(count, int)
            or isinstance(count, bool)
            or not 1 <= count <= 999
            or len(parts) >= 50
        ):
            return None
        parts.append(f"{item_id},{count}")
        used.add(item_id)
    fragment = "#basket=1~" + "~".join(parts)
    return "/" + fragment if parts and len(fragment) <= 1750 else None


def share_origin(config=PHONE):
    """Only share the explicitly configured bridge, never an HTTP Host header."""
    try:
        lan = IPv4Address(config.read_text().strip())
    except (OSError, ValueError):
        return None
    if any(lan in subnet for subnet in PRIVATE_RANGES):
        return f"http://{lan}:8767"
    return None


def reference(row, labels, dates):
    return {
        "id": row["id"],
        "name": row["name"],
        "store": row["store"],
        "seller": labels[row["store"]],
        "area": row.get("area"),
        "last_seen": row.get("sourceDay") or dates[row["store"]],
        "ends": row.get("ends"),
        "codes": [code for code in row["codes"] if global_code(code)],
        "qty": row.get("qty") if not row.get("sizeConflict") else None,
        "unit": row.get("unit"),
    }


def cutoff(day):
    return (date.fromisoformat(day) - timedelta(days=KEEP_DAYS)).isoformat()


def remember_missing(
    snapshot: Path, db_path: Path, current: set[str], day: str, *, review=None
):
    if not snapshot.exists():
        return
    with gzip.open(lite(snapshot), "rb") as stream:
        old = json.load(stream)
    if review is not None:
        review(old)
    missing = [
        (
            i["id"],
            day,
            json.dumps(reference(i, old["stores"], old["dates"]), ensure_ascii=False),
        )
        for group in ("items", "upcoming")
        for i in old.get(group, ())
        if i["id"] not in current
    ]
    del old
    if not missing and not db_path.exists():
        return
    with closing(sqlite3.connect(db_path, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS retired (
            id TEXT PRIMARY KEY, removed TEXT NOT NULL, label TEXT NOT NULL
        ) WITHOUT ROWID""")
        db.executemany("INSERT OR REPLACE INTO retired VALUES(?,?,?)", missing)
        db.execute("DELETE FROM retired WHERE removed < ?", (cutoff(day),))


def retired(db_path: Path, item_id: str, day: str):
    if not db_path.exists():
        return None
    with closing(sqlite3.connect(db_path, timeout=5)) as db:
        row = db.execute(
            "SELECT label FROM retired WHERE id=? AND removed >= ?",
            (item_id, cutoff(day)),
        ).fetchone()
    return json.loads(row[0]) if row else None
