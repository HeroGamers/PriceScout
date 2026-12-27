# Repository Guidelines

## Project Structure

PriceScout compares Danish grocery prices using a shared local catalogue.

- `backend/main.py` serves FastAPI. `catalog.py` assembles snapshots from retailer adapters in `backend/sources/`. Keep pricing and matching logic reusable by the API and MCP adapter.
- `frontend/src/routes/` contains the SvelteKit page and layout. Put reusable components and JavaScript helpers in `frontend/src/` and static assets in `frontend/static/`.
- `shared/` holds reviewed JSON mappings used across languages. Document source evidence in `research/` and behaviour in `docs/`. Keep generated snapshots, SQLite files and caches in ignored `data/`.

## Build and Local Development

Use Python 3.13 with uv and Node 24 with npm. Run these commands from the repository root.

```sh
(cd frontend && npm ci && npm run build)
(cd backend && uv sync --locked --extra agents)
```

The build produces the static site and offline template. The optional `agents` extra enables MCP. If `data/dk.gz` is missing, run `uv run --locked --extra agents python catalog.py` in `backend/`. Collection can take over an hour. Use `--cached --preview` for subsequent experiments without contacting retailers or replacing the live snapshot.

On WSL with systemd, run `./pricescout start` for localhost on port 8765. Use `./pricescout reload` after backend changes. Run `npm run dev` in `frontend/` for live UI updates.

## Coding Style

Use four spaces and snake_case in Python. Use two spaces, camelCase helpers and PascalCase Svelte components in the frontend. Format with Ruff and Prettier plus `prettier-plugin-svelte`. Keep prices in øre and deposits separate.

## Testing

- In `backend/`, prefix each check with `uv run --locked --extra agents`. Run `ruff format --check .`, `ruff check .`, `ty check` and `pytest -q`. Add regressions in `test_*.py`.
- In `frontend/`, run `npm run check`, `npm test` and `npm run build`. Extend `search.test.js` for matching changes. Run `npm run test:browser` with Chromium and the local service running. Playwright scenarios in `*.mjs` rely on dated offers. Verify changed expectations against the snapshot.

## Privacy

Keep browser requests same-origin. Avoid marketing and analytics. Store only functional shopping state. Run `node privacy.mjs` in `frontend/` after storage changes.

## Commits and Pull Requests

Group related work into Conventional Commits at tested feature or milestone boundaries. Keep intermediate edits together. Use `type(scope): imperative summary`, for example `fix(search): separate member prices from regular offers`. Omit the scope when unnecessary. Describe behaviour changes, link relevant issues and report checks run. Include mobile and desktop screenshots for UI changes.
