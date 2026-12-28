"""Small local history ledger for feeds without a maintained price series."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path


def tracked(row):
    return not row.get("flyer") and (
        row["store"] in ("nemlig", "lidl")
        or row.get("source")
        in {"madpris", "shopify", "bilkatogo-live", "wolt", "direct", "barcode"}
    )


def signature(row):
    return json.dumps(
        [row["name"], row["qty"], row["unit"], sorted(row["codes"])], ensure_ascii=False
    )


def record(items: list[dict], path: Path, *, preview=False):
    """Keep local observations through interruptions, including temporary delistings.

    A name, pack or barcode change starts a separate series. Keep a single
    closing price per observed day, and compress consecutive equal values
    only in the browser snapshot. There is no imputation of unseen days.
    """
    monitored = [row for row in items if tracked(row) and row["h"]]
    if not monitored:
        return
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS prices(
            id TEXT NOT NULL, version TEXT NOT NULL, day TEXT NOT NULL, price INTEGER NOT NULL,
            PRIMARY KEY(id, version, day)) WITHOUT ROWID""")
        db.execute("BEGIN")
        try:
            db.executemany(
                "INSERT OR REPLACE INTO prices VALUES(?,?,?,?)",
                (
                    (i["id"], signature(i), day, p)
                    for i in monitored
                    for day, p in i["h"]
                ),
            )
            for i in monitored:
                changes = []
                for day, p in db.execute(
                    "SELECT day,price FROM prices WHERE id=? AND version=? AND day<=? ORDER BY day",
                    (i["id"], signature(i), i["h"][0][0]),
                ):
                    if not changes or changes[-1][1] != p:
                        changes.append([day, p])
                i["h"] = changes[::-1]
            if not preview:
                db.commit()
        finally:
            db.rollback()
