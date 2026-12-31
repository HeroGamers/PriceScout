"""Food labels from cached retailer declarations and optional local OFF product exports."""

import json
import re
from functools import lru_cache
from html import unescape
from math import isfinite

from pricing import same_code, unrestricted
from products import global_code
from timing import specific


def plain(value):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


@lru_cache(maxsize=1)
def declarations(path, stamp):
    return {str(i["id"]): i for i in json.loads(path.read_bytes())}


def matching_rema(index, row, codes):
    if not codes:
        return None
    if row["store"] == "rema1000":
        return row
    if len(codes) != 1 or not row.get("qty"):
        return None
    # Never borrow declarations from a similar name, a possible barcode, or
    # an unpriced SKU that isn't in the shopper's visible catalogue.
    matches = [
        other
        for other in index.barcode(next(iter(codes)))
        if other["store"] == "rema1000"
        and specific(other)
        and not index.stale(other)
        and other.get("qty")
        and same_code(row, other)
    ]
    return matches[0] if len(matches) == 1 else None


def cached_food(data, codes):
    # A row describing several possible codes cannot pick one OFF variant.
    if len(codes) != 1:
        return None
    code = next(iter(codes))
    path = data / "food-labels" / (code + ".json")
    if not path.is_file():
        return None
    try:
        product = json.loads(path.read_bytes()).get("product")
    except (OSError, ValueError, AttributeError):
        return None
    if isinstance(product, dict) and global_code(str(product.get("code", ""))) == code:
        return product
    return None


def tags(food, field):
    items = food.get(field)
    if isinstance(items, list):
        return [tag for tag in items if isinstance(tag, str) and tag.strip()] or None
    return None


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
    rema = matching_rema(index, row, codes)
    if rema and cache.exists():
        sku = rema["id"].removeprefix("rema1000-")
        product = declarations(cache, cache.stat().st_mtime_ns).get(sku)
        if (
            product
            and sku.isdigit()
            and codes.intersection(global_code(c) for c in product.get("barcodes", ()))
        ):
            raw = product.get("declaration")
            raw = raw if isinstance(raw, str) else ""
            declaration = plain(raw) or None
            result.update(
                declaration=declaration,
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
            if declaration:
                result["declaration_source"] = "REMA 1000"
                result["sources"].append(
                    {
                        "name": "REMA 1000",
                        "url": "https://shop.rema1000.dk/varer/" + sku,
                        "date": index.stamp(rema),
                        "item_id": rema["id"],
                    }
                )
    food = cached_food(data, codes)
    if food:
        code = next(iter(codes))
        nutrients = food.get("nutriments")
        if not isinstance(nutrients, dict):
            nutrients = {}
        values = {
            k: nutrients[k]
            for k in (
                "energy-kcal_100g",
                "proteins_100g",
                "carbohydrates_100g",
                "sugars_100g",
                "fat_100g",
                "saturated-fat_100g",
                "fiber_100g",
                "salt_100g",
            )
            if type(nutrients.get(k)) in (int, float)
            and isfinite(nutrients[k])
            and nutrients[k] >= 0
        }
        modifiers = {
            k: mark
            for k in values
            if (mark := nutrients.get(k.removesuffix("_100g") + "_modifier"))
            in ("<", ">", "~", "≤", "≥")
        }
        basis = food.get("nutrition_data_per")
        if not result.get("declaration"):
            raw = food.get("ingredients_text_da") or food.get("ingredients_text")
            if isinstance(raw, str) and plain(raw):
                result.update(
                    declaration=plain(raw), declaration_source="Open Food Facts"
                )

        result.update(
            matched_code=code,
            product_name=food.get("product_name"),
            nutrition=values or None,
            nutrition_basis=basis if basis in ("100g", "100ml") else None,
            nutrition_modifiers=modifiers,
            allergens=tags(food, "allergens_tags"),
            traces=tags(food, "traces_tags"),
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
    result["status"] = "label_evidence" if result["sources"] else "unknown"
    result["notice"] = (
        "Incomplete evidence. Check the package. Missing fields never mean allergen-free."
    )
    return result
