"""Public Danish MineTilbud viewer catalogues, including machine-read price leads."""

import json
import re
import time
from datetime import date, datetime, timedelta
from hashlib import sha256
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo

import httpx
from bs4 import BeautifulSoup

from paths import DATA
from products import fold, measure, ore
from sources.cache import save

CACHE = DATA / "minetilbud"
CHAINS = {
    "brugsen": ("brugsen", "Brugsen"),
    "kvickly": ("kvickly", "Kvickly"),
    "superbrugsen": ("superbrugsen", "SuperBrugsen"),
    "365-discount": ("365discount", "365discount"),
    "philipsonwineaps": ("philipsonwine", "Philipson Wine"),
}
SITE = "https://minetilbud.dk/tilbudsavis/"


def catalogues(html):
    seen = set()
    for node in BeautifulSoup(html, "html.parser").select("av-catalogue[url]"):
        url = str(node["url"]).rstrip("/")
        parsed = urlparse(url)
        if (
            parsed.scheme != "https"
            or not re.fullmatch(r"[a-z0-9-]+\.dayli\.(eu|se|dk)", parsed.netloc)
            or not re.fullmatch(r"/[\w-]+", parsed.path)
        ):
            continue
        if url not in seen:
            seen.add(url)
            yield url


def verified(doc):
    terms = doc["variables"]["offers"]
    start = date.fromisoformat(terms["start"])
    end = date.fromisoformat(terms["expiration"])
    if not 0 <= (end - start).days <= 90 or not doc["content"]:
        raise ValueError("Unexpected catalogue")
    return start.isoformat(), end.isoformat()


def viewer_allows(client, url, cache):
    """Public leaflet links can lead to viewers that opt out of crawling."""
    host = urlparse(url).netloc
    path = cache / "policies" / (host + ".txt")
    if not path.exists() or path.stat().st_mtime < time.time() - 86400:
        time.sleep(2.5)
        res = client.get("https://" + host + "/robots.txt", follow_redirects=False)
        res.raise_for_status()
        if "user-agent:" not in res.text.casefold():
            return False
        save(path, res.text)
    rules = RobotFileParser()
    rules.parse(path.read_text().splitlines())
    return rules.can_fetch("PriceScout", url)


def collect(client, cache=CACHE, *, skip_stores=()):
    cache.mkdir(parents=True, exist_ok=True)
    for slug, (store, _) in CHAINS.items():
        if store in skip_stores:
            continue
        dest = cache / (store + ".json")
        if dest.exists() and dest.stat().st_mtime > time.time() - 16 * 3600:
            continue
        try:
            time.sleep(2.5)
            page = client.get(SITE + slug + "/").raise_for_status()
            urls = list(catalogues(page.text))[:4]
            old = (
                {v["url"]: v for v in json.loads(dest.read_bytes())}
                if dest.exists()
                else {}
            )
            result = []
            for url in urls:
                if "legetoej" in url:
                    continue
                if url in old and old[url].get("fetched", 0) > time.time() - 36 * 3600:
                    result.append(old[url])
                    continue
                resource = url + "/feed.json"
                if not viewer_allows(client, resource, cache):
                    print(store, "viewer excludes automated downloads", flush=True)
                    continue
                time.sleep(2.5)
                feed = (
                    client.get(
                        resource,
                        follow_redirects=False,
                        headers={"User-Agent": "PriceScout"},
                    )
                    .raise_for_status()
                    .json()
                )
                dates = verified(feed)
                print(
                    store,
                    dates,
                    feed["variables"]["author"].get("name"),
                    len(json.dumps(feed)),
                    flush=True,
                )
                result.append({"url": url, "feed": feed, "fetched": time.time()})
            if result:
                tmp = dest.with_suffix(".tmp")
                tmp.write_text(json.dumps(result, ensure_ascii=False))
                tmp.replace(dest)
            else:
                print(store, "no public flyer", flush=True)
        except httpx.HTTPStatusError as error:
            print(store, "status", error.response.status_code, flush=True)
            if error.response.status_code == 429:
                break
        except (httpx.HTTPError, TypeError, KeyError, ValueError) as error:
            print(store, type(error).__name__, flush=True)


RATE = re.compile(
    r"\b(kg[. -]?pris|liter[. -]?pris|l[. -]?pris)\s*[:.]?\s*(\d+(?:[,.]\d{1,2})?)\b",
    re.IGNORECASE,
)
WEEKDAYS = ("mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag")


