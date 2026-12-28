"""Public product lists, including online prices before delivery charges."""

import json
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from bs4 import BeautifulSoup

from products import measure, ore
from sources.cache import save
from sources.nemlig import ROOT as NEM
from sources.nemlig import comparison_weight, page, paused, recent, state
from sources.nemlig_codes import SKU as NEMLIG_SKU
from sources.nemlig_codes import product_url

DATA = Path(__file__).resolve().parents[1] / "data"
LIDL = "https://www.lidl.dk/q/api/search?q=*&assortment=DK&locale=da_DK&version=2.0"


def collect_lidl(client):
    offset = 0
    results = []
    while offset < 3000:
        data = client.get(LIDL + f"&offset={offset}").raise_for_status().json()
        if not data["fetchsize"] or not data["items"]:
            raise ValueError("Missing Lidl results")
        results.extend(data["items"])
        offset += data["fetchsize"]
        if offset >= data["numFound"]:
            break
        time.sleep(2)
    if len(results) < data["numFound"]:
        raise ValueError("Incomplete Lidl catalogue")
    save(DATA / "lidl-pages.json", {"items": results})


def collect_nemlig(client, cached=False):
    if paused(DATA):
        return
    root = DATA / "nemlig-tilbud.html"
    if not cached and not recent(root):
        raw = page(client, NEM + "/tilbud", DATA).raise_for_status().text
        if not state(raw):
            raise ValueError("Missing Nemlig catalogue")
        save(root, raw)
    links = dict.fromkeys(
        str(a["href"])
        for a in BeautifulSoup(root.read_text(), "html.parser").select(
            'a[href^="/kategori/"]'
        )
    )
    links["/kategori/drikkevarer/energidrikke"] = None
    for link in list(links)[:24]:
        if link == "/kategori/kiosk":
            continue
        if not re.fullmatch("/kategori/[a-z0-9-]+(?:/[a-z0-9-]+)?", link):
            continue
        dest = DATA / f"nemlig-{link.split('/')[-1]}.html"
        if recent(dest):
            continue
        r = page(client, NEM + link, DATA)
        print(link, r.status_code, len(r.content), flush=True)
        if not r.is_success:
            break
        if state(r.text):
            save(dest, r.text)


def walk(value):
    if isinstance(value, dict):
        if "availability" in value and "price" in value and "title" in value:
            yield value
        else:
            for item in value.values():
                yield from walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item)


if __name__ == "__main__":
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        collect_nemlig(client, True)


def bundle(lines, price):
    for line in lines or []:
        text = line.get("text") or ""
        m = re.fullmatch(r"(?:Mix )?(\d+) stk\. (\d+),(\d{2}|-)", text)
        if m:
            count = int(m[1])
            total = int(m[2]) * 100 + (0 if m[3] == "-" else int(m[3]))
            if count >= 2 and 0 < total < count * price:
                return {"count": count, "price": total, "label": text}
    return None


def source_day(path):
    stamp = datetime.fromtimestamp(path.stat().st_mtime, ZoneInfo("Europe/Copenhagen"))
    return stamp.date().isoformat()


def short_date(part, day):
    # Lidl uses a day and month on either side of New Year.
    dd, mm = map(int, part.split(".")[:2])
    ref = date.fromisoformat(day)
    candidates = []
    for year in range(ref.year - 1, ref.year + 2):
        try:
            candidates.append(date(year, mm, dd))
        except ValueError:
            continue
    return (
        min(candidates, key=lambda d: abs((ref - d).days)).isoformat()
        if candidates
        else None
    )


def online(day=None):
    rows = {}
    for path in sorted(
        DATA.glob("nemlig-*.html"),
        key=lambda p: (
            source_day(p),
            p.name == "nemlig-tilbud.html",
            p.stat().st_mtime,
        ),
    ):
        stamp = source_day(path)
        if path.name == "nemlig-kiosk.html":
            continue
        if day and stamp < (date.fromisoformat(day) - timedelta(days=2)).isoformat():
            continue
        doc = state(path.read_text())
        if doc is None:
            continue
        for i in walk(doc):
            sku = str(i.get("id"))
            if (
                not NEMLIG_SKU.fullmatch(sku)
                or (i.get("availability") or {}).get("type") != "Available"
                or i.get("currency") != "DKK"
                or not i["title"]
                or not i["price"]
            ):
                continue
            name = i["title"] + " · " + (i.get("description") or "")
            offer = bundle(i.get("campaignLines"), i["price"])
            rows[sku] = {
                "store": "nemlig",
                "online": True,
                "sourceDay": stamp,
                "category": (i.get("tracking") or {}).get("item_category"),
                **comparison_weight(i),
                **({"bundle": offer} if offer else {}),
                "sale": bool(offer or (i.get("priceOriginal") or 0) > i["price"]),
                "id": "nemlig-" + sku,
                "name": name,
                "price": i["price"],
                "codes": [],
                "image": (i.get("image") or {}).get("source"),
                "link": product_url(sku),
                "limit": i.get("quantityLimit")
                if isinstance(i.get("quantityLimit"), int)
                else None,
            }
    return list(rows.values())


