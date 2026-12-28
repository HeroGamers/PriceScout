"""Public membership offers. No accounts, personalised offers or checkout.

A card can cover many SKUs, even when the retailer includes a sales barcode
in its metadata. Identify the dated card, never a particular trade item.
"""

import json
import re
import time
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup
from pricescout_collectors.dk import coop

from products import measure, ore
from sources.cache import save
from sources.grocers import dkk, text
from sources.webshops import CACHE as STORES
from sources.webshops import cached, today

CACHE = STORES.parent / "members"
URLS = {
    "coop-member": "https://medlem.coop.dk/medlemsfordele/medlemstilbud/medlemstilbud/",
    "netto-plus": "https://netto.dk/netto-plus/",
}
MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "maj",
    "jun",
    "jul",
    "aug",
    "sep",
    "okt",
    "nov",
    "dec",
]
PERIOD = re.compile(r"(\d{1,2})\. ([a-z]{3})\.? [-–] (\d{1,2})\. ([a-z]{3})\.?")
IMAGE = "https://offercontentimagespro.blob.core.windows.net/offer-images/"
ASSETS = "https://digitalassets.sallinggroup.com/image/upload/"


def current_window(period, day):
    """The public Coop card omits the year. Require a short, current window."""
    match = PERIOD.fullmatch(period.strip().lower())
    if not match:
        return None
    now = date.fromisoformat(day)
    left, start, right, end = match.groups()
    if start not in MONTHS or end not in MONTHS:
        return None
    for year in (now.year - 1, now.year):
        first, last = MONTHS.index(start) + 1, MONTHS.index(end) + 1
        try:
            a = date(year, first, int(left))
            b = date(year + (last < first), last, int(right))
        except ValueError:
            continue
        if a <= now <= b and (b - a).days <= 35:
            return a.isoformat(), b.isoformat()
    return None


def offer(source, store, key, title, day, window, price, image):
    return {
        "id": f"{store}-member-{key}",
        "store": store,
        "source": source,
        "sourceDay": day,
        "name": title,
        "link": URLS[source],
        "image": image,
        "price": price,
        "codes": [],
        "h": [],
        "qty": 0,
        "unit": "",
        "starts": window[0],
        "ends": window[1],
        "sale": True,
        "member": True,
        "flyer": True,
        "groupOffer": True,
    }


def coop_cards(doc, day):
    for group in doc.select(".chain-wrapper"):
        logo = group.select_one("img.chain-logo[src]")
        chain = (
            re.fullmatch(
                r"/assets/images/chain/logo-([a-z0-9]+)\.png(?:\?.*)?", str(logo["src"])
            )
            if logo
            else None
        )
        if not chain or chain[1] not in coop.CHAINS:
            continue
        for card in group.select(".personal-offer-wrapper"):
            marker = card.select_one('a[data-offertype="2"][data-fancy-personal-offer]')
            period = card.select_one(".valid-period")
            buy = card.select_one(".buy-price")
            if not (marker and period and buy and period.contents and buy.contents):
                continue
            key = str(marker["data-fancy-personal-offer"])
            window = current_window(str(period.contents[0]), day)
            # Do not let the nested normal-price caption supply the price.
            major, minor = str(buy.contents[0]).strip(), text(buy.select_one("sup"))
            if (
                not window
                or not re.fullmatch(r"\d{4,12}", key)
                or not re.fullmatch(r"\d{1,4}", major)
                or not re.fullmatch(r"\d\d", minor)
            ):
                continue
            price = 100 * int(major) + int(minor)
            title = text(card.select_one(".offer-title"))
            size = text(card.select_one(".item-amount")).lstrip("-– ")
            per = text(card.select_one(".price-comparison"))
            if not price or not title.startswith("1 ") or not size:
                continue
            pic = card.select_one(".image-wrapper img[src]")
            image = (
                str(pic["src"])
                if pic and str(pic["src"]).startswith(IMAGE + key + "/")
                else None
            )
            row = offer("coop-member", chain[1], key, title, day, window, price, image)
            row["qty"], row["unit"] = measure(size)
            if count := re.fullmatch(r"([1-9]\d?) stk\.?", size, re.IGNORECASE):
                row["packCount"] = int(count[1])
            basis = {"g": "Kg-pris", "ml": "Literpris"}.get(row["unit"], "Stk-pris")
            number = row.get("packCount") or row["qty"] / 1000
            if number:
                rate = dkk(per.removeprefix(basis + " "))
                if not rate or abs(rate * number - price) > max(1, number):
                    continue
            else:
                row["variants"] = True
            yield row


