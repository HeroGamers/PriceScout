"""Food labels from cached retailer declarations and optional local OFF product exports."""

import json
import re
from functools import lru_cache
from html import unescape
from math import isfinite

from pricing import unrestricted
from products import global_code
from timing import specific


def plain(value):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


@lru_cache(maxsize=1)
def declarations(path, stamp):
    return {str(i["id"]): i for i in json.loads(path.read_bytes())}


def label(data, index, row):
    result = {
        "id": row["id"],
        "declaration": None,
        "emphasised_terms": [],
        "nutrition": None,
        "allergens": None,
        "traces": None,
        "sources": [],
    }
    cache = data / "rema-live.json"
    codes = {c for c in unrestricted(row) if global_code(c)} if specific(row) else set()
    if row["store"] == "rema1000" and cache.exists():
        product = declarations(cache, cache.stat().st_mtime_ns).get(
            row["id"].removeprefix("rema1000-")
        )
        if product and codes.intersection(c.zfill(14) for c in product["barcodes"]):
            raw = product.get("declaration") or ""
            result.update(
                declaration=plain(raw) or None,
                emphasised_terms=sorted(
                    {
                        plain(t)
                        for t in re.findall(
                            r"<b>(.*?)</b>", raw, re.IGNORECASE | re.DOTALL
                        )
                    }
                ),
                storage=product.get("temperature_zone"),
            )
            result["sources"].append(
                {"name": "REMA 1000", "url": row.get("link"), "date": index.stamp(row)}
            )
    for code in sorted(codes):
        path = data / "food-labels" / (code + ".json")
        if not path.is_file():
            continue
        food = json.loads(path.read_bytes()).get("product", {})
        if str(food.get("code", "")).zfill(14) != code:
            continue
        nutrients = food.get("nutriments") or {}
        values = {
            k: nutrients[k]
            for k in (
                "energy-kcal_100g",
                "proteins_100g",
                "carbohydrates_100g",
                "sugars_100g",
                "fat_100g",
                "fiber_100g",
                "salt_100g",
            )
            if type(nutrients.get(k)) in (int, float)
            and isfinite(nutrients[k])
            and nutrients[k] >= 0
        }
        result.update(
            matched_code=code,
            product_name=food.get("product_name"),
            nutrition=values or None,
            allergens=food.get("allergens_tags") or None,
            traces=food.get("traces_tags") or None,
        )
        result["sources"].append(
            {
                "name": "Open Food Facts",
                "code": code,
                "url": "https://world.openfoodfacts.org/product/" + str(food["code"]),
                "modified": food.get("last_modified_t"),
                "licence": "ODbL",
            }
        )
        break
    result["status"] = "label_evidence" if result["sources"] else "unknown"
    result["notice"] = (
        "Incomplete evidence. Check the package. Missing fields never mean allergen-free."
    )
    return result
