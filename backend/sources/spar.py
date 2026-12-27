"""Public SPARtid and Min Købmand online prices at named branches.

The browser reads visible cards without an account or checkout. Some amount
labels are internally implausible (e.g. 50 LT soft drinks or 1000 KG dairy).
Retain only a usable metric size or unambiguous product label. The normal
GTIN pass can fill a gap when sizes elsewhere all agree.
"""

import json
import os
import re
import shutil
import subprocess
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from products import dagrofa_size, global_code, measure, ore
from sources.cache import save

CACHE = Path(__file__).resolve().parents[2] / "data/spar"
SHOP = "spar-risskov-web"
BRANCHES = json.loads((CACHE.parents[1] / "shared/dk-click-collect.json").read_bytes())
DEPARTMENTS = (
    "/produkter/drikkevarer/sodavand-og-vand",
    "/produkter/drikkevarer/energidrik",
    "/produkter/mejeri",
    "/produkter/koed",
    "/produkter/kolonial",
    "/produkter/frugt-og-groent",
    "/produkter/drikkevarer/oel",
    "/produkter/mejeri/smoer-aeg-og-gaer",
    "/produkter/broed-og-kager",
    "/produkter/frost",
    "/produkter/mejeri/ost",
    "/produkter/vin-og-spiritus",
    "/produkter/paalaeg-og-koelede-middagsretter",
    "/produkter/drikkevarer",
    "/",
)
LIMIT = re.compile(
    r"Max (\d{1,3})\. af produktet pr\. kunde pr\. dag\. Herefter er prisen (\d{1,4},\d{2}) DKK pr\. produkt"
)
UNIT = re.compile(r"(\d+(?:[.,]\d+)?) (ML|CL|LT|GR|KG|ST)")
IMAGE = "https://dagrofa-dam.s3.eu-central-1.amazonaws.com/PROD/"


def price(parts):
    if not isinstance(parts, list) or len(parts) != 3:
        return 0
    major, minor, full = parts
    if not minor and (m := re.fullmatch(r"(\d{1,4}),-", full)):
        return int(m[1]) * 100
    if (
        re.fullmatch(r"\d{1,4}", major)
        and re.fullmatch(r"\d\d", minor)
        and major + minor == re.sub(r"\s", "", full)
    ):
        return int(major) * 100 + int(minor)
    return 0


def normalize(card, stamp, shop=SHOP):
    branch = BRANCHES[shop]
    link = card.get("link") or ""
    item = re.fullmatch(r"/produkter/[^/?#\s]+-(\d{8,14})", link)
    name = (card.get("name") or "").strip()
    p = price(card.get("price"))
    if not item or not global_code(item[1]) or not name or not p:
        return None
    code = item[1]
    row = {
        "id": f"{shop}-{code}",
        "store": shop,
        "name": name,
        "area": branch["area"],
        "branch": branch["name"],
        "source": "direct",
        "sourceDay": stamp,
        "online": True,
        "price": p,
        "codes": [code],
        "link": "https://" + branch["host"] + link,
        "sale": False,
        "h": [[stamp.replace("-", ""), p]],
    }
    image = card.get("image") or ""
    if image.startswith(IMAGE) and ("/" + code + ".") in image:
        row["image"] = image
    declared = (0, "")
    if size := UNIT.fullmatch(card.get("size") or ""):
        number, u = size.groups()
        amount = float(number.replace(",", "."))
        if u == "ST" and amount.is_integer() and 1 <= amount <= 60:
            # Piece count is used for eggs and produce, never as a weight.
            row["packCount"] = int(amount)
        elif u != "ST" and not (u in {"LT", "KG"} and amount > 10):
            declared = measure(number + " " + u)
    row["qty"], row["unit"] = dagrofa_size(name, *measure(name, *declared))
    if re.search(
        r"pr\.?\s*k(?:ilo|g)\b|vej selv|vejes|variabel vægt", name, re.IGNORECASE
    ):
        row["variableWeight"] = True
    if limit := card.get("limit"):
        cap = LIMIT.fullmatch(limit)
        if not cap or not int(cap[1]):
            return None
        row["limit"] = int(cap[1])
        higher = ore(cap[2].replace(",", "."))
        if higher >= p:
            row["over"] = higher
    label = card.get("badge") or ""
    if label == "SKARP PRIS" and not card.get("deal"):
        row["sale"] = True
    elif m := re.fullmatch(r"(\d+) STK\.", label):
        n = int(m[1])
        deal = price(card.get("deal"))
        if 2 <= n <= 100 and p < deal < p * n:
            row["bundle"] = {"count": n, "price": deal}
    elif label or card.get("deal"):
        return None
    return row