def lidl(day=None):
    rows = {}
    all_pages = DATA / "lidl-pages.json"
    sources = (
        [all_pages]
        if all_pages.exists()
        else sorted(DATA.glob("ps-lidl*.json"), key=lambda p: p.stat().st_mtime)
    )
    for path in sources:
        stamp = source_day(path)
        if day and stamp < (date.fromisoformat(day) - timedelta(days=2)).isoformat():
            continue
        for result in json.loads(path.read_bytes())["items"]:
            grid = result.get("gridbox", {})
            a = grid.get("data", {})
            price = a.get("price", {})
            if not price.get("price") or price["price"] <= 0:
                continue
            sku = str(a["erpNumber"])
            badges = (a.get("stockAvailability") or {}).get("badgeInfo", {}).get(
                "badges"
            ) or []
            if not badges:
                continue
            badge = badges[0]
            dates = [
                short_date(d, stamp)
                for d in re.findall(r"\d{1,2}\.\d{1,2}\.", badge["text"])
            ]
            if (
                not a.get("store")
                or "FUTURE" in badge["type"]
                or "OUT_OF_STOCK" in badge["type"]
            ):
                continue
            if day and dates and dates[0] and dates[0] > day:
                continue
            if len(dates) > 1 and day and dates[-1] and dates[-1] < day:
                continue
            facts = a.get("keyfacts", {})
            detail = facts.get("supplementalDescription") or ""
            name = " · ".join(
                filter(
                    None,
                    [
                        a["fullTitle"],
                        detail,
                        (price.get("basePrice") or {}).get("text"),
                    ],
                )
            )
            code = grid.get("meta", {}).get("ean")
            rows[sku] = {
                "store": "lidl",
                "sourceDay": stamp,
                "starts": dates[0] if dates else None,
                "ends": dates[-1] if len(dates) > 1 else None,
                "sale": bool(dates or price.get("oldPrice")),
                "category": facts.get("analyticsCategory"),
                "id": "lidl-" + sku,
                "name": name,
                "price": ore(price["price"]),
                "codes": [code] if isinstance(code, str) and code.isdigit() else [],
                "image": a.get("image"),
                "link": "https://www.lidl.dk" + a["canonicalPath"],
            }
    return list(rows.values())


def abc(path, day):
    nodes = BeautifulSoup(path.read_text(), "html.parser").select("astro-island[props]")
    for node in nodes:
        props = json.loads(str(node["props"]))
        if "offers" not in props:
            continue
        for _, offer in props["offers"][1]:
            if not offer.get("listItem"):
                continue
            item = offer["listItem"][1]
            end = item["validTo"][1]
            p = round(item["price"][1] * 100)
            if day <= end and p > 0:
                yield {
                    "id": item["offerId"][1],
                    "store": "abc",
                    "sourceDay": day,
                    "name": item["heading"][1] + " · Se pakning på tilbudsbilledet",
                    "price": p,
                    "image": item["largeImageUrl"][1],
                    "link": item["largeImageUrl"][1],
                    "ends": end,
                    "codes": [],
                    "qty": 0,
                    "unit": "",
                    "h": [[day.replace("-", ""), p]],
                    "sale": True,
                }


FLYERS = {
    "Netto": "netto",
    "Føtex": "fotex",
    "Bilka": "bilka",
    "Rema 1000": "rema1000",
    "365discount": "365discount",
}
HVERDAG = "https://mmelkersen.github.io/hverdag/data/offers.json"


def flyers(docs, day, *, include_future=False, windows=None):
    seen = set()
    for doc in docs:
        store = FLYERS.get(doc["chain"])
        if not store:
            continue
        for record in doc["items"]:
            fields = dict(zip(doc["fields"], record, strict=True))
            start = fields["fra"]
            window = (windows or {}).get((store, fields.get("avisId")))
            if (
                window
                and window[1] == fields["til"]
                and date.fromisoformat(window[0]) - date.fromisoformat(start)
                == timedelta(days=1)
            ):
                start = window[0]
            if fields["til"] < day or (not include_future and start > day):
                continue
            price = fields["pris"]
            uid = f"{store}-avis-{fields['tilbudId']}"
            if not price or price <= 0 or uid in seen or not fields["navn"]:
                continue
            seen.add(uid)
            desc = fields["beskrivelse"] or ""
            limit = re.search(
                r"ma[ k]*[xks]+\.?\s+(\d+)\s+(?:stk|pakker|rammer)\b",
                desc,
                re.IGNORECASE,
            )
            qty, unit = measure(desc)
            reported = fields.get("enhedspris")
            if reported and qty and abs(price * 1000 / qty - reported) > 0.05:
                qty, unit = 0, ""
            yield {
                "id": uid,
                "store": store,
                "name": fields["navn"] + " · " + desc,
                "codes": [],
                "qty": qty,
                "unit": unit,
                "price": ore(price),
                "h": [],
                "sale": True,
                "flyer": True,
                "ends": fields["til"],
                "starts": start,
                "sourceDay": doc["updated"][:10],
                "limit": int(limit[1]) if limit else None,
            }
