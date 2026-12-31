"""Populate a separate local label cache for explicitly selected public GTINs."""

import argparse
import time

import httpx

from paths import DATA
from products import global_code
from sources.cache import retry_after, save

CACHE = DATA / "food-labels"
FIELDS = (
    "code,product_name,nutriments,nutrition_data_per,ingredients_text_da,"
    "ingredients_text,allergens_tags,traces_tags,last_modified_t"
)


def fetch(client, code, directory=CACHE):
    key = global_code(code)
    if not key:
        raise ValueError("Expected an unrestricted GTIN")
    path = directory / (key + ".json")
    if path.exists() and time.time() - path.stat().st_mtime < 7 * 86400:
        return "cached"
    pause = directory / "pause"
    if pause.exists() and float(pause.read_text()) > time.time():
        return "paused"
    response = client.get(
        f"https://world.openfoodfacts.org/api/v2/product/{code}.json",
        params={"fields": FIELDS},
    )
    if response.status_code == 404:
        return "unknown"
    if response.status_code in {403, 429} or "Retry-After" in response.headers:
        save(pause, str(retry_after(response)))
        return "paused"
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
        headers={"User-Agent": "PriceScout-DK/1.0 (https://pricescout.herogamers.dev)"},
    ) as client:
        for i, code in enumerate(codes):
            if i:
                time.sleep(5)
            status = fetch(client, code)
            print(code, status)
            if status == "paused":
                break


if __name__ == "__main__":
    main()
