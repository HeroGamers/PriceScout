"""Small, rotating sample of Nemlig's public product structured data.

Only enrich existing shelf records. Collection is independent of searches,
price checks and shared links. Never take a GTIN from a recommendation.
"""

import json
import re
import time
from datetime import date, timedelta
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

from products import global_code
from sources.cache import save
from sources.nemlig import ROOT, page, paused, state

CACHE = Path(__file__).resolve().parents[2] / "data/nemlig-gtin.json"
LIMIT = 36
MAX_AGE = 90
SKU = re.compile(r"[0-9]{5,10}")


def product_url(sku):
    if not SKU.fullmatch(str(sku)):
        raise ValueError("Invalid Nemlig SKU")
    return f"{ROOT}/produkt/{sku}"


def label(row):
    return " ".join(row["name"].split())


def descriptions(data, sku):
    if isinstance(data, dict):
        if (
            str(data.get("id")) == sku
            and data.get("title")
            and data.get("currency") == "DKK"
        ):
            yield label(
                {"name": data["title"] + " · " + (data.get("description") or "")}
            )
        for v in data.values():
            if isinstance(v, (dict, list)):
                yield from descriptions(v, sku)
    elif isinstance(data, list):
        for v in data:
            yield from descriptions(v, sku)


def package_type(value):
    """Only labelled packaging for this SKU. A foil wrapper is not a can."""
    parts = {s.strip().casefold() for s in value.split(";")} - {"folie", "pap", ""}
    if parts and parts <= {"dåse", "metaldåse", "aluminiumsdåse"}:
        return "can"
    if parts and parts <= {
        "flaske",
        "glasflaske",
        "pet flaske",
        "plastflaske",
        "pet-flaske",
    }:
        return "bottle"
    return None


def product_evidence(html, sku, expected):
    url = product_url(sku)
    doc = BeautifulSoup(html, "html.parser")
    link = doc.select_one('link[rel="canonical"]')
    if not link or link.get("href") != url:
        return None
    ids = set()
    containers = set()
    for tag in doc.select('script[type="application/ld+json"]'):
        try:
            payload = json.loads(tag.get_text())
        except json.JSONDecodeError:
            return None
        if not isinstance(payload, dict):
            continue
        graph = payload.get("@graph", [payload])
        if not isinstance(graph, list):
            continue
        for item in graph:
            if (
                not isinstance(item, dict)
                or item.get("@type") != "Product"
                or item.get("url") != url
                or str(item.get("sku")) != sku
                or item.get("@id") != url + "#product"
                or item.get("name") != expected.split(" · ", 1)[0]
            ):
                continue
            code = item.get("gtin")
            if not global_code(code):
                return None
            ids.add(code)
            for entry in item.get("additionalProperty") or ():
                if (
                    isinstance(entry, dict)
                    and entry.get("name") == "Emballage"
                    and isinstance(entry.get("value"), str)
                ):
                    containers.add(package_type(entry["value"]))
    if len(ids) != 1 or set(descriptions(state(html), sku)) != {expected}:
        return None
    result = {"code": ids.pop()}
    if len(containers) == 1 and None not in containers:
        result.update(container=containers.pop())
    return result


def read_code(html, sku, expected):
    return (product_evidence(html, sku, expected) or {}).get("code")


def read(cache):
    return json.loads(cache.read_bytes()) if cache.exists() else {"products": {}}


def attach(rows, day, cache=CACHE):
    seen = read(cache)["products"]
    oldest = (date.fromisoformat(day) - timedelta(days=MAX_AGE)).isoformat()
    for row in rows:
        rec = seen.get(row["id"].removeprefix("nemlig-"))
        if (
            not rec
            or row["store"] != "nemlig"
            or row["codes"]
            or rec.get("name") != label(row)
        ):
            continue
        if not global_code(rec.get("code")) or not oldest <= rec["day"] <= day:
            continue
        row.update(
            codes=[rec["code"]], codeSource="nemlig-product", codeObserved=rec["day"]
        )
        if rec.get("container") in {"can", "bottle"}:
            row.update(container=rec["container"], containerSource="nemlig-product")


def priority(row):
    title = label(row).casefold().split(" · ", 1)[0]
    for index, name in enumerate(
        (
            "pepsi max",
            "monster ultra white",
            "monster ultra vice guava",
            "aspargessnitter",
            "monster",
            "hakket oksekød",
            "absolut",
            "smør",
            "minimælk",
            "mælk",
            "kaffe",
            "øl",
        )
    ):
        if name in title:
            return (index, row["id"])
    return (100, row["id"])


def collect(client: httpx.Client, rows, day, cache=CACHE):
    data = read(cache)
    if data.get("day") != day:
        data.update(day=day, attempts=0)
    if (
        data["attempts"] >= LIMIT
        or data.get("pause_until", 0) > time.time()
        or paused(cache.parent)
    ):
        return
    saved = data["products"]
    cutoff = (date.fromisoformat(day) - timedelta(days=MAX_AGE - 7)).isoformat()
    pending = []
    for row in rows:
        if (
            row.get("store") != "nemlig"
            or row.get("codes")
            or not row["id"].startswith("nemlig-")
            or not SKU.fullmatch(row["id"].removeprefix("nemlig-"))
        ):
            continue
        sku = row["id"].removeprefix("nemlig-")
        prior = saved.get(sku)
        if prior and prior["day"] >= cutoff and prior["name"] == label(row):
            continue
        pending.append(row)
    for row in sorted(pending, key=priority)[: LIMIT - data["attempts"]]:
        sku = row["id"].removeprefix("nemlig-")
        data["attempts"] += 1
        save(cache, data)
        res = page(client, product_url(sku), cache.parent)
        if res.status_code not in {404, 410}:
            res.raise_for_status()
            evidence = product_evidence(res.text, sku, label(row))
        else:
            evidence = None
        saved[sku] = {"day": day, "name": label(row), **(evidence or {"code": None})}
        save(cache, data)
        print("Nemlig product", sku, "matched" if evidence else "unknown", flush=True)
