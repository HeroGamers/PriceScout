"""Small Danish subset of Open Food Facts Open Prices, served independently.

The whole series is kept separate from retailer snapshots. Never admit a
community sighting to quotes, inferred discounts, product matches or stock.
"""

import json
import time
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from products import global_code, ore
from sources.cache import save

CACHE = Path(__file__).resolve().parents[2] / "data/open-prices"
FILE = "denmark.json"
API = "https://prices.openfoodfacts.org/api/v1/prices"
FILTERS = {"location__osm_address_country_code": "dk", "currency": "DKK", "size": 100}
SOURCE = {
    "source": "Open Food Facts Open Prices",
    "url": "https://prices.openfoodfacts.org/",
    "licence": "ODbL 1.0",
    "licence_url": "https://opendatacommons.org/licenses/odbl/1-0/",
    "locations": "© OpenStreetMap contributors",
    "location_url": "https://www.openstreetmap.org/copyright",
    "market": "DK",
    "currency": "DKK",
    "minor_unit": "øre",
}


def clean(row, day):
    shop = row.get("location") or {}
    code = row.get("product_code")
    if (
        row.get("type") != "PRODUCT"
        or not global_code(code)
        or row.get("currency") != "DKK"
        or not row.get("date")
        or date.fromisoformat(row["date"]) > date.fromisoformat(day)
        or row.get("price_per") not in {None, "UNIT"}
        or not row.get("price")
        or row["price"] <= 0
        or shop.get("type") != "OSM"
        or shop.get("osm_address_country_code") != "DK"
        or shop.get("osm_tag_key") != "shop"
        or not (shop.get("osm_name") or shop.get("osm_brand"))
        or not isinstance(row.get("id"), int)
    ):
        return None
    # Retain publicly named shops and a price reference, without authors,
    # receipt URLs, purchase quantities, street addresses or coordinates.
    return {
        "id": row["id"],
        "code": code,
        "date": row["date"],
        "store": shop.get("osm_name") or shop.get("osm_brand"),
        "brand": shop.get("osm_brand"),
        "city": shop.get("osm_address_city"),
        "price": ore(row["price"]),
        "discounted": bool(row.get("price_is_discounted")),
    }


def collect(client, cache=CACHE, first=None):
    target = cache / FILE
    if target.exists() and time.time() - target.stat().st_mtime < 7 * 86400:
        return
    stamp = datetime.now(ZoneInfo("Europe/Copenhagen")).date().isoformat()

    def request(page):
        return (
            client.get(API, params={**FILTERS, "page": page}).raise_for_status().json()
        )

    initial = first or request(1)
    if not (
        initial["page"] == 1
        and initial["size"] == FILTERS["size"]
        and 1 <= initial["pages"] <= 40
    ):
        raise ValueError("Unexpected DK Open Prices page count")
    ids = set()
    entries = []
    for page in range(1, initial["pages"] + 1):
        if page > 1:
            time.sleep(3)
        data = initial if page == 1 else request(page)
        if data.get("page") != page or data.get("total") != initial["total"]:
            raise ValueError("Changing Open Prices pagination")
        for raw in data["items"]:
            ids.add(raw["id"])
            if item := clean(raw, stamp):
                entries.append(item)
    if len(ids) != initial["total"] or not entries:
        raise ValueError("Incomplete Danish price observations")
    save(
        target,
        {
            **SOURCE,
            "retrieved": stamp,
            "observations": sorted(
                entries, key=lambda r: (r["date"], r["id"]), reverse=True
            ),
        },
    )
    print(
        "Open Prices",
        len(entries),
        "observations",
        len({i["code"] for i in entries}),
        "barcodes",
    )


def read(cache=CACHE):
    target = cache / FILE
    return (
        json.loads(target.read_bytes())
        if target.exists()
        else {**SOURCE, "retrieved": None, "observations": []}
    )


if __name__ == "__main__":
    with httpx.Client(timeout=40, follow_redirects=True) as client:
        collect(client)


def for_code(code, cache=CACHE):
    key = global_code(code)
    if not key:
        raise ValueError("An unrestricted barcode is required")
    data = read(cache)
    data["observations"] = [
        r for r in data["observations"] if r["code"].zfill(14) == key
    ]
    return data
