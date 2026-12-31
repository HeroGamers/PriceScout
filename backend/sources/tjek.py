"""Anonymous weekly grocery editions from eTilbudsavis for København."""

import argparse
import base64
import json
import re
import time
from collections import defaultdict
from datetime import datetime
from urllib.parse import quote

import httpx
from pricescout_collectors.dk import coop

from extra import FLYERS
from products import PACK, RANGE, measure, ore
from sources.cache import retry_after, save
from sources.etilbudsavis import CACHE as ROOT
from sources.etilbudsavis import (
    CHAINS,
    CITY,
    fresh,
    identity,
    local_day,
    same_window,
    weekly,
)
from sources.incito import ZONE, clean
from sources.leaflets import window

CACHE = ROOT / "direct"
URL = "https://etilbudsavis.tjek.com/"
# Without a market, both operations use the country of the collector's IP.
# Use a fixed point in central København and its matching geographic cell.
MARKET = quote(
    json.dumps(
        {
            "country": "DK",
            "city": CITY,
            "latitude": 55.68,
            "longitude": 12.57,
            "geohash": "u3buy01",
            "mode": "fallback",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ),
    safe="",
)
ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
DEPARTMENTS = {
    "beverages",
    "bread-and-cakes",
    "cold-cuts",
    "colonial",
    "dairy-and-cold",
    "frozen",
    "fruits-and-vegetables",
    "meat-and-fish",
    "snacks-and-candies",
}
UNITS = {
    "kg": ("kilogram", "g", 1000),
    "g": ("kilogram", "g", 1),
    "l": ("liter", "ml", 1000),
    "dl": ("liter", "ml", 100),
    "cl": ("liter", "ml", 10),
    "ml": ("liter", "ml", 1),
    "pcs": ("piece", "", 1),
}
PROGRAMS = {
    "netto": "Netto+",
    "fotex": "Føtex Plus",
    "bilka": "Bilka Plus",
    "lidl": "Lidl Plus",
}
# Hverdag mirrors these offer IDs. Coop's print and interactive editions
# use separate IDs, so keep the existing eTilbudsavis prefix there.
MIRRORED = set(FLYERS.values()) - coop.CHAINS.keys()


def listing_id(store, public_id):
    prefix = "avis" if store in MIRRORED else "eta"
    return f"{store}-{prefix}-{public_id}"


def editions(data, day):
    """Keep only the identifiers and dates needed to fetch weekly publications."""
    names = {label.casefold(): store for store, label in CHAINS.items()}
    books = {}
    for category, entries in data:
        if category != "groceries":
            continue
        for entry in entries:
            shop = entry["business"]
            if not isinstance(shop["name"], str):
                raise TypeError("Invalid eTilbudsavis business")
            store = names.get(clean(shop["name"]).casefold())
            if (
                not store
                or shop["countryCode"] != "DK"
                or shop["primaryCategoryId"] != category
                or shop.get("isWebstore")
                or shop.get("isEnabled") is False
            ):
                continue
            for book in entry["publications"]:
                if not weekly(book["label"] or ""):
                    continue
                start = local_day(book["validFrom"])
                end = local_day(book["validUntil"], end=True)
                if end < day or start > end or local_day(book["publish"]) > day:
                    continue
                business, slug, edition = shop["publicId"], shop["slugs"][0], book["id"]
                if not all(ID.fullmatch(v) for v in (business, slug, edition)):
                    raise ValueError("Invalid publication identifiers")
                books[store, edition] = {
                    "store": store,
                    "business": business,
                    "slug": slug,
                    "edition": edition,
                    "starts": start,
                    "ends": end,
                }
    return list(books.values())


def positive(value):
    return type(value) in (float, int) and 0 < value <= 1_000_000


def size(ad, desc, price):
    """A price may cover multiple sizes. Never infer a pack from a maximum rate."""
    symbol = ad.get("unitSymbol")
    if symbol not in UNITS:
        return None
    base, unit, factor = UNITS[symbol]
    count, upper = ad["pieceCountFrom"], ad["pieceCountTo"]
    lo, hi = ad["unitSizeFrom"], ad["unitSizeTo"]
    rate = ad.get("unitPrice")
    if (
        base != ad.get("baseUnit")
        or not all(positive(v) for v in (lo, hi, count, upper))
        or lo > hi
        or count > upper
        or int(count) != count
    ):
        return None
    desc = re.sub(r"\b1/2\s*kg\b", "½ kg", desc, flags=re.IGNORECASE)
    # A slash may separate two complete sizes (e.g. "1 liter/1 kg").
    label = desc.replace("/", " / ")
    declared, dimension = measure(label)
    if (
        lo != hi
        or count != upper
        or RANGE.search(desc)
        or (not declared and PACK.search(label))
    ):
        return {"qty": 0, "unit": "", "variants": True}
    amount = lo * factor * count
    expected = (price / 100) * (1000 if unit else 1) / amount
    if not positive(rate) or abs(expected - rate) > 0.05:
        return None
    # A statement like "33 cl. 24 stk." gives the size per can.
    if (
        count > 1
        and declared
        and abs(declared * count - amount) < 0.01
        and re.search(rf"\b{count} stk\b", desc, re.IGNORECASE)
    ):
        declared *= count
    if not unit:
        if int(amount) != amount:
            return None
        count = int(amount)
    elif not 1 <= amount <= 25000 or (
        declared and (dimension != unit or abs(amount - declared) > 0.01)
    ):
        return None
    fields = {"qty": amount if unit else 0, "unit": unit}
    if count > 1:
        fields["packCount"] = int(count)
    if unit == "g" and (
        re.search(
            r"\bpr\.?\s*(?:½|1/2|\d+)\s*(?:kg|g)\b|\bpris pr\. kg\b",
            desc,
            re.IGNORECASE,
        )
        or (
            symbol == "kg"
            and not re.search(r"\d\s*(?:kg|g)\b", desc, re.IGNORECASE)
            and re.search(r"\bpr\.?\s*kg\b", desc, re.IGNORECASE)
        )
    ):
        fields["variableWeight"] = True
    return fields


def conditions(ad, desc, price):
    limit = ad.get("pieceCountMax")
    printed = re.search(
        r"(?:\bma(?:ks|x)\.?|ved køb af flere end)\s*(\d+)\s+(stk|pakker|poser|dåser|flasker|rammer|ps|bk|pk)\b",
        desc,
        re.IGNORECASE,
    )
    if printed:
        if limit is not None and limit != int(printed[1]):
            return None
        limit = int(printed[1])
    fields = {}
    if limit is not None:
        if type(limit) is not int or limit <= 0:
            return None
        # Per-can caps apply to the individual cans in a case. Never
        # extrapolate a per-can price above the limit to a whole case.
        pieces = ad["pieceCountFrom"]
        if (
            pieces > 1
            and printed
            and printed[2].casefold() in {"stk", "dåser", "flasker"}
        ):
            if pieces != ad["pieceCountTo"] or limit < pieces:
                return None
            fields["limit"] = int(limit // pieces)
        else:
            fields["limit"] = limit
        excess = re.search(
            r"ved køb af flere end \d+ stk[^0-9]*?er prisen (\d+(?:[,.]\d{1,2})?) pr\. stk",
            desc,
            re.IGNORECASE,
        )
        if (
            pieces == 1
            and excess
            and (over := ore(excess[1].replace(",", "."))) > price
        ):
            fields["over"] = over
    if re.search(r"begrænset|ikke i alle|partivare", desc, re.IGNORECASE):
        fields["limited"] = True
    return fields


def parse(ad, book, day):
    if not isinstance(ad.get("name"), str) or not isinstance(
        ad.get("description") or "", str
    ):
        return []
    title = clean(ad.get("name") or "").strip("* ")
    desc = clean(ad.get("description") or "")
    text = title + " · " + desc
    if (
        not title
        or len(title) > 165
        or not ID.fullmatch(ad["publicId"])
        or ad["currencyCode"] != "DKK"
        or ad.get("departmentSlug") not in DEPARTMENTS
        or any(ad.get(k) for k in ("fromPrice", "priceNote", "pieceCountGetFor"))
        or (ad.get("pieceCountGet") or 1) != 1
        or (ad.get("pieceCountMin") or 1) != 1
        or re.search(
            r"\b(?:v/\d|ved køb af \d|ved køb (?:på|for) |fra[- ]?pris|spar op til|\d+ for |inkl\.? pant|https?://)",
            text,
            re.IGNORECASE,
        )
    ):
        return []
    start = local_day(ad["validFrom"])
    end = local_day(ad["validUntil"], end=True)
    dates = window(desc, start, end)
    if (
        not dates
        or dates[0] > dates[1]
        or dates[1] < day
        or local_day(ad["visibleFrom"]) > day
    ):
        return []
    public = ad.get("price")
    discounts = {
        ad[k] for k in ("appPrice", "membershipPrice") if ad.get(k) is not None
    }
    reduced = next(iter(discounts), None)
    if (
        len(discounts) > 1
        or (reduced is not None and not positive(reduced))
        or (public is not None and not positive(public))
        or not positive(public or reduced)
        or (reduced and not 0 < ore(reduced) <= 1_000_000)
        or (public and reduced and ore(reduced) >= ore(public))
    ):
        return []
    price = ore(public or reduced)
    pack = size(ad, desc, price)
    terms = conditions(ad, desc, price)
    if not pack or terms is None or not 0 < price <= 1_000_000:
        return []
    # A mix-and-match total may appear next to a single-item price.
    # Only use a bundle when size() confirmed the entire pack and rate.
    choice = re.search(r"\bvælg\s+([2-9]|\d{2,})\b", text, re.IGNORECASE)
    if choice and int(choice[1]) != ad["pieceCountFrom"]:
        return []
    bundle = choice or re.search(r"\bmer\s*køb(?:et)?\b", text, re.IGNORECASE)
    if bundle and (ad["pieceCountFrom"] < 2 or not pack.get("packCount")):
        return []
    store = book["store"]
    row = {
        "id": listing_id(store, ad["publicId"]),
        "store": store,
        "source": "etilbudsavis",
        "sourceDay": day,
        "edition": book["edition"],
        "name": text,
        "price": price,
        "starts": dates[0],
        "ends": dates[1],
        "codes": [],
        "h": [],
        "sale": True,
        "flyer": True,
        "link": f"https://etilbudsavis.dk/{book['slug']}?offer={ad['publicId']}",
        **pack,
        **terms,
    }
    if re.search(r"flere varianter|\beller\b", text, re.IGNORECASE):
        row["variants"] = True
    restricted = re.search(
        r"medlem|coop app|app[ -]?pris|plus[ -]?pris|kun med .*app\b|kuponpris",
        text,
        re.IGNORECASE,
    )
    if not reduced:
        restricted = restricted or re.search(
            r"\b(?:lidl|føtex|bilka) plus\b|\bnetto\+", text, re.IGNORECASE
        )
    if not reduced and not restricted:
        return [row]
    program = PROGRAMS.get(store, "App" if ad.get("appPrice") else "Medlem")
    member = dict(
        row,
        id=row["id"] + "-plus",
        price=ore(reduced or public),
        member=True,
        memberProgram=program,
    )
    if not public or restricted:
        return [member]
    row["memberOffer"] = {
        "id": member["id"],
        "price": member["price"],
        "program": program,
    }
    member["publicOffer"] = {"id": row["id"], "price": price}
    return [row, member]


def request(client, cache, operation, params=None):
    pause = cache / "retry-after"
    if pause.exists() and float(pause.read_text()) > time.time():
        raise ValueError("eTilbudsavis collection paused")
    payload = json.dumps([operation, params], separators=(",", ":")).encode()
    key = base64.b64encode(payload).decode("ascii")
    # One operation per request. Do not inherit cookies from earlier responses
    # or forward credentials and device headers from a shared catalogue client.
    req = httpx.Request(
        "POST",
        URL,
        headers={
            "User-Agent": "PriceScout (public catalogue check)",
            "Accept": "*/*",
            "X-Location": MARKET,
        },
        json={"data": [key]},
    )
    time.sleep(1.5)
    response = client.send(req, auth=None, follow_redirects=False)
    if not response.is_success or "Retry-After" in response.headers:
        save(pause, str(retry_after(response)))
    if not response.is_success:
        raise ValueError(f"eTilbudsavis HTTP {response.status_code}")
    result = response.json()
    if (
        not isinstance(result, dict)
        or result.get("key") != key
        or result.get("status") != "success"
    ):
        raise ValueError("Unexpected eTilbudsavis response")
    return result["value"]


def fetch(client, cache, book, day):
    seen = set()
    rows = []
    for offset in range(0, 1000, 100):
        pagination = {"limit": 100, "offset": offset}
        page = request(
            client,
            cache,
            "offers",
            {
                "pagination": pagination,
                "sort": ["popularity_desc"],
                "sources": ["publication"],
                "publicationIds": [book["edition"]],
            },
        )
        ads = page["data"]
        if (
            not isinstance(ads, list)
            or len(ads) > pagination["limit"]
            or page["metadata"]["pagination"] != pagination
        ):
            raise ValueError("Invalid offer pagination")
        for ad in ads:
            if (
                ad["publicationPublicId"] != book["edition"]
                or ad["businessPublicId"] != book["business"]
                or ad["business"]["publicId"] != book["business"]
                or ad["business"]["countryCode"] != "DK"
                or ad["publicId"] in seen
            ):
                raise ValueError("Duplicate or unrelated publication offer")
            seen.add(ad["publicId"])
            rows.extend(parse(ad, book, day))
        if len(ads) < pagination["limit"]:
            if not rows:
                raise ValueError(f"No usable grocery offers for {book['store']}")
            return rows
    raise ValueError("Unfinished eTilbudsavis pagination")


def collect(client, stores, day, cache=CACHE):
    """Return stores with current coverage only after checking all selected editions."""
    index = cache / "index.json"
    if fresh(index):
        books = json.loads(index.read_bytes())
    else:
        books = editions(request(client, cache, "groupedFronts"), day)
        if not books:
            raise ValueError("Empty eTilbudsavis weekly index for Denmark")
        save(index, books)
    covered = set()
    for book in books:
        store = book["store"]
        if store not in stores or book["ends"] < day:
            continue
        if not ID.fullmatch(book["edition"]) or store not in CHAINS:
            raise ValueError("Invalid eTilbudsavis edition")
        path = cache / f"offers-{store}-{book['edition']}.json"
        if fresh(path):
            rows = json.loads(path.read_bytes())["offers"]
        else:
            rows = fetch(client, cache, book, day)
            if path.exists():
                previous = json.loads(path.read_bytes())["offers"]
                remaining = sum(r["ends"] >= day for r in previous)
                if len(rows) < remaining * 0.6:
                    raise ValueError(f"Possibly incomplete weekly feed for {store}")
            save(path, {**book, "day": day, "offers": rows})
        if any(not r.get("member") and r["starts"] <= day <= r["ends"] for r in rows):
            covered.add(store)
        print(
            store, book["edition"], book["starts"], book["ends"], len(rows), flush=True
        )
    return covered


def cached(day, cache=CACHE):
    """Read completed editions offline, including those still valid after a failure."""
    books = {}
    for path in sorted(cache.glob("offers-*.json")):
        book = json.loads(path.read_bytes())
        # An individual weekend deal can outlast the cover that advertised it.
        if book["day"] <= day:
            rows = [r for r in book["offers"] if r["ends"] >= day]
            if rows:
                books[book["store"], book["edition"]] = rows
    return books


def offer_label(row):
    """Coop may reorder a stock warning or append a single package label."""
    title, _, desc = row["name"].casefold().partition(" · ")
    if row.get("limited"):
        desc = clean(desc.replace("begrænset parti.", " "))
    desc = re.sub(r"\s*/\s*", "/", desc.replace("stk.-pris", "stk-pris"))
    if row.get("member"):
        desc = re.sub(r"\bmedlemspris\.?$", "", desc).rstrip()
    desc = re.sub(
        r"(?:^| )1 (?:stk|flaske|pakke|pose|bakke|glas|dåse|bæger|net)\.?$", "", desc
    )
    return title, desc.rstrip(" .")


def offer_terms(row):
    """Compare complete labels, dates, packaging and purchase conditions."""
    label = offer_label(row)
    qty, unit = row["qty"], row["unit"]
    if not qty and not row.get("packCount") and not RANGE.search(label[1]):
        # A print edition can index a one-litre bottle by piece. Compare
        # the size on its label without inventing a quantity on that row.
        qty, unit = measure(label[1].replace("/", " / "))
    return (
        row["store"],
        label,
        row["starts"],
        row["ends"],
        row["price"],
        qty,
        unit,
        row.get("packCount"),
        row.get("variableWeight"),
        row.get("variants"),
        row.get("limit"),
        row.get("over"),
        row.get("limited"),
        row.get("member"),
        row.get("memberProgram") or row.get("memberOffer", {}).get("program"),
    )


def distinct_offers(books, day):
    """Prefer linked prices and checked metric sizes across parallel editions."""
    offers = {}
    # A revision can add or withdraw a discount. Read both prices from
    # the latest edition of a given offer, never one from each edition.
    editions_by_link = {}
    editions = (rows for rows in books.values() if rows)
    for rows in sorted(editions, key=lambda rows: rows[0]["sourceDay"], reverse=True):
        for ad in rows:
            if (
                ad["ends"] >= day
                and editions_by_link.setdefault(ad["link"], ad["edition"])
                == ad["edition"]
                and ad["id"] not in offers
            ):
                offers[ad["id"]] = ad

    def priority(row):
        return not (row.get("publicOffer") or row.get("memberOffer")), not row["qty"]

    accepted = defaultdict(list)
    for ad in sorted(offers.values(), key=priority):
        matches = accepted[offer_terms(ad)]
        paired = (ad.get("memberOffer") or ad.get("publicOffer") or {}).get("price")
        # A standalone member price can repeat the member side of a pair.
        # Keep distinct pairs and separate listings within one edition.
        if any(
            edition != ad["edition"] and (paired is None or paired == price)
            for edition, price in matches
        ):
            del offers[ad["id"]]
        else:
            matches.append((ad["edition"], paired))
    return offers.values()


def attach(items, upcoming, chains, dates, day, books):
    """Prefer direct IDs. Preserve an existing mirror ID for equivalent print editions."""
    if not books:
        return
    mirrors = defaultdict(list)
    by_id = {}
    for row in items + upcoming:
        if row.get("flyer") and row.get("source") in (None, "hverdag"):
            mirrors[identity(row)].append(row)
            by_id[row["id"]] = row
    for ad in distinct_offers(books, day):
        store = ad["store"]
        chains.setdefault(store, CHAINS[store])
        dates.setdefault(store, ad["sourceDay"])
        # Some Coop print and interactive editions share all the text
        # but have different publication and offer IDs.
        matches = [
            r
            for r in mirrors[identity(ad)]
            if same_window(r, ad, day)
            and offer_label(r) == offer_label(ad)
            and all(
                not r.get(k) or r[k] == ad.get(k)
                for k in ("qty", "unit", "packCount", "limit", "over")
            )
        ]
        old = by_id.get(ad["id"])
        if (
            not old
            and len(matches) == 1
            and not (ad.get("memberOffer") or ad.get("publicOffer"))
        ):
            old = matches[0]
            ad = {**ad, "id": old["id"]}
        if old:
            del by_id[old["id"]]
            mirrors[identity(old)].remove(old)
            (upcoming if old["starts"] > day else items).remove(old)
        (upcoming if ad["starts"] > day else items).append(ad)


def selection(value):
    if value.strip().casefold() == "all":
        return set(CHAINS)
    stores = {s.strip().casefold() for s in value.split(",") if s.strip()}
    if stores - CHAINS.keys():
        raise ValueError(
            "Unknown eTilbudsavis store. See python -m sources.tjek --help"
        )
    return stores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stores", choices=sorted(CHAINS), nargs="+")
    args = parser.parse_args()
    with httpx.Client(timeout=30, trust_env=False) as session:
        collect(session, args.stores, datetime.now(ZONE).date().isoformat())
