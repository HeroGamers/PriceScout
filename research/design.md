# What to build first

Start with a watchlist of packaged groceries in Denmark and a single question per item. What is the cheapest way to get the quantity I want before my deadline? Use the [source checks](README.md) to choose inputs. A small SQL database, a scheduled import and a read-only query interface are enough to test the idea.

## Keep the evidence separate from the match

| Record | Purpose |
| --- | --- |
| Source run | Source, retrieval time, source timestamp, scope, parser version, success, expected and actual pages, row counts, permitted uses. A failed or partial run cannot retire listings. |
| Listing | Source, catalogue namespace, retailer SKU and version. Retain the source name and quantity. Split versions on a material change to pack size or variant. |
| Identifier claim | Listing version, raw code, scheme, issuer scope, packaging level if known, first and last seen, evidence. Several claims per listing are normal. |
| Trade item | Internal ID for one purchasable package. A contents relation links a pack to its component item with a quantity. A variant groups verified alternatives such as the White can and its multipacks. |
| Match decision | Listing version, candidate item, accepted, rejected or unresolved, evidence, method and decision date. Preserve corrections without overwriting price observations. |
| Price observation | Listing, seller, channel, branch or delivery zone if known, amount in minor units, currency, deposit treatment, time observed, source link and run. Keep stock as a separate nullable fact. |
| Offer | Source text, eligible items or unresolved group, validity, when first seen, membership, mix-and-match rules, limits and over-limit price. Preserve revisions and withdrawals. |
| Fulfilment quote | Seller, channel, destination zone, delivery slot, minimum spend, fees, discount thresholds and expiry. Quote per order. Keep precise addresses out of the index. |

[GS1 permits international use of the same GTIN](https://support.gs1.org/support/solutions/articles/43000756213-if-i-have-a-gtin-on-my-product-can-i-use-the-same-gtin-if-i-want-to-sell-the-product-in-a-different-). [Pack and declared content changes](https://ref.gs1.org/standards/gtin-management/1.1.0/) can require a new identifier. Some [restricted circulation codes](https://ref.gs1.org/guidelines/2d-in-retail/1.0.0/) encode weight or price. Keep the original text, normalise validated GTINs to 14 digits for comparison and scope local codes to their issuer. Store market, language, currency, timezone, tax and deposit rules separately. Imported goods need explicit evidence of equivalence.

1. Parse Danish decimal commas and units into count × amount per unit, preserving unknowns. Four litres alone gives no proof of eight cans.
2. Use exact validated GTIN at the right packaging level plus compatible attributes for automatic links. Flag contradictory flavours, amounts, code sets and reused SKUs. Never collapse all codes linked through one listing into one product.
3. For missing IDs, use brand, aliases, variant, sugar status, package and size to propose candidates. A query like “hvid Monster” can recover Ultra White. Fuzzy text should help find candidates without changing identity. Preserve explicit negative matches.
4. Keep substitutions in the shopping request. A sealed pack, exactly eight cans, at least eight cans and any sugar-free energy drink are different requests. Never assume a flyer saying “flere varianter” includes Vice Guava. Show the flyer as a lead with a link to the page.

## Price the purchase, then compare dates

For each date and allowed store set, enumerate feasible integer pack combinations for small quantities. Apply quantity limits, club status and basket discounts, then add non-refundable fees per order. Report refundable pant and checkout cash separately. Optimise all lines jointly when they share offers or thresholds. Begin with one store and every pair of nearby stores. Label a two-store cap explicitly. Never allow a basket missing a line to win on price.

| Shopper question | Calculation |
| --- | --- |
| Where should I go? | Cheapest complete one-stop basket, cheapest allowed split, extra stops and net savings. Exclude unknown delivery quotes from a delivered-price winner. |
| What if everything hit its low? | Sum the independent line minima over 30, 60 or 120 days. Label this a hypothetical merchandise benchmark. It may combine different days and omit fees. |
| Could I have paid that? | Run the same basket rules on each adequately observed day and take the best complete result. Report date, stores, assumptions and observed days. Skip comparisons that depend on unknown historic fees. |
| Is the price good? | Compare the same quantity and terms with the typical daily cost, recent lows and median of distinct eligible sale episodes. Show how often that price was attainable. One week-long promotion counts as one episode. |
| Should I wait? | Check dated offers first, including expiring offers on other lines. Compare the whole basket at the earliest feasible dates through the deadline. Show confirmed, ambiguous and forecast results separately. |

Collect daily coverage even if storing prices as change events. Keep both when a price applies and when it became known. This makes it possible to replay what could have been recommended yesterday. Do not fill missing days indefinitely or silently mix online, clearance and in-store prices.

Only forecast after collecting repeated sale episodes. Start with the empirical probability of beating today's eligible price within seven days given time since the last sale. Compare against an unconditional baseline on rolling past dates, using only observations available at each cutoff. Report sample size, calibration and realised savings. With sparse history, say how many deals were seen and omit the forecast. Avoid annual seasonality claims from a single holiday.

## First experiment

* Use the three verified Ultra White packages, a separate Vice Guava item, two ambiguous listings and a capped offer. Include everyday products found at multiple retailers so a basket can actually be completed. Record prices for specific local stores from receipts or shelf checks when possible.
* Use REMA as the first live input and Daglige Priser as historical evidence. Check permitted uses before publishing. Verify Føtex and Netto pack links separately. Record a small number of dated offers from [Netto](https://netto.dk/netto-avisen/) and [REMA](https://rema1000.dk/avis) with original page links, including uncertain ones. Compare them to the subsequent shelf price.
* Expose the same calculations to the UI and agents through read-only search, history, basket and wait queries. Return matched IDs, evidence, scope, exclusions, freshness, known dates and quote expiry. Keep ingestion restricted to configured grocery sources. User free text is a query, never a new collection target.
* Test that two identical-looking Strawberry Dreams listings remain separate pending review, that a missing product blocks a complete basket, and that a future offer cannot leak into a backtest before publication. Compare recommendations with actual receipts, counting wrong matches and missed restrictions separately.

## Search by need, independent of brand

Model each listing with a product type plus attributes such as ingredient, cut, preservation, package, fat range, organic certification and weight basis. Record which details are inferred and which the source confirms. A butcher's product can participate in category ranking even without a global barcode. Prefer its quoted price per kg if sold by variable weight.

Use market-specific query aliases and tolerate typos when retrieving candidates. Map Danish compounds and abbreviations to the same concept as their expanded form. A query determines which attributes matter. For example, “snittet asparges” requires pieces while “asparges på dåse” specifies packaging and leaves cut open. Offer a broader preserved group when the container is unknown. Keep asparagus soup, asparagus potatoes and meals containing asparagus out. Do not derive drained weight from ingredient percentages.

Rank compatible offers by cost per kg or litre using a common basis, rounding after sorting. Show the smallest purchase that achieves each rate, cash due, refund and conditions. When a target quantity is supplied, show the least expensive feasible purchase separately. Distinguish an indivisible eight-pack from a promotional bundle of loose cans and from a price break for every quantity above a threshold. These may all give the same cost for eight but different costs for nine.

On a scan, serve indexed listings immediately and look up absent or stale results independently for each supported seller and channel. Validate the returned code and scope. Store verified matches with the retailer ID and queue them for subsequent refresh, preferring normal catalogue updates where available. Deduplicate concurrent misses, briefly cache negative responses and back off on failures. Keep a miss, an unsupported lookup and a sold-out product distinct. A scanned can can suggest verified pack alternatives, but it does not identify which pack the shopper has in hand.
