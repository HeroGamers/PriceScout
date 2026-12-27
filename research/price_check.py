"""REMA DK price-check experiment. Takes a barcode from a keyboard or USB scanner."""
import argparse
import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from check_rema import candidate

SEARCH = "https://api.digital.rema1000.dk/api/search/products?query="
COPENHAGEN = ZoneInfo("Europe/Copenhagen")


def search(code):
    if not candidate(code):
        raise ValueError("Expected a candidate EAN-13")
    with urlopen(SEARCH + code, timeout=12) as result:
        return json.load(result)["data"]


def exact(code, results):
    # This experiment covers drinks, including spirits, without indexing all of Kiosk.
    matches = [
        item for item in results
        if code in item["barcodes"] and (
            item["department"]["slug"] == "drikkevarer"
            or item["category"]["name"] in ("Spiritus", "Shots")
        )
    ]
    if len(matches) != 1:
        return None
    item = matches[0]
    return {key: item[key] for key in ("id", "name", "underline", "prices")}


def display(code, hit, seen):
    print("REMA DK", code, hit["name"], hit["underline"], "observed", seen)
    for row in hit["prices"]:
        unit = row.get("compare_unit")
        amount = row.get("compare_unit_price")
        details = [f'{row["price"]:.2f} DKK']
        if unit and amount is not None:
            details.append(f"{amount:.2f} DKK/{unit}")
        if row.get("deposit") is not None:
            details.append(f'pant {row["deposit"]:.2f} DKK')
        if row.get("max_quantity"):
            details.append(f'limit {row["max_quantity"]}, then {row.get("price_over_max_quantity")} DKK')
        print(" ", row["starting_at"][:10], "to", row["ending_at"][:10], " | ".join(details))


def check(db, code, refresh=False, fetch=search):
    if not candidate(code):
        raise ValueError("Expected a candidate EAN-13")
    last = db.execute(
        "SELECT seen, payload FROM observations WHERE code=? ORDER BY seen DESC LIMIT 1",
        (code,),
    ).fetchone()
    now = datetime.now(COPENHAGEN)
    if last:
        old = json.loads(last[1])
        display(code, old, last[0])
        if not refresh and datetime.fromisoformat(last[0]).date() == now.date():
            return
    hit = exact(code, fetch(code))
    if not hit:
        print(code, "No unique exact drink match in search results")
        return
    if last and old["id"] != hit["id"]:
        print(code, "Retailer ID changed, review before linking")
        return
    display(code, hit, now.isoformat())
    with db:
        db.execute("INSERT INTO observations VALUES (?, ?, ?)",
                   (code, now.isoformat(), json.dumps(hit)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("barcode", nargs="?")
    mode.add_argument("--refresh", action="store_true", help="Recheck previous exact matches")
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    db = sqlite3.connect(args.db)
    db.execute("CREATE TABLE IF NOT EXISTS observations "
               "(code TEXT, seen TEXT, payload TEXT, PRIMARY KEY(code,seen))")
    codes = ([args.barcode] if args.barcode else
             [row[0] for row in db.execute("SELECT DISTINCT code FROM observations")])
    failed = False
    for index, code in enumerate(codes):
        if index:
            time.sleep(1)
        try:
            check(db, code, refresh=args.refresh)
        except (OSError, ValueError, KeyError, TypeError) as error:
            failed = True
            print(code, "Check failed", error)
    db.close()
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
