# Proposed PriceScout architecture

The [running local beta](local-beta.md) uses FastAPI, SQLite, compressed snapshots and a static SvelteKit build managed with npm. The PostgreSQL design below is the proposed next stage for concurrent workers and public clients.

**Status** — proposal for public operation. The [product brief](product.md) defines the shopping experience. The [source inventory](../research/README.md) records the data we have actually tested.

Build a reusable Python library in a modular monolith. Run the web app, API and worker as separate processes with one PostgreSQL database. The first useful release should compare a small number of verified products at multiple sellers and explain every result. Keep retailer-specific parsing and grocery-specific rules out of the interfaces.

## System boundary

```text
Phone or desktop → SvelteKit → FastAPI ─────┐
Agents and independent apps → FastAPI ─────┤
CLI, notebooks and MCP tools ───────────────┤
                                            ↓
                                 Python application services
                                   ↙        ↓         ↘
                           Catalogue     Pricing     Search
                                   ↘        ↓         ↙
                                    PostgreSQL + jobs
                                            ↑
Retailer feeds → Adapters → Validation → Worker
```

The Python package owns identity, eligibility, price arithmetic and comparison decisions. It accepts typed requests and injected storage, clock and source interfaces. No web server is required to call it from a test, notebook or CLI. HTTP, CLI and MCP translate requests, apply caller permissions and serialise the same results. Collection jobs use the same services to record observations.

### Current package boundaries

PriceScout uses one repository. The Python workspace lives in `backend/` so
the launcher, API, MCP and collection commands share the existing environment
and lockfile. The SvelteKit application keeps its own npm lockfile.

The first standalone workspace package is
[pricescout-collectors](../backend/packages/collectors/README.md).
It depends on HTTPX and Beautiful Soup. Its registry exposes four Coop
storefronts and ABC Lavpris. A collector validates each downloaded page before
replacing the cache. Reading the cache returns immutable offers without network
access. The CLI writes JSON Lines and the catalogue builder translates the
same observations into snapshot rows. Matching and history stay in the backend.

Markets are geographical. Each collector registration identifies one market,
retailer and provider, with independent lists of domains, channels and
capabilities. The CLI and builder share a selection policy. A domain must
match both the source's declared coverage and the individual offer.
For example, a mixed retailer can supply groceries and electronics while
a grocery import accepts only offers classified as groceries.

The remaining adapters migrate incrementally. Keep specialised capabilities
such as publication discovery, barcode lookups and member prices separate
until the common model can preserve their conditions. SQLite and compressed
snapshots remain the current local storage. The layout below describes future
boundaries and does not require separate repositories or server processes.

### Proposed repository layout

```text
backend/
  pyproject.toml                 uv project and tool configuration
  uv.lock                        committed dependency resolution
  src/pricescout/
    catalog/                     identities, packages, identifiers and matches
    pricing/                     measures, offers, quotes, history and gauge
    search/                      candidate retrieval and filters
    baskets/                     feasible purchases and store combinations
    ingestion/                   source protocols, validation and refresh policy
    adapters/                    retailer integrations and shared backend clients
    domains/                     category schemas and comparison rules
    markets/                     local vocabulary, currency, time and deposit rules
    storage/                     SQLAlchemy repositories and transactions
    api/  cli/  mcp/  workers/   entry points
  migrations/                    Alembic
  tests/                         unit, database and adapter contract tests
frontend/                        SvelteKit, generated REST types and browser tests
research/                        exploratory scripts and dated observations
docs/                            product decisions and technical proposals
compose.yaml                     local services and single-host beta
```

Start with one Python distribution. Extract independently installed adapter packages when contributors need separate release cycles. A shared client for a retail group can serve multiple adapters without conflating their SKUs or prices.

## Technology choices

