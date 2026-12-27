"""Danish grocery addresses. Registration does not confirm local price or stock.

Read the public XML once per week. Keep only the address of a recognised
retail grocer. Never store inspection results, owners, or business identifiers.
"""

import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from sources.cache import retry_after, save
from spelling import unaccent

CACHE = Path(__file__).resolve().parents[2] / "data/branches.json"
EXPORT = "https://pub.fvst.dk/publikationer/Smileydata.xml"
SOURCE = "https://www.findsmiley.dk/om-smiley/statistik-og-data/hent-smileydata"
REFRESH = 7 * 86400
MAX_DAYS = 35
BRANDS = {
    "netto": r"netto",
    "fotex": r"føtex",
    "bilka": r"bilka",
    "rema1000": r"rema ?1000",
    "lidl": r"lidl",
    "365discount": r"365 ?discount",
    "kvickly": r"kvickly",
    "superbrugsen": r"super ?brugsen",
    "brugsen": r"(?:dagli['’]?|lokal)?brugsen",
    "meny": r"meny",
    "minkobmand": r"min købmand",
    "spar": r"spar",
    "letkob": r"let[- ]?køb",
    "lovbjerg": r"løvbjerg",
    "abc": r"abc lavpris",
    "bigdollar": r"big ?dollar",
}
LABELS = [
    (store, re.compile(rf"(?:coop )?{brand}\b", re.IGNORECASE))
    for store, brand in BRANDS.items()
]
EXCLUDE = re.compile(
    r"\b(?:fængsel|kiosk|lager|automat|to ?go|pickup|udlevering|kantine|"
    r"slagter|delikatesse|bager\w*|bake off|apotek\w*|lukket)\b",
    re.IGNORECASE,
)


def clean(value):
    return " ".join((value or "").split())


def address(row):
    if (
        row.get("Virksomhedstype") != "Detail"
        or row.get("FVST_branchenummer") != "DD.47.10.99"
    ):
        return None
    title = clean(row.get("Virksomhed"))
    if EXCLUDE.search(title) and "dagligvare" not in title.lower():
        return None
    store = next((key for key, pattern in LABELS if pattern.match(title)), None)
    if not store:
        return None
    street, city, code = [clean(row.get(k)) for k in ("Adresse", "By", "Postnummer")]
    if (
        not 2 <= len(street) <= 120
        or not 1 <= len(city) <= 70
        or not re.fullmatch(r"[1-9][0-9]{3}", code)
    ):
        return None
    return {"store": store, "street": street, "city": city, "postcode": code}


def directory(records, day):
    unique = {}
    for rec in records:
        if loc := address(rec):
            unique[loc["postcode"], loc["store"], loc["street"].casefold()] = loc
    return {
        "day": day,
        "source": "Fødevarestyrelsen",
        "url": SOURCE,
        "branches": [unique[k] for k in sorted(unique)],
    }


def read_xml(chunks):
    parser = ET.XMLPullParser()
    size = 0
    tail = b""
    fields = {
        "Virksomhedstype",
        "FVST_branchenummer",
        "Virksomhed",
        "Adresse",
        "By",
        "Postnummer",
    }
    try:
        for chunk in chunks:
            size += len(chunk)
            if size > 96_000_000 or b"<!DOCTYPE" in tail + chunk:
                raise ValueError("Unexpected branch export")
            tail = (tail + chunk)[-10:]
            parser.feed(chunk)
            for event in parser.read_events():
                node = event[-1]
                if isinstance(node, ET.Element) and node.tag == "Row":
                    yield {key: node.findtext(key) for key in fields}
                    node.clear()
        parser.close()
    except ET.ParseError as exc:
        raise ValueError("Invalid address XML") from exc


def collect(client, day, cache=CACHE):
    pause = cache.with_suffix(".retry")
    if (cache.exists() and cache.stat().st_mtime > time.time() - REFRESH) or (
        pause.exists() and float(pause.read_text()) > time.time()
    ):
        return
    with client.stream("GET", EXPORT, follow_redirects=False) as response:
        if response.status_code in {403, 429, 503}:
            save(pause, str(retry_after(response)))
        response.raise_for_status()
        data = directory(read_xml(response.iter_bytes(65536)), day)
    stores = {r["store"] for r in data["branches"]}
    if (
        len(data["branches"]) < 1500
        or not {
            "netto",
            "fotex",
            "rema1000",
            "brugsen",
            "kvickly",
            "superbrugsen",
            "365discount",
        }
        <= stores
    ):
        raise ValueError("Incomplete Danish branch directory")
    save(cache, data)


def active(data, day):
    return bool(
        data
        and 0
        <= (date.fromisoformat(day) - date.fromisoformat(data["day"])).days
        <= MAX_DAYS
    )


def load(stores, day, cache=CACHE):
    if not cache.exists():
        return None
    try:
        data = json.loads(cache.read_bytes())
        if active(data, day):
            return {
                **data,
                "branches": [r for r in data["branches"] if r["store"] in stores],
            }
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return None


def normalize(place):
    text = re.sub("ø|oe", "o", unaccent(place.casefold()))
    text = re.sub("æ|ae|å|aa", "a", text)
    return re.sub("[^a-z0-9]", "", text)


def lookup(data, day, place, store="", limit=30, offset=0):
    valid = active(data, day)
    text = normalize(place)
    hits = []
    if valid and len(text) >= 2:
        for row in data["branches"]:
            if store and row["store"] != store:
                continue
            if (
                row["postcode"].startswith(text)
                if text.isdigit()
                else normalize(row["city"]).startswith(text)
            ):
                hits.append(row)
    return {
        "source": "Fødevarestyrelsen",
        "url": SOURCE,
        "as_of": data["day"] if valid else None,
        "basis": "addresses_only",
        "stores": sorted({r["store"] for r in hits}),
        "total": len(hits),
        "items": hits[offset : offset + limit],
    }
