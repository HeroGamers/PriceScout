"""Published weekly grocery flyers. Two public HTML pages per chain.

Read the cover dates and printed offers, then discard the page text. Only
validated offer facts and references to the retailer's own pages are cached.
There is no app login, customer identifier or per-product network request.
"""

import json
import re
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from products import fold
from sources.cache import retry_after, save

CACHE = Path(__file__).resolve().parents[2] / "data/salling-flyers"
CHOICES = json.loads((CACHE.parents[1] / "shared/dk-flyer-choices.json").read_bytes())
SITES = {
    "fotex": ("https://www.foetex.dk/foetex-avis/", "avis.foetex.dk"),
    "bilka": ("https://www.bilka.dk/bilkaavisen/", "avis.bilka.dk"),
}
MONTHS = [
    "januar",
    "februar",
    "marts",
    "april",
    "maj",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "december",
]
DAYS = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]
STAMP = r"(\w+dag) (?:d\. |den )?(\d{1,2})\. (\w+)(?: (20\d\d))?"
DATES = re.compile(
    r"\b(?:priserne gælder|gælder fra) " + STAMP + r" (?:til og med|til|[-–]) " + STAMP
)


def linked_books(store, html):
    seen = set()
    for link in BeautifulSoup(html, "html.parser").select("a[href]"):
        address = str(link["href"]).strip()
        parts = urlparse(address)
        if (
            parts.scheme != "https"
            or parts.netloc != SITES[store][1]
            or parts.path.startswith("/kataloger/")
            or not re.fullmatch(r"/[a-z0-9/-]*/uge-\d{1,2}(?:-food)?/?", parts.path)
            or (store == "bilka" and not parts.path.rstrip("/").endswith("-food"))
        ):
            continue
        url = parts._replace(query="", fragment="").geturl()
        if url not in seen:
            yield url
            seen.add(url)


def cover_window(cover, day):
    ref = date.fromisoformat(day)
    m = DATES.search(" ".join(cover.casefold().split()))
    if not m:
        return None
    for year in range(ref.year - 1, ref.year + 2):
        try:
            start = date(year, MONTHS.index(m[3]) + 1, int(m[2]))
            month = MONTHS.index(m[7]) + 1
            end = date(year + (month < start.month), month, int(m[6]))
        except ValueError:
            continue
        if (
            DAYS[start.weekday()] == m[1]
            and DAYS[end.weekday()] == m[5]
            and (not m[4] or int(m[4]) == start.year)
            and (not m[8] or int(m[8]) == end.year)
            and 0 <= (end - start).days <= 14
            and ref <= end
            and start <= ref + timedelta(days=21)
        ):
            return start.isoformat(), end.isoformat()
    return None


def pages_of(html):
    block = re.search(r'"pageTexts"\s*:\s*(?=\[)', html)
    if not block:
        raise ValueError("Missing published page text")
    pages, _ = json.JSONDecoder().raw_decode(html, block.end())
    if not 1 <= len(pages) <= 250 or not all(
        isinstance(s, str) and len(s) < 50000 for s in pages
    ):
        raise ValueError("Invalid flyer text")
    return [" ".join(s.replace("\u00ad", "").split()) for s in pages]


# The regular amount and printed DKK/litre must independently corroborate
# one another. Restrict intervening words to known conditions, since columns
# in a flyer can be read out of order. Never use a price for a nearby item.
CURRENCY = r"\d{1,4}[.,](?:-|\d{2})"
PLUS = re.compile(
    rf"(?P<price>{CURRENCY}) Pr\. liter (?P<rate>{CURRENCY}) Gælder kun med føtex plus appen $",
    re.IGNORECASE,
)
DRINK = re.compile(
    r"\b(?P<name>Monster Energy|Red Bull|Faxe Kondi eller Pepsi Max sodavand|Coca-Cola sodavand|Faxe Kondi|Pepsi Max)"
    r" (?:(?P<count>\d{1,2})\s*[x×]\s*)?(?P<amount>\d+(?:[.,]\d+)?) (?P<unit>ml|cl|liter)\.? (?P<container>ds|fl)\. "
    r"(?P<conditions>(?:(?:Flere varianter|Original eller zero|Gælder kun lukkede forpakninger)\. )*)"
    rf"Ekskl\. embl\. Pr\. liter (?P<rate>{CURRENCY}) "
    r"(?:\d{6,12} FRIT VALG )?"
    r"(?P<cap>Max\. \d+ (?:rammer|stk\.?) til denne pris )?"
    rf"(?P<price>{CURRENCY})(?P<after> Max\. \d+ (?:rammer|stk\.?) til denne pris)?",
    re.IGNORECASE,
)