| Area | Proposed choice and reason |
| --- | --- |
| Python | **uv** for the environment, dependencies and lockfile. **Ruff** for formatting and linting. **ty** for static type checking. Run the same checks locally and in CI. |
| Interfaces | FastAPI and Pydantic for HTTP validation and OpenAPI. Generate TypeScript types with openapi-typescript and call the API with openapi-fetch. Keep the stdio MCP adapter small and add Typer when more CLI operations are needed. |
| Web | SvelteKit, TypeScript and pnpm. Render the first search results on the server. Enhance camera scanning and local preferences in the browser. Use Tailwind CSS and accessible components where helpful. |
| Persistence | PostgreSQL, SQLAlchemy 2, Psycopg and Alembic. Use relational constraints for identity and money, typed JSONB for category-specific attributes and SQL for analytical queries. |
| Collection | HTTPX for structured sources. Procrastinate is the proposed PostgreSQL-backed job queue. Validate retries and deduplication in the first worker integration. |
| Search and geography | Start with PostgreSQL full-text search and pg_trgm. Add PostGIS when radius queries ship. Evaluate embeddings only against a labelled set of missed matches. |
| Analysis | Keep Polars and DuckDB optional for offline research. Consider OR-Tools if basket enumeration becomes too expensive. |
| Testing | pytest and Hypothesis for Python, Vitest for UI behaviour and Playwright for browser flows. |

### Python workflow

These commands run in the current `backend/` project with the optional agent adapter installed. Declare the supported Python range in `pyproject.toml`, pin the development interpreter, and commit `uv.lock`. Add development packages once with `uv add --dev ruff ty pytest hypothesis`. Use `uv add` and `uv remove` for dependency changes. Review lockfile changes with the corresponding dependency edits.

Run the following from `backend/` on a clean checkout and in CI. Each failure blocks the change.

```bash
uv sync --locked --extra agents
uv run --locked --extra agents ruff format --check .
uv run --locked --extra agents ruff check .
uv run --locked --extra agents ty check
uv run --locked --extra agents pytest
```

