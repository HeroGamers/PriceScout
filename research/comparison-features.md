# Price comparison features worth borrowing

Reviewed 28 December 2026. These proposals informed the [shopping controls](../docs/shopping.md#watch-a-price-across-stores). The examples below use illustrative prices.

## 1. Watch a search by unit price

[Flipp](https://help.flipp.com/hc/en-ca/articles/24399372638484-How-to-Use-Watch-List) lets people type items into a watch list and opt into deal alerts. [Prisjakt](https://www.prisjakt.nu/information/prisbevakningar) distinguishes any price reduction from a target price and considers availability.

PriceScout already tracks selected packs by listing or barcode. Extend Saved with **Watch this search**. A shopper could set “hakket oksekød, 8–12% fat, under 80 kr/kg” across their usual shops. Store the query, filters, unit, threshold and membership preference locally. Check it against the downloaded catalogue when the app opens or refreshes.

- Present the cheapest qualifying pack, full amount to pay and start date. Separate upcoming matches from current ones.
- Exclude ranges, unknown sizes and ambiguous variants from threshold hits. A generic Monster offer can be a lead for Vice Guava, never proof.
- Show a single match per shop and product. Repeated snapshots of the same deal should not keep increasing the badge.
- Call these in-app matches. Background notifications need a separate design.

## 2. Compare the same basket on two dates

[Trolley](https://www.trolley.co.uk/help-guide/how-do-i-create-a-shopping-list/3667) links list sharing, supermarket comparison and item price alerts. [Flipp](https://help.flipp.com/hc/en-ca/articles/24398069349140-How-to-Use-Shopping-List) distinguishes flexible list items from offers clipped to a retailer. [PriceRunner Denmark](https://www.pricerunner.dk/info/faq) offers delivery-based sorting alongside price.

Add a change summary beside the existing basket totals. For “buy today or Friday”, show the lines that become cheaper, offers that expire, and the extra trip or delivery charge that changes the winner. Keep a pinned flyer item at its shop unless the shopper allows a substitute.

Only report a guaranteed net saving when both baskets are fully priced under the same rules. Otherwise show confirmed changes and the number of unpriced lines. A Friday offer for coffee alone cannot establish Friday’s basket total. Keep refundable pant separate.

## 3. Show how often a price was available

[PriceSpy](https://pricespy.co.uk/information/how-we-calculate-deals) uses the trend in daily market lows over three months to judge discounts. [Goma](https://goma.gg/om-goma) describes nightly Danish grocery price collection and historical comparisons. [Heisse Preise](https://github.com/badlogic/heissepreise) documents its per-product history format.

PriceScout already shows a median, a stepped chart, store comparisons and prior lows. Add one sentence below the gauge, for example “At or below 10 kr on 6 of 42 observed days in the last 90 days.” Let the user switch between the selected shop and all included shops.

First distinguish daily observations from price changes. A sparse series of 42 changes does not prove 42 days of coverage. Never fill gaps for this statistic. Count a date once across stores and show the denominator. Suppress the result when daily coverage cannot be established.

## 4. Report a bad match from the offer

[idealo](https://www.idealo.co.uk/magazine/faqs) provides a short reporting flow for incorrect offers. PriceScout already supports private shelf checks. Add **Report a mismatch** beside the source link with reasons for wrong size, wrong variant, missing membership requirement or expired price. Generate a copyable report containing public listing IDs, source, date and selected reason. Keep location, basket and search history out of the report. Let the shopper decide whether to share it.

## Implementation notes

Saved searches show one best match and one qualifying future improvement per rule. The badge counts rules, so repeated collection of the same deal cannot inflate it. Searching again opens the wider comparison. Basket dates hold shops and quantities fixed. Switching retailers remains a separate choice in the basket planner.

The local ledger stores consecutive observations for the same listing, pack and membership terms. It skips unverified dates, flyer-only prices and ambiguous offers. The frequency indicator needs five distinct completed days and takes the daily low across the selected series. The mismatch report is a manual copy action.

## Design constraints

Keep search results compact. Put watch rules in Saved, date comparisons in Basket and evidence in product details. Reuse the current Danish and English controls and the system, light and dark palettes. None of these features requires a new navigation tab or marketing cookies.