def window(desc, start, end):
    dates = re.search(r"\bfra\s+(\d{1,2})[./](\d{1,2})\b", desc, re.IGNORECASE)
    valid_day = re.search(
        r"gælder (?:kun )?(" + "|".join(WEEKDAYS) + r")\b", desc.casefold()
    )
    if not dates and not valid_day:
        return start, end
    initial = date.fromisoformat(start)
    if (date.fromisoformat(end) - initial).days > 7:
        return None
    for n in range(8):
        d = initial + timedelta(days=n)
        if d.isoformat() > end:
            break
        if dates and d.day == int(dates[1]) and d.month == int(dates[2]):
            return d.isoformat(), end
        if valid_day and d.weekday() == WEEKDAYS.index(valid_day[1]):
            return d.isoformat(), d.isoformat()
    return None


def price_terms(store, entry):
    """Return one purchase price, quantity and terms. Suppress conflicting rates."""
    desc = entry.get("description") or ""
    price = ore(entry["price"])
    if not 0 < price <= 1_000_000 or entry.get("price_note"):
        return None
    extra = {}
    if store == "philipsonwine":
        single = re.search(r"\b([\d.,]+)\s+pr\.\s*fl\.\s*v/1\b", desc, re.IGNORECASE)
        pack = re.search(
            r"\bpr\.\s*fl\.\s*v/(\d{1,2})\b", re.sub(r"v/1\b", "", desc), re.IGNORECASE
        )
        if not single or not pack or not 1 < int(pack[1]) <= 24:
            return None
        regular = ore(single[1].replace(".", "").replace(",", "."))
        if not price < regular <= 1_000_000:
            return None
        extra.update(
            online=True,
            bundle={
                "price": price * int(pack[1]),
                "count": int(pack[1]),
                "label": "Mængderabat",
            },
        )
        return regular, 0, "", "1 flaske", extra
    text = desc.replace("1/2 kg", "500 g").replace("½ kg", "500 g")
    if re.search(
        r"\b(?:v/\d+|ved køb af \d|fra[- ]?pris|spar op til|\d+ for )",
        text,
        re.IGNORECASE,
    ):
        return None
    qty, unit = measure(text)
    rates = RATE.findall(text)
    if len(rates) > 1:
        return None
    if qty and rates:
        kind, value = rates[0]
        if (unit == "g") != kind.casefold().startswith("kg") or abs(
            price * 1000 / qty - ore(value.replace(",", "."))
        ) > 3:
            return None
        extra["checkedRate"] = True
    if re.search(r"\bmin\.?\s*\d|pris\s+maks", text, re.IGNORECASE):
        qty, unit = 0, ""
    if re.search(r"\bpr\.?\s*(?:\d+\s*)?(?:kg|g)\b", text, re.IGNORECASE):
        extra["variableWeight"] = True
    if m := re.search(
        r"ma(?:ks|x)\.?\s*(\d+)\s+(?:stk|flasker|pakker|poser|dåser)",
        text,
        re.IGNORECASE,
    ):
        extra["limit"] = int(m[1])
    if re.search("medlem|coop app|apppris|app-pris", text, re.IGNORECASE):
        extra["member"] = True
    if re.search(
        "flere varianter|\\beller\\b", entry["title"] + " " + text, re.IGNORECASE
    ) or ";" in (entry.get("variants") or ""):
        extra["variants"] = True
    if "begrænset" in text.casefold() or "ikke i alle" in text.casefold():
        extra["limited"] = True
    if (
        qty
        and (m := re.search(r"\b(\d{1,2})\s*[x×]\s*\d", text))
        and 2 <= int(m[1]) <= 48
    ):
        extra["packCount"] = int(m[1])
    details = ""
    if qty:
        label = (
            f"{qty / 1000:g} " + ("kg" if unit == "g" else "l")
            if qty >= 1000
            else f"{qty:g} {unit}"
        )
        details = ("Pr. " if extra.get("variableWeight") else "") + label.replace(
            ".", ","
        )
    elif (
        m := re.search(
            r"\d+(?:[.,]\d+)?\s*[-–]\s*\d+(?:[.,]\d+)?\s*(?:kg|g|cl|ml|liter)\b",
            text,
            re.IGNORECASE,
        )
    ) or (
        m := re.search(r"\b1 (?:pakke|pose|flaske|dåse|bakke|stk|buket|glas)\b", text)
    ):
        details = m[0]
    if not details and not rates:
        return None
    return price, qty, unit, details, extra