def cents(s):
    return int(Decimal(s.replace(",", ".").replace("-", "00")) * 100)


def consistent(price, rate, ml):
    return 0 < price < 100_000 and 0 < rate and abs(price * 1000 - rate * ml) * 2 <= ml


def drinks(text):
    for m in DRINK.finditer(text):
        count = int(m["count"] or 1)
        amount = (
            Decimal(m["amount"].replace(",", "."))
            * {"ml": 1, "cl": 10, "liter": 1000}[m["unit"].lower()]
        )
        ml = int(amount)
        price = cents(m["price"])
        if (
            amount != ml
            or not 1 <= count <= 48
            or not 150 <= ml <= 2000
            or not consistent(price, cents(m["rate"]), ml * count)
        ):
            continue
        sale = {
            "label": m["name"],
            "price": price,
            "count": count,
            "ml": ml,
            "container": "can" if m["container"].lower() == "ds" else "bottle",
            "conditions": m["conditions"].strip(),
        }
        cap = m["cap"] or m["after"]
        if cap and (limit := re.search(r"\d+", cap)):
            sale["limit"] = int(limit[0])
        before = text[max(0, m.start() - 110) : m.start()]
        if (
            (p := PLUS.search(before))
            and 0 < cents(p["price"]) < price
            and consistent(cents(p["price"]), cents(p["rate"]), count * ml)
        ):
            sale["plus"] = cents(p["price"])
        yield sale


def read_book(store, url, html, day):
    pages = pages_of(html)
    window = cover_window(pages[0], day)
    if not window:
        return None
    return {
        "store": store,
        "url": url,
        "day": day,
        "starts": window[0],
        "ends": window[1],
        "pages": len(pages),
        "ads": [
            {**ad, "page": n} for n, text in enumerate(pages, 1) for ad in drinks(text)
        ],
    }


def collect(client, store, day, cache=CACHE):
    dest = cache / (store + ".json")
    pause = cache / (store + ".retry")
    if (dest.exists() and dest.stat().st_mtime > time.time() - 20 * 3600) or (
        pause.exists() and float(pause.read_text()) > time.time()
    ):
        return

    def page(url):
        response = client.get(url, follow_redirects=False)
        if response.status_code in {403, 429, 503}:
            save(pause, str(retry_after(response)))
        response.raise_for_status()
        return response.text

    books = []
    for n, url in enumerate(linked_books(store, page(SITES[store][0]))):
        if n >= 3:
            break
        if n:
            time.sleep(8)
        book = read_book(store, url, page(url), day)
        if book:
            books.append(book)
    if not books:
        raise ValueError("No current dated weekly flyers")
    save(dest, books)


def verified_choices(book, ad):
    for review in CHOICES:
        if (
            all(review[key] == book[key] for key in ("store", "url", "starts", "ends"))
            and all(
                review[key] == ad.get(key)
                for key in ("page", "label", "price", "plus", "ml", "count")
            )
            and ad["container"] == "can"
            and "Flere varianter" in ad["conditions"]
        ):
            return review
    return None


