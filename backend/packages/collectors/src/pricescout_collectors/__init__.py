"""Built-in PriceScout collectors, usable without a server or database."""

from .base import Collector, HtmlOffers, Offer
from .dk import abc, coop
from .selection import Selection

__all__ = ["COLLECTORS", "Collector", "HtmlOffers", "Offer", "Selection"]

COLLECTORS: dict[str, Collector] = {
    c.id: c
    for c in [
        *(
            HtmlOffers(
                store,
                label,
                coop.home(store),
                coop.parse,
                provider="coop",
                domains=("groceries",),
                channels=("physical",),
            )
            for store, label in coop.CHAINS.items()
        ),
        HtmlOffers(
            "abc",
            "ABC Lavpris",
            "https://www.abc-lavpris.dk/",
            abc.parse,
            max_age_days=None,
            provider="abc",
            domains=("groceries",),
            channels=("physical",),
        ),
    ]
}
