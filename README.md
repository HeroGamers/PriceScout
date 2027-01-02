# [![PriceScout](frontend/static/social.png)](https://pricescout.herogamers.dev/)

[Open PriceScout](https://pricescout.herogamers.dev/) · [Shopping guide](docs/shopping.md) · [API](https://pricescout.herogamers.dev/docs) · [MCP](#connect-an-ai-assistant) · [Contribute](CONTRIBUTING.md)

PriceScout compares grocery prices across stores in Denmark. Find the cheapest pack, check how often it goes on sale, or see whether a second stop would save enough to be worth the trip.

Free to use, with no paid rankings or account required for public prices. The interface opens in English. Choose **Dansk** beside **DK** to switch to Danish on your phone or desktop.

<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="docs/images/theme-mobile.png">
    <img src="docs/images/theme-desktop.png" alt="Pepsi Max search results grouped by pack size with prices from different stores">
  </picture>
</p>

## Try it

| Shopping question | Where to start |
| --- | --- |
| Who sells this exact pack? | Search [Pepsi Max](https://pricescout.herogamers.dev/?q=Pepsi%20Max) or scan a barcode. Use **Scan** to see known prices immediately and check the remaining supported stores automatically. Prices may differ at your local store. Open a grouped result to compare stores and price history. |
| What’s in this pack? | Open **Ingredients & nutrition** in a product’s details for available retailer declarations and cached [Open Food Facts](https://world.openfoodfacts.org/) figures. Check the package for allergens and changes. |
| Which stores list organic milk? | Open **Categories & labels**, select **Dairy & eggs** and **Organic**, then search for mælk. Results say whether the label comes from a retailer marking or the product name. |
| Which brand gives me the most for my money? | Search [minced beef](https://pricescout.herogamers.dev/?q=minced%20beef) or [hakket oksekød](https://pricescout.herogamers.dev/?q=hakket%20oksek%C3%B8d), set a maximum fat percentage and sort by price per kg. |
| Are singles cheaper than a multipack? | Try [8 Monster Original](https://pricescout.herogamers.dev/?q=8%20Monster%20Original). Compare whole packs and loose cans, with refundable deposits shown separately. |
| Should I wait for a sale? | Check [upcoming offers and historical lows](docs/shopping.md#best-offers-right-now), or [watch a search](docs/shopping.md#watch-a-price-across-stores) for your target price. |
| Is a second stop worth it? | [Compare stores in your basket](docs/shopping.md#compare-stores) to see how much two stops or the cheapest combination would save against your preferred shop. Review missing items and approve any substitutes. |
| Where should I buy the whole list? | [Paste a shopping list](docs/shopping.md#from-a-shopping-list-to-a-basket) in English or Danish. Compare store totals or [plan trips](docs/shopping.md#plan-shopping-across-dates) for a date range including published single-pack offers. |

In this [basket comparison](docs/shopping.md#compare-stores), a second stop saves 20 kr. Visiting two more stores saves another 10 kr.

<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="docs/images/basket-stores-mobile.png">
    <img src="docs/images/basket-stores-desktop.png" alt="The same basket costs 116 kr. at one store, 96 kr. across two stores and 86 kr. across four stores before deposits.">
  </picture>
</p>

Prices come from retailer catalogues, flyers and other published sources. Coverage and update times vary by store. Check the [source dates](https://pricescout.herogamers.dev/api/v1/sources), membership requirements and purchase limits before travelling. A listed price does not guarantee local stock.

If a source stops confirming a price, PriceScout marks it **Older price** on day four and leaves it out of basket totals. On day eight it disappears from search, including offline. A new observation can bring back the same price. Offers with a published start and end date follow that period. See **Stores → Source health and flyer archive** for older and hidden price counts.

PriceScout removes confirmed online sellouts at BilkaToGo and Nemlig from current prices. For selected BilkaToGo products, the shop’s own product card supplies a barcode, photo and [dated stock count](docs/shopping.md#online-stock). Check availability at your pickup location before ordering. [See how barcode matches are checked](docs/local-api.md#stores-and-flyer-matches).

Searches against the loaded catalogue, saved items and baskets work on your device. Choose [Shop together](docs/shopping.md#shop-together) in your basket to share a live copy with another shopper. [Shop online](docs/shopping.md#shop-online) previews matching packs for Nemlig and BilkaToGo before opening the store. Enable [price notifications](docs/shopping.md#watch-a-price-across-stores) under **Saved** to hear about matches after a refresh, even when the app is closed. Under **Saved**, [import receipts](docs/shopping.md#receipts-and-spending) and track monthly spending in this browser. You can [install PriceScout, keep public prices up to date offline or download a standalone copy](docs/shopping.md#take-it-shopping). PriceScout uses no advertising or visitor analytics. See [privacy and external lookups](docs/shopping.md#privacy).

## Connect an AI assistant

Add a remote MCP server in a compatible client. Choose **Streamable HTTP** and **no authentication** for public prices.

```text
https://pricescout.herogamers.dev/mcp
```

Try asking “I can shop at Netto and REMA 1000. I need 800 g of minced beef, two litres of milk and ten eggs by Friday. What should I buy today, and what gets cheaper later?”

The read-only tools use the same catalogue as the website. The [MCP guide](docs/local-api.md#optional-read-only-mcp) covers remote access, local stdio and private collectors.

## Use the REST API

```sh
curl -fsS 'https://pricescout.herogamers.dev/api/v1/search?q=Pepsi%20Max&group_by_product=true&limit=3'
```

Prices and deposits are separate integer amounts in øre. For example, a price of `1295` means 12.95 DKK. Use [interactive API docs](https://pricescout.herogamers.dev/docs), the [OpenAPI schema](https://pricescout.herogamers.dev/openapi.json) or [worked examples](docs/local-api.md) for barcode searches, price history and basket planning.

## Run locally

For a local instance, install Python 3.13, uv, Node 24 and npm. From the repository root, build the SvelteKit frontend and start FastAPI. The first collection contacts retailers and can take over an hour. Skip it if you already have `data/dk.gz`.

```sh
(cd frontend && npm ci && npm run build)
cd backend
uv sync --locked --extra agents
uv run --locked --extra agents python catalog.py
uv run --locked --extra agents uvicorn main:app --host 127.0.0.1 --port 8765 --no-access-log
```

Open [localhost:8765](http://127.0.0.1:8765/). See [local setup and maintenance](docs/running.md) for optional browser dependencies, phone access, cached builds and verification. For self-hosting, see the [NixOS module](docs/nixos.md), [Cloudflare guide](docs/cloudflare.md) and [collector access controls](docs/collector-access.md).

The [optional eTilbudsavis importer](docs/etilbudsavis.md) reads current and upcoming weekly offers directly from Tjek for a fixed sample market in København. You can try it for one chain and inspect an offline preview before changing the served catalogue.

## Contribute

You can test a retailer parser offline without building the site or collecting a catalogue. From the repository root, try the synthetic Brugsen fixture.

```sh
(cd backend && uv run --locked --extra agents pricescout collect dk.brugsen \
  --fixture packages/collectors/tests/fixtures/coop.html --day 2026-12-28)
```

The [contributor guide](CONTRIBUTING.md) covers collector fixes, frontend changes and pull requests. The [collector package](backend/packages/collectors/README.md) also supports [external modules](backend/packages/collectors/README.md#external-collectors) from a separate checkout.

<details>
<summary>Download PriceScout logos (PNG)</summary>

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.png">
    <img src="docs/images/logo.png" width="220" alt="PriceScout">
  </picture>
</p>

- Light mode · [Full logo](docs/images/logo.png) · [Compass](docs/images/logo-mark.png)
- Dark mode · [Full logo](docs/images/logo-dark.png) · [Compass](docs/images/logo-mark-dark.png)

</details>

[Documentation index](docs/README.md) · [Source research](research/README.md) · [Architecture](docs/architecture.md)
