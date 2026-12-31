"""Opt-in weekly flyer import from the public eTilbudsavis shopping MCP."""

import argparse
import asyncio
import json
import re
import time
from collections import defaultdict
from datetime import date, datetime, timedelta

from pricescout_collectors.dk import coop

from paths import DATA
from sources.cache import save
from sources.incito import ZONE, clean, key
from sources.leaflets import price_terms, window

CACHE = DATA / "etilbudsavis"
CITY = "København"
CHAINS = {
    **coop.CHAINS,
    "fotex": "Føtex",
    "netto": "Netto",
    "bilka": "Bilka",
    "rema1000": "REMA 1000",
    "lidl": "Lidl",
    "meny": "MENY",
    "spar": "SPAR",
    "minkobmand": "Min Købmand",
    "letkob": "LET-KØB",
}


def weekly(label):
    return re.search(
        r"\b(?:uge\s*|au)\d{1,2}\b", label, re.IGNORECASE
    ) and not re.search(r"nonfood|trend|magasin|menu", label, re.IGNORECASE)


def editions(data, stores):
    if data["market"]["country"] != "DK":
        raise ValueError("Unexpected market")
    names = {CHAINS[s].casefold(): s for s in stores}
    for category in data["categories"]:
        if category["id"] != "groceries":
            continue
        for business in category["businesses"]:
            store = names.get(business["name"].casefold())
            if not store:
                continue
            for book in business["publications"]:
                if weekly(book["label"]):
                    yield store, business["id"], book["id"]


def local_day(value, *, end=False):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("Missing timezone")
    local = stamp.astimezone(ZONE)
    # Covers end at exclusive midnight, individual offers at 23:59:59.
    if end and local.time() == datetime.min.time():
        local -= timedelta(seconds=1)
    return local.date().isoformat()


def parse(ad, store, stamp):
    if ad["source"] != "publication" or ad["currency"] != "DKK" or not ad.get("price"):
        return None
    if (
        any(
            ad.get(k)
            for k in (
                "fromPrice",
                "priceNote",
                "membershipPrice",
                "appPrice",
                "pieceCountGetFor",
            )
        )
        or (ad.get("pieceCountGet") or 1) != 1
    ):
        return None
    title = clean(ad.get("name") or "").strip("* ")
    desc = clean(ad.get("description") or "")
    if not title or len(title) > 165 or not re.fullmatch(r"[\w-]{1,100}", ad["id"]):
        return None
    dates = window(desc, local_day(ad["validFrom"]), local_day(ad["validUntil"]))
    if not dates or dates[0] > dates[1] or dates[1] < stamp:
        return None
    terms = price_terms(
        store, {"title": title, "description": desc, "price": ad["price"]}
    )
    if not terms:
        return None
    price, qty, unit, _, extra = terms
    if qty and ad.get("unitPrice") and abs(price * 10 / qty - ad["unitPrice"]) > 0.05:
        return None
    link = ad["link"]
    if not re.fullmatch(
        r"https://etilbudsavis\.dk/[^/?#\s]+\?offer=" + re.escape(ad["id"]), link
    ):
        return None
    return {
        "id": f"{store}-eta-{ad['id']}",
        "store": store,
        "name": title + " · " + desc,
        "price": price,
        "qty": qty,
        "unit": unit,
        "codes": [],
        "h": [],
        "flyer": True,
        "sale": True,
        "source": "etilbudsavis",
        "sourceDay": stamp,
        "starts": dates[0],
        "ends": dates[1],
        "link": link,
        "edition": ad["publicationId"],
        **extra,
    }


async def collect(call, store, business, edition):
    rows = {}
    stamp = datetime.now(ZONE).date().isoformat()
    for offset in range(0, 1000, 100):
        page = await call(
            "offers_search", publicationIds=[edition], limit=100, offset=offset
        )
        ads = page["queries"][0]["offers"]
        for ad in ads:
            if ad["publicationId"] != edition or ad["business"]["id"] != business:
                raise ValueError("Offer outside requested edition")
            rows[ad["id"]] = parse(ad, store, stamp)
        if len(ads) < 100:
            if not any(rows.values()):
                raise ValueError(f"No usable offers for {store} {edition}")
            return [r for r in rows.values() if r]
    raise ValueError("Unfinished pagination")


