"""Audit saved REMA catalogue and search JSON files. No network or dependencies."""
import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def candidate(code):
    """Match the narrow EAN-13 screen in Priskurven. This does not verify ownership."""
    return (
        isinstance(code, str) and len(code) == 13 and code.isascii() and code.isdigit()
        and not code.startswith("2")
        and sum(int(d) * (1 if n % 2 == 0 else 3) for n, d in enumerate(code)) % 10 == 0
    )


def index(items):
    result = {}
    for item in items:
        key = str(item["id"])
        if key in result:
            raise ValueError(f"Duplicate product ID {key}")
        result[key] = item
    return result


def audit(catalog, pages):
    timestamp = datetime.fromtimestamp(catalog["timestamp"], ZoneInfo("Europe/Copenhagen"))
    items = index(item for dept in catalog["departments"]
                  for category in dept["categories"] for item in category["items"])
    codes = [{b for b in item["bar_codes"] if candidate(b)} for item in items.values()]
    counts = Counter(b for group in codes for b in group)
    print("Catalogue timestamp", timestamp.isoformat())
    print("Unique catalogue IDs", len(items))
    print("IDs with at least one candidate", sum(bool(group) for group in codes))
    print("IDs with several candidates", sum(len(group) > 1 for group in codes))
    print("Distinct candidates", len(counts))
    print("Candidates shared across IDs", sum(n > 1 for n in counts.values()))
    print("IDs with a positive quantity limit",
          sum((item["pricing"]["max_quantity"] or 0) > 0 for item in items.values()))
    if not pages:
        return

    products = index(item for page in pages for item in page["data"])
    pagination = [page["meta"]["pagination"] for page in pages]
    if (sorted(p["current_page"] for p in pagination) != list(range(1, len(pages) + 1))
            or any(p["last_page"] != len(pages) or p["total"] != len(products)
                   for p in pagination)):
        raise ValueError("Incomplete or inconsistent search pages")
    common = items.keys() & products.keys()
    print("Unique search IDs", len(products))
    print("Shared IDs", len(common))
    print("Identical barcode sets", sum(
        set(items[k]["bar_codes"]) == set(products[k]["barcodes"]) for k in common))
    # Compare source calendar dates, without inferring the exact time offers change.
    future = [price for item in products.values() for price in item["prices"]
              if price["starting_at"] and price["starting_at"][:10] > timestamp.date().isoformat()]
    print("Future price rows", len(future))
    print("Future campaign or advertised rows",
          sum(bool(p["is_campaign"] or p["is_advertised"]) for p in future))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("search_pages", type=Path, nargs="*")
    args = parser.parse_args()
    audit(json.loads(args.catalog.read_bytes()),
          [json.loads(path.read_bytes()) for path in args.search_pages])
