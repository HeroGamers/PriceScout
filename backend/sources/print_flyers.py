"""Extract metric prices from public retailer PDFs. Discard files and temporary URLs."""

import json
import os
import re
import shutil
import subprocess
import time
from datetime import date, datetime, timedelta
from hashlib import sha256
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from pricescout_collectors.dk import coop

from paths import DATA
from products import fold, measure
from sources.cache import retry_after, save
from sources.salling_flyers import cents, confirm_member, consistent, cover_window

CACHE = DATA / "print-flyers"
SITES = {
    key: f"https://{key}.coop.dk/avis-pdf/"
    for key in ("kvickly", "superbrugsen", "brugsen")
}
SITES["netto"] = "https://netto.dk/netto-avisen/"
SITES["365discount"] = "https://365discount.coop.dk/365avisen-pdf/"
ZONE = ZoneInfo("Europe/Copenhagen")


def publication(store, html, day):
    if store != "netto":
        # Incito (interactive) publications use a separate ID space.
        document = BeautifulSoup(html, "html.parser")
        wrapper = document.select_one(".shopgun-wrapper[data-publication-id]")
        edition = str(wrapper["data-publication-id"]) if wrapper else ""
        if re.fullmatch(r"[\w-]{5,32}", edition):
            return edition, cover_window(document.get_text(" ", strip=True), day)
    else:
        text = html.replace('\\"', '"')
        _, _, payload = text.partition('"leaflets":')
        for book in json.JSONDecoder().raw_decode(payload)[0]:
            info = book["catalog"]
            dates = [
                datetime.fromisoformat(info[k]).astimezone(ZONE).date().isoformat()
                for k in ("run_from", "run_till")
            ]
            if (
                info.get("all_stores")
                and dates[0] <= day <= dates[1]
                and re.fullmatch(r"[\w-]{5,32}", info["id"])
            ):
                return info["id"], dates
    raise ValueError("No current edition")


RATE = re.compile(
    r"(?<![\d,.-])(\d+(?:,\d+)?)\s*(ml|cl|liter|kg|g)\.?(?:\s*\+\s*pant\.?)?\s*(?:pr\.\s*)?(kg-?pris|literpris|kg|liter)\s*(\d{1,4},\d\d)",
    re.IGNORECASE,
)
PRICE = re.compile(r"(?<![\d.,])(\d{1,4})[.,]\s*-(?!\d)")
RESTRICTED = re.compile(
    r"medlem|kupon|kun (?:med|fra)|gælder kun|mandag|tirsdag|onsdag|torsdag|fredag|lørdag|søndag|netto\+",
    re.IGNORECASE,
)


def parse(text, store, day, dates=None):
    pages = text.replace("\xad", "").replace("\b", " ").split("\f")
    if dates is None:
        cover = re.sub(r"(?i)gælder (?!fra )", "gælder fra ", pages[0][:300])
        dates = cover_window(cover, day)
    if not dates:
        raise ValueError("Missing printed dates")
    start, end = dates
    rows = {}
    for number, page in enumerate(pages, 1):
        if RESTRICTED.search(page):
            continue
        prices = {int(p) * 100 for p in PRICE.findall(page)}
        for m in RATE.finditer(page):
            prefix = page[: m.start()].rstrip()
            if re.search(r"[\d–-]$|\d\s*[x×]$", prefix):
                continue
            qty, unit = measure(m[1] + " " + m[2])
            if not qty or (unit == "g") != m[3].lower().startswith("kg"):
                continue
            valid = [p for p in prices if consistent(p, cents(m[4]), qty)]
            if len(valid) != 1:
                continue
            # A title must end immediately before a size or a known qualifier.
            prefix = re.sub(
                r"(?i)(?:\s*(?:Dybfrost|Flere\s*varianter)\.)+$", "", prefix
            )
            parts = []
            for line in reversed(prefix.splitlines()):
                line = line.strip()
                if (
                    not re.fullmatch(r"[\wæøåÆØÅ &,/'’-]+", line)
                    or line.isupper()
                    or line[0].isdigit()
                ):
                    break
                parts.insert(0, line)
                if len(parts) > 4:
                    break
            title = (
                " ".join(parts).replace("- ", "").removeprefix("Ikke egnet til børn ")
            )
            if (
                not 4 <= len(title) <= 66
                or not title[0].isupper()
                or len(parts) > 4
                or re.search(r"(?i)^(eller|pr |kg|stk)|maks|spar|ved køb", title)
            ):
                continue
            if store == "netto":
                title = re.sub(r"(?<=[a-zæøå])(?=[A-ZÆØÅ])", " ", title)
            context = page[m.end() : m.end() + 110]
            cap = re.match(r"\s*Ma(?:ks|x)\.\s*(\d+)\s*stk", context, re.IGNORECASE)
            key = fold(title), qty, unit, valid[0]
            rows[key] = {
                "title": title,
                "qty": qty,
                "unit": unit,
                "price": valid[0],
                "page": number,
                "limit": int(cap[1]) if cap else None,
            }
    return {
        "store": store,
        "day": day,
        "starts": start,
        "ends": end,
        "offers": list(rows.values()),
    }


