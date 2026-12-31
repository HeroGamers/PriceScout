"""Small, cached slices of the public Madpris API.

Use the documented store observations inside groups. Never use a group price
as a listing, nor assign a group barcode to other sellers' offers.
"""

import json
import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

from paths import DATA

CACHE = DATA / "madpris"
BASE = "https://madpris.gratis.dk/api/"
COLLECTION_LIMIT = 135
DAILY_LIMITS = {"catalog": COLLECTION_LIMIT, "barcode": 60, "history": 25}
MAX_PAGE_COUNT = 65
COOP = {
    "Kvickly": "kvickly",
    "SuperBrugsen": "superbrugsen",
    "365discount": "365discount",
    "Brugsen": "brugsen",
}
SPECIALISTS = {
    "EASIS": "easis",
    "Bodylab": "bodylab",
    "Nupo": "nupo",
    "PurePower": "purepower",
    "Summerbird": "summerbird",
    "Simply Chocolate": "simplychocolate",
    "RawBite": "rawbite",
}
OTHERS = {"Letkøb": "letkob", "ABC Lavpris": "abc", "Helsam": "helsam"}
SALLING = {"Føtex": "fotex", "Bilka": "bilkatogo", "Netto": "netto"}
STORES = {
    **COOP,
    **SPECIALISTS,
    **OTHERS,
    **SALLING,
    "Rema 1000": "rema1000",
    "Spar": "spar",
    "Min Købmand": "minkobmand",
    "Meny": "meny",
    "Nemlig": "nemlig",
    "Lidl": "lidl",
}
CATEGORIES = [
    "Drikkevarer",
    "Mejeri & køl",
    "Kød & fisk",
    "Vin & spiritus",
    "Brød & kager",
    "Frost",
    "Frugt & grønt",
    "Slik & snacks",
    "Kolonial",
]


class QuotaReached(Exception):
    pass


def check_pause(db, now):
    row = db.execute("SELECT until FROM throttle WHERE source='madpris'").fetchone()
    if row and row[0] > now:
        raise QuotaReached("backoff")


def reserve(cache: Path, purpose: str, now: float, cooldown: float) -> float:
    """Reserve one slot across processes. Leave most of the public allowance unused."""
    cache.mkdir(parents=True, exist_ok=True)
    day = datetime.fromtimestamp(now, UTC).date().isoformat()
    with closing(sqlite3.connect(cache / "budget.sqlite")) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS calls (day TEXT, purpose TEXT, stamp REAL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS throttle (source TEXT PRIMARY KEY, until REAL)"
        )
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM calls WHERE day < ?", (day,))
        check_pause(db, now)
        (used,) = db.execute(
            "SELECT COUNT(*) FROM calls WHERE day=? AND purpose=?", (day, purpose)
        ).fetchone()
        (last,) = db.execute("SELECT MAX(stamp) FROM calls").fetchone()
        if used >= DAILY_LIMITS[purpose]:
            raise QuotaReached(purpose)
        at = max(now, (last or 0) + cooldown)
        if at - now > 10 or datetime.fromtimestamp(at, UTC).date().isoformat() != day:
            raise QuotaReached("backlog")
        db.execute("INSERT INTO calls VALUES (?,?,?)", (day, purpose, at))
    return at - now


def wait_for_slot(cache, purpose, cooldown):
    delay = reserve(cache, purpose, time.time(), cooldown)
    if delay:
        time.sleep(delay)
        # Another request may have received Retry-After while this one queued.
        with closing(sqlite3.connect(cache / "budget.sqlite")) as db:
            check_pause(db, time.time())


def throttled(response):
    return response.status_code in {403, 429} or (
        response.is_error and "retry-after" in response.headers
    )


def pause(cache, response):
    now = time.time()
    reset = response.headers.get("X-RateLimit-Reset", "")
    retry = response.headers.get("Retry-After", "")
    try:
        retry_at = (
            now + int(retry)
            if retry.isdigit()
            else parsedate_to_datetime(retry).timestamp()
        )
    except (ValueError, TypeError, OverflowError, OSError):
        retry_at = now + 900
    until = max(float(reset) if reset.isdigit() else 0, retry_at)
    with closing(sqlite3.connect(cache / "budget.sqlite")) as db, db:
        db.execute(
            """INSERT INTO throttle VALUES('madpris',?) ON CONFLICT(source)
               DO UPDATE SET until=MAX(throttle.until,excluded.until)""",
            (until,),
        )


def get(client: httpx.Client, resource: str, params: dict, *, cache: Path = CACHE):
    purpose = {
        "merged-products": "catalog",
        "product-by-ean": "barcode",
        "products": "history",
        "products/price-history/batch": "history",
    }[resource]
    wait_for_slot(cache, purpose, 2.0)
    if resource == "products/price-history/batch":
        response = client.post(BASE + resource, json=params)
    else:
        response = client.get(BASE + resource, params=params)
    if (
        throttled(response)
        or int(response.headers.get("X-RateLimit-Remaining", 500)) < 30
    ):
        pause(cache, response)
        raise QuotaReached("upstream")
    if resource == "product-by-ean" and response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def fetch_group(
    client, key, stores, *, category=None, cache=CACHE, pages=MAX_PAGE_COUNT
):
    path = cache / f"{key}.json"
    today = datetime.now(UTC).date()
    if (
        path.exists()
        and datetime.fromtimestamp(path.stat().st_mtime, UTC).date() == today
    ):
        return
    params = {"stores": ",".join(stores)}
    if category:
        params["category"] = category
    rows = []
    for page in range(1, pages + 1):
        block = get(client, "merged-products", {**params, "page": page}, cache=cache)
        if int(block["page"]) != page or not isinstance(block["products"], list):
            raise ValueError(f"{key} invalid page {page}")
        for group in block["products"]:
            for offer in group.get("stores", []):
                if (
                    offer.get("store") not in stores
                    or offer.get("price_status") != "observed"
                ):
                    continue
                stamp = offer.get("price_last_seen_at")
                if not stamp or stamp < (today - timedelta(days=14)).isoformat():
                    continue
                rows.append(
                    {
                        **offer,
                        "group": group["group_id"],
                        "category": group.get("category"),
                    }
                )
        if page >= block["total_pages"]:
            break
    if not rows:
        print(key, "no recent observations")
        return
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False))
    tmp.replace(path)
    print(key, len(rows), page, "pages", flush=True)


def collect(client, cache=CACHE):
    cache.mkdir(exist_ok=True, parents=True)
    # Price feeds first. Rotate category lookups for identity enrichment.
    tasks = [
        ("coop", ["SuperBrugsen", "Kvickly", "365discount"], None, 30),
        ("extra", [*SPECIALISTS, "Letkøb"], None, 25),
        ("abc", ["ABC Lavpris"], "Drikkevarer", 10),
    ]
    for category in CATEGORIES:
        tasks.append(
            (
                f"salling-{CATEGORIES.index(category)}",
                list(SALLING),
                category,
                MAX_PAGE_COUNT,
            )
        )

    def age(task):
        path = cache / f"{task[0]}.json"
        return path.stat().st_mtime if path.exists() else 0

    tasks[3:] = sorted(tasks[3:], key=age)
    for key, stores, category, pages in tasks:
        try:
            fetch_group(
                client, key, stores, category=category, cache=cache, pages=pages
            )
        except QuotaReached:
            print("Madpris daily budget reached")
            break
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as error:
            print("Madpris import failed", key, error)
            break


if __name__ == "__main__":
    with httpx.Client(timeout=35) as session:
        collect(session)
