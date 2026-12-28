"""Private sharing links and old product labels, kept separate from quotes."""

import gzip
import json
import re
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

from products import global_code
from snapshot import lite

KEEP_DAYS = 180
PHONE = Path(__file__).resolve().parents[1] / "data/phone-ip"
PRIVATE_RANGES = tuple(
    IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
LINE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,87}")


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