async def refresh(stores):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    index = CACHE / "index.json"
    if fresh(index):
        books = list(editions(json.loads(index.read_bytes()), stores))
        if books and all(
            fresh(CACHE / f"offers-{store}-{edition}.json")
            for store, _, edition in books
        ):
            print("Using cached editions")
            return
    async with (
        streamable_http_client("https://etilbudsavis.dk/mcp") as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()

        async def call(tool, **params):
            await asyncio.sleep(1)
            result = await session.call_tool(tool, {"near": CITY, **params})
            if (
                result.is_error
                or not result.content
                or result.content[0].type != "text"
            ):
                raise ValueError(f"Unexpected {tool} response")
            return json.loads(result.content[0].text)

        if fresh(index):
            data = json.loads(index.read_bytes())
        else:
            data = await call("publications_list", limit=60)
            save(index, data)
        for store, business, edition in editions(data, stores):
            if not re.fullmatch(r"[\w-]{1,64}", edition):
                raise ValueError("Invalid edition ID")
            path = CACHE / f"offers-{store}-{edition}.json"
            if fresh(path):
                print(store, edition, "cached")
                continue
            rows = await collect(call, store, business, edition)
            save(path, rows)
            print(store, edition, len(rows), flush=True)


def fresh(path):
    return path.exists() and time.time() - path.stat().st_mtime < 12 * 3600


def identity(row):
    return (
        row["store"],
        key(row["name"]),
        row["price"],
        bool(row.get("member")),
    )


def same_window(row, ad, day):
    if row.get("starts") == ad["starts"]:
        # Keep the original expiry. The longer offer can stand on its own
        # once the shorter one disappears from the current catalogue.
        return row.get("ends") == ad["ends"] or (
            row.get("source") == "minetilbud"
            and ad["starts"] <= day
            and row.get("ends")
            == (date.fromisoformat(ad["ends"]) - timedelta(days=1)).isoformat()
        )
    # Some feeds store the UTC day of Danish midnight.
    return (
        row.get("source") in (None, "hverdag", "madpris")
        and row.get("ends") == ad["ends"]
        and row.get("starts")
        == (date.fromisoformat(ad["starts"]) - timedelta(days=1)).isoformat()
    )


def check_terms(ad):
    # A comparison like "200 g. Pr. kg 50,00" describes a fixed pack.
    desc = ad["name"].partition(" · ")[2]
    if ad.get("variableWeight") and not re.search(
        r"\bpr\.?\s*(?:½|1/2|\d+)\s*(?:kg|g)\b|\bpris pr\. kg\b", desc, re.IGNORECASE
    ):
        ad.pop("variableWeight")
    if limit := re.search(r"ved køb af flere end (\d+) stk", desc, re.IGNORECASE):
        ad.setdefault("limit", int(limit[1]))


def attach(items, upcoming, chains, dates, day, cache=CACHE, *, skip_editions=()):
    existing = defaultdict(list)
    for row in items + upcoming:
        if row.get("flyer") and not row.get("fromPrice"):
            existing[identity(row)].append(row)
    seen = set()
    for path in sorted(cache.glob("offers-*.json")):
        for ad in json.loads(path.read_bytes()):
            if (ad["store"], ad["edition"]) in skip_editions or ad["sourceDay"] > day:
                continue
            if ad["ends"] < day or ad["id"] in seen:
                continue
            seen.add(ad["id"])
            check_terms(ad)
            matches = [
                r
                for r in existing[identity(ad)]
                if same_window(r, ad, day)
                and all(
                    not r.get(k) or not ad.get(k) or r[k] == ad[k]
                    for k in ("qty", "unit", "packCount", "limit")
                )
            ]
            if matches:
                if len(matches) == 1:
                    row = matches[0]
                    if row["starts"] != ad["starts"]:
                        row["starts"] = ad["starts"]
                        if ad["starts"] > day and row in items:
                            items.remove(row)
                            upcoming.append(row)
                    if not row.get("link") and not row.get("flyerLink"):
                        row["link"] = ad["link"]
                    for field in ("limit", "packCount", "variableWeight"):
                        if ad.get(field):
                            row[field] = ad[field]
                continue
            store = ad["store"]
            chains.setdefault(store, CHAINS[store])
            dates.setdefault(store, ad["sourceDay"])
            (upcoming if ad["starts"] > day else items).append(ad)
            existing[identity(ad)].append(ad)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stores", choices=sorted(CHAINS), nargs="+")
    asyncio.run(refresh(parser.parse_args().stores))