def collect(client, store, day, cache=CACHE):
    dest = cache / (store + ".json")
    pause = cache / (store + ".pause")
    if pause.exists() and float(pause.read_text()) > time.time():
        raise ValueError("Flyer download paused")
    if dest.exists() and time.time() - dest.stat().st_mtime < 20 * 3600:
        return

    def fetch(url, limit):
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.status_code in {403, 429, 503}:
                save(pause, str(retry_after(response)))
            if response.status_code != 200:
                raise ValueError(f"Flyer HTTP {response.status_code}")
            buf = bytearray()
            for chunk in response.iter_bytes():
                if len(buf) + len(chunk) > limit:
                    raise ValueError("Oversized publication")
                buf.extend(chunk)
            return bytes(buf)

    edition, dates = publication(store, fetch(SITES[store], 2_000_000).decode(), day)
    if dates:
        # Keep the retailer's published dates even if the PDF is unavailable.
        save(
            cache / "dates" / (store + ".json"),
            {"edition": edition, "starts": dates[0], "ends": dates[1]},
        )
    if dest.exists():
        previous = json.loads(dest.read_bytes())
        if previous["edition"] == edition and previous["ends"] >= day:
            return
    binary = shutil.which(os.environ.get("PDFTOTEXT", "pdftotext")) or shutil.which(
        str(cache.parent / "bin/pdftotext")
    )
    if not binary:
        raise ValueError("Install Poppler pdftotext for printed flyers")

    time.sleep(3)
    response = fetch(
        "https://squid-api.tjek.com/v2/catalogs/" + edition + "/download", 8192
    )
    url = json.loads(response)["pdf_url"]
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "sgn-prd-assets.s3.eu-west-1.amazonaws.com"
        or not parsed.path.startswith("/uploads/")
    ):
        raise ValueError("Unexpected PDF host")
    pdf = fetch(url, 105_000_000)
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("Expected PDF")
    try:
        job = subprocess.run(
            [binary, "-raw", "-l", "100", "-", "-"],
            input=pdf,
            capture_output=True,
            timeout=40,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Cannot read PDF") from error
    book = parse(job.stdout.decode(), store, day, dates if store == "netto" else None)
    if dates and (book["starts"], book["ends"]) != tuple(dates):
        raise ValueError("Flyer cover and landing page disagree")
    if not book["offers"]:
        raise ValueError("No verifiable printed prices")
    save(dest, dict(book, edition=edition))


def windows(cache=CACHE):
    result = {}
    for store in SITES:
        path = cache / "dates" / (store + ".json")
        if not path.exists():
            path = cache / (store + ".json")
        if path.exists():
            book = json.loads(path.read_bytes())
            result[store, book["edition"]] = (book["starts"], book["ends"])
    return result


def key(title):
    return fold(title.partition(" · ")[0]).replace(" ", "")


def standalone_id(book, label, ad, existing):
    # Netto often loses spaces in PDF text. Use only as confirmation.
    store = book["store"]
    if store == "netto" or any(
        r["price"] == ad["price"]
        and (label in key(r["name"]) or key(r["name"]) in label)
        for r in existing
    ):
        return None
    fingerprint = f"{book['edition']}|{label}|{ad['qty']}|{ad['unit']}|{ad['price']}"
    return store + "-print-" + sha256(fingerprint.encode()).hexdigest()[:16]


def attach(items, upcoming, chains, dates, day, cache=CACHE):
    for store, url in SITES.items():
        path = cache / (store + ".json")
        if not path.exists():
            continue
        book = json.loads(path.read_bytes())
        if book["store"] != store or book["ends"] < day or book["day"] > day:
            continue
        target = upcoming if book["starts"] > day else items
        existing = [r for r in target if r["store"] == store and r.get("sale")]
        for ad in book["offers"]:
            title = ad["title"]
            label = key(title)
            matches = [r for r in existing if key(r["name"]) == label]
            proof = {
                "flyerLink": url,
                "flyerPage": ad["page"],
                "edition": book["edition"],
            }
            if matches:
                # A UTC midnight conversion in a secondary index may put
                # Saturday on a Sunday flyer. Only narrow a published window.
                yesterday = (
                    date.fromisoformat(book["starts"]) - timedelta(days=1)
                ).isoformat()
                for r in matches:
                    if (
                        r.get("flyer")
                        and (
                            r.get("starts") == book["starts"]
                            or (
                                r.get("source") != "etilbudsavis"
                                and r.get("starts") == yesterday
                            )
                        )
                        and r.get("ends") == book["ends"]
                        and not r.get("member")
                        and not r.get("fromPrice")
                        and all(r[k] == ad[k] for k in ("price", "qty", "unit"))
                    ):
                        # Preserve a standalone print listing's ID when the new
                        # weekly feed confirms it. Never break a linked price.
                        if (
                            len(matches) == 1
                            and r.get("source") == "etilbudsavis"
                            and r["id"].startswith(store + "-eta-")
                            and not r.get("memberOffer")
                        ):
                            prior = (
                                x for x in existing if x.get("source") != "etilbudsavis"
                            )
                            r["id"] = standalone_id(book, label, ad, prior) or r["id"]
                        r.update(printEvidence=proof, starts=book["starts"])
                        if store != "netto":
                            r["alsoFrom"] = r.get("source") or "hverdag"
                            r["source"] = "print-flyer"
                            r["sourceDay"] = book["day"]
                        if not r.get("flyerLink"):
                            r.update(proof)
                        if ad["limit"] and not r.get("limit"):
                            r["limit"] = ad["limit"]
                            confirm_member(matches, r, ad)
                continue
            uid = standalone_id(book, label, ad, existing)
            if not uid:
                continue
            row = {
                "store": store,
                "source": "print-flyer",
                "sourceDay": book["day"],
                "id": uid,
                "name": f"{title} · {ad['qty']:g} {ad['unit']}",
                "price": ad["price"],
                "qty": ad["qty"],
                "unit": ad["unit"],
                "flyer": True,
                "sale": True,
                "groupOffer": True,
                "machineRead": True,
                "variants": True,
                "starts": book["starts"],
                "ends": book["ends"],
                "codes": [],
                "h": [],
                "limit": ad["limit"],
                **proof,
            }
            chains.setdefault(store, coop.CHAINS[store])
            dates[store] = max(dates.get(store, ""), book["day"])
            target.append(row)
            existing.append(row)