Use `uv run ruff format .` and `uv run ruff check --fix .` for local edits. Keep Ruff and ty settings in `pyproject.toml` and check source and tests. The lockfile pins the tools as well as runtime dependencies. See [uv locking](https://docs.astral.sh/uv/concepts/projects/sync/), [Ruff formatting](https://docs.astral.sh/ruff/formatter/), [Ruff linting](https://docs.astral.sh/ruff/linter/) and [ty type checking](https://docs.astral.sh/ty/type-checking/).

In CI, also migrate an empty PostgreSQL database, run integration tests against it, regenerate the OpenAPI client and fail on unexpected drift. Check the frontend with its locked pnpm installation, Svelte type checks, tests and a production build. Use local fixtures for routine tests and separate opt-in smoke checks for live retailers.

## Model the purchase

| Entity | Data and invariants |
| --- | --- |
| Market, retailer, seller, location, channel | Scope the quote to a market, seller and channel, plus a branch or delivery zone when supplied. A Wolt listing and a physical store may disagree. Preserve unknown scope. |
| Category, alias, attribute definition | Define localised names, units, validation and filterability. Store category attributes as validated JSONB. Index commonly filtered fields as needed. |
| Product, variant, trade item | Internal IDs identify a product family, a specific variant and the sellable unit. A component relation records verified counts and evidence for packs. Reject cycles. |
| Measurement | Store a decimal amount, dimension, unit and basis. Keep pack count, mass, drained mass and volume distinct. A butcher can quote per kg without a fixed pack weight. |
| Listing and listing version | Scope retailer SKUs by source catalogue. Start a new version on a material change to variant or pack. Keep the original label and quantity. |
| Identifier claim and match decision | Record raw and normalised identifier, scheme, issuer scope, packaging level and evidence. Keep accepted, rejected and unresolved links with their decision time. Corrections preserve original observations. |
| Source, run and coverage | Record supported operations, usage permissions, parser version, source time, retrieved time, expected pages, observed counts, scope and outcome. |
| Price observation and availability | Append observed amount in integer currency minor units, currency, tax and deposit treatment, listing version, selling scope, evidence link and run. Stock is a separate time-stamped fact. |
| Promotion and eligibility | Preserve applicable listings or unresolved groups, validity window, publication evidence, quantity rules, membership, mix-and-match terms, revisions and withdrawals. |
| Fulfilment quote | Store delivery zone, slot, minimum spend, non-refundable fees, thresholds and expiry for an order. Avoid storing a shopper's exact address. |

Record **when a price applies** separately from **when we learned it**. Keep the original source dates and timezone conventions. Normalise verified windows to half-open intervals in the market timezone, storing instants in UTC. Explicitly test inclusive end dates and daylight-saving transitions. A price seen once does not prove availability on every subsequent day.

Maintain a fast current-price view and rebuildable history from observations. Index scoped identifier lookups, source and SKU, and listing plus seller scope and observation time. For large feeds, compact unchanged runs into intervals only when per-day coverage remains recoverable. Benchmark before partitioning or introducing a separate analytics database.

### Extending the catalogue

A **market** supplies locale, timezone, currency and deposit conventions. A **domain** supplies category attributes, matching constraints and valid comparison units. A **retailer adapter** supplies data and capabilities. These axes can vary independently.

For example, Denmark can gain an SSD category with manufacturer part numbers, capacity, interface and kr./TB without changing the observation schema. A Swedish grocery adapter can reuse the grocery definitions with Swedish aliases, SEK and local deposit rules. Keep currencies separate unless a dated conversion is explicitly requested.

## Collect, identify and refresh

1. **Register a source.** Declare market, seller scopes and supported operations such as catalogue, keyword search, barcode, promotions, locations and stock. Configure timeouts, rate limits, freshness and permissions for fetching, retention, display and export. Start with REMA and permitted fixtures for a second seller. Treat historical imports as evidence with known limitations.
2. **Stage and validate.** Check pagination, duplicate IDs, currency, unit and plausible price fields. Quarantine contradictions. A partial fetch cannot retire a listing. A failed run leaves the last observation visible with its age. Retain minimal evidence and raw payloads only where permitted.
3. **Record idempotently.** Give each scheduled run a stable ID. A retry of the same source record within that run must yield one observation. Include scope, listing version and source price row or validity window in the key so different offers survive. A later successful check records new coverage even at the same price.
4. **Resolve identity.** Preserve leading zeros. Validate GTIN lengths and check digits and compare standard codes in 14-digit form. Scope restricted codes to their issuer. Require compatible pack and variant evidence. A valid checksum alone cannot resolve a product. Use fuzzy matches to nominate candidates for review.
5. **Publish and refresh.** Update covered scopes transactionally, invalidate affected search and quote caches and record collection health. Apply per-source concurrency limits, bounded retries and backoff. Alert on stale feeds, coverage drops or sudden unit changes.

A scan first reads the local index. For stale or missing sellers, an explicit check request can queue work keyed by market, source, scope and barcode. Coalesce concurrent checks, briefly cache misses and allow only configured categories and sources. Verify the exact returned code before tracking a listing. Prefer its normal catalogue refresh, otherwise schedule a bounded per-item refresh. A search result containing several similar numbers is a candidate list. Leave ambiguous matches unresolved. A timeout is a failed check, never a stock or price observation.

## Quote, search and explain

Resolve the shopper's intent separately from product identity. Retrieve candidates using local aliases, compound splitting, abbreviations and typo tolerance. Filter by verified category, attributes, pack constraints, date, location and eligibility. Use precision-focused rules for declaring a winner. Retain uncertain candidates as labelled alternatives.

For a fixed quantity, enumerate feasible integer combinations of sellable packs. Apply promotions and caps to eligible quantities, then order-level fees and discounts. For eight loose cans, a four-pack plus four singles is valid. For a sealed eight-pack, it is ineligible. A physical pack, a repeating multi-buy and a volume threshold behave differently for a ninth can.

Use exact decimal arithmetic and round for display after ranking. Return both effective unit cost and minimum spend. Normalise included and excluded deposits once. Show net spend, refundable pant and cash due. For a basket, start with single stores and pairs. A complete quote requires every line and all material fees. Show the store cap, assumptions, per-line assignment, extra stops and savings.

Use the same quote service to replay past days and evaluate confirmed future windows. Restrict backtests to knowledge available at the cutoff. The [price gauge](price-gauge.md) consumes eligible quotes and daily coverage. Forecasting is a separate, later analysis.

## Interfaces and operation

Publish the [public API and caching contract](public-api.md) with the beta. Anonymous clients can discover the same read operations used by SvelteKit through OpenAPI. Only workers contact retailers. All clients share the stored observations, refresh schedule and upstream request limits.

| Proposed interface | Behaviour |
| --- | --- |
| `GET /openapi.json` and `GET /docs` | Machine-readable schema and interactive documentation with examples, field units and limits. |
| `GET /api/v1/search` | Query, market, filters, quantity, sorting and pagination. Return interpreted constraints and alternatives. |
| `POST /api/v1/offers/batch` | Read indexed offers for a bounded list of ingredients or item IDs in one request. Preserve per-line matches and gaps. |
| `GET /api/v1/barcodes/{code}` | Read indexed matches with scope, age and seller status. |
| `POST /api/v1/checks` | Request a bounded refresh for a barcode. Return a check ID for polling via `GET /api/v1/checks/{id}`. |
| `GET /api/v1/items/{id}/offers` and `GET /api/v1/items/{id}/history` | Current and scheduled offers, price series, coverage, gauge and evidence for the selected comparison. |
| `POST /api/v1/baskets/quote` | Price an explicit basket under quantity, location, deadline and store constraints. No purchase takes place. |
| MCP and CLI | Expose read-only search, offers, history and quote operations through the same Python services. Separate administrative imports from public tools. |

Run SvelteKit, FastAPI, a worker and PostgreSQL on one host with Compose for the beta. Serve the web app and API behind HTTPS on the proposed subdomain. Keep PostgreSQL private. Back up the database, test restoration, and monitor queue age, collection coverage, error rates and latency.

Cache public results by market, scope, eligibility and query. Avoid sharing personalised quotes across shoppers. Use pagination, per-client request budgets and versioned static exports to control load. Generate permitted per-market snapshots with a manifest listing schema version, coverage, provenance and licence. Exclude private information and sources without redistribution permission. A software licence does not settle a dataset's terms.

## Delivery plan

| Stage | Deliverable | Evidence to move on |
| --- | --- | --- |
| 1. Foundation | uv package, checks, migrations, REMA import and a second seller fixture | A clean checkout passes the Python checks. Replaying a run adds no duplicate observations. A partial run preserves listings. |
| 2. First comparison | SvelteKit search, product page, filters and pack quotes | The [catalogue cases](../research/README.md) cover asparagus typos, blended meat, conflicting weights and pack IDs. Eight packs cost 121 kr. when the first six cost 12 kr. each and additional packs cost 24.50 kr. each. |
| 3. Friends beta | Second permitted live seller, camera and manual scan, gauge, dated offers, free documented API and batch reads | A phone can recover from camera denial and distinguish stale prices and unverified offers. An agent can price ingredients anonymously. Repeated reads and scans pass the [retailer load tests](public-api.md#acceptance-tests). |
| 4. Wider access | Basket splits, historical replay, CLI, MCP, permitted downloads and alerts | A cheaper incomplete basket loses. No future announcement leaks into a backtest. The same inputs produce the same totals across interfaces. Exports pass source-policy tests. |
| 5. Expansion | Another category or market, optional PWA installation and evaluated forecasts | Add the extension without altering the observation model. Publish forecast performance before showing probabilities. |

Open decisions include which second live source has adequate coverage and permissions, the software licence, which datasets can be shared, and how to tune freshness and gauge coverage thresholds using beta evidence.

### Future TODO — optional on-device intelligence

- [ ] Prototype semantic search and free-text shopping lists in the HTTPS-hosted SvelteKit site. Try Transformers.js in a Web Worker with WebGPU and a WebAssembly fallback. Keep ordinary shopping fully usable without a model or app installation.
- [ ] Make downloads opt-in, show their size, serve model files from the same origin and let shoppers remove cached models. Keep prompts on the device and preview structured shopping requests before submitting them.
- [ ] Reuse the [REST and MCP shopping operations](local-api.md) for verified prices, availability evidence and basket calculations. Keep model suggestions separate from confirmed product identities.
- [ ] Compare Danish search quality against the [436-query benchmark](../research/README.md#everyday-search-checks). Measure download size, latency and peak memory on phones. Evaluate NobodyWho for offline catalogue enrichment or a future native integration if browser performance warrants it.
