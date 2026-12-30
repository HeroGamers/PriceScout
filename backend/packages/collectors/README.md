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

## Select sources and products

Run these examples from `backend/`. The first two inspect declared coverage.
The last two read cached offers from the local catalogue directory.

```sh
uv run --locked --extra agents pricescout collectors --market dk --json
uv run --locked --extra agents pricescout collectors --provider coop --channel physical
uv run --locked --extra agents pricescout collect --domain groceries --market dk --cached ../data
uv run --locked --extra agents pricescout collect --retailer brugsen --capability offers --cached ../data
```

| Filter | Meaning | Example |
| --- | --- | --- |
| `--market` | Geography of one collector registration | `dk` |
| `--retailer` | Chain selling the product | `brugsen` |
| `--provider` | Source shared by one or more retailers | `coop` |
| `--domain` | Product family covered by the source and assigned to the offer | `groceries` |
| `--channel` | Purchase channel supported by the source | `physical` |
| `--capability` | Operation implemented by the collector | `offers` |

Filters intersect. Repeat `--domain` to allow any of several domains.
Use a collector ID or at least one filter to collect. A fixture requires
exactly one matching collector. A live run can fetch multiple pages, so
inspect the matching registrations with `collectors` first.

Source selection runs before fetching. Domain selection also runs on the
individual offers. The Danish front pages omit department IDs, so the two
parsers use conservative title hints in `dk/domains.py`. Unrecognised items
have a null domain and appear only when no domain filter is applied.
A complete raw HTML page may contain unrelated products.

The DK catalogue builder enables `groceries` by default. Override
`PRICESCOUT_COLLECTOR_DOMAINS` with a comma-separated list of supported
domains. Empty values and unknown domains fail validation. Groceries is
currently the only supported domain. These settings apply to the five
registered collectors. Legacy adapters keep their existing scope.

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

## External collectors

Point `PRICESCOUT_COLLECTOR_PATHS` at a uv project, Python file or package
directory containing `__init__.py`. Use absolute paths for services. Separate
multiple entries with `:` on Linux and WSL or `;` on native Windows. PriceScout
never clones or updates a checkout. Plain files and packages share the host
Python environment. A uv project manages its own dependencies.

**Only enable trusted code.** Listing collectors, parsing fixtures and
building catalogues all execute Python with the caller's permissions, including
access to its environment and files. Review each checkout before updating it.
Published prices, labels and URLs are visible to users of the instance.
Keep credentials out of offer fields.

### One private repo with several modules

Copy the [example project](../../../examples/uv-shops/) into a standalone
checkout outside the backend workspace. It contains two modules, one of
which uses PyYAML. Each module exports its own `PRICESCOUT_API = 1` and
`COLLECTORS` dictionary and may register several retailers.

```toml
[project]
name = "private-shops"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = ["beautifulsoup4>=4.15", "httpx>=0.29", "pyyaml>=6"]

[tool.pricescout]
modules = ["coffee.py", "shops"]
```

Keep HTTPX and Beautiful Soup in the project for the collector SDK.
PriceScout supplies the SDK itself. Use `uv add` for additional libraries
in the checkout and commit both `pyproject.toml` and `uv.lock`. Module
paths are relative to the project root. Packages can use relative imports.
All modules in one checkout share its `.venv`. Use separate projects for
conflicting dependencies.

From `backend/`, run the example without contacting retailers.

```sh
export PRICESCOUT_COLLECTOR_PATHS="$(realpath ../examples/uv-shops)"
uv run --locked --extra agents pricescout collectors --sync --json
uv run --locked --extra agents pricescout collect dk.localtea \
  --fixture "$PRICESCOUT_COLLECTOR_PATHS/tea.yaml" --day 2026-12-30
unset PRICESCOUT_COLLECTOR_PATHS
```

