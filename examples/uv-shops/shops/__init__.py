"""Example package using a parser from another file."""

from pricescout_collectors import HtmlOffers

from .parser import parse

PRICESCOUT_API = 1
shop = HtmlOffers(
    "localtea",
    "Local Tea",
    "https://example.org/tea",
    parse,
    provider="localtea",
    domains=("groceries",),
    channels=("online",),
)
COLLECTORS = {shop.id: shop}