def published(doc):
    # Decode the site's JSON strings as data. Never evaluate script text.
    prefix = "self.__next_f.push("
    marker = '"carouselName":"nettoMembershipOffers","offers":'
    for script in doc.select("script"):
        value = (script.string or "").strip()
        if not value.startswith(prefix) or "nettoMembershipOffers" not in value:
            continue
        raw, _ = json.JSONDecoder().raw_decode(value[len(prefix) :])
        if (
            not isinstance(raw, list)
            or len(raw) != 2
            or raw[0] != 1
            or not isinstance(raw[1], str)
        ):
            continue
        _, found, body = raw[1].partition(marker)
        if found:
            records, _ = json.JSONDecoder().raw_decode(body)
            if isinstance(records, list) and len(records) <= 50:
                yield from records


def netto_cards(doc, day):
    visible = set()
    for box in doc.select("li"):
        if "Kun med Netto+ appen" not in text(box):
            continue
        title = text(box.select_one("a.link-cover h5"))
        spans = box.select("a.link-cover p")
        if len(spans) != 3 or not title:
            continue
        raw = text(spans[1]).replace(" ", "")
        if m := re.fullmatch(r"(\d{1,4})[.,](-|\d\d)", raw):
            visible.add((title, int(m[1]) * 100 + int(m[2].replace("-", "0"))))
    for obj in published(doc):
        if (
            not isinstance(obj, dict)
            or obj.get("currency") != "DKK"
            or obj.get("brand") != "netto"
            or obj.get("country") != "dk"
            or obj.get("membershipOffer") is not True
            or obj.get("personalizedOffer") is not False
            or obj.get("offerState") != "active"
            or obj.get("hidePrice") is not False
            or obj.get("promotedUOM") != "EA"
            or obj.get("packageDealId")
            or obj.get("priceText")
            or obj.get("specialOffer")
            or obj.get("type") != "mixedbuy"
            or not re.fullmatch(r"A\d{6,12}-\d{6,14}-\d{5,14}", obj.get("id") or "")
        ):
            continue
        name = " ".join(obj["title"].split())
        price = ore(obj["price"])
        if price <= 0 or (name, price) not in visible:
            continue
        start = datetime.fromisoformat(obj["startTime"])
        end = datetime.fromisoformat(obj["endTime"])
        # These cards cover complete retail days, with overnight boundaries.
        if start.hour not in (0, 1, 2) or end.hour not in (23, 0, 1, 2):
            continue
        last = end.date() - timedelta(days=int(end.hour < 3))
        if (
            not start.date() <= date.fromisoformat(day) <= last
            or (last - start.date()).days > 35
        ):
            continue
        desc = " ".join((obj.get("description") or "").split())
        image = obj.get("offerImage") or ""
        row = offer(
            "netto-plus",
            "netto",
            obj["id"],
            name + " · " + desc,
            day,
            (start.date().isoformat(), last.isoformat()),
            price,
            image if image.startswith(ASSETS) else None,
        )
        row["qty"], row["unit"] = measure(desc)
        if row["qty"]:
            prefix = "Pr. liter " if row["unit"] == "ml" else "Pr. kg "
            rate = dkk((obj.get("unitPriceText") or "").removeprefix(prefix))
            if not rate or abs(rate - price * 1000 / row["qty"]) > 1:
                continue
        row["variants"] = True
        yield row


def parse(source, html, day):
    doc = BeautifulSoup(html, "html.parser")
    result = {}
    for row in (coop_cards if source == "coop-member" else netto_cards)(doc, day):
        if row["id"] in result and row != result[row["id"]]:
            raise ValueError("Conflicting public offer cards")
        result[row["id"]] = row
    return list(result.values())


def collect(client, source, cache=CACHE):
    pause = cache / (source + ".pause")
    target = cache / (source + ".json")
    if cached(target) or (pause.exists() and float(pause.read_text()) > time.time()):
        return
    response = client.get(URLS[source])
    if response.status_code in {403, 429}:
        save(pause, str(time.time() + 48 * 3600))
    response.raise_for_status()
    rows = parse(source, response.content, today())
    if not rows:
        raise ValueError("No current public membership offers")
    save(target, rows)


def attach(items, stores, dates, day, cache=CACHE):
    for source in URLS:
        path = cache / (source + ".json")
        if not path.exists():
            continue
        for row in json.loads(path.read_bytes()):
            key = row["store"]
            if (
                row["starts"] <= day <= row["ends"]
                and row["sourceDay"] == day
                and row.get("member")
            ):
                stores.setdefault(key, coop.CHAINS.get(key, "Netto"))
                dates.setdefault(key, day)
                items.append(row)
