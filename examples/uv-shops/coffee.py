"""Copy this file outside PriceScout and adapt the parser to your own shop."""

from bs4 import BeautifulSoup
from pricescout_collectors import HtmlOffers, Offer

PRICESCOUT_API = 1
URL = "https://example.org/offers"


def parse(store, html, day):
    for card in BeautifulSoup(html, "html.parser").select("[data-sku][data-ore]"):
        yield Offer(
            id=f"{store}-{card['data-sku']}",
            store=store,
            name=card.get_text(" ", strip=True),
            price=int(str(card["data-ore"])),
            observed=day,
            link=URL,
            domain="groceries",
        )


shop = HtmlOffers(
    "localshop",
    "Local Shop",
    URL,
    parse,
    provider="localshop",
    domains=("groceries",),
    channels=("physical",),
)
COLLECTORS = {shop.id: shop}
