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


def daily_observations(items, path: Path, day: str, *, preview=False):
    """Keep 90 completed days and today, separate from sparse price changes.

    A run [first ordinal, last ordinal, price] includes consecutive observations
    only. Rebuilding the same day replaces its closing price.
    """
    from datetime import date

    today = date.fromisoformat(day).toordinal()
    epoch = date(1970, 1, 1).toordinal()
    cutoff = today - 90
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS daily_runs(
            id TEXT PRIMARY KEY, version TEXT, last_seen INTEGER, runs TEXT
        ) WITHOUT ROWID""")
        db.execute("BEGIN")
        db.execute("DELETE FROM daily_runs WHERE last_seen < ?", (cutoff,))
        for row in items:
            if any(
                row.get(k)
                for k in (
                    "flyer",
                    "upcoming",
                    "groupOffer",
                    "machineRead",
                    "variableWeight",
                    "variants",
                    "fromPrice",
                    "sizeConflict",
                    "variantConflict",
                    "strengthConflict",
                    "scheduled",
                )
            ):
                continue
            version = json.dumps(
                [signature(row), row.get("packCount"), bool(row.get("member"))]
            )
            previous = db.execute(
                "SELECT runs FROM daily_runs WHERE id=? AND version=?",
                (row["id"], version),
            ).fetchone()
            runs = json.loads(previous[0]) if previous else []
            runs = [[max(a, cutoff), b, p] for a, b, p in runs if b >= cutoff]
            if row.get("sourceDay") == day:
                if runs and runs[-1][1] == today:
                    runs[-1][1] -= 1
                    if runs[-1][1] < runs[-1][0]:
                        runs.pop()
                if runs and runs[-1][1] == today - 1 and runs[-1][2] == row["price"]:
                    runs[-1][1] = today
                else:
                    runs.append([today, today, row["price"]])
                db.execute(
                    "INSERT OR REPLACE INTO daily_runs VALUES (?,?,?,?)",
                    (
                        row["id"],
                        version,
                        today,
                        json.dumps(runs, separators=(",", ":")),
                    ),
                )
            if runs and runs[0][0] < today:
                # Days since Unix epoch allow direct comparison with browser dates.
                row["dailyRuns"] = [[a - epoch, b - epoch, p] for a, b, p in runs]
        if preview:
            db.rollback()
