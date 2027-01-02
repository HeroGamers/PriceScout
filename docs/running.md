# Run PriceScout locally

Tested with Python 3.13, uv, Node 24 and npm. From the project root, build the interface and create the initial snapshot. The first collection uses public sources and can take over an hour with all shops enabled. The optional BilkaToGo price and stock checks and the SPARtid and Min Købmand reader use the frontend's Playwright dependency and system Chromium. Set `CHROMIUM` to the browser executable if needed. The BilkaToGo collector uses an anonymous browser with `--password-store=basic` and no desktop session bus. It requires no keyring access or store login. Skip the collection command if you already have `data/dk.gz`.

```sh
(cd frontend && npm ci && npm run build)
(cd backend && uv sync --locked --extra agents)
(cd backend && uv run --locked --extra agents python catalog.py)
```

On WSL with systemd user services and localhost forwarding, use the Windows host's private IPv4 address and /24 subnet. Windows Python must be on the WSL path. The following address is an example.

```sh
./pricescout start 192.168.0.100/24
./pricescout status
```

Omit the address for localhost only. Use `./pricescout reload` to restart the API after backend changes and `./pricescout stop` to stop both processes. The launcher creates transient user services. It leaves boot and firewall settings alone. The Windows bridge binds port 8767 on that interface, accepts clients on the chosen private subnet and forwards GET and three bounded JSON POST routes. This is an unauthenticated beta for a trusted network.

For a manual start, run one FastAPI worker. On native Linux you can substitute your private LAN address if you want to serve the phone directly on port 8765. A direct bind does not add the Windows bridge's subnet filter.

```sh
cd backend
uv run --locked --extra agents uvicorn main:app --host 127.0.0.1 --port 8765 --no-access-log
```

Find the [interactive API](http://127.0.0.1:8765/docs), [OpenAPI document](http://127.0.0.1:8765/openapi.json) and [REST and MCP guide](local-api.md) on the host. Install the optional `agents` extra for local stdio or remote MCP. The REST API runs without it.

## Data and maintenance

On NixOS, import the [PriceScout module](nixos.md) and set `services.pricescout.enable = true;` for localhost. Add `services.pricescout.url` for an HTTPS site with Caddy or nginx.

For an optional loopback origin behind Cloudflare Tunnel, see the [deployment and caching guide](cloudflare.md).

The [local implementation notes](local-beta.md) describe the snapshot, source coverage, change history, matching and refresh policy. The [documentation index](README.md) links to the design proposals. Source caches, SQLite data and generated files stay out of version control. Check upstream permissions before publishing data.

The standalone local API attempts a daily refresh after 10 am Copenhagen time. Managed NixOS installations use a separate systemd timer. See `data/collection.json` for the latest collection attempt, including active sources when it is running, and `data/catalogue.json` for published counts. Run the following in `backend/` to inspect or rebuild the cached data without another network collection.

```sh
uv run --locked --extra agents python catalog.py --cached --preview
uv run --locked --extra agents python catalog.py --cached
```

The preview writes `data/preview.gz`. A successful normal build replaces `data/dk.gz` and its compact companion. While visible, the app checks the local catalogue version about every ten minutes. Press **Update prices** to get new prices in place. If you have left Wi-Fi and the request fails, previously loaded prices remain available. Calendar changes hide known expired offers even without a new import.

## Verification

```sh
cd backend
uv run --locked --extra agents ruff format --check .
uv run --locked --extra agents ruff check .
uv run --locked --extra agents ty check
uv run --locked --extra agents pytest -q
cd ../frontend
npm run check
npm test
npm run build
```

With the local service running and Chromium installed, run the shopping scenarios from the repository root. They use specific products from the December 2026 snapshot. Refresh their expectations when the underlying offers change.

```sh
(cd frontend && CHROMIUM="$(command -v chromium)" npm run test:browser)
(cd backend && uv run --locked --extra agents python verify_agent.py)
```

For a dated replay, set `TEST_URL` to the address of a test service using the snapshot’s observation date and set `TEST_DAY` to the same date, such as `2026-12-29`. This sets the browser clock only. The default run uses the current date. Scenarios that check Danish labels opt into Danish. The language and privacy scenarios also cover a first visit in English.

Pass `TEST_URL=file:///path/to/PriceScout.html` to `node check.mjs` to exercise a generic downloaded copy with networking disabled. The personalised offline test downloads and checks its own file.
