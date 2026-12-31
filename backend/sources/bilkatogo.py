"""Anonymous BilkaToGo category prices, barcodes and product images."""

import json
import os
import re
import shutil
import subprocess
import time
from datetime import date
from pathlib import Path

from classification import labelled_count, pack_size
from paths import DATA
from photos import image_host
from products import PACK, fold, global_code, measure
from softdrinks import soft_drink
from sources.cache import save

CACHE = DATA / "bilkatogo-live.json"
PAGES = [
    "drikkevarer/energidrikke-og-sportsdrikke/energidrikke",
    "drikkevarer/sodavand/cola",
    "koed-og-fisk/oksekoed/hakket-oksekoed",
    "mejeri-og-koel/mejeri/maelk",
    "mejeri-og-koel/aeg-og-gaer/aeg",
    "mejeri-og-koel/mejeri/smoer-og-fedtstof/smoer",
    "frugt-og-groent/frugt/bananer",
    "frugt-og-groent/groentsager/kartofler-og-rodfrugter/guleroedder",
    "drikkevarer/spiritus-og-likoer/rom",
    "drikkevarer/spiritus-og-likoer/vodka",
    "drikkevarer/oel",
    "kolonial/kaffe-te-og-kakao/kaffe",
]


def collect(client, day, path=CACHE):
    pause = path.with_suffix(".pause")
    if pause.exists() and float(pause.read_text()) > time.time():
        raise ValueError("BilkaToGo cooling down")
    if path.exists() and time.time() - path.stat().st_mtime < 20 * 3600:
        return
    chrome = shutil.which(os.environ.get("CHROMIUM") or "chromium")
    if not chrome:
        raise ValueError("Chromium unavailable")
    save(pause, str(time.time() + 3600))
    try:
        job = subprocess.run(
            ["node", str(Path(__file__).with_suffix(".mjs")), json.dumps(PAGES)],
            capture_output=True,
            check=False,
            timeout=420,
            env={**os.environ, "CHROMIUM": chrome},
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError("Browser failed") from e
    if job.returncode == 2:
        save(pause, str(time.time() + 48 * 3600))
    pages = [json.loads(line) for line in job.stdout.splitlines()]
    if job.returncode or [p["path"] for p in pages] != PAGES:
        raise ValueError(f"Only {len(pages)} complete BilkaToGo pages")
    for page in pages:
        if not page["hits"]:
            raise ValueError("Empty category")
        for hit in page["hits"]:
            if not hit["name"] or not str(hit["objectID"]).isdigit():
                raise ValueError("Invalid product")
            observation(hit)
    save(path, {"day": day, "pages": pages})
    save(pause, "0")


def observation(hit):
    """Only take a shared price and shared terms from available branches."""
    stores = [s for s in hit["storeData"].values() if s.get("inStock") is True]
    if (
        not stores
        or hit.get("cpOffer")
        or any(
            s.get(k)
            for s in stores
            for k in (
                "multipromo",
                "multiPromoPrice",
                "offerCount",
                "offerFrom",
                "offerUntil",
            )
        )
    ):
        return None
    terms = {
        (s["price"], s["offerMax"], s["offerDescription"], s["unitsOfMeasureShowPrice"])
        for s in stores
    }
    if len(terms) != 1:
        return None
    price, cap, label, rate = terms.pop()
    if (
        type(price) is not int
        or price <= 0
        or type(cap) is not int
        or cap < 0
        or label not in ("", "Skarp pris")
    ):
        return None
    qty, unit = measure(hit["netcontent"])
    if not qty or not rate or abs(rate - price * 1000 / qty) > 1:
        return None
    return price, cap, label, qty, unit


def product_ean(hit):
    """Only the card's labelled EAN can identify a pack, never its article or PID."""
    infos = hit.get("infos")
    if not isinstance(infos, list):
        return None
    codes = []
    for section in infos:
        if not isinstance(section, dict) or section.get("code") != "product_details":
            continue
        fields = section.get("items")
        if not isinstance(fields, list):
            return None
        for field in fields:
            if not isinstance(field, dict):
                continue
            if field.get("title") == "PID" and str(field.get("value")) != str(
                hit["objectID"]
            ):
                return None
            if field.get("title") == "EAN":
                codes.append(field.get("value"))
    keys = {global_code(c) for c in codes}
    if len(keys) == 1 and None not in keys:
        return codes[0]
    return None


def drink_variant(label, row, netcontent):
    """Check a drink qualifier using the same recognised flavours as the catalogue."""
    candidate = {
        "name": f"{label} · {netcontent}",
        "qty": row["qty"],
        "unit": row["unit"],
    }
    pack_size(candidate)
    soft_drink(candidate, fold(candidate["name"]))
    return candidate.get("drinkName")


def matches_product(hit, row, code):
    if (
        code
        and row["codes"]
        and {global_code(c) for c in row["codes"]} != {global_code(code)}
    ):
        return False
    brand = fold(hit.get("brand") or "")
    if brand and f" {brand} " not in f" {fold(row['name'])} ":
        return False
    _, count = labelled_count(row)
    if count:
        _, reported = labelled_count({"name": hit["name"] + " · " + hit["netcontent"]})
        if reported and count != reported:
            return False
    # Historical labels normally end with the card's comma-separated title.
    parts = row["name"].split(" · ")
    names = [fold(part) for part in parts]
    label = [fold(part) for part in hit["name"].split(", ")]
    if names[-len(label) :] == label:
        return True
    # Some start with the title. A matching brand alone cannot resolve a
    # qualifier such as Lime. Require the size and account for all extra text.
    if names[: len(label)] != label:
        return False
    detail = " · ".join(parts[len(label) :])
    if measure(detail) != (row["qty"], row["unit"]):
        return False
    if fold(PACK.sub(" ", detail)) in {"", fold(hit["name"])}:
        return True
    variant = drink_variant(hit["name"], row, hit["netcontent"])
    return bool(variant) and variant == drink_variant(
        row["name"], row, hit["netcontent"]
    )


def attach(items, chains, dates, day, path=CACHE):
    if not path.exists():
        return
    doc = json.loads(path.read_bytes())
    stamp = doc["day"]
    if not 0 <= (date.fromisoformat(day) - date.fromisoformat(stamp)).days <= 1:
        return
    existing = {i["id"]: i for i in items if i["store"] == "bilkatogo"}
    seen = set()
    for page in doc["pages"]:
        for hit in page["hits"]:
            sku = str(hit["objectID"])
            values = observation(hit)
            if not values or not re.fullmatch(r"[0-9]+", sku) or sku in seen:
                continue
            seen.add(sku)
            price, cap, label, qty, unit = values
            uid = "bilkatogo-" + sku
            row = existing.get(uid)
            code = product_ean(hit)
            if row:
                if (
                    row.get("sourceDay", "") > stamp
                    or (qty, unit) != (row["qty"], row["unit"])
                    or not matches_product(hit, row, code)
                ):
                    continue
            else:
                row = {
                    "id": uid,
                    "store": "bilkatogo",
                    "name": " · ".join(
                        filter(None, [hit["brand"], hit["name"], hit["netcontent"]])
                    ),
                    "qty": qty,
                    "unit": unit,
                    "codes": [],
                    "h": [],
                }
                items.append(row)
            compact = stamp.replace("-", "")
            history = [[d, p] for d, p in row["h"] if d < compact]
            row.update(
                price=price,
                source="bilkatogo-live",
                sourceDay=stamp,
                sale=bool(label),
                h=[[compact, price], *history],
                online=True,
            )
            if cap:
                row["limit"] = cap
            if code:
                row.update(
                    codes=[code], codeSource="bilkatogo-product", codeObserved=stamp
                )
            images = hit.get("images")
            if (
                isinstance(images, list)
                and images
                and isinstance(images[0], str)
                and image_host(images[0]) == "digitalassets.sallinggroup.com"
            ):
                row["image"] = images[0]
            chains["bilkatogo"] = "BilkaToGo"
            dates["bilkatogo"] = max(stamp, dates.get("bilkatogo", ""))
