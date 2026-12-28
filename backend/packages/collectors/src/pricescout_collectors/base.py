"""Public contract for collectors. Storage and catalogue enrichment live downstream."""

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx

from .cache import retry_after, save


@dataclass(frozen=True, slots=True)
class Offer:
    id: str
    store: str
    name: str
    price: int  # minor units, excluding refundable deposit
    observed: date
    link: str
    currency: str = "DKK"
    image: str | None = None
    limit: int | None = None
    ends: date | None = None
    domain: str | None = None

    def __post_init__(self):
        if (
            not self.id
            or not self.name.strip()
            or type(self.price) is not int
            or self.price <= 0
        ):
            raise ValueError("Invalid offer identity or price")
        if self.limit is not None and self.limit < 1:
            raise ValueError("Invalid purchase limit")
        if self.ends and self.ends < self.observed:
            raise ValueError("Offer expired before observation")
        for url in (self.link, self.image):
            if url is not None and not url.startswith(("https://", "http://")):
                raise ValueError("Expected HTTP(S) offer URL")


class Collector(Protocol):
    @property
    def id(self) -> str: ...
    @property
    def label(self) -> str: ...
    @property
    def market(self) -> str: ...
    @property
    def retailer(self) -> str: ...
    @property
    def provider(self) -> str: ...
    @property
    def domains(self) -> tuple[str, ...]: ...
    @property
    def channels(self) -> tuple[str, ...]: ...
    @property
    def timezone(self) -> str: ...
    @property
    def capabilities(self) -> tuple[str, ...]: ...
    def collect(self, client: httpx.Client, cache: Path, day: date) -> list[Offer]: ...
    def cached(self, cache: Path, day: date) -> list[Offer]: ...


@dataclass(frozen=True, slots=True)
class HtmlOffers:
    store: str
    label: str
    url: str
    parser: Callable[[str, str, date], Iterable[Offer]]
    max_age_days: int | None = 1
    market: str = "DK"
    timezone: str = "Europe/Copenhagen"
    capabilities: tuple[str, ...] = ("offers",)

    provider: str = ""
    domains: tuple[str, ...] = ()
    channels: tuple[str, ...] = ()

    @property
    def retailer(self) -> str:
        return self.store

    @property
    def id(self):
        return f"{self.market.lower()}.{self.store}"

    def parse(self, html: str, observed: date) -> list[Offer]:
        rows = list(self.parser(self.store, html, observed))
        if not rows or len({o.id for o in rows}) != len(rows):
            raise ValueError(f"{self.id}: empty or duplicate offers")
        if any(o.store != self.store or o.observed != observed for o in rows):
            raise ValueError(f"{self.id}: mismatched store or date")
        return rows

    def cached(self, cache: Path, day: date) -> list[Offer]:
        path = cache / f"{self.store}.html"
        if not path.exists():
            return []
        observed = datetime.fromtimestamp(
            path.stat().st_mtime, ZoneInfo(self.timezone)
        ).date()
        if observed > day or (
            self.max_age_days is not None and (day - observed).days > self.max_age_days
        ):
            return []
        return [
            o
            for o in self.parse(path.read_text(encoding="utf-8"), observed)
            if not o.ends or o.ends >= day
        ]

    def collect(self, client: httpx.Client, cache: Path, day: date) -> list[Offer]:
        path = cache / f"{self.store}.html"
        if path.exists() and time.time() - path.stat().st_mtime < 3600:
            cached = self.cached(cache, day)
            if cached:
                return cached
        pause = path.with_suffix(".pause")
        if pause.exists() and float(pause.read_text()) > time.time():
            return self.cached(cache, day)
        response = client.get(self.url)
        if response.status_code in {403, 429}:
            save(pause, str(retry_after(response)))
        response.raise_for_status()
        offers = self.parse(response.text, day)
        save(path, response.text)
        return offers
