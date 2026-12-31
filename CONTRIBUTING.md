# Contributing to PriceScout

You can fix a retailer parser or add a new collector without downloading the full catalogue. For UI work, jump to [Frontend changes](#frontend-changes).

## Reproduce a collector issue

Use Python 3.13 and uv. From the repository root, try the synthetic Brugsen offer.

```sh
cd backend
uv sync --locked --extra agents
uv run --locked --extra agents pricescout collectors
uv run --locked --extra agents pricescout collect dk.brugsen \
  --fixture packages/collectors/tests/fixtures/coop.html --day 2026-12-28
uv run --locked --extra agents pytest -q packages/collectors/tests
```

Look for **Eksempelkaffe** at **3995 øre** with a two-pack purchase limit. The limit tells shoppers how many packs they can buy at that price. It doesn't make this a two-pack offer.

If you're reporting a problem, include the retailer, public source URL, observation date, product and pack size, expected price and what PriceScout showed. Mention any branch, membership or purchase conditions.

## Fix or add a collector

1. **Find the source.** Check the [collector registry](backend/packages/collectors/src/pricescout_collectors/__init__.py). Several Coop chains share a parser. Specialised sources such as [Incito](backend/sources/incito.py) live in `backend/sources/` and have their own tests, such as [test_incito.py](backend/test_incito.py).
2. **Reproduce the failure offline.** Add a minimal synthetic fixture and a regression in the nearest `test_*.py`. Check malformed input, duplicates and offer dates. Keep credentials, cookies, full captures and generated data out of Git.
3. **Implement the change.** For a new retailer, follow the [collector walkthrough](backend/packages/collectors/README.md#add-a-collector). Use stable store-specific IDs, pass observation dates explicitly and keep refundable deposits separate. Preserve member prices and purchase conditions. Skip offers you cannot represent accurately. Leave cross-store matching and unit calculations to the shared backend.
4. **Respect the source.** Reuse cached responses and honour retry delays. Document the source URL, coverage, refresh frequency and known gaps in [research](research/). If a live check is needed, [test one collector in a separate cache](backend/packages/collectors/README.md#read-retailer-pages).

With an existing cache, run `uv run --locked --extra agents python catalog.py --cached --preview` from `backend/` to inspect the result without replacing the live snapshot.

### Backend checks

Use four spaces and snake_case. Run from `backend/`.

```sh
uv run --locked --extra agents ruff format --check .
uv run --locked --extra agents ruff check .
uv run --locked --extra agents ty check
uv run --locked --extra agents pytest -q
```

## Frontend changes

Use Node 24 and npm. Follow [Run locally](README.md#run-locally) for the catalogue and API. With the API running on port 8765, run `npm run dev` in `frontend/`.

- Start in [the SvelteKit routes](frontend/src/routes/). Keep reusable components and helpers in `frontend/src/`. Use two spaces, PascalCase components, camelCase helpers and Prettier with the Svelte plugin.
- Write interface text in English, for example `translate("Compare stores")`. Add the Danish translation under the English key in [da.json](frontend/src/da.json). Verify that English and Danish search shortcuts select the same catalogue items. Check both languages on a phone-sized screen and desktop, in light and dark mode.
- Keep browser requests same-origin and storage limited to shopping functionality. Run `node privacy.mjs` after storage changes.
- Run `npm run check`, `npm test` and `npm run build`. Extend `search.test.js` for matching changes. Run `npm run test:browser` with Chromium and the local service. Check dated offer expectations against your snapshot.

## Open a pull request

Group related changes into a Conventional Commit such as `fix(collectors): preserve Coop purchase limits`. Describe the shopper-visible change, link relevant issues and list the checks you ran. Include a before-and-after offer for parser fixes or mobile and desktop screenshots for UI changes.
