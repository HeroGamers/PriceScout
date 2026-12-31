"""Published weekly grocery flyers. Read one landing page and up to three editions.

Read the cover dates and printed offers, then discard the page text. Only
validated offer facts and references to the retailer's own pages are cached.
There is no app login, customer identifier or per-product network request.
"""

import json
import re
import time
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from paths import DATA, SHARED
from products import fold
from sources.cache import retry_after, save

CACHE = DATA / "salling-flyers"
CHOICES = json.loads((SHARED / "dk-flyer-choices.json").read_bytes())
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


# The text reader sometimes interleaves columns. Accept a complete, contiguous
# block with a bounded title, one fixed pack size and a matching unit price.
# In particular, "Pr. kg max." is not an exact unit price for a range.
METRIC = re.compile(
    r"(?<![\w/.,-])(?:(?P<count>[1-9]\d?)\s*[x×]\s*)?"
    r"(?P<amount>\d{1,5}(?:[.,]\d{1,3})?) (?P<unit>g|kg|ml|cl|liter)\. "
    r"(?P<terms>(?:(?![0-9]|Pr\. (?:kg|liter)).){0,92}?)"
    rf"Pr\. (?P<basis>kg|liter) (?P<rate>{CURRENCY}) "
    r"(?:\d{6,12} )?(?:(?:FRIT VALG|Pr\. (?:pose|pakke|flaske|stk|bakke|dåse|kasse|bæger)\.) )?"
    r"(?P<cap>Max\. \d+ \w+\.? til denne pris )?"
    rf"(?P<price>{CURRENCY})(?P<after> Max\. \d+ \w+\.? til denne pris)?(?= |$)",
    re.IGNORECASE,
)
BOUNDARY = re.compile(
    rf"\b(?:{CURRENCY}|\d{{6,12}}|til denne pris|plus appen|\d+ (?:kg|g|liter|ml|cl)) ",
    re.IGNORECASE,
)
APP = re.compile(
    rf"(?P<price>{CURRENCY}) Pr\. (?P<basis>kg|liter) (?:max\. )?(?P<rate>{CURRENCY}) Gælder kun med føtex plus appen",
    re.IGNORECASE,
)
RESTRICTED = re.compile(
    r"\b(?:plus|appen|medlem\w*|ved køb|v/merkøb|max|kun|fra|pr\.|priser?|spar|tilbud|"
    r"\w+dag\w*|gælder|bestil|afhent\w*|op til|udvalgte|frit valg|nye? år|årets|xxl)\b",
    re.IGNORECASE,
)
FACTORS = {"kg": 1000, "g": 1, "liter": 1000, "cl": 10, "ml": 1}


def metric_ads(text, store):
    matches = []
    for m in METRIC.finditer(text):
        # A long prefix is usually ad copy. Do not truncate to its last few
        # words, which might drop an important qualifier such as "alkoholfri".
        prefix = text[: m.start()]
        title = BOUNDARY.split(prefix)[-1].strip()
        terms = m["terms"].strip()
        if (
            not 3 <= len(title) <= 74
            or not title[0].isupper()
            or not re.fullmatch(r"[\w ’'&/,–-]+", title)
            or RESTRICTED.search(title + " " + terms)
            or re.search(r"\d+(?:[.,]\d+)?(?: ?- ?| ?[x×] ?)$", title)
            or title.endswith((" -", "/", " eller"))
            or re.search(r"\b(?:ds|fl)\.", terms, re.IGNORECASE)
            and not re.search(r"Ekskl\. embl\.", terms, re.IGNORECASE)
        ):
            continue
        printed = m["unit"].lower()
        unit = "g" if printed in ("kg", "g") else "ml"
        count = int(m["count"] or 1)
        size = Decimal(m["amount"].replace(",", ".")) * FACTORS[printed]
        qty = int(size) * count
        price = cents(m["price"])
        if (
            size != int(size)
            or not 1 <= qty <= 50000
            or count > 48
            or (m["basis"].lower() == "kg") != (unit == "g")
            or not consistent(price, cents(m["rate"]), qty)
        ):
            continue
        sale = {
            "label": title,
            "price": price,
            "unit": unit,
            "qty": qty,
            "count": count,
            "conditions": terms,
            "rate": cents(m["rate"]),
        }
        if unit == "ml":
            sale["ml"] = int(size)
            if terms.lower().startswith(("ds.", "fl.")):
                sale["container"] = (
                    "can" if terms.lower().startswith("ds.") else "bottle"
                )
        if cap := m["cap"] or m["after"]:
            sale["limit"] = int(cap.split()[1])
        matches.append((m.start() - len(title) - 1, m.end(), sale))
    by_position: dict[int, list[tuple[int, int]]] = {}
    if store == "fotex":
        for app in APP.finditer(text):
            value = cents(app["price"])
            # The Plus badge can precede or follow an offer. Check both
            # neighbours, reject ties and never guess from proximity alone.
            adjacent = [
                start
                for start, end, ad in matches
                if (start == app.end() + 1 or end + 1 == app.start())
                and (app["basis"].lower() == "kg") == (ad["unit"] == "g")
                and 0 < value < ad["price"]
                and consistent(value, cents(app["rate"]), ad["qty"])
            ]
            if len(adjacent) == 1:
                candidate = adjacent[0]
                by_position.setdefault(candidate, []).append(
                    (value, cents(app["rate"]))
                )
    for start, _, ad in matches:
        badges = by_position.get(start, [])
        if len(badges) == 1:
            ad["plus"], ad["plusRate"] = badges[0]
        yield ad


