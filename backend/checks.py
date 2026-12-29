"""Coalesced, opt-in checks for missing barcodes. All ordinary reads stay local."""

import json
import sqlite3
import time
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx

from products import enrich, global_code
from snapshot import changes
from sources import madpris, rema, supplement

CACHE = madpris.CACHE
ZONE = ZoneInfo("Europe/Copenhagen")
HOUR = 3600
MISS = 900
UNKNOWN = 24 * HOUR
GAP = 6 * HOUR
LEASE = 45
DAILY_RECHECKS = 20

SCHEMA = """CREATE TABLE IF NOT EXISTS lookups(
 key TEXT PRIMARY KEY, code TEXT NOT NULL, state TEXT NOT NULL,
 until REAL NOT NULL, token TEXT NOT NULL, attempted REAL NOT NULL,
 payload TEXT NOT NULL DEFAULT '[]', misses INTEGER NOT NULL DEFAULT 0
)"""


def database(cache: Path):
    cache.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(cache / "checks.sqlite", timeout=8)
    db.row_factory = sqlite3.Row
    db.execute(SCHEMA)
    return db


def generation(cache=CACHE):
    try:
        return (cache / "checks.version").stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def eligible(rows, day):
    return [
        r
        for r in rows
        if supplement.observed(
            {
                "price_last_seen_at": r["sourceDay"],
                "price": r["price"],
                "price_status": "observed",
                "valid_to": r.get("ends"),
                "valid_from": r.get("starts"),
            },
            day,
        )
    ]


def stores():
    return {v: k for k, v in madpris.STORES.items()} | {
        "bilkatogo": "BilkaToGo",
        "rema1000": "REMA 1000",
        "spar": "SPAR",
        "meny": "MENY",
    }


def parse_response(payload, code, day):
    if payload is None:
        return []
    # The upstream response groups similar products. Only individual seller
    # entries explicitly reporting the requested GTIN can join the index.
    if not isinstance(payload, dict) or not isinstance(payload.get("stores"), list):
        raise TypeError("Invalid response shape")
    by_store = {}
    key = global_code(code)
    for item in payload["stores"]:
        store = madpris.STORES.get(item.get("store"))
        if not store or not key or global_code(item.get("ean")) != key:
            continue
        row = supplement.make_row(
            {**item, "category": payload.get("category")},
            day,
            store,
            scan_code=item["ean"],
        )
        if not row:
            continue
        row["codeSource"] = "checked"
        row["id"] = f"{store}-ean-{key}"
        if item.get("valid_to"):
            row["ends"] = item["valid_to"]
        if item.get("valid_from"):
            row["starts"] = item["valid_from"]
        if store in {"bilkatogo", "nemlig"}:
            row["online"] = True
        if store in by_store:
            old = by_store[store]
            if not old or (row["price"], row["qty"], row["unit"]) != (
                old["price"],
                old["qty"],
                old["unit"],
            ):
                by_store[store] = None
                continue
        by_store[store] = row
    rows = [row for row in by_store.values() if row is not None]
    enrich(rows)
    return rows


def claim(code, now, cache):
    key = global_code(code)
    if not key:
        raise ValueError("A valid unrestricted GTIN is required")
    with closing(database(cache)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "DELETE FROM lookups WHERE attempted<? AND payload='[]' AND (misses=0 OR misses>=3)",
            (now - 86400,),
        )
        old = db.execute("SELECT * FROM lookups WHERE key=?", (key,)).fetchone()
        if old and old["until"] > now:
            return "", old
        token = uuid4().hex
        db.execute(
            """INSERT INTO lookups(key,code,state,until,token,attempted) VALUES(?,?,'pending',?,?,?)
        ON CONFLICT(key) DO UPDATE SET state='pending',until=excluded.until,token=excluded.token,attempted=excluded.attempted""",
            (key, code, now + LEASE, token, now),
        )
    return token, old


def response(state, raw, day, reuse):
    return {
        "status": state,
        "items": eligible(raw, day),
        "cached": reuse,
        "scheduled": bool(raw),
    }


