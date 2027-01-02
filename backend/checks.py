"""Coalesced, opt-in checks for missing barcodes. All ordinary reads stay local."""

import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx

from pricing import PRICE_AGE, price_age
from products import enrich, global_code
from snapshot import changes
from sources import madpris, rema, salling_scan, supplement
from timing import specific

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
            max_age=PRICE_AGE["freshDays"],
        )
    ]


def stores():
    return {v: k for k, v in madpris.STORES.items()} | {
        "bilka": "Bilka",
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


def providers():
    """Only enable adapters that can verify an individual seller's exact GTIN."""
    return {
        "madpris": set(madpris.STORES.values()),
        "rema1000": {"rema1000"},
        **{key: {info["store"]} for key, info in salling_scan.BRANCHES.items()},
    }


def claim(code, now, cache, sources):
    gtin = global_code(code)
    if not gtin:
        raise ValueError("A valid unrestricted GTIN is required")
    claims = {}
    with closing(database(cache)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            """DELETE FROM lookups WHERE attempted<? AND
               (key LIKE 'salling-%' OR (payload='[]' AND (misses=0 OR misses>=3)))""",
            (now - 86400,),
        )
        for source in sources:
            # Preserve the old shared cache as a Madpris observation. Independent
            # retailer checks can now succeed or back off without hiding each other.
            key = gtin if source == "madpris" else f"{source}:{gtin}"
            old = db.execute("SELECT * FROM lookups WHERE key=?", (key,)).fetchone()
            if (
                old
                and old["until"] > now
                and not (
                    source in salling_scan.BRANCHES
                    and old["state"] == "found"
                    and datetime.fromtimestamp(old["attempted"], ZONE).date()
                    != datetime.fromtimestamp(now, ZONE).date()
                )
            ):
                claims[source] = (key, "", old)
                continue
            token = uuid4().hex
            db.execute(
                """INSERT INTO lookups(key,code,state,until,token,attempted) VALUES(?,?,'pending',?,?,?)
                ON CONFLICT(key) DO UPDATE SET state='pending',until=excluded.until,token=excluded.token,attempted=excluded.attempted""",
                (key, code, now + LEASE, token, now),
            )
            claims[source] = (key, token, old)
    return claims


def response(state, raw, day, reuse):
    return {
        "status": state,
        "items": eligible(raw, day),
        "cached": reuse,
        "scheduled": bool(raw),
    }


def fetch_source(source, code, client, day, cache):
    if source == "madpris":
        payload = madpris.get(client, "product-by-ean", {"ean": code}, cache=cache)
        return parse_response(payload, code, day), bool(payload)
    if source == "rema1000":
        row = rema.by_barcode(client, code, day, cache)
        if (
            row
            and row["store"] == source
            and {global_code(c) for c in row["codes"]} == {global_code(code)}
        ):
            enrich([row])
            return [row], True
        return [], False
    if source in salling_scan.BRANCHES:
        row = salling_scan.by_barcode(client, code, day, cache, source)
        return ([row], True) if row else ([], False)
    raise ValueError("Unsupported source")


def check_source(source, code, client, day, cache, now, lease):
    key, token, previous = lease
    old = json.loads(previous["payload"]) if previous else []
    if source in salling_scan.BRANCHES and token:
        # Never pass off a cached branch price after a timeout or day change.
        old = []
    if not token:
        return response(previous["state"], old, day, True)
    misses = previous["misses"] if previous else 0
    try:
        result, related = fetch_source(source, code, client, day, cache)
    except madpris.QuotaReached:
        state, ttl, result = "busy", MISS, old
    except (
        httpx.HTTPError,
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        ArithmeticError,
        OSError,
    ):
        state, ttl, result = "unavailable", MISS, old
    else:
        if result:
            state, ttl, misses = "found", HOUR, 0
        else:
            state = "no_match"
            ttl = GAP if related or old or misses else UNKNOWN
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
                key,
                token,
            ),
        )
        if not update.rowcount:
            return response("pending", [], day, True)
    if result != old and source not in salling_scan.BRANCHES:
        (cache / "checks.version").touch()
    return response(state, result, day, False)


def merged(rows):
    # For equal dates use a direct observation ahead of the aggregated one.
    best = {}
    for row in rows:
        key = row["store"], row["codes"][0].zfill(14)
        old = best.get(key)
        if not old or (row["sourceDay"], row.get("source") != "madpris") > (
            old["sourceDay"],
            old.get("source") != "madpris",
        ):
            best[key] = row
    return list(best.values())