def pages(nodes):
    for node in nodes:
        if node.get("kind") == "pages":
            yield node
        elif node.get("content_items"):
            yield from pages(node["content_items"])


def offers(doc, store, stamp, day):
    start, end = verified(doc)
    if end < day or (
        store != "philipsonwine"
        and (date.fromisoformat(end) - date.fromisoformat(start)).days > 15
    ):
        return
    seen = set()
    for page in pages(doc["content"]):
        info = page["overrides"]
        link = info.get("pdf_file") or ""
        if not re.fullmatch(r"https://pdf\.dayli\.(eu|se)/[\w-]+/[\w-]+\.pdf", link):
            continue
        for node in page["content_items"]:
            if node.get("kind") != "zone":
                continue
            entry = node.get("overrides") or {}
            title = " ".join((entry.get("title") or "").split()).strip("* ")
            desc = entry.get("description") or ""
            if not title or not entry.get("price") or len(title) > 165:
                continue
            dates = window(desc, start, end)
            if not dates or dates[1] < day:
                continue
            terms = price_terms(store, entry)
            if not terms:
                continue
            price, qty, unit, detail, extra = terms
            key = f"{store}|{start}|{fold(title)}|{detail}|{price}|{dates[0]}|{extra.get('member')}"
            uid = store + "-mt-" + sha256(key.encode()).hexdigest()[:16]
            if uid in seen:
                continue
            seen.add(uid)
            yield {
                "id": uid,
                "store": store,
                "name": title + (" · " + detail if detail else ""),
                "price": price,
                "qty": qty,
                "unit": unit,
                "source": "minetilbud",
                "sourceDay": stamp,
                "codes": [],
                "h": [],
                "flyer": True,
                "sale": True,
                "groupOffer": True,
                "machineRead": True,
                "starts": dates[0],
                **({"specificDates": True} if dates != (start, end) else {}),
                "ends": dates[1],
                "link": link,
                "flyerPage": info["page_no"],
                **extra,
            }


def fingerprint(i):
    return (
        i["store"],
        fold(i["name"].split(" · ")[0]),
        i["price"],
        bool(i.get("member")),
    )


def attach(items, upcoming, chains, dates, day, cache=CACHE):
    existing = {fingerprint(i): i for i in [*items, *upcoming] if i.get("sale")}
    for store, label in CHAINS.values():
        path = cache / (store + ".json")
        if not path.exists():
            continue
        for src in json.loads(path.read_bytes()):
            stamp = (
                datetime.fromtimestamp(
                    src.get("fetched") or path.stat().st_mtime,
                    ZoneInfo("Europe/Copenhagen"),
                )
                .date()
                .isoformat()
            )
            if "legetoej" in src["url"] or fold(label) not in fold(
                src["feed"]["variables"]["author"].get("name", "")
            ):
                continue
            for row in offers(src["feed"], store, stamp, day):
                key = fingerprint(row)
                prior = existing.get(key)
                if (
                    row.get("specificDates")
                    and prior
                    and prior.get("flyer")
                    and prior.get("ends") == row["ends"]
                    and row["starts"] > prior.get("starts", "")
                ):
                    if prior["starts"] <= day < row["starts"] and prior in items:
                        items.remove(prior)
                        upcoming.append(prior)
                    prior["starts"] = row["starts"]
                    prior["specificDates"] = True
                if (
                    prior
                    and (
                        not prior["qty"]
                        or not row["qty"]
                        or (prior["qty"], prior["unit"]) == (row["qty"], row["unit"])
                    )
                    and (prior.get("starts", "") > day) == (row["starts"] > day)
                ):
                    prior.setdefault("flyerLink", row["link"])
                    prior.setdefault("flyerPage", row["flyerPage"])
                    if row.get("checkedRate") and not prior["qty"] and row["qty"]:
                        prior.update(
                            qty=row["qty"], unit=row["unit"], sizeSource="minetilbud"
                        )
                    if row.get("variableWeight"):
                        prior["variableWeight"] = True
                    if row.get("limit") and not prior.get("limit"):
                        prior["limit"] = row["limit"]
                    continue
                chains[store] = label
                dates[store] = max(dates.get(store, ""), stamp)
                (upcoming if row["starts"] > day else items).append(row)
                existing[key] = row


if __name__ == "__main__":
    with httpx.Client(timeout=25, follow_redirects=True) as session:
        collect(session)