def lookup(code, client, *, cache=CACHE, now=None):
    """Only the lease owner may call the source or publish its result."""
    start = time.time() if now is None else now
    day = datetime.fromtimestamp(start, ZONE).date().isoformat()
    token, previous = claim(code, start, cache)
    old = json.loads(previous["payload"]) if previous else []
    if not token:
        return response(previous["state"], old, day, True)
    misses = previous["misses"] if previous else 0
    result = []
    failures = (
        httpx.HTTPError,
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        ArithmeticError,
    )
    error = ""
    payload = None
    try:
        payload = madpris.get(client, "product-by-ean", {"ean": code}, cache=cache)
        result = parse_response(payload, code, day)
    except madpris.QuotaReached:
        error = "busy"
    except failures:
        error = "unavailable"
    try:
        direct = rema.by_barcode(client, code, day, cache)
        if direct:
            enrich([direct])
            result = [row for row in result if row["store"] != "rema1000"] + [direct]
    except madpris.QuotaReached:
        error = "busy"
    except failures:
        error = "unavailable"
    if result:
        state, ttl, misses = "found", HOUR, 0
    elif error:
        state, ttl, result = error, MISS, old
    else:
        state = "no_match"
        ttl = GAP if payload or old or misses else UNKNOWN
        if old or misses:
            misses += 1
    finished = time.time() if now is None else now
    with closing(database(cache)) as db, db:
        update = db.execute(
            """UPDATE lookups SET state=?,until=?,payload=?,misses=? WHERE key=? AND token=?""",
            (
                state,
                finished + ttl,
                json.dumps(result, ensure_ascii=False),
                misses,
                global_code(code),
                token,
            ),
        )
        if not update.rowcount:
            return response("pending", [], day, True)
    if result != old:
        (cache / "checks.version").touch()
    return response(state, result, day, False)


def pending_codes(cache=CACHE, now=None):
    if not (cache / "checks.sqlite").exists():
        return []
    now = time.time() if now is None else now
    with closing(database(cache)) as db:
        return [
            r["code"]
            for r in db.execute(
                """SELECT code FROM lookups
            WHERE (payload!='[]' OR misses BETWEEN 1 AND 2) AND until<=? AND attempted<=?
            ORDER BY attempted LIMIT ?""",
                (now, now - 6 * HOUR, DAILY_RECHECKS),
            )
        ]


def refresh(client, cache=CACHE):
    for code in pending_codes(cache):
        state = lookup(code, client, cache=cache)["status"]
        if state in ("busy", "unavailable"):
            break


def additions(day, cache=CACHE):
    if not (cache / "checks.sqlite").exists():
        return []
    with closing(database(cache)) as db:
        return [
            row
            for result in db.execute("SELECT payload FROM lookups WHERE payload!='[]'")
            for row in eligible(json.loads(result["payload"]), day)
        ]


def extend(items, chains, dates, day, cache=CACHE):
    extra = additions(day, cache)
    if not extra:
        return
    cutoff = (date.fromisoformat(day) - timedelta(days=3)).isoformat()
    present = {
        (item["store"], code.zfill(14)): item
        for item in items
        for code in item["codes"]
    }
    ids = {item["id"] for item in items}
    labels = stores()
    for row in extra:
        store = row["store"]
        key = store, row["codes"][0].zfill(14)
        old = present.get(key)
        if old:
            if (
                len(old["codes"]) != 1
                or old.get("flyer")
                or old.get("sourceDay", day) >= cutoff
                or old.get("future")
                or (old.get("starts") and old.get("ends"))
            ):
                continue
            row = {**row, "id": old["id"]}
            if row["qty"] and (row["qty"], row["unit"]) == (
                old.get("qty"),
                old.get("unit"),
            ):
                row["h"] = row["h"] + changes(old)
                if old.get("dailyRuns"):
                    row["dailyRuns"] = old["dailyRuns"]
            old.clear()
            old.update(row)
        elif row["id"] not in ids:
            items.append(row)
            ids.add(row["id"])
        else:
            continue
        present[key] = row
        chains.setdefault(store, labels[store])
        dates[store] = max(dates.get(store, ""), row["sourceDay"])