def lookup(code, client, *, cache=CACHE, now=None, wanted=None, sources=None):
    return next(
        lookup_updates(
            code,
            client,
            cache=cache,
            now=now,
            wanted=wanted,
            sources=sources,
            live=False,
        )
    )


def lookup_updates(
    code, client, *, cache=CACHE, now=None, wanted=None, sources=None, live=True
):
    """Claim one lease per provider and GTIN, independently of the shopper's store list."""
    start = time.time() if now is None else now
    day = datetime.fromtimestamp(start, ZONE).date().isoformat()
    wanted = set(stores()) if wanted is None else set(wanted)
    relevant = {
        name: shops & wanted
        for name, shops in providers().items()
        if shops & wanted and (sources is None or name in sources)
    }
    if not relevant:
        yield {
            **response("unsupported", [], day, True),
            "sources": {},
            "coverage": dict.fromkeys(wanted, "unsupported"),
        }
        return
    claims = claim(code, start, cache, relevant)

    def check(name):
        return check_source(name, code, client, day, cache, now, claims[name])

    results = {}
    pending = []
    for name, (_, token, _) in claims.items():
        if token:
            pending.append(name)
        else:
            results[name] = check(name)
    if not pending:
        yield summarize(day, wanted, relevant, results)
        return
    if len(pending) == 1 and not live:
        results[pending[0]] = check(pending[0])
    else:
        # A slow provider must not block starting the fifth lookup. Salling
        # branches still share a rate limit and honour the same retry delay.
        with ThreadPoolExecutor(max_workers=min(5, len(pending))) as pool:
            tasks = {pool.submit(check, name): name for name in pending}
            if results and live:
                yield summarize(day, wanted, relevant, results)
            for task in as_completed(tasks):
                results[tasks[task]] = task.result()
                if live and len(results) < len(claims):
                    yield summarize(day, wanted, relevant, results)
    yield summarize(day, wanted, relevant, results)


def summarize(day, wanted, relevant, completed):
    # Each update is a complete replacement. An aggregate and a direct lookup
    # can finish in either order and report the same seller.
    results = {
        name: completed.get(name) or response("pending", [], day, False)
        for name in relevant
    }
    rows = merged(
        row
        for s, r in results.items()
        if s not in salling_scan.BRANCHES
        for row in r["items"]
        if row["store"] in wanted
    )
    branches = [
        row
        for s, r in results.items()
        if s in salling_scan.BRANCHES
        for row in r["items"]
        if row["store"] in wanted and row["sourceDay"] == day
    ]
    coverage = {}
    for store in sorted(wanted):
        matched = []
        for source, shops in relevant.items():
            if store not in shops:
                continue
            result = results[source]
            state = result["status"]
            if state == "found" and not any(
                r["store"] == store for r in result["items"]
            ):
                state = "no_match"
            matched.append(state)
        coverage[store] = priority(matched)
    return {
        **({"partial": True} if len(completed) < len(relevant) else {}),
        "status": priority(coverage.values()),
        "items": rows,
        "branches": branches,
        "cached": all(r["cached"] for r in results.values()),
        "scheduled": bool(rows),
        "sources": {
            s: {"status": r["status"], "cached": r["cached"]}
            for s, r in results.items()
        },
        "coverage": coverage,
    }


def priority(states):
    for status in ("pending", "found", "busy", "unavailable", "sold_out", "no_match"):
        if status in states:
            return status
    return "unsupported"


def sold_out_at_shop(row, sold_out):
    """A secondary price check cannot reinstate a withdrawn online listing."""
    store = row["store"]
    if not sold_out or store not in {"bilkatogo", "nemlig"}:
        return False
    uid = supplement.retailer_id(store, row.get("link")) or row["id"]
    return sold_out.get(uid, "") >= row["sourceDay"]


def missing(index, code, selected, client, *, cache=CACHE, now=None):
    return next(
        missing_updates(index, code, selected, client, cache=cache, now=now, live=False)
    )


