"""Populate a separate local label cache for explicitly selected public GTINs."""

import argparse
import time
from pathlib import Path

import httpx

from products import global_code
from sources.cache import save

CACHE = Path(__file__).resolve().parents[2] / "data/food-labels"
FIELDS = "code,product_name,nutriments,allergens_tags,traces_tags,last_modified_t"


def fetch(client, code, directory=CACHE):
    key = global_code(code)
    if not key:
        raise ValueError("Expected an unrestricted GTIN")
    path = directory / (key + ".json")
    if path.exists() and time.time() - path.stat().st_mtime < 7 * 86400:
        return "cached"
    response = client.get(
        f"https://world.openfoodfacts.org/api/v2/product/{code}.json",
        params={"fields": FIELDS},
    )
    if response.status_code == 404:
        return "unknown"
    response.raise_for_status()
    product = response.json().get("product") or {}
    if global_code(str(product.get("code", ""))) != key:
        return "unconfirmed"
    directory.mkdir(exist_ok=True, parents=True)
    save(path, {"product": product})
    return "saved"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("codes", nargs="+")
    args = parser.parse_args()
    codes = list(dict.fromkeys(args.codes))
    if len(codes) > 20 or any(not global_code(code) for code in codes):
        parser.error("Supply up to 20 public GTINs")
    with httpx.Client(
        timeout=12,
        headers={"User-Agent": "PriceScout-DK/1.0 (local grocery comparison)"},
    ) as client:
        for i, code in enumerate(codes):
            if i:
                time.sleep(2)
            print(code, fetch(client, code))


if __name__ == "__main__":
    main()
