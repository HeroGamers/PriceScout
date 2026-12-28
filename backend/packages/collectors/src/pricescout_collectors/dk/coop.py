"""Public front-page offers from Coop Denmark's retail chains."""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..base import Offer
from .domains import domain

CHAINS = {
    "kvickly": "Kvickly",
    "brugsen": "Brugsen",
    "superbrugsen": "SuperBrugsen",
    "365discount": "365discount",
}


def home(store):
    return f"https://{store}.coop.dk/"


def parse(store, html, day):
    seen = set()
    for card in BeautifulSoup(html, "html.parser").select(".offer-wrapper .offer"):
        a = card.select_one("a.image-wrapper")
        price = card.select_one(".price")
        if not a or not price:
            continue
        url = urljoin(home(store), str(a["href"]))
        m = re.search(r"view_id=(\d+)", url)
        if not m or m[1] in seen:
            continue
        seen.add(m[1])
        minor = price.select_one(".superscript")
        p = int(str(price.contents[0]).strip()) * 100 + (
            int(minor.text) if minor else 0
        )
        name = card.select_one(".header b")
        info = card.select_one(".info-text")
        img = card.select_one("img")
        if not name or not p:
            continue
        desc = info.get_text(" ", strip=True) if info else ""
        cap = re.search(r"Maks\. (\d+) ", desc)
        title = name.get_text(strip=True).strip("*")
        yield Offer(
            id=store + "-" + m[1],
            store=store,
            domain=domain(title),
            name=title + " · " + desc,
            price=p,
            observed=day,
            link=url,
            image=urljoin(home(store), str(img["data-src"]))
            if img and img.get("data-src")
            else None,
            limit=int(cap[1]) if cap else None,
        )