Live runs and `collectors --sync` allow uv to install locked runtime
dependencies automatically. Other operations run uv offline and require a
prepared environment or locally cached packages. A missing or stale lockfile
stops the run. The service needs `uv` on PATH and write access to the project
environment. Project operations run in fresh Python processes with a five-minute
timeout. They exchange metadata and offers as JSON. Write logs to stderr.
Separate environments isolate dependencies. They still run with the host
user's permissions.

### Try it without network requests

From `backend/`, copy the example to a separate directory. This uses a synthetic
HTML fixture and a placeholder shop URL.

```sh
shop_dir=$(mktemp -d)
cp packages/collectors/examples/local_shop.py "$shop_dir/shop.py"
export PRICESCOUT_COLLECTOR_PATHS="$shop_dir/shop.py"
uv run --locked --extra agents pricescout collectors --provider localshop --json
uv run --locked --extra agents pricescout collect dk.localshop \
  --fixture packages/collectors/examples/local_shop.html --day 2026-12-30
unset PRICESCOUT_COLLECTOR_PATHS
```

### Connect a real checkout

Start from [local_shop.py](examples/local_shop.py). Export
`PRICESCOUT_API = 1` and a nonempty `COLLECTORS` dictionary keyed by collector
ID. Each value implements the [Collector protocol](src/pricescout_collectors/base.py).
Use a unique retailer slug and ID such as `dk.myshop`, stable shop-prefixed
offer IDs, explicit domains on offers and prices in øre. A collector can
implement its own transport using `collect` and offline `cached`. Its cache
directory is `<cache root>/plugins/dk.myshop/`. Missing cache files should
yield an empty list. A package can split its parser into sibling files and
import them with `from .parser import parse`.

The DK catalogue accepts DKK offers with enabled domains, by default
`groceries`. Set `channels=("online",)` for a web-only shop. Duplicate registrations fail by default.
Self-hosters can explicitly [replace a built-in or restrict access](../../../docs/collector-access.md). Invalid configuration stops the build
before a new snapshot is published.

```sh
# From backend/ with a trusted checkout present
export PRICESCOUT_COLLECTOR_PATHS=/srv/private-shop/src/myshop
uv run --locked --extra agents pricescout collect dk.myshop --live ../data
uv run --locked --extra agents python catalog.py --cached --preview
```

After reviewing the preview, run the same catalogue command without
`--preview` to publish from cache. For daily updates, set the variable in the
collector service environment. The repository launcher forwards it on
`./pricescout start` or `./pricescout reload` from the repository root.
Use reload for an already running service after the current import finishes.
The next collection process reads updated source files. Unset the variable
and rebuild to remove external listings. Readers, including the public
origin, consume the published snapshot without importing the checkout.

## Add a collector

1. Add a parser in `src/pricescout_collectors/dk/`. Start from `dk/abc.py`.
   Keep the parser deterministic and pass the observation date explicitly.
2. Yield an immutable `Offer` per listing with a stable store-specific ID.
   Express price in minor currency units, excluding refundable deposits.
   Preserve limits and explicit end dates. Skip offers whose conditions
   cannot be represented safely.
3. Register an `HtmlOffers` instance in `__init__.py`. For another transport
   implement the `Collector` protocol, including an offline `cached` method.
   Set the provider, domains and purchase channels explicitly. Give each
   market a distinct registration. Assign the offer domain from item evidence.
   The DK builder selects registered DK offer sources with enabled domains.
4. Add a small synthetic response in `tests/fixtures/` and an offline test.
   Check prices, dates, duplicates, malformed input and failed refreshes.
   Document the source URL, scope, refresh policy and restrictions.
5. Run the package tests above and the backend checks. With an existing
   catalogue, compare `python catalog.py --cached --preview` with the live
   snapshot before publishing.

Product matching, unit calculations, history and basket rules belong downstream.
Specialised adapters such as Incito and eTilbudsavis still live in
`backend/sources/` and retain their own refresh policies.