def missing_updates(index, code, selected, client, *, cache=CACHE, now=None, live=True):
    """A fresh hit at another shop never prevents a requested lookup."""
    selected = set(selected)
    covered = {
        row["store"]
        for row in index.barcode(code)
        if row["store"] in selected
        and specific(row)
        and type(row.get("price")) is int
        and row["price"] > 0
        and not index.stale(row)
        and not row.get("area")
        and not row.get("member")
    }
    # Another scanner may have completed the request while this client
    # polled. Return its now-indexed match to clients with an older snapshot.
    existing = [
        index.render(r, history=True)
        for r in index.barcode(code)
        if r["store"] in covered
        and r.get("codeSource") == "checked"
        and not index.stale(r)
    ]
    indexed = dict.fromkeys(sorted(covered), "indexed")
    if covered == selected:
        yield {
            **response("indexed", [], index.day, True),
            "items": existing,
            "scheduled": bool(existing),
            "sources": {},
            "coverage": indexed,
        }
        return
    for result in lookup_updates(
        code, client, cache=cache, now=now, wanted=selected - covered, live=live
    ):
        blocked = {
            row["store"]
            for row in result["items"]
            if sold_out_at_shop(row, index.sold_out)
        }
        if blocked:
            result["items"] = [r for r in result["items"] if r["store"] not in blocked]
            result["coverage"].update(dict.fromkeys(blocked, "sold_out"))
            result["status"] = priority(result["coverage"].values())
        result["items"].extend(existing)
        result["scheduled"] = bool(result["items"])
        result["coverage"].update(indexed)
        yield result


def pending_codes(cache=CACHE, now=None):
    if not (cache / "checks.sqlite").exists():
        return []
    now = time.time() if now is None else now
    with closing(database(cache)) as db:
        return [
            r["code"]
            for r in db.execute(
                """SELECT code FROM lookups
            WHERE key NOT LIKE 'salling-%' AND (payload!='[]' OR misses BETWEEN 1 AND 2) AND until<=? AND attempted<=?
            GROUP BY code ORDER BY MIN(attempted) LIMIT ?""",
                (now, now - 6 * HOUR, DAILY_RECHECKS),
            )
        ]


def refresh(client, cache=CACHE):
    paused = set()
    for code in pending_codes(cache):
        with closing(database(cache)) as db:
            due = {
                row["key"].partition(":")[0] if ":" in row["key"] else "madpris"
                for row in db.execute(
                    """SELECT key FROM lookups WHERE key NOT LIKE 'salling-%' AND code=? AND until<=? AND attempted<=?
                    AND (payload!='[]' OR misses BETWEEN 1 AND 2)""",
                    (code, time.time(), time.time() - GAP),
                )
            }
        # Stop on the first failure for that provider, including a partial
        # failure where a second provider confirmed the same barcode.
        due -= paused
        if due:
            result = lookup(code, client, cache=cache, sources=due)
            paused.update(
                name
                for name, info in result["sources"].items()
                if info["status"] in ("busy", "unavailable")
            )


def additions(day, cache=CACHE):
    if not (cache / "checks.sqlite").exists():
        return []
    with closing(database(cache)) as db:
        return merged(
            row
            for result in db.execute(
                "SELECT payload FROM lookups WHERE key NOT LIKE 'salling-%' AND payload!='[]'"
            )
            for row in eligible(json.loads(result["payload"]), day)
        )


def listing_slots(items):
    """Positions refer to an immutable publication, never another scan's result."""
    present = {
        (item["store"], code.zfill(14)): position
        for position, item in enumerate(items)
        for code in item["codes"]
    }
    legacy = [i for i, row in enumerate(items) if not row.get("sourceDay")]
    return present, {item["id"] for item in items}, legacy


def extend(items, chains, dates, day, cache=CACHE, *, slots=None, sold_out=None):
    extra = additions(day, cache)
    if not extra:
        return
    present, ids, legacy = slots or listing_slots(items)
    # Pin the original date of legacy listings before a single barcode check
    # can advance the date for the whole store. Never mutate a previous reader.
    for position in legacy:
        old = items[position]
        items[position] = {**old, "sourceDay": dates[old["store"]]}
    inserted = set()
    labels = stores()
    for row in extra:
        if sold_out_at_shop(row, sold_out):
            continue
        store = row["store"]
        key = store, row["codes"][0].zfill(14)
        position = present.get(key)
        if position is not None:
            old = items[position]
            if (
                len(old["codes"]) != 1
                or old.get("flyer")
                or price_age(old, day, dates) == "fresh"
                or old.get("future")
                or (old.get("starts") and old["starts"] > day)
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
            # A request may still be reading the earlier published price.
            # Replace its slot, leaving the original listing and history intact.
            items[position] = row
        elif row["id"] not in ids and row["id"] not in inserted:
            # additions() has already merged repeated seller and GTIN pairs.
            items.append(row)
            inserted.add(row["id"])
        else:
            continue
        chains.setdefault(store, labels[store])
        dates[store] = max(dates.get(store, ""), row["sourceDay"])
