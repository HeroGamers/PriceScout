# Repository Guidelines

## Architecture and collectors

`backend/catalog.py` builds Danish grocery snapshots. FastAPI (`backend/main.py`) serves the site and REST API. Keep pricing and matching logic reusable by both MCP transports (`agent.py` and `remote_mcp.py`).

- See the [collector guide](backend/packages/collectors/README.md) for registered collectors and trusted external modules. Specialised adapters live in `backend/sources/`.
- Reproduce bugs with synthetic fixtures. Reuse caches, honour retry delays and limit live checks to affected sources. Keep generated data in ignored `data/`.
- Preserve stable listing IDs, observation dates, purchase limits and membership conditions. Store prices in integer øre with deposits separate.
- Prefer general matching rules. Test equivalent listings and distinct variants. Document evidence for reviewed `shared/` mappings in `research/`.

## Development and testing

Use Python 3.13, uv, Node 24 and npm. Run from the root

```sh
(cd backend && uv sync --locked --extra agents)
(cd frontend && npm ci && npm run build)
```

See [local setup](docs/running.md) for first import and startup. Run `uv run --locked --extra agents python catalog.py --cached --preview` in `backend/` to preview cached data offline without publishing.

- **Backend** — Use four spaces and snake_case. Add regressions in `test_*.py`. In `backend/`, prefix `ruff format --check .`, `ruff check .`, `ty check` and `pytest -q` with `uv run --locked --extra agents`.
- **Frontend** — Use two spaces, camelCase helpers, PascalCase components and Prettier with the Svelte plugin. Start in `frontend/src/routes/`. Write labels in English and add Danish translations in `frontend/src/da.json`. Check mobile and desktop, both languages and themes, keyboard navigation and accessible labels.
- In `frontend/`, run `npm run check`, `npm test` and `npm run build`. Extend `search.test.js` for matching changes. Run `npm run test:browser` with Chromium and the local service. Verify dated expectations against the snapshot.

## Privacy and access

Keep browser requests same-origin. Store only functional shopping state. Avoid analytics and marketing. Run `node privacy.mjs` in `frontend/` after storage changes.

Never log or commit secrets. Test [collector visibility](docs/collector-access.md) anonymously and across groups. Keep private data out of public snapshots, previews and shared caches. Remote MCP uses bearer tokens and ignores cookies.

## Deployment and contributions

For [NixOS](docs/nixos.md) changes, check lockfiles and package hashes. Run `nix build --no-link` and `nix flake check`. After deployment, verify HTTPS, search and refresh timers.

Update the [README](README.md) and [API and MCP guide](docs/local-api.md) when behaviour changes. Follow [CONTRIBUTING.md](CONTRIBUTING.md). Use Conventional Commits at tested milestones, e.g. `fix(search): preserve pack sizes`. Link relevant issues, report checks and include mobile and desktop screenshots for UI changes.
