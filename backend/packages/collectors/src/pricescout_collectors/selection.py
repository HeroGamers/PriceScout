"""Source selection and per-offer eligibility are separate decisions."""

from collections.abc import Iterable
from dataclasses import dataclass

from .base import Collector, Offer


@dataclass(frozen=True, slots=True)
class Selection:
    market: str | None = None
    retailer: str | None = None
    provider: str | None = None
    domains: tuple[str, ...] = ()
    channel: str | None = None
    capability: str | None = None

    def matches(self, source: Collector) -> bool:
        return (
            (not self.market or self.market.upper() == source.market)
            and (not self.retailer or self.retailer == source.retailer)
            and (not self.provider or self.provider == source.provider)
            and (not self.domains or not set(self.domains).isdisjoint(source.domains))
            and (not self.channel or self.channel in source.channels)
            and (not self.capability or self.capability in source.capabilities)
        )

    def sources(self, registry: Iterable[Collector]) -> list[Collector]:
        return [c for c in registry if self.matches(c)]

    def accepts(self, offer: Offer) -> bool:
        return not self.domains or offer.domain in self.domains