def store_cards(lines, stamp, cache=CACHE, shop=SHOP):
    merged = {}
    conflicts = set()
    seen = set()
    for line in lines:
        page = json.loads(line)
        if page.get("shop", SHOP) != shop:
            raise ValueError("Wrong grocery branch")
        path = page["path"]
        if path not in DEPARTMENTS or path in seen or len(page["rows"]) > 120:
            raise ValueError("Unexpected SPARtid shelf")
        seen.add(path)
        for card in page["rows"]:
            row = normalize(card, stamp, shop)
            if row is None:
                continue
            key = row["id"]
            prior = merged.get(key)
            if prior and any(
                prior.get(k) != row.get(k)
                for k in ("price", "limit", "over", "qty", "unit", "bundle")
            ):
                conflicts.add(key)
            else:
                merged[key] = row
    for key in conflicts:
        del merged[key]
    if len(seen) < len(DEPARTMENTS) * 0.8 or len(merged) < 250:
        raise ValueError("Incomplete SPARtid grocery pages")
    save(cache / (shop + ".json"), list(merged.values()))
    print(
        shop,
        len(seen),
        "shelves",
        len(merged),
        "products",
        len(conflicts),
        "conflicts",
    )


def import_shops(lines, shops, stamp, cache=CACHE):
    grouped = {shop: [] for shop in shops}
    for line in lines:
        shop = json.loads(line)["shop"]
        if shop not in grouped:
            raise ValueError("Unexpected branch")
        grouped[shop].append(line)
    failures = []
    for shop, pages in grouped.items():
        try:
            store_cards(pages, stamp, cache, shop)
        except (ValueError, KeyError, TypeError):
            failures.append(shop)
    if failures:
        raise ValueError("Missing or incomplete shops: " + ", ".join(failures))


def collect(_client, cache=CACHE):
    pause = cache / "pause-until"
    if pause.exists() and float(pause.read_text()) > time.time():
        return
    shops = []
    for shop in BRANCHES:
        path = cache / (shop + ".json")
        if not path.exists() or time.time() - path.stat().st_mtime >= 20 * 3600:
            shops.append(shop)
    if not shops:
        return
    node = shutil.which("node")
    chrome = shutil.which(os.environ.get("CHROMIUM") or "chromium")
    if not (node and chrome):
        raise ValueError("Optional Node and Chromium unavailable for SPARtid")
    try:
        job = subprocess.run(
            [
                node,
                str(Path(__file__).with_suffix(".mjs")),
                json.dumps(DEPARTMENTS),
                json.dumps(shops),
            ],
            check=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            # 101 s between pages per host, 30 s across hosts plus load time.
            timeout=len(DEPARTMENTS) * (max(101, 30 * len(shops)) + 50),
            env={**os.environ, "CHROMIUM": chrome},
            text=True,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError("SPARtid browser unavailable") from e
    if job.returncode == 2:
        save(pause, str(time.time() + 48 * 3600))
    if job.returncode:
        raise ValueError("SPARtid reader stopped without publishing")
    import_shops(
        job.stdout.splitlines(),
        shops,
        datetime.now(ZoneInfo("Europe/Copenhagen")).date().isoformat(),
        cache,
    )


def attach(items, stores, dates, areas, day, cache=CACHE):
    cutoff = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    for shop, branch in BRANCHES.items():
        path = cache / (shop + ".json")
        if not path.exists():
            continue
        rows = [
            row
            for row in json.loads(path.read_bytes())
            if row.get("store") == shop
            and row.get("area") == branch["area"]
            and row.get("branch") == branch["name"]
            and cutoff <= row["sourceDay"] <= day
        ]
        if rows:
            stores[shop] = branch["name"] + " (" + branch["channel"] + ")"
            dates[shop] = max(r["sourceDay"] for r in rows)
            items.extend(rows)
            area = areas.setdefault(
                branch["area"], {"name": branch["city"], "branches": {}}
            )
            area["branches"][shop] = branch["name"] + " · " + branch["channel"]
