"""Separate evidence ledger. Never use expired or announced prices in checkout."""

import json
import sqlite3
import time
from contextlib import closing
from datetime import date

import extra
from pricing import evidence
from products import fold, ore
from sources.cache import save
from spelling import searchable, unaccent


def collect(client, day, data):
    year = day[:4]
    path = data / "benchmark" / f"tilbud-{year}.json"
    if path.exists() and time.time() - path.stat().st_mtime < 7 * 86400:
        return
    archive = (
        client.get(
            f"https://raw.githubusercontent.com/mmelkersen/hverdag/main/site/data/history/tilbud-{year}.json"
        )
        .raise_for_status()
        .json()
    )
    if not archive["recs"]:
        raise ValueError("Empty history")
    list(backfill(archive, day))
    save(path, archive)


def backfill(archive, day):
    for chain, name, price, _, _, start, end in archive["recs"]:
        if chain < 0 or name < 0 or date.fromisoformat(start) > date.fromisoformat(end):
            raise ValueError("Invalid archive entry")
        store = extra.FLYERS.get(archive["chains"][chain])
        label = archive["names"][name].replace(" | ", " · ", 1)
        if store and end < day and price and price > 0:
            yield (
                "hverdag",
                store,
                label,
                searchable(fold(unaccent(label))),
                ore(price),
                start,
                end,
                "{}",
                None,
            )


def facts(rows):
    for row in rows:
        start, end = row.get("starts"), row.get("ends")
        if not (row.get("flyer") and start and end and start <= end < "2099"):
            continue
        terms = {
            k: row[k]
            for k in (
                "member",
                "limit",
                "limited",
                "fromPrice",
                "groupOffer",
                "pieces",
                "qty",
                "unit",
                "packCount",
                "bundle",
                "machineRead",
                "variants",
                "flyerPage",
                "edition",
                "printEvidence",
                "deposit",
                "link",
                "flyerLink",
            )
            if row.get(k)
        }
        yield (
            evidence(row),
            row["store"],
            row["name"],
            searchable(fold(unaccent(row["name"]))),
            row["price"],
            start,
            end,
            json.dumps(terms, sort_keys=True),
            row["id"],
        )


def record(data, day, rows):
    with closing(sqlite3.connect(data / "flyers.sqlite")) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS ads(
        source TEXT,store TEXT,name TEXT,search TEXT,price INTEGER,starts TEXT,ends TEXT,
        terms TEXT, listing TEXT, PRIMARY KEY(source,store,name,price,starts,ends,terms)) WITHOUT ROWID""")
        db.execute("CREATE INDEX IF NOT EXISTS by_end ON ads(ends DESC)")
        db.execute(
            "CREATE TABLE IF NOT EXISTS imports(file TEXT PRIMARY KEY,stamp INTEGER,day TEXT)"
        )
        insert = "INSERT OR IGNORE INTO ads VALUES(?,?,?,?,?,?,?,?,?)"
        for path in sorted((data / "benchmark").glob("tilbud-????.json")):
            stamp = path.stat().st_mtime_ns
            if db.execute(
                "SELECT 1 FROM imports WHERE file=? AND stamp=? AND day>=?",
                (path.name, stamp, day),
            ).fetchone():
                continue
            db.executemany(insert, backfill(json.loads(path.read_bytes()), day))
            db.execute(
                "INSERT OR REPLACE INTO imports VALUES(?,?,?)", (path.name, stamp, day)
            )
        db.executemany(insert, facts(rows))


def read(data, day, q="", store="", limit=50):
    path = data / "flyers.sqlite"
    if not path.exists():
        return [] if q else 0
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if not q:
            return db.execute(
                "SELECT count(*) FROM ads WHERE ends<?", (day,)
            ).fetchone()[0]
        words = fold(unaccent(q)).split()
        if not words:
            return []
        db.row_factory = sqlite3.Row
        conditions = " AND ".join("instr(search,?)>0" for _ in words)
        result = db.execute(
            f"""SELECT source,store,name,price,starts,ends,terms,listing FROM ads
        WHERE ends<? AND (?='' OR store=?) AND {conditions}
        ORDER BY ends DESC,store,name,price,source LIMIT ?""",
            (day, store, store, *words, limit),
        )
        return [{**dict(row), "terms": json.loads(row["terms"])} for row in result]
