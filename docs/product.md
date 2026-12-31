# PriceScout product brief

For features you can use now, see [the local shopping guide](../README.md) and [coverage notes](local-beta.md). This brief also includes future features.

A shopper is standing in Netto with a 500 ml can of Monster Ultra White. They want eight cans. Singles cost 10 kr. each, an eight-pack elsewhere costs 79 kr., and a flyer mentions a deal tomorrow. The useful answer fits in one glance.

> **Save 1 kr. with the eight-pack.** Pay 87 kr. at checkout, including 8 kr. refundable pant. Eight singles here cost 88 kr. including pant. Tomorrow's flyer doesn't specify the flavour.

Show the store, distance if known and time checked beside the saving. A shopper can decide for themselves whether one krone warrants another stop.

## Commitments

- Keep search, scanning, history, comparisons, API access and other features free. No paid placement or retailer influence over ranking.
- Publish the code for self-hosting and contribution. Publish reusable data and its provenance wherever source permissions allow. Decide software, data and brand licences separately.
- Let people search, scan and build a basket without an account. Keep preferences, recent searches and saved items on the device by default, with a clear way to delete them.
- Make the evidence inspectable. Always distinguish a chain catalogue, a branch price and an online offer. Show coverage gaps, stale prices and unknown availability.
- Begin with Danish groceries, including alcoholic drinks. New categories and markets are explicit additions. Search text never creates arbitrary collection targets.

## Let other people build on the prices

A friend should be able to point a meal-planning agent at PriceScout's OpenAPI description and ask, “Which of these dinners can I make for under 100 kr. this week?” The agent supplies recipes and ingredient amounts. PriceScout returns matching groceries, pack sizes, comparable prices, offer dates, sources and gaps in coverage. Missing ingredients must stay visible when the agent totals a meal.

Offer free, anonymous read access during the beta. The website and other clients should see the same public prices. The optional local MCP adapter makes those operations easier to discover in compatible assistants. Anyone can build their own client using HTTP alone.

Collect broadly across supported retailers where access, coverage and source capacity allow. [Share the results](public-api.md) across shoppers and agents so popular products cost the retailer no more to serve as the audience grows.

## One-handed shopping

Design the first screen for a phone, then use extra width for side-by-side comparisons. Keep search and scan within reach. Use compact rows, tabular prices, touch-friendly controls and accessible text labels. Support light and dark themes. Do not rely on colour alone for price judgements.

| Screen | What a shopper sees first | What opens on demand |
| --- | --- | --- |
| Home | Search, scan and market picker | Recent searches, saved items and location preferences |
| Results | Product, brand, size, seller, pack price and comparable unit price | Category filters, pack alternatives, eligibility and source |
| Product | Exact item, quantity selector, best eligible offer, [price gauge](price-gauge.md) and next confirmed deal | Store table, history, calculation, barcode and corrections |
| Scanner | Camera frame, manual entry and a compact result | Store checks in progress, package alternatives and full comparison |
| Basket | One-store total, two-store total and cheapest combination with savings against the selected store | Other useful store counts, missing items, substitutions, fees, deposits and historical comparisons |

Write navigation labels in English, such as **Search**, **Saved**, **Scan** and **Basket**. Provide Danish translations and keep retailer names and product labels as supplied. Retain the query, filters and scroll position when returning from a product. Shareable links should preserve public search intent without exposing a precise location or private list.

Market, language and location are independent. Default to Denmark, DKK and English. Honour a saved language preference and follow browser languages when the shopper selects **Automatic**. A compact market picker should support later expansion. Allow a postcode, a radius or selected stores. Request geolocation only when the shopper chooses it. Without a location, label prices at the scope supplied by the source.

## Search by what the shopper means

| Query | Include | Keep separate |
| --- | --- | --- |
| `hakket oksekød` | Plain minced beef across brands, private labels and butchers, sorted by kr./kg | Pork mixes, patties and vegetable blends |
| `hakket oksekød max 12%` | Products with a known upper fat bound at or below 12% | Products with an unknown range or a higher upper bound |
| `apargessnitter`, `snittet asparges` | Cut asparagus, including split compounds and spelling variants | Soup, potatoes, whole spears and conflicting descriptions |
| `asparges på dåse` | Canned asparagus, with the cut left open | Other preserved candidates with unknown packaging |
| `Monster Ultra White 8-pak` | A verified sealed eight-pack | Loose cans as an optional alternative |
| `8 Monster Ultra White` | Eight verified cans in any permitted pack combination | Different flavours, sizes or excess quantity without consent |

Offer relevant filters such as fat range, organic certification, origin, storage, flavour, package size and membership. Show what a corrected query means and let the shopper change it. Search suggestions can be broad. The cheapest result must satisfy the chosen constraints.

Always show the minimum spend and quantity required for a unit price. A shopper who wants 400 g can spend less on a small pack even when a kilogram bag wins on kr./kg. Use comparable weight bases, including drained weight where verified. Label unknowns separately.

### Check a barcode

1. Ask for camera access on **Scan**. Decode locally and provide manual entry if permission is denied or scanning fails. Stop the camera on exit.
2. Show indexed prices immediately with their age. Check missing or stale sellers independently so one slow store cannot block the result.
3. Distinguish checking, verified match, ambiguous result, no match, unsupported lookup, temporary failure and explicit out-of-stock evidence.
4. After a verified hit, include that listing in subsequent refreshes. A can barcode can suggest multipacks. Identifying the outer pack requires separate evidence.
5. Offer **Se priser** and **Tilføj**. A later continuous scanning mode can add multiple items with visible quantities and undo.

### Decide whether to wait

Put the [price gauge](price-gauge.md) above a detailed history chart. Let users switch between the selected store and the cheapest comparable offer across stores. Offer 30 days, 90 days, one year and all available history. Display gaps and distinguish scheduled prices from past observations.

Lead with a confirmed future price, start date, eligible quantity and potential saving before the shopper's deadline. A flyer saying “flere varianter” is a lead until the exact flavour is verified. Keep predictions separate from published offers. Suppress unsupported probabilities.

### Compare a basket

Keep each line's quantity, allowed substitutions and pack preferences. Compare the chosen store with the cheapest complete two-store and unrestricted options. Favour fewer stops at the same price. List incomplete stores and missing lines separately. Wait for the shopper to approve substitutes before including them in a saved basket’s total. State any limit on the search. Include minimum orders, delivery slots, membership, discounts and fees where known. Separate refundable pant from cost and checkout cash.

For 30, 60 and 120 days, distinguish the sum of each item's independent low from the cheapest complete basket attainable on a single observed day. The first is hypothetical. The second needs a date and comparable purchase terms. Explain missing evidence.

## What makes the first beta useful?

A friend should be able to open the site on a phone, find a generic grocery or scan a barcode, compare at least two sellers where data overlaps and explain why an offer ranks first. They should be able to identify when a price was checked, see a confirmed future offer where available, and understand when there is too little history for a verdict.

Also test that an independent client can discover the API, price an ingredient list in one request and recognise a missing price. Start with these flows and a small set of verified catalogue examples. Expand into basket optimisation, alerts, installable PWA support, public downloads, MCP and forecasting in the [delivery plan](architecture.md#delivery-plan). Hosting recipes, retailer checkout and arbitrary web monitoring are outside the initial scope.
