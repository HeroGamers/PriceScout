# Is this a good price?

See [the current history implementation](local-beta.md#history-and-timing) for sparse observations, the three-label gauge and tentative estimates. The daily-coverage method below is a longer-term proposal.

The proposed `PriceGauge` answers one question before the shopper opens a chart. How does this offer compare with what I could usually have paid for the same purchase?

```text
Monster Ultra White · 500 ml · 1 stk.
10,00 kr.                              God pris

        ▼ 10,00
━━━━━━━━━━━━━━┯━━━━━━━━━━━━━━━━━━┯━━━━━━━━━━━━━
   Billigt    12,00    Normalt   17,00    Dyrt

33 % under medianprisen på 15,00 kr.
Alle valgte butikker · 84 af 90 dage
[Alle butikker]  [Denne butik]  [Tilbudspriser]
```

These numbers are illustrative. The bar is a compact percentile summary. Its central band runs from the 25th to the 75th percentile. Position the pointer on a linear price scale spanning the observed range and current price. Use a single labelled tick when all values coincide. Include the price, verdict, comparison basis and coverage as text for screen readers. A tap opens the calculation and history.

## Compare like with like

Use the shopper's product, quantity, acceptable packs, substitutions, channel, market, currency, selected area and membership terms. Compare the effective merchandise cost for that purchase after eligible discounts, excluding refundable pant. Display checkout totals separately. If a necessary fee or deposit adjustment is unknown, explain the limitation and exclude the quote from comparisons requiring it.

| View | Historical sample | Question |
| --- | --- | --- |
| Alle butikker | Cheapest eligible complete quote per covered day across the same selected stores | Could I usually do better nearby? |
| Denne butik | Cheapest eligible complete quote per covered day at the selected store | Is this a good price here? |
| Tilbudspriser | One comparable price per distinct confirmed promotion in the selected scope | Is this sale unusually good? |

A current store offer can be cheap for that store and ordinary across stores. Keep the current offer fixed while the comparison changes. A category gauge measures the cheapest qualifying option per day with the same filters. An exact-item gauge never silently broadens to a category.

## Proposed calculation

1. Use the previous 90 complete local calendar days by default. Exclude today, future promotions, forecasts, duplicate imports and unverified matches. Use a consistent daily shopping time for historical observations, initially noon in the market timezone. Display it in the methodology.
2. Count a daily sample when the relevant seller scopes have evidence at that time. A confirmed unavailable item cannot win. Missing coverage differs from verified absence. For a cross-store minimum, skip days with missing selected-store coverage. Exclude days with no feasible quote. Report the resulting count, window and gaps.
3. For the sale view, deduplicate repeated flyer pages and daily observations of the same campaign. Count each eligible promotion once, using its lowest verified attainable price for the request. Show the number of promotions. Label a non-promotional current price as a comparison against earlier sales.
4. Sort unrounded amounts. Use continuous, linearly interpolated quantiles for the 10th, 25th, 50th, 75th and 90th percentiles. Use the median for the percentage difference, computed as `100 × (current − median) / median`. Suppress the percentage for a zero median.
5. Apply the rules below in order to the unrounded current price. Keeping both quartile boundaries inside the normal band makes a frequently repeated ordinary price read as normal.

| Condition | Danish verdict |
| --- | --- |
| Below P10 | Usædvanligt billigt |
| Below P25 | God pris |
| At or below P75 | Normal pris |
| At or below P90 | Over normalpris |
| Above P90 | Usædvanligt dyrt |

**Provisional coverage policy.** Start by requiring 30 comparable daily samples for a 90-day gauge or five distinct campaigns for the sale view. These are beta tuning choices. Test them against observed coverage and short-lived campaigns. Below the threshold, show “For lidt prishistorik”, the sample count and observed prices without a verdict. Keep gauge window and chart zoom independent and label both.

## Examples to test

- With P10 of 9, P25 of 12, median of 15, P75 of 17 and P90 of 20, a 10 kr. quote is **God pris**, 33% below the median. A 21.95 kr. quote is **Usædvanligt dyrt**, 46% above.
- Ninety identical 15 kr. observations and a 15 kr. quote give **Normal pris** with zero difference. A failed import creates a gap. It never creates a zero-price observation.
- A seven-day campaign contributes seven covered days to the daily view and one campaign to the sale view. An offer published today for Friday can appear below the gauge immediately. It cannot change the historical sample.
- The eight-can example from the [product brief](product.md) compares totals of 79 and 80 kr. The per-can display can round 9.875 to 9.88 without changing the one-krone saving.

## Shared output

Have the Python pricing module return the current amount, currency, comparison unit and quantity, scope, window, coverage, sample type and count, quantiles, signed difference, stable verdict code, insufficient-data reason and method version. The website localises the labels. REST and MCP expose the same result. Preserve the underlying offer references for inspection.

The gauge describes the past. A later forecast should answer a separate question about the chance of beating the current price before a deadline. Test it on rolling historical cutoffs using only information known at each cutoff, compare against a simple baseline and report calibration and realised savings before showing probabilities.
