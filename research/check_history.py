"""Find products in a saved Daglige Priser compressed JSON file. See research notes."""
import argparse
import json
from pathlib import Path


def listings(snapshot):
    # Layout defined by Herover/heissepreise analysis.js, compress().
    fields = iter(snapshot["data"])
    for _ in range(snapshot["n"]):
        chain, sku, name, category, missing, count = [next(fields) for _ in range(6)]
        history = []
        for _ in range(count):
            day, price, quantity, unit = [next(fields) for _ in range(4)]
            history.append((snapshot["dates"][day], price, quantity, unit))
        unit, quantity, weighted, organic, url = [next(fields) for _ in range(5)]
        yield snapshot["stores"][chain], sku, name, missing, history
    if list(fields):
        raise ValueError("Unexpected trailing data. Check upstream format.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="Name fragment or exact source ID")
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--changes", type=int, default=1)
    args = parser.parse_args()
    for path in args.files:
        rows = list(listings(json.loads(path.read_bytes())))
        active = sum(not row[3] for row in rows)
        print(path.name, len(rows), "total,", active, "present in latest list")
        for chain, sku, name, missing, history in rows:
            if args.query.casefold() in name.casefold() or args.query == str(sku):
                print(chain, sku, "absent" if missing else "listed", name)
                for day, price, quantity, unit in history[:args.changes]:
                    print("  ", day, price, "DKK", quantity, unit)