def offer(book, ad, name):
    slug = fold(name).replace(" ", "-")
    count, ml = ad["count"], ad["ml"]
    row = {
        "store": book["store"],
        "id": f"{book['store']}-avis-{book['starts'].replace('-', '')}-{slug}",
        "name": name + " · " + (f"{count} × " if count > 1 else "") + f"{ml} ml",
        "source": "salling-flyer",
        "sourceDay": book["day"],
        "flyerLink": book["url"] + "?page=" + str(ad["page"]),
        "flyerPage": ad["page"],
        "price": ad["price"],
        "unit": "ml",
        "qty": ml * count,
        "pieces": count,
        "pieceSize": ml,
        "container": ad["container"],
        "starts": book["starts"],
        "ends": book["ends"],
        "codes": [],
        "h": [],
        "groupOffer": True,
        "sale": True,
        "flyer": True,
        "variants": True,
        "checkedRate": True,
    }
    if ad["container"] == "can" and ml < 1000:
        row.update(deposit=count * 100, depositSource="pant-a")
    if ad.get("limit"):
        row["limit"] = ad["limit"]
    return row


def attach_choices(rows, book, ad, review, generic):
    by_id = {i["id"]: i for i in rows if i["store"] == book["store"]}
    variants = []
    for choice in review["choices"]:
        name = choice["name"]
        regular = offer(book, ad, name)
        if choice.get("pictured"):
            regular["picturedVariant"] = name
        regular["listedVariant"] = name
        regular["choiceSource"] = review["evidence"]
        rows.append(regular)
        variants.append(regular)
        if not (member_id := choice.get("memberOffer")):
            continue
        member = by_id.get(member_id)
        if member:
            if not (
                member.get("member")
                and member.get("source") == "tilbudsugen"
                and member["price"] == ad["plus"]
                and all(
                    member.get(k) == regular[k]
                    for k in ("starts", "ends", "qty", "unit")
                )
            ):
                continue
            regular["image"] = member.get("image")
            regular["variantLink"] = member.get("link")
            member.update(
                {k: v for k, v in regular.items() if k not in {"id", "price"}}
            )
        else:
            member = {
                **regular,
                "id": member_id,
                "price": ad["plus"],
                "member": True,
            }
            rows.append(member)
        regular["memberOffer"] = {
            "id": member["id"],
            "price": member["price"],
            "program": "Føtex Plus",
        }
        member.update(
            memberProgram="Føtex Plus",
            publicOffer={"id": regular["id"], "price": regular["price"]},
        )
    ids = [r["id"] for r in variants]
    for row in [*variants, generic]:
        row["flyerChoices"] = ids


def attach_ad(items, upcoming, book, ad, day):
    dest = upcoming if book["starts"] > day else items
    regular = offer(book, ad, ad["label"])
    # The secondary export can give the preceding UTC date for a midnight
    # start. Prefer the actual printed Danish dates and preserve old links.
    earliest = (date.fromisoformat(book["starts"]) - timedelta(days=1)).isoformat()
    for rows in (items, upcoming):
        source = next(
            (
                r
                for r in rows
                if r["store"] == book["store"]
                and r["id"].startswith(book["store"] + "-avis-")
                and not r.get("member")
                and r.get("ends") == book["ends"]
                and r.get("starts") in {earliest, book["starts"]}
                and r["price"] == ad["price"]
                and r["qty"] == regular["qty"]
                and r["unit"] == "ml"
                and fold(r["name"].split(" · ")[0]) == fold(ad["label"])
            ),
            None,
        )
        if source:
            rows.remove(source)
            regular.update(name=source["name"], id=source["id"])
            if source.get("limit"):
                regular["limit"] = min(
                    source["limit"], ad.get("limit") or source["limit"]
                )
            break
    dest.append(regular)
    if review := verified_choices(book, ad):
        attach_choices(dest, book, ad, review, regular)


def attach(items, upcoming, day, cache=CACHE):
    for store in SITES:
        path = cache / (store + ".json")
        if not path.exists():
            continue
        for book in json.loads(path.read_bytes()):
            if (
                book["store"] != store
                or book["day"] > day
                or book["ends"] < day
                or urlparse(book["url"]).netloc != SITES[store][1]
            ):
                continue
            ads = book["ads"]
            for ad in ads:
                # Ambiguous repeats (e.g. two different Coca-Cola packs) are
                # left to the original source until we can separate them.
                if sum(x["label"] == ad["label"] for x in ads) == 1:
                    attach_ad(items, upcoming, book, ad, day)
