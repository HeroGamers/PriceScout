# eTilbudsavis weekly offers

PriceScout can read current and upcoming grocery offers directly from [eTilbudsavis](https://etilbudsavis.dk/). The importer selects København even when the server runs outside Denmark. Prices and availability can vary by branch.

## Try one or more chains

From the repository root, with the [local setup](running.md) complete, run

```sh
cd backend
uv run --locked --extra agents python -m sources.tjek rema1000 lidl
uv run --locked --extra agents python catalog.py --cached --preview
```

The first command downloads weekly editions for the selected chains. The second builds `data/preview.gz` and `data/preview.mobile.gz` offline and leaves the served snapshot unchanged. Run `python catalog.py --cached` in the same environment to publish the cached data locally. Once published, future offers appear under **Upcoming**, in `GET /api/v1/upcoming` and in the `upcoming_offers` MCP tool.

Supported chain keys are `365discount`, `bilka`, `brugsen`, `fotex`, `kvickly`, `letkob`, `lidl`, `meny`, `minkobmand`, `netto`, `rema1000`, `spar` and `superbrugsen`. The available editions vary by day.

## Catalogue refreshes

Direct downloads are off by default. For a regular collection, set `PRICESCOUT_ETILBUDSAVIS` to comma-separated chain keys or `all` in the collection environment. For example, from `backend/` run

```sh
PRICESCOUT_ETILBUDSAVIS=rema1000,lidl uv run --locked --extra agents python catalog.py
```

The local `./pricescout start` and `./pricescout reload` commands also forward the setting to a newly started API service. Unsetting it stops direct downloads. Builds continue to read saved offers through their individual expiry dates, including in `--cached` mode.

On [NixOS](nixos.md), set `services.pricescout.collectors.etilbudsavis = true;` to include all supported chains in scheduled refreshes.

After a successful collection, PriceScout skips Hverdag's combined offer download when the direct feed has a current public price for each of its five chains. A failed direct refresh leaves the usual downloads enabled. Weekly editions can omit special campaigns that Hverdag carried.

Tilbudsugen and MineTilbud can supply individual variants and extra campaigns. PriceScout keeps those downloads enabled by default. To reduce requests further, also set `PRICESCOUT_PREFER_ETILBUDSAVIS=1`. This skips their per-chain offer requests where Tjek has current public coverage. Expect fewer current listings as older caches expire. Retailer feeds, uncovered stores and the separate flyer archive remain available.

## Data quality and caching

Each anonymous request for the index or a page of offers specifies the same fixed point in central København (55.68, 12.57). Without this selection the service can return another country's catalogue based on the server's IP address. The importer sends no shopper location, account details, cookies, device identifiers, API key or user searches.

The importer stores a reduced index and parsed offers in `data/etilbudsavis/direct/`, reuses files for 12 hours and waits at least 1.5 seconds between requests. It honours server retry delays and replaces an edition only after its pages pass validation. An empty or foreign index leaves the previous Danish index intact.

The importer checks prices in DKK and saves integer øre. Individual start and end dates use Danish local time. Where available, public and app or member prices have separate linked listings. Check the original offer for limits, participating shops and refundable deposits.

A choice of pack sizes can have one price with no comparable metric quantity. For a multi-buy deal marked `v/merkøb`, PriceScout requires a confirmed count and a unit price consistent with the whole bundle. A verified offer of two 230 ml bottles for 35 kr. represents 460 ml. Offers with an unclear bundle size, only a starting price or a minimum spend are excluded. Flyer coverage does not establish a barcode, a particular flavour or stock at a branch.

Direct editions take precedence over Hverdag and shopping MCP records for the same chain and publication. Equivalent print and interactive offers can share a listing when the descriptions, dates, quantities and pricing conditions agree. If one edition includes a linked regular price or a verified pack size, PriceScout keeps that version. Other feeds can still carry overlapping offers.

## Shopping MCP import

The [public shopping MCP](https://etilbudsavis.dk/agenter) remains an alternative manual importer. It uses København as a fixed sample market, caches completed editions for 12 hours and skips separate app and member prices. From `backend/` run

```sh
uv run --locked --extra agents python -m sources.etilbudsavis 365discount brugsen superbrugsen kvickly
uv run --locked --extra agents python catalog.py --cached --preview
```

This is a local trial. Confirm bulk collection and redistribution terms before scheduling imports or publishing this data externally.
