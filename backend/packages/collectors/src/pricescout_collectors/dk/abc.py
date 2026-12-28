"""ABC Lavpris public front-page offers embedded in Astro properties."""

import json
from datetime import date

from bs4 import BeautifulSoup

from ..base import Offer
from .domains import domain


def parse(store, html, day):
    nodes = BeautifulSoup(html, "html.parser").select("astro-island[props]")
    for node in nodes:
        props = json.loads(str(node["props"]))
        if "offers" not in props:
            continue
        for _, offer in props["offers"][1]:
            if not offer.get("listItem"):
                continue
            item = offer["listItem"][1]
            end = date.fromisoformat(item["validTo"][1][:10])
            p = round(item["price"][1] * 100)
            if day <= end and p > 0:
                title = item["heading"][1]
                yield Offer(
                    id=item["offerId"][1],
                    store=store,
                    observed=day,
                    domain=domain(title),
                    name=title + " · Se pakning på tilbudsbilledet",
                    price=p,
                    image=item["largeImageUrl"][1],
                    link=item["largeImageUrl"][1],
                    ends=end,
                )
