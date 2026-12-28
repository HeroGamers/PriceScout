# PriceScout

**Hvad koster det egentlig?**

PriceScout helps people decide where to shop, which quantity to buy and whether to wait. The beta runs on a private home network in Denmark. PriceScout is the working name.

| Start here | What it covers |
| --- | --- |
| [Running the app](../README.md) | Set up the host, connect a phone, share a link and take a personal offline copy |
| [Local implementation](local-beta.md) | Actual seller coverage, price-drop analysis, data sources and operational limits |
| [Cloudflare deployment](cloudflare.md) | Test the separate public origin, configure cache rules and publish snapshots |
| [REST and MCP guide](local-api.md) | Working search, GTIN, history, exact-count price and basket examples |
| [Product brief](product.md) | The shopping experience, public access principles and beta scope |
| [Public API and shared caching](public-api.md) | How agents can price a meal plan and how repeated lookups share one retailer check |
| [Price gauge](price-gauge.md) | How to explain whether a price is unusually low or high |
| [Proposed architecture](architecture.md) | The Python library, SvelteKit, data model, collection jobs, development checks and delivery plan |
| [Danish source research](../research/README.md) | Dated findings, example data and instructions for running the research scripts |
| [Earlier design experiments](../research/design.md) | Matching, basket comparisons and difficult cases from the catalogues |

The product brief, public service architecture, gauge and public API documents describe the broader proposal. Product and gauge examples use illustrative prices.
