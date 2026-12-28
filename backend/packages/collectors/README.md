# PriceScout collectors

Use the Python package or the `pricescout` command to read public front-page
offers from ABC Lavpris, Brugsen, SuperBrugsen, Kvickly and 365discount.
These pages show selected offers. They give no guarantee of branch availability.

## Try a synthetic example

From `backend/`, run the following commands with Python 3.13 and uv. The fixture
commands work offline once the dependencies are installed. They need no catalogue,
browser, FastAPI server or database.

```sh
uv run --locked --extra agents pricescout collectors
uv run --locked --extra agents pricescout collect dk.brugsen \
  --fixture packages/collectors/tests/fixtures/coop.html --day 2026-12-28
uv run --locked --extra agents pytest -q packages/collectors/tests
```

Each output line is a JSON object. The example coffee costs 3995 øre, has a
two-pack purchase limit and carries a synthetic observation date.

## Read retailer pages

```sh
uv run --locked --extra agents pricescout collect dk.abc --live ../data/trial
uv run --locked --extra agents pricescout collect dk.abc --cached ../data/trial
```

Only `--live` can contact a retailer. Use a separate trial directory for experiments.
The catalogue builder reads the same cache format from `../data`.
It publishes snapshots separately. These CLI commands never publish a snapshot.

HTML collectors reuse a recent page for one hour and validate responses before
atomic replacement. A 403 or 429 pauses the collector for at least 48 hours.
Keep the cache directory between runs to preserve that pause. A cached result
keeps its original observation date. Coop pages age out after the following
Copenhagen day. ABC offers expire individually on the advertised end date.

## Use from another Python project

Install the local package with `uv add /path/to/openprices/backend/packages/collectors`.
The wheel depends directly on HTTPX and Beautiful Soup. The following example
reads an existing cache.

```python
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pricescout_collectors import COLLECTORS

today = datetime.now(ZoneInfo("Europe/Copenhagen")).date()
for offer in COLLECTORS["dk.brugsen"].cached(Path("data"), today):
    print(offer.name, offer.price, offer.currency)
```

## Add a collector

1. Add a parser in `src/pricescout_collectors/dk/`. Start from `dk/abc.py`.
   Keep the parser deterministic and pass the observation date explicitly.
2. Yield an immutable `Offer` per listing with a stable store-specific ID.
   Express price in minor currency units, excluding refundable deposits.
   Preserve limits and explicit end dates. Skip offers whose conditions
   cannot be represented safely.
3. Register an `HtmlOffers` instance in `__init__.py`. For another transport
   implement the `Collector` protocol, including an offline `cached` method.
   The DK builder automatically includes registered DK offer sources.
4. Add a small synthetic response in `tests/fixtures/` and an offline test.
   Check prices, dates, duplicates, malformed input and failed refreshes.
   Document the source URL, scope, refresh policy and restrictions.
5. Run the package tests above and the backend checks. With an existing
   catalogue, compare `python catalog.py --cached --preview` with the live
   snapshot before publishing.

Product matching, unit calculations, history and basket rules belong downstream.
Specialised adapters such as Incito and eTilbudsavis still live in
`backend/sources/` and retain their own refresh policies.
