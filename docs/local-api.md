# Using the local API and MCP tools

Use [OpenAPI](http://127.0.0.1:8765/openapi.json) for the machine-readable routes and [Swagger UI](http://127.0.0.1:8765/docs) to try them. This is the running beta contract. See [the design proposal](public-api.md) for multi-user plans.

## Find a product

All prices, totals and deposits are **øre**, with 100 øre to a Danish krone. `unit_price` is øre per `unit_basis` of `kg`, `l` or `stk` (per egg). Only the original source field `rate` uses DKK per kg or litre. A null unit price means there is no reliable denominator. A missing deposit may mean it is unknown. Dates use the Copenhagen calendar and offer end dates are inclusive.

```sh
api=http://127.0.0.1:8765/api/v1
curl -fsS "$api/stores"
curl -fsS "$api/branches?place=8000&limit=10"
curl -fsS "$api/barcodes/5056784919958?stores=fotex"
curl -fsSG "$api/search" --data-urlencode 'q=Pepsi Max' \
  -d 'qty=1500&unit=ml&flavour=Original&stores=netto&stores=rema1000'
curl -fsSG "$api/search" --data-urlencode 'q=Pepsi Max' -d 'group_by_pack=true'
curl -fsSG "$api/search" --data-urlencode 'q=hakket oksekød' \
  -d 'max_fat_percent=12&sort=unit&limit=5'
curl -fsS "$api/barcodes/5741000123676"
curl -fsS "$api/community/prices?code=5701205001582"
curl -fsS "$api/items/rema1000-213942/offers?packs=8"
curl -fsS "$api/items/rema1000-213942/history?days=90&same_code=true"
curl -fsS "$api/items/nemlig-5071552/packs?pieces=8"
curl -fsS "$api/items/nemlig-5071552/packs?pieces=9"
curl -fsSG "$api/upcoming" --data-urlencode 'q=Pepsi Max'
```

| Route under `/api/v1` | Result |
| --- | --- |
| `GET /stores` | Seller IDs, coverage, dates, channels and available local branches |
| `GET /search` | A paginated page of labelled listings. Use `next_offset` until null. Sort by `best`, `price` or `unit`. Use `include_history=true` to include change points. |
| `GET /barcodes/{code}` | Indexed hits under `items` and name-based leads under `possible`. A malformed GTIN returns 422. |
| `GET /items/{id}` | One current or future listing with `store_name`, source, date, pack, terms, product path and history. Unknown or expired IDs return 404. |
| `GET /items/{id}/last-seen` | Resolve a shared link, including the identifying label for a recently retired price. Never returns a purchasable quote. |
| `GET /items/{id}/offers` | `same_code`, `name_and_size` and `other_sizes` plus separate future offers. Check `pack_conflicts` for conflicting evidence, and read `groupOffer`, `variants` and `member` before making a recommendation. |
| `GET /items/{id}/history` | Newest-first change points and summaries. `days=0` means all. `same_code=true` adds eligible listings. `older_assumed_size` is excluded from summaries. `price_drops_365` has its own one-year window. |
| `GET /items/{id}/packs` | Supply `pieces=1` through `48` for a drink with a known variant and per-piece volume. Returns exact mixes and single-size alternatives per seller, with deposits separately. |
| `GET /upcoming` | Dated future offers ordered by start day. The `future` field on a current REMA listing can also describe its next regular price. |
| `GET /catalog` | Gzip JSON export with raw seller rows and upcoming offers. Use the ETag for conditional requests. The phone uses `?compact=true`. |
| `GET /discoveries` | Recent accepted barcode observations. A verified seller and GTIN can refresh an older single-code shelf listing under its existing ID. Preserve dated offers and scheduled changes. |
| `GET /info` | Local network origin for the host's share and QR buttons and `catalogueETag` for the compact export |
| `GET /community/prices` | Independent Danish [Open Prices](https://prices.openfoodfacts.org/) observations, with [ODbL attribution](https://opendatacommons.org/licenses/odbl/1-0/). Use `?code=...` for a single GTIN. Both support conditional GET. Each entry has a date, an amount in øre and a shop name. Display separately from current offers. |

The default filters include nationwide physical and online listings, excluding member-only prices. `channel=store` and `channel=online` narrow the channel. Repeat `stores` to select up to 128 sellers, use `member=true` to include membership prices and `only_offers=true` to require a marked sale. Read the `areas` map in `GET /stores` for the currently stocked cities and branch IDs. Set one key, such as `area=kobenhavn` or `area=herning`, to include that area's local online prices alongside nationwide listings. Delivery and collection depend on the shop and address. Direct item links can identify a listing outside the selected area.

The search endpoint and `search_prices` report `hidden_member_count` before grouping and pagination. The count respects the other filters. A positive count with `total=0` means that matching prices require membership. Include those prices with `member=true` or MCP `filters.member=true` only when applicable. Counts describe offers, so two offers can represent one product.

### When a source stops updating

Use the listing's `sourceDay` to count calendar days since the last price observation in Copenhagen. Legacy rows fall back to the store date in the original snapshot. A price can be observed daily without changing. Rebuilding the catalogue, a failed lookup and a successful check of a different item do not renew it.

| Days since observation | Search, API and MCP | Basket |
| --- | --- | --- |
| 0–3 | Listed with `stale: false` | Eligible subject to normal purchase terms |
| 4–7 | Listed with `stale: true` and the observation date | Excluded from totals |
| 8 or more | Hidden from normal results. A saved ID can still resolve via `/items/{id}/last-seen` without quoting the price. | No current price |

Fixed offers with both `starts` and `ends` follow their inclusive dates. End years from 2099 onward indicate open-ended prices. Earlier expirations, purchase-limit evidence and stricter collector freshness rules still apply. The raw `/catalog` exports retain observations. Reapply these rules when the day changes, even if the ETag stays the same. A new observation makes the listing eligible again even if the price is unchanged.

### Stores and flyer matches

`GET /api/v1/branches` and `find_branches` accept a postcode or city prefix in `place`, an optional `store`, `limit` and `offset`. The `stores` field includes every matching chain across pages. Addresses come from [Fødevarestyrelsen](https://www.findsmiley.dk/om-smiley/statistik-og-data/hent-smileydata). Do not infer branch stock or prices from an address. The browser searches the embedded directory locally.

For directly checked grocery ads, `printedRate` (when present) is the printed price in øre per kg or litre. `flyerLink` opens the retailer page and `storeNotice` reports known format exclusions. Carry those restrictions into any shopping recommendation. Missing restrictions do not guarantee availability.

A barcode response separates `flyer_matches` from `items`. A named flyer variant can match the size and flavour without printing a GTIN. Report its source, dates and any membership terms separately. A `memberOffer` points to a conditional price. Its `publicOffer` counterpart links back to the regular listing.

With the [optional eTilbudsavis importer](etilbudsavis.md), look for `source` set to `etilbudsavis` in search, `GET /upcoming` and the MCP tool `upcoming_offers`. The observation date is `sourceDay`. The individual offer's `starts` and `ends` are inclusive Danish dates and can differ from the cover dates. The importer always samples København, regardless of the server or shopper location. An ad supplies no barcode or branch stock information. App and member prices require the member filter. A zero `qty` means the metric pack size is unknown.

For BilkaToGo, `source: "bilkatogo-live"` identifies an online price. When the same product card supplies one unambiguous, unrestricted EAN, `codeSource` is `bilkatogo-product` and `codeObserved` is the collection date. A matching secondary record can add a link or category. A barcode from that secondary record alone is marked `madpris-sku`. The website, `GET /barcodes/{code}` and MCP `barcode_prices` use the same index. Use `channel=store` to exclude delivery and pickup prices.

The `image` URL alone cannot establish pack size, availability or price. The website requests thumbnails from the same origin at `/api/v1/photos/{item_id}`. A missing photo has no effect on a barcode match.

### Online stock

For selected BilkaToGo listings, `stock.day` is the Danish observation date, `stock.checked` counts the online locations reporting a stock flag, and `stock.inStock` counts those reporting availability. A response with 12 of 18 locations says nothing about a particular pickup point. A missing `stock` field means there is no verified count. A stock check leaves the price, `sourceDay`, deposit and purchase terms unchanged.

The importer removes a BilkaToGo listing if every location in a complete stock report says it is sold out and the report is at least as recent as the price. It also honours the latest explicit Nemlig shelf status. Current search, barcode results, baskets and both MCP transports use this filtered catalogue. The two home feeds and `GET /deals` require a positive check today or yesterday to feature secondary BilkaToGo prices from Madpris. An unchecked secondary price can still appear in search. Physical store offers are independent.

Both catalogue exports include a `soldOut` map from listing ID to check date for observed online sellouts. It can include barcode lookup IDs. A retired `GET /items/{id}/last-seen` or MCP `resolve_listing` response can include `sold_out_on`. A saved ID can keep its label without contributing a price to a basket. These reports describe the last check and can change on the next import.

### Monthly price drops

`GET /items/{id}/history` includes `monthly_price_drops` for eligible series even at a shorter chart zoom. The interval covers 24 completed months with a full 35-day follow-up. For each calendar month, `records` counts dated observations and `starts` lists completed drops by start day and lowest recorded price. `repeated_months` lists calendar month numbers (January is 1) with a qualifying drop in both periods. A null result means insufficient evidence. The MCP summary returns `counts` oldest first and uses null for months without observations. Do not promise a future price from this pattern.

### Whole packs of a known item

Pass `packs=1` through `999` to `GET /items/{id}/offers` or the `compare_prices` MCP tool. Read `quantity.now` for current single-seller prices, sorted by total before pant. A returned `deposit` covers the whole quantity. Null means the deposit is unknown. A documented price after a limit is applied to extra units. Without that price, the listing drops out of single-store quotes when the cap is exceeded. A name match or mixed flyer alone cannot support a quantity quote.

`quantity.two_stores` contains a cheaper way to divide the quantity between two sellers, or an available combination when neither shop can supply the requested count alone. The field is null if a split cannot help. Both listings and the original selection must share one unrestricted barcode with compatible pack information. Each line shows its own quantity, cost and deposit. `savings_vs_single` is null if a one-store quote is unavailable. Use `basket_path` to open the two lines on the phone.

Store charges are optional estimates. Supply one `fee=seller:øre` per seller or use the MCP argument `store_fees={"spar": 300}`. Each estimate, from 0 to 9,999,999 øre, applies once per seller. `subtotal` is merchandise alone and `total` includes the stated `fee_total`. `with_deposit` is null when any deposit is unknown. The service does not check minimum orders or fetch delivery rates.

```sh
curl -fsSG "$api/items/rema1000-213942/offers" -d 'packs=8&channel=store'
curl -fsSG "$api/items/rema1000-213942/offers" -d 'packs=8&fee=bilkatogo:2995&fee=nemlig:2995'
```

`quantity.announced` uses published start dates. Signed changes compare against the same listing today and the cheapest eligible choice today, including a beneficial split. A negative number means a saving. `first_lower` is the earliest dated single-store option beating today's best eligible price. It is null without a current baseline or a confirmed saving. Historical patterns and today's offers cannot establish a future price.

For example, on 27 December 2026 [REMA's 1.5 l Pepsi Max](https://shop.rema1000.dk/varer/213942) was 800 øre for the first six and 2,053 øre per bottle thereafter. Eight cost 8,906 øre and another 2,400 øre in pant. `quantity.product_path` opens [the same calculation](http://127.0.0.1:8765/?item=rema1000-213942&packs=8) with current prices and the recipient's filters. Use `item.product_path` for just the item.

### Search spelling

Use `o` or `oe` for `ø`, `a` or `ae` for `æ`, and `a` or `aa` for `å`. For example, `sodmaelk` finds `sødmælk`. Common Latin accents are optional, so `cafe` and `café` work alike. Spelling alternatives apply to discovery only. Product identity, barcode matching and display names keep the original evidence.

### Grouped search

For the default website view use the following requests. API searches return individual listings unless you request grouping.

```sh
curl -fsSG "$api/search" -d 'q=Fireball' -d 'group_by_product=true'
curl -fsS "$api/products/fireball-70-cl?days=90"
```

With MCP, pass `group_by_product=True` to `search_prices`, then pass the returned `productKey` to `compare_product(product_key=...)`. Apply the same filters to both requests. Current text search supports one grouping mode at a time. Barcode and upcoming queries use individual listings.

Each combined hit represents the cheapest matching pack. `product_group` includes the comparison path, seller and listing IDs, and an optional `upcoming_saving` in øre relative to the cheapest eligible price today. This requires a dated announcement. The comparison endpoint also returns store histories and upcoming offers.

Product keys normally require a shared unrestricted GTIN, size and count. Reviewed named flyer options in `shared/dk-product-links.json` can join a comparison without acquiring a barcode. A matching mixed ad stays searchable for its other products. Flyer rows stay out of historical series. Keep basket actions tied to the listing ID.

Product comparisons and item history default to 365 calendar days including today. Pass `days=0` for all recorded history.

The comparison also returns `prior_lows` for the preceding 30, 60, 120 and 365 complete days. These fixed windows are independent of the chart's `days` option. Each entry gives the minimum recorded change in øre, its latest date, the seller and the number of distinct dates observed. Missing windows are omitted. Today's prices, flyers and inferred historical sizes are excluded.

The importer also checks flyer titles against catalogue listings for brands in `shared/dk-flyer-brands.json`. A `nameMatch` indicates a single candidate product with matching normalized title and metric size. Verify the variant and conditions before purchase. To inspect unresolved names locally, run `uv run --locked python flyer_matches.py` from `backend/`. Review candidate titles against the original offer before expanding the brand list.

#### Strict pack grouping

Set `group_by_pack=true` or call `search_prices(group_by_pack=True)` from MCP to combine unambiguous listings before pagination. `listing_total` counts listings before grouping. `total` and `next_offset` describe the grouped result. A combined result shows the cheapest listing, with `pack_group` recording the seller IDs, listing IDs and highest price. Open the representative's offers for conditions and alternatives. Search filters determine which sellers can be grouped.

The shared barcode, metric size and pack count must agree. Membership offers, variant groups, duplicate prices from one seller, uncertain sizes, stale and upcoming prices stay separate. A conflicting barcode match in `pack_conflicts` needs a label check before comparing units or substituting a purchase. For cordials, `preparedMl` refers to diluted volume. Only `qty` in ml can support a price per litre of concentrate.

The offers response also includes `lower_price_leads`, a subset of `name_and_size` with a cheaper, equally recent or newer price in the same store and a suggested barcode. Each lead identifies the separate `barcode_listing_id`, `barcode_price`, `barcode_day` and `barcode_source`. Request a label check before using a lead. It cannot replace a barcode match in a quote. When `limitEvidence` is present the planner caps a shelf price using a closely matching ad. Inspect its `id` and `through` date for the original conditions.

### Pack comparisons

Broad searches such as [sugar-free cola](http://127.0.0.1:8765/api/v1/search?q=sukkerfri%20cola) and [energy drinks](http://127.0.0.1:8765/api/v1/search?q=energidrikke) span brands. Use a named listing as the starting point for [24 Coke Zero cans](http://127.0.0.1:8765/api/v1/items/rema1000-212650/packs?pieces=24&container=can) or [nine Red Bulls](http://127.0.0.1:8765/api/v1/items/bilkatogo-73856/packs?pieces=9). The pack calculator supports Pepsi Max, Monster, Coca-Cola, Red Bull, Faxe Kondi and Booster when the variant and volume are known. A search for `8 Red Bull 250 ml` finds listed eight-packs. Request `pieces=8` for alternative combinations.

On a listing, `drinkName` contains a normalized label and `name` preserves the shop title. Where available, `packLabels` cites the manufacturer catalogue pages used to verify pack, container and variant. All listed barcodes must agree. The seller's price and stock still come from the retailer source. A `variantConflict` prevents automatic substitutions, grouping and checkout. It can flag contradictory caffeine information even if the barcode and size match.

The anchor listing supplies the drink family, flavour and container size. For an exact quantity, read `plans`. Each plan has a store, total before pant, separate deposit information and parts. Multiply each part's `packs` by `pieces_per_pack` to check the count. The first result for nine White Monsters can be one eight-pack plus one single. Changing `pieces` leaves the volume of each can unchanged.

When available, the top-level `product_path` opens this calculation in the browser. The [nine-can example](http://127.0.0.1:8765/?item=nemlig-5071552&pieces=9) uses `pieces=9`. The [Pepsi Max can comparison](http://127.0.0.1:8765/?item=spar-5741000139769&pieces=24&container=can) also fixes the container. `pieces` accepts 1–48 individual units. The separate `packs` parameter is for whole retail packs, and takes precedence if both are supplied. The MCP `compare_packs` tool returns `product_url` and optionally `share_url` for opening the comparison. The basket link on each plan selects actual listings and counts.

Supply `container=can` or `container=bottle` to require evidence for that packaging. The MCP `compare_packs` tool accepts the same argument. The default `any` allows both types and records with unknown packaging. Danish text searches such as `24 dåser Pepsi Max 33 cl` also constrain packaging. A leading quantity in a search asks for one listing with that count. For other possible combinations use [24 cans](http://127.0.0.1:8765/api/v1/items/nemlig-5605602/packs?pieces=24&container=can) or [24 bottles](http://127.0.0.1:8765/api/v1/items/nemlig-5605602/packs?pieces=24&container=bottle). The two requests use the same flavour and volume.

`with_deposit` is the amount before delivery including deposit, or null if any deposit is unknown. A tied merchandise price favours the lower known deposit. In a plan part, `deposit_source` of `pant-rate` means estimated from reviewed packaging and the [Danish rates](https://danskretursystem.dk/om-pant/pantmaerker-og-pantsatser/). `no-dk-pant` indicates an explicit zero. A non-null `expected_deposit` warns that a seller displays a different amount. Use the store's reported amount for that offer and verify at payment. `minimum_units` is already included in that listing's price, and `preorder` indicates an advance order. Personal delivery estimates are applied by the browser or a separate basket quote.

Keep `flyers_check_variant` separate. These are ads for exactly the requested pack count with multiple possible variants. A `picturedVariant` means a reviewer saw the product in this exact ad. It cannot establish the barcode, available flavours in a particular shop or stock. Never add those rows to an exact purchase plan automatically.

### Sharing a result

The interface defaults to English and can be switched to Danish. Links keep the recipient’s language and use the same English parameters in either language. Use `?q=` for search, `?product=` for an aggregated comparison and `?item=` for a single listing. Add `packs` for retail packs or `pieces` and an optional `container` for individual drinks. Open baskets use the `#basket=` fragment.

Existing links using `vare`, `produkt`, `antal`, `stk`, `emballage` or `#kurv=` still open. Sharing them again generates the English form. Product IDs and stored preferences stay the same.

Use the listing's product path on the same origin as the app, for example [a 1.5 l Pepsi Max](http://127.0.0.1:8765/?item=rema1000-213942). The browser can use `shareOrigin` from `/info` to substitute the configured private network address when the host uses localhost. This address is intended for devices on the trusted LAN. The server does not store shared carts. The optional `#basket=` fragment is decoded locally and the recipient must accept a preview. Its format is internal to the UI. Use the JSON endpoints below for agent integrations. The local MCP adapter provides `product_url` on localhost and an additional `share_url` for the phone when the private bridge is configured. Both identify the same item. For an explicit count, use the URLs inside `quantity`. Eligible complete shopping plans from `/items/{id}/packs` and `/baskets/quote` can include a `basket_path`. The MCP adapter provides `basket_url` and, on the configured LAN, `share_url`. Omit the handoff if a path is absent, for example when a plan exceeds the link size limit. The agent still contacts only the loopback API.

### Category and label filters

`GET /categories` lists the supported `departments` and `labels` alongside the original category counts. Try `GET /categories?department=dairy&label=organic` for current packs sorted by price, or `GET /search?q=mælk&department=dairy&label=organic` to narrow a text search. The same parameters work in `browse_categories` and `search_prices` on either MCP transport. Category browsing excludes stale or ambiguous items. Use `upcoming=true` on a search for future prices.

The filters apply before counts, grouping and pagination. A filtered listing includes `label_evidence`, for example `{"organic":"retailer"}` for a source marking and `{"organic":"name"}` for wording in the product name. These are seller claims. Missing evidence is unknown. See the [Danish mappings](../research/danish-shelves.md).

## Price ingredients and compare a trip

Both calls read the local index. Use a unique caller-provided line ID and exactly one of `query` or `item_id`. An ID restricts alternatives to the same listing or compatible barcode. Free text allows brand substitutions. Review the returned products. Text matching cannot verify recipes, allergens or dietary suitability.

English and Danish terms in the [ingredient vocabulary](../shared/dk-staples.json) share their matching rules. For example, `salted butter` and `saltet smør` both require an explicit salted variant. A drink search can specify `24 cans Pepsi Max 33 cl` or `24 dåser Pepsi Max 33 cl`. In a basket request, supply the required amount and unit separately, such as `{"id":"drink","query":"Pepsi Max 33 cl","amount":24,"unit":"can"}`.

Browsing an ingredient category may show more varieties than a shopping list uses. For example, an `onions` or `løg` line in a batch, quote or dated plan asks for ordinary onions. Specify `spring onions`, `shallots` or `red onions` to price those varieties. A dated plan can also include them in a line’s explicit `alternatives`.

```sh
order='{
  "market":"DK",
  "channel":"store",
  "stores":["rema1000","netto","fotex","spar"],
  "lines":[
    {"id":"beef","query":"hakket oksekød","max_fat_percent":12,"amount":800,"unit":"g"},
    {"id":"drink","item_id":"rema1000-213942","amount":2,"unit":"pack"}
  ]
}'
curl -fsS --json "$order" "$api/offers/batch"
curl -fsS --json "$order" "$api/baskets/quote"
```

- Both requests accept 1 to 50 lines. `unit` accepts `pack`, `piece`, `can`, `bottle`, `kg`, `g`, `l` or `ml`. The default is one pack. Counted units must be whole. Measured amounts round up to enough whole packs of one listing. Use the separate pack endpoint to combine sealed sizes and singles.
- Batch returns up to ten candidates per line, using `matched`, `no_match`, `ambiguous`, `stale` or `limit` to explain coverage. Unknown container counts and uncertain prices do not get a total.
- Quote returns complete single-store plans, a two-store option when available, an unconstrained split and the best eligible plan. Supply `max_stores` of 1 or 2 to restrict the search. Merge repeat requests for the same product first. A plan that could count the same limited offer twice is rejected. This can hide feasible alternatives for overlapping broad queries.
- Check `complete` before quoting `best.total`. Unresolved lines and store constraints can prevent a complete plan. Stock, minimum orders and expenses the caller did not specify remain unchecked.

To compare the cost of extra stops, omit `max_stores` and use the same stores, filters and fees for the whole request. Each entry in `single_store` covers the entire basket. Choose the shopper’s preferred store from that array, or the first entry for the cheapest one-stop shop. Subtract `two_stores.total` and `best.total` from that store’s `total` to get the respective savings in øre before deposits. Skip missing options and avoid recommending extra stops for zero or negative savings. If `split_limited` is true, describe the result as the best found.

If a shop lacks a full quote, `store_coverage` counts matched lines. A partial basket cannot be used as the savings baseline. The [browser comparison](shopping.md#compare-stores) runs locally and can also show intermediate store counts. Its substitute selections are local to the preview. Use an approved product’s `item_id` for a new quote when a specific substitute is agreed.

### Basket history

Set `history_days` on a quote or MCP `quote_basket` call to 30, 60, 120 or 365. A complete quote returns `history` for the whole packs in `best.assignments`. An ingredient query is resolved to the chosen pack first. `chosen` follows those exact listings and `same_code` also considers verified equivalent packs in eligible stores.

```sh
curl -fsS --json '{
  "history_days":120,
  "lines":[
    {"id":"pepsi","item_id":"rema1000-213942"},
    {"id":"zero","item_id":"rema1000-213865"}
  ]
}' "$api/baskets/quote"
```

In the 27 December 2026 catalogue, `same_code.independent_low.total` was 1495 øre. Those two lows were on different dates. `same_code.same_day_low.total` was 2000 øre on 25 September, the cheapest of 22 dates with a record for both products. Each sum has a `lines` breakdown with listing, shop, date, price and pack count. Ties use the most recent date.

Check `missing` for lines without a reliable observation. Both lows are null if any line is missing. When the lines have no overlapping records, only the independent total is available. These are sparse price changes multiplied by pack count. They omit historical purchase limits, multibuys, maximum store counts, availability, pant and extra costs. `current_subtotal` includes current quantity terms and excludes pant and fees.

### Optional cost per seller

`POST /baskets/quote` and the MCP `quote_basket` tool accept `store_fees`. Set an estimate in integer øre per seller using IDs from `GET /stores`. Use a value from 0 to 9,999,999. Unknown IDs and non-integers are rejected. The following example compares two stores with a hypothetical 29.95 kr. pickup cost at one.

```sh
curl -fsS --json '{
  "stores":["rema1000","bilkatogo"],
  "store_fees":{"bilkatogo":2995},
  "lines":[{"id":"drink","item_id":"rema1000-213942","amount":8}]
}' "$api/baskets/quote"
```

In each plan, `subtotal` is the merchandise cost. `store_fees` contains only the nonzero amounts applied once for the sellers actually used. `total` is `subtotal + fee_total`. `with_known_deposit` adds `known_deposit`. Links contain only listing IDs and counts. A browser opening one applies its local settings. With no supplied costs, `total` retains its original meaning.

The split checks whether skipping a shop saves more in fees than it adds in merchandise. When totals tie, PriceScout favours fewer shops, including for trips to three or more stores. The search checks potential savings first and stops after 256 allocations. If `split_limited` is true, the cap or an overlap prevented a full comparison. Report the result as the best plan found among the options evaluated.

## Optional discovery

The web app stores only complete catalogue responses with the explicit `X-PriceScout-Catalogue: public` header and without a private or no-store cache directive. Restricted exports omit the marker. Automatic offline updates require an opt-in and never cache individual API queries.

`GET /api/v1/previous?q=blossa%20gl%C3%B6gg&stores=fotex,bilkatogo` searches dated barcode observations. Omit stores for all chains. Each result includes a code, store, name, price in øre and observation date. These prices cannot confirm availability. Use the separate flyer archive for expired adverts without barcodes.

Only `POST /api/v1/checks` can start an external barcode price lookup from a shopper request. `GET /api/v1/checks/sources` returns the supported stores, source coverage and reference branches without a product query. Send `{"code":"5741000119020","stores":["bilka","fotex","netto","rema1000"]}` to check just the missing selected stores. A fresh exact listing in a different store does not suppress these checks. With only `code`, fresh indexed matches return immediately. If all matches are stale or hidden, the usual rate-limited lookup can run. Set `refresh` to true to check all missing sellers. Local and invalid codes cannot trigger external checks.

The scanner uses the full supported store list independently of saved shopping filters. It skips fresh exact public listings both in the browser and on the server. A member-only price, an ambiguous pack or a local delivery listing cannot answer an unrestricted store lookup. Local prices from the downloaded catalogue appear separately, with the area and shop. Simultaneous scans share a per-source lease. Successful branch checks are reused for up to one hour and expire at local midnight. The shopper can turn off automatic checks. Opening a link and ordinary searches stay local.

Send `Accept: application/x-ndjson` with a store selection or `refresh: true` to receive one JSON object per line. Each update replaces the previous one. Objects with `partial: true` include intermediate prices. Only the final object omits `partial`. If its `status` is `pending`, another request holds the lease and the client can poll after two seconds. Ordinary JSON responses retain the single-result format.

The response separates nationwide `items` from reference-store `branches`, with per-store `coverage` and per-provider `sources`. Each branch observation has an exact barcode, store, branch number, Copenhagen date and price in øre. `depositRequired` with `deposit: null` means a fee is indicated but the amount is unknown. The [verified reference branches](../research/README.md#salling-barcode-checks-31-december-2026) are Bilka 5253, Føtex 2230 (`fotex`) and Netto 7339. BilkaToGo remains a separate online seller.

The scanner shows each reference price under the chain name and warns that local prices may vary. If both lists contain the same seller, pack, channel and purchase terms, the scanner shows the direct shelf observation first, with the catalogue price underneath if it differs. Branch results never enter the national snapshot, discovery feed, basket planner or recheck queue. The server sends only the code and fixed lookup parameters to Madpris, REMA 1000 or the relevant Salling shop. It sends no scanner image or device, location or account details.

A pending lookup may return 202 with `Retry-After`. The result reports `indexed`, `found`, `sold_out`, `no_match`, `pending`, `busy`, `unsupported` or `unavailable`. Per-store `sold_out` means a dated retailer report rules out a secondary price for that online listing. The seller contributes no current item. There is no client-supplied source URL or forced refresh. See [the collection notes](local-beta.md) for the budgets. A verified miss says nothing about unindexed sellers.

## Receipt privacy

**Saved → Receipts & spending** is browser-only. No upload endpoint or MCP tool is involved. A photo import downloads the local OCR worker, WebAssembly code and Danish language data under `/receipt-ocr/`. The only persisted receipt fields are the approved store, date and item descriptions, types and signed line totals in øre. This browser also stores the optional monthly budget. Neither the catalogue nor the portable download contains the history.

## Online shopping links

`POST /api/v1/baskets/quote` and the MCP tool `quote_basket` can include a `store_link` for a complete online plan from one supported retailer. `POST /api/v1/baskets/plan` and `plan_shopping` can include it on individual trips for today. This is separate from the `basket_path` preview in PriceScout. Treat the URL as private. Offer it to the shopper for review without fetching, preloading or unfurling it.

Nemlig accepts SKU and quantity pairs. BilkaToGo lists product numbers together and requires the shopper to choose quantities. The app builds these links locally and also previews partial matches with exclusions. Links are limited to 50 distinct products. No account data, prices or search text are included. PriceScout has no checkout integration.

## Live baskets

`POST /api/v1/baskets/live` accepts a JSON request and the `X-PriceScout-Token` header. Create the invitation token locally with 32 random bytes encoded as lowercase hex. Share the token only via a private invitation fragment `/#live=…`. All participants can edit. Keep the separate creator key off the link. Responses use private, no-store caching.

- `{"action":"create","items":{"rema1000-211240":{"count":2,"done":false}}}` returns the complete map, `revision` 1, an expiry timestamp in Unix seconds and a one-time `owner` key.
- `{"action":"read"}` returns the map, revision and expiry. A missing, expired or deleted basket returns 404.
- `{"action":"change","revision":1,"items":{}}` replaces the map conditionally. On 409, read again and reconcile before retrying. Up to 100 lines with integer counts from 1 to 999 are allowed. Additions and increases use the public catalogue and respect purchase limits.
- `{"action":"delete","owner":"…"}` revokes the link immediately. A basket expires 30 days after its last write. Neither the invitation nor the creator key is stored in clear text on the server.

## Optional price notifications

`GET /api/v1/alerts` reports availability and, when enabled, the public application key for PushManager. A user gesture and permission are required. The site sends `POST /api/v1/alerts` with a random device secret in `X-PriceScout-Token` (64 lowercase hexadecimal characters). Keep it out of query strings and logs. A registration contains the browser's `subscription` (endpoint and keys), and `preferences` (language, selected stores, area, channel, membership, up to 100 target listing prices in øre and 20 watched searches). To revoke, send `{"enabled":false}` with the same header. This is separate from bearer-token and cookie authentication.

The public refresh worker applies the same current-price logic as **Saved**. Delivery uses Web Push for supported Google, Apple and Mozilla browser endpoints. A generic message links to `/#saved`. PriceScout forgets registrations on revocation, on an expired push endpoint or after 90 days without a sync. No receipt, basket, account identity or private catalogue enters the worker.

## Plan a week of shopping

Send `POST /api/v1/baskets/plan` or call `plan_shopping` with the same object under `plan`. For example, the following request covers seven days starting today. Adapt queries to the conversation and combine repeated amounts before planning.

```json
{
  "stores": ["netto", "fotex", "rema1000", "superbrugsen"],
  "channel": "store",
  "max_stores": 2,
  "max_trips": 2,
  "minimum_trip_saving": 2500,
  "budget": 40000,
  "store_fees": {"fotex": 1200},
  "items": [
    {"id": "beef", "query": "hakket oksekød", "unit": "kg", "amount": 0.8, "max_fat_percent": 12, "allow_frozen": false},
    {"id": "milk", "query": "minimælk", "alternatives": ["letmælk"], "unit": "l", "amount": 2},
    {"id": "eggs", "query": "æg", "unit": "piece", "amount": 10}
  ]
}
```

- Set `from` and `deadline` to inclusive Copenhagen dates in YYYY-MM-DD format, within today and the next 13 days. Use per-line `earliest` and `latest` for fresh ingredients. Storage life and actual stock are unknown. `allow_frozen: false` excludes recognised frozen items. Missing freezer information is inconclusive.
- Use up to 50 items, with optional unique IDs. An omitted ID defaults to its one-based position as a string. Pin `item_id` for a specific listing or confirmed barcode equivalent. A text query permits product substitutions. Up to four additional approved queries can share its amount and unit. Review the chosen names. One line uses one listing and whole packs, with any surplus in g, ml or counts.
- A query or a direct flyer ID can use a structured single-product ad with a known pack and validity window. Lines with `confidence="flyer"` carry the source and dates. Check the advertised pack in store. A shelf ID or barcode never picks an ad by name alone. Mixed variants, variable weights and starting prices stay out of dated totals.
- Choose one to three shops and visits. Each shop/date pair counts as a visit with its own fee. The planner compares up to 60,000 combinations, keeping the cheapest eligible choice per line per visit. Searches stop at 1,500 distinct candidates per line. Overlapping lines that may reuse the same promotion are skipped. Treat `search_limited` as a warning that other plans might be cheaper.
- `recommended`, `cheapest`, `fewest_trips` and `today` are zero-based indices into `plans`. They may coincide. A null index means unavailable. The recommendation favours plans within budget and adds the requested saving threshold to the ranking cost for each extra trip. Displayed totals only include merchandise and actual supplied fees. If all plans exceed budget, inspect `over_budget_by`.
- Check `complete` before quoting a total. A partial plan covers matched lines only. `missing` gives reasons and may include `review_only` products with unconfirmed packaging. Neither budget success nor savings are asserted for partial lists. A missing today comparison never implies a saving. Future dates require published evidence. A flexible line has another date at the same shop and price, subject to the rest of the schedule.
- Trip links carry item IDs and counts. Opening them checks current prices again. Include the intended date in the message. Keep `known_deposit` separate from budgets. Membership, limits and local availability still apply.

## Discovery and evidence

| MCP tool | Local route under `/api/v1` | Use |
| --- | --- | --- |
| `find_deals` | GET `/deals` | Browse without a query or filter by `q`, category and shops. Defaults to 15% below the median of at least five prior records within 90 days. |
| `evaluate_price` | GET `/items/{id}/evaluate` | Optional pack `price` in øre. Distinguishes historical changes, observed days and estimated sale timing. |
| `compare_batch` | POST `/comparisons` | Send `{"item_ids":["rema1000-213942"],"days":90}` under MCP argument `comparison`. Up to 20 IDs and five eligible offers per ID. |
| `browse_categories` | GET `/categories` | List indexed categories and available department and label keys, then pass `category`, `department` or `label` to browse matching current packs. |
| `source_coverage` | GET `/sources` | Inspect source dates, flyer coverage and stale counts. The MCP wrapper accepts an optional store. |
| `search_flyer_history` | GET `/flyers/history` | Search expired ads by `q` and optional `store`. Revisions can overlap. |
| `resolve_listing` | GET `/items/{id}/last-seen` | Recover retired listing details and review current barcode candidates. |
| `food_label` | GET `/items/{id}/label` | Read available REMA ingredient declarations, emphasised text and optional cached nutrition data. |

The label reader never contacts a retailer or another API. `status` is `unknown` when no evidence is available. The product panel and `food_label` use the same data. The reader can reuse a REMA declaration for a pack from another store only with an unambiguous match to a compatible current REMA pack in the visible catalogue. Open Food Facts data requires one unrestricted barcode confirmed by the cache. Use `declaration_source`, `sources`, `nutrition_basis` (100 g or 100 ml when supplied) and `nutrition_modifiers` alongside the values. The provider can use the `_100g` key suffix for either basis.

To cache selected public products from [Open Food Facts](https://openfoodfacts.github.io/openfoodfacts-server/api/) separately, run `uv run --locked --extra agents python -m sources.food_labels 5741000123676 5060337502290` in `backend/`. This explicit command sends the given codes, accepts up to 20, and reuses entries for seven days. The local reader can still show older cached entries. Preserve source, barcode and ODbL attribution. Nutrient keys retain the provider's units. Check the actual package for allergies. Neither missing tags nor retailer typography establishes safety.

## Optional read-only MCP

### Remote clients

Add `https://pricescout.herogamers.dev/mcp` as a Streamable HTTP server with no authentication for public prices. Try asking “Where can I buy Pepsi Max 1.5 L this week, and how does the cheapest price compare with the last year?” The endpoint accepts MCP POST requests. Opening it in a browser returns 405.

For self-hosting, enable [remote MCP on NixOS](nixos.md) or install the `agents` extra and set `PRICESCOUT_MCP=1` with the HTTPS `PRICESCOUT_PUBLIC_ORIGIN` behind the same trusted proxy as the public API. The endpoint is stateless. Each request must fit in 64 KiB. Each client IP has 60 MCP requests per minute and shares the usual API limits for the underlying operations. Calls use the existing catalogue and return links on that HTTPS origin.

On hosts with private collectors, clients that support custom headers can send `Authorization: Bearer <access_token>` from a JSON login on each request. Tokens expire and are lost on service restart. MCP ignores browser cookies. Keep credentials out of URLs and chat prompts.

### Local stdio clients

Run the HTTP service first. With the optional [official Python SDK](https://github.com/modelcontextprotocol/python-sdk) installed, a local MCP client can start a stdio subprocess. Replace the example absolute directory with the path on the machine running the client.

```json
{
  "mcpServers": {
    "pricescout": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/openprices/backend", "run", "--locked", "--extra", "agents", "python", "agent.py"]
    }
  }
}
```

The adapter uses the loopback API on port 8765. It opens no listener and only reads the local service. In addition to the planning and discovery tools above, use `list_stores`, `find_branches`, `search_prices`, `barcode_prices`, `community_prices`, `compare_prices`, `price_history`, `compare_product`, `upcoming_offers`, `compare_packs`, `price_ingredients` and `quote_basket`. The last two take `ingredients` and `basket` objects respectively, with the same fields as the HTTP bodies above. The other tools take optional nested `filters` where applicable. External barcode discovery is excluded.

Three optional MCP prompts take a free-text `preferences` argument. Try `meal_plan`, `deal_hunt` or `shopping_trips`. Use `compact=true` on `compare_prices` to limit the quantity response to three offers per period.

For a short response, the adapter returns up to three ingredient candidates, 15 listings per comparison group and 30 changes per historical series. Quote summaries keep full assignments for the winning plan. REST exposes the longer results. Run `uv run --locked --extra agents python verify_agent.py` from `backend/` to exercise the real stdio client against the local catalogue.

### Price sources and expired flyers

Open **Stores → Source health and flyer archive** on the connected site. This panel reads the local service. A search there never contacts a retailer.

```sh
curl -fsS "$api/sources"
curl -fsSG "$api/flyers/history" --data-urlencode 'q=Pepsi Max' -d 'store=netto&limit=10'
```

`GET /sources` counts primary price evidence before grouping, including overlapping listings. In the totals and each store and feed, `current` includes visible `stale` prices. The panel subtracts these to show current and older prices separately. `aged_out` counts observations hidden for age in the loaded snapshot. Ended offers are separate. Missing counts mean zero. The API and MCP `source_coverage` report the inclusive age limits in `freshness.freshDays` and `freshness.visibleDays`.

The in-store subtotal excludes membership, local delivery and online shops. Its aggregator count covers Daglige Priser, eTilbudsavis, Hverdag, Madpris, MineTilbud and Tilbudsugen. Other providers include shopping platforms. A smaller aggregator share alone does not establish independence. Barcode and historical enrichment can have different origins.

`collection` describes the latest attempted run, which can differ from the published snapshot. A successful collector may have reused its cache. Check the store dates and older-price counts. The optional `review` compares consecutive publications. It flags feeds losing more than half of at least 50 listings and shows up to 50 same-name, same-source SKU changes in metric quantity or price by a factor of three. Treat these as review candidates. Promotions and measurement corrections can explain them.

`GET /flyers/history` searches expired ads by words in the archived label, newest end date first. The required `q` takes 2–100 characters. Optional `store` uses the seller ID and `limit` defaults to 50 with a maximum of 100. Prices are in øre. Terms vary by publisher. A single campaign may have revisions, membership prices and multiple independent reports. Never sum them as sales or use an archived price in a current basket.

The daily collector refreshes the current Hverdag archive at most weekly after a successful download. Each normal build retains dated flyer facts in `data/flyers.sqlite`. A cached build also imports available `data/benchmark/tilbud-YYYY.json` files. Preview builds leave this database untouched. Only offers ending before the Danish calendar day appear in archive search.

The [mobile view in English](images/sources-mobile.png) and [desktop view in Danish](images/sources-desktop.png) simulate five days without a refresh using the 29 December 2026 snapshot. Prices already several days old at publication disappear first.

Current Coop flyer offers also link to each chain’s weekly publication. See [365discount on mobile](images/coop-flyer-mobile.png) and [SuperBrugsen on desktop](images/coop-flyer-desktop.png). These links change with the weekly edition.

## Previous prices in the app

On an older listing with one verified global barcode, choose **Find same barcode** to see other prices. Use **Check missing stores** to request a lookup at supported stores. When a name has no current results, choose **Search previous prices** to query the local archive for the selected stores. Each barcode has its own **Check price** button. A normal search never triggers an external check. See the [mobile example](images/previous-mobile.png) and [desktop example](images/previous-desktop.png). Run `node previous.mjs` from `frontend/` with the December Blossa observations available to verify the history view and simulated price responses.