def page_ads(text, store):
    # Keep the more specific beverage rules for cans, capped packs and the
    # manually reviewed variant list. Never emit both parses of one offer.
    known = list(drinks(text))
    yield from known
    for ad in metric_ads(text, store):
        if not any(
            ad["label"].endswith(d["label"])
            and ad["price"] == d["price"]
            and ad["qty"] == d["count"] * d["ml"]
            for d in known
        ):
            yield ad


def read_book(store, url, html, day):
    pages = pages_of(html)
    window = cover_window(pages[0], day)
    if not window:
        return None
    restrictions = []
    cover = pages[0].casefold()
    if store == "fotex":
        if "gælder ikke føtex go og føtex city." in cover:
            restrictions.append("Gælder ikke i føtex Go eller føtex City.")
        if "ikke alle varer føres i føtex food." in cover:
            restrictions.append("Begrænset udvalg i føtex food.")
    return {
        "store": store,
        "storeNotice": " ".join(restrictions),
        "url": url,
        "day": day,
        "starts": window[0],
        "ends": window[1],
        "pages": len(pages),
        "ads": [
            {**ad, "page": n}
            for n, text in enumerate(pages, 1)
            for ad in page_ads(text, store)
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
            and ad.get("container") == "can"
            and "Flere varianter" in ad["conditions"]
        ):
            return review
    return None


def offer(book, ad, name):
    slug = fold(name).replace(" ", "-")
    count = ad["count"]
    unit = ad.get("unit", "ml")
    qty = ad["qty"] if "qty" in ad else count * ad["ml"]
    size = qty // count
    extra = " " + ad["conditions"] if "rate" in ad and ad["conditions"] else ""
    row = {
        "store": book["store"],
        "id": f"{book['store']}-avis-{book['starts'].replace('-', '')}-{slug}",
        "name": name
        + " · "
        + (f"{count} × " if count > 1 else "")
        + f"{size} {unit}"
        + extra,
        "source": "salling-flyer",
        "sourceDay": book["day"],
        "flyerLink": book["url"] + "?page=" + str(ad["page"]),
        "flyerPage": ad["page"],
        "price": ad["price"],
        "unit": unit,
        "qty": qty,
        "starts": book["starts"],
        "ends": book["ends"],
        "codes": [],
        "h": [],
        "groupOffer": True,
        "sale": True,
        "flyer": True,
        "checkedRate": True,
    }
    if book.get("storeNotice"):
        row["storeNotice"] = book["storeNotice"]
    if "rate" in ad:
        row["printedRate"] = ad["rate"]
    else:
        row["variants"] = True
    if unit == "g" and count > 1:
        row.update(packCount=count, reportedUnitG=size)
    elif count > 1 or ad.get("container"):
        row.update(pieces=count, pieceSize=size)
    if ad.get("container"):
        row["container"] = ad["container"]
    if ad.get("container") == "can" and size < 1000:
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


def pair_plus(rows, regular, ad):
    amount = ad["plus"]
    # Reuse an indexed member option only with a unique, matching title,
    # package and date. A multi-variant deal always keeps its generic price.
    title = fold(regular["name"].split(" · ")[0])
    candidates = [
        r
        for r in rows
        if r.get("member")
        and r.get("source") == "tilbudsugen"
        and all(
            r.get(k) == regular[k] for k in ("store", "starts", "ends", "qty", "unit")
        )
        and r["price"] == amount
        and (fold(r["name"].split(" · ")[0]) + " ").startswith(title + " ")
        and f"-1_{regular['flyerPage']}_" in r.get("image", "")
    ]
    if len(candidates) == 1:
        member = candidates[0]
        member.update(flyerPage=regular["flyerPage"], flyerLink=regular["flyerLink"])
    else:
        member = {
            **regular,
            "id": regular["id"] + "-plus",
            "member": True,
            "price": amount,
        }
        member["name"] = re.split(
            r" Pr\. (?:kg|liter) ", regular["name"], maxsplit=1, flags=re.IGNORECASE
        )[0].strip()
        rows.append(member)
    if regular.get("storeNotice"):
        member["storeNotice"] = regular["storeNotice"]
    if "plusRate" in ad:
        member.update(checkedRate=True, printedRate=ad["plusRate"])
    regular["memberOffer"] = {
        "id": member["id"],
        "price": amount,
        "program": "Føtex Plus",
    }
    member.update(
        memberProgram="Føtex Plus",
        publicOffer={"id": regular["id"], "price": regular["price"]},
    )


def same_label(name, label):
    title, _, description = name.partition(" · ")
    # A qualifier can be a heading in the newspaper or in the description
    # of the secondary feed. Require the qualifier in both representations.
    if (
        label.casefold().startswith("alkoholfri ")
        and "alkoholfri" in fold(description).split()
    ):
        label = label.split(" ", 1)[1]
    return fold(title).replace(" ", "") == fold(label).replace(" ", "")


def compatible_offer(row, regular, ad):
    if row.get("memberOffer") and row["memberOffer"]["price"] != ad.get("plus"):
        return False
    if row.get("source") == "etilbudsavis":
        # Direct dates are already local. Equal total volumes can also be
        # different cases, with different deposits and purchase limits.
        return (
            all(row[k] == regular[k] for k in ("starts", "qty", "unit"))
            and row.get("packCount", 1) == ad["count"]
            and not (
                row.get("limit") and ad.get("limit") and row["limit"] != ad["limit"]
            )
        )
    return not row["qty"] or (
        row["qty"] == regular["qty"] and row["unit"] == regular["unit"]
    )


def confirm_member(rows, regular, ad):
    """Keep the purchase cap on a pair. Only a printed Plus price confirms its pack."""
    if not (offer := regular.get("memberOffer")):
        return
    for member in rows:
        if (
            member["id"] != offer["id"]
            or member.get("publicOffer", {}).get("id") != regular["id"]
        ):
            continue
        if regular.get("limit"):
            member.setdefault("limit", regular["limit"])
        if ad.get("plus") != member["price"]:
            return
        for key in (
            "flyerLink",
            "flyerPage",
            "container",
            "pieces",
            "pieceSize",
            "deposit",
            "depositSource",
            "storeNotice",
        ):
            if key in regular:
                member[key] = regular[key]
        if "plusRate" in ad:
            member.update(checkedRate=True, printedRate=ad["plusRate"])
        return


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
                and compatible_offer(r, regular, ad)
                and same_label(r["name"], ad["label"])
            ),
            None,
        )
        if source:
            rows.remove(source)
            regular["id"] = source["id"]
            if source.get("source") == "etilbudsavis":
                for key in (
                    "memberOffer",
                    "packCount",
                    "limited",
                    "variableWeight",
                    "variants",
                    "over",
                ):
                    if key in source:
                        regular[key] = source[key]
            if source["qty"]:
                regular["name"] = source["name"]
            if source.get("limit"):
                regular["limit"] = min(
                    source["limit"], ad.get("limit") or source["limit"]
                )
            confirm_member(rows, regular, ad)
            break
    dest.append(regular)
    if review := verified_choices(book, ad):
        attach_choices(dest, book, ad, review, regular)
    elif ad.get("plus") and book["store"] == "fotex" and not regular.get("memberOffer"):
        pair_plus(dest, regular, ad)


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
                if sum(fold(x["label"]) == fold(ad["label"]) for x in ads) == 1:
                    attach_ad(items, upcoming, book, ad, day)
