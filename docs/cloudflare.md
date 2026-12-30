# Cloudflare deployment

## Run the origin locally

Build the frontend and generate a catalogue using the [local setup](../README.md). Keep one collector running, either the existing local service on 8765 or a scheduled run of `backend/catalog.py`. The public process never schedules a second import. It reads the same data and has its own in-memory index.

Run `./pricescout origin https://pricescout.herogamers.dev` in the foreground. This sets `PRICESCOUT_PUBLIC_ORIGIN` for that process only. It binds to 127.0.0.1:8766, disables Uvicorn proxy header processing and access logs, and requires the configured Host and a valid CF-Connecting-IP. Stop with Ctrl+C. Keep the port private. Any local process can supply those headers.

Test without a Cloudflare account with `(cd frontend && node edge.mjs)` while port 8766 is free. Chromium uses a simulated tunnel and loads the real local snapshot. No DNS changes or retailer image requests are needed.

## Connect later

Review source redistribution permissions first. This exposes the catalogue, history, API documentation, offline export and bounded live price checks. Keep MCP, the LAN bridge and the data directory private.

1. Configure a [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/) on the same host. Route only `pricescout.herogamers.dev` to `http://127.0.0.1:8766`. Preserve the original Host and [CF-Connecting-IP](https://developers.cloudflare.com/fundamentals/reference/http-headers/). Enforce HTTPS at Cloudflare. Do not expose ports 8765 or 8767.
2. Keep the full query string in the [cache key](https://developers.cloudflare.com/cache/how-to/cache-keys/). Compact and raw exports, filters, regions and pack quantities can change a response.
3. Create an **Eligible for cache** [Cache Rule](https://developers.cloudflare.com/cache/how-to/cache-rules/settings/) with the expression below. Respect origin headers for edge and browser TTLs. Disable caching when cache headers are absent. Avoid any overriding cache rules on this hostname. Leave search, photos, checks, shopping calculations and other unmatched routes out of shared caches.

```text
(http.host eq "pricescout.herogamers.dev" and (
  http.request.uri.path in {"/" "/index.html" "/api/v1/info" "/api/v1/catalog" "/api/v1/catalog/manifest" "/api/v1/stores" "/api/v1/categories" "/api/v1/deals" "/api/v1/upcoming"}
  or starts_with(http.request.uri.path, "/_app/immutable/")
  or starts_with(http.request.uri.path, "/catalog/dk/")
  or starts_with(http.request.uri.path, "/api/v1/items/")
  or starts_with(http.request.uri.path, "/api/v1/products/")
  or starts_with(http.request.uri.path, "/api/v1/barcodes/")
))
```

For [restricted collectors](collector-access.md), add a final **Bypass cache** rule for requests with an Authorization header, a [session cookie](https://developers.cloudflare.com/cache/how-to/cache-rules/examples/bypass-cache-on-cookie/) containing `pricescout_session=`, or paths `/login` and `/logout`. Check that signed-in requests never produce a cache hit. The origin marks them private with no-store. Only the current public version remains available at the origin while a collector policy file has a published sidecar.

The backend further restricts eligibility with [Cloudflare-CDN-Cache-Control](https://developers.cloudflare.com/cache/concepts/cdn-cache-control/). Mutable responses revalidate in browsers. Edge lifetimes end by Copenhagen midnight.

| Response | Maximum edge lifetime |
| --- | --- |
| Content-addressed catalogue and immutable JS, CSS and fonts | 1 year |
| Manifest and info | 60 seconds |
| HTML and legacy catalogue | 5 minutes |
| Deals, upcoming, item, product and barcode details | 15 minutes |
| Item history | 1 hour |
| Stores and categories | 6 hours |

Photos retain their same-origin check and private one-hour browser cache. Search queries, POST responses and errors use no-store. Keep browser analytics and injected scripts off. Check Cloudflare logging, cookie and challenge settings before inviting testers.

## Publishing and invalidation

The public page preloads `/api/v1/info`, also available as `/api/v1/catalog/manifest`. On the first request after a release the origin atomically archives the compressed mobile snapshot in `data/published/` before returning its SHA-256 URL. The client tracks the manifest version independently of any CDN changes to ETags. Old snapshots remain available. Monitor disk use and retain files for the advertised cache lifetime. At 8 MB per daily generation this adds about 3 GB a year.

TTL expiry works without credentials. For optional [single-file purging](https://developers.cloudflare.com/api/resources/cache/methods/purge/), set these variables in the collector's environment only.

- `PRICESCOUT_PURGE_ORIGIN=https://pricescout.herogamers.dev`
- `PRICESCOUT_ZONE_ID` holds the 32-character zone ID.
- `PRICESCOUT_PURGE_TOKEN_FILE` points to a protected file outside the repository containing a zone-scoped Cache Purge token.

Successful live publications then prepare the archive and purge the manifest, standard catalogue URLs and unfiltered store, category, deal and upcoming endpoints. Filtered requests and individual products expire normally. A failed purge logs a warning and leaves the new catalogue available. Preview runs skip the hook.

## Operational checks

Repeat `curl -sS -D - -o /dev/null https://pricescout.herogamers.dev/api/v1/info` and the returned catalogue URL. Check CF-Cache-Status and Age, verify the version changes after publication, and confirm search and basket responses never show a cache hit. Check the phone camera, share URLs and a same-origin POST. Except for login and logout forms, POSTs require JSON with Content-Length up to 64 KiB.

Origin limits count requests reaching one worker per client IP. Per minute, allow 10 live checks, 15 plans, 30 other batch operations, 120 other API calls, 300 photos and 600 static requests. Exports share a 30-per-hour allowance. Counters reset on restart. Apply additional edge limits if necessary. Disconnect the tunnel to withdraw public access and purge cached URLs when removing published material.
