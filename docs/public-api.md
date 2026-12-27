# Public API and shared caching

For the working REST endpoints, optional stdio MCP adapter and verified examples, use the [local API guide](local-api.md). The design below also includes future multi-user features.

**Proposed beta contract.** A hundred agents asking about the same Monster offer should read the same evidence. **Ordinary API reads make zero retailer requests.** Scheduled imports and explicit barcode checks share a bounded refresh process.

## Price a meal plan

Publish `/openapi.json` and `/docs` on the beta host. Allow ordinary public reads without an account, API key or MCP installation. Document stable operation names, pagination, units, currencies, error states and request budgets. Keep MCP tools thin so they return the same offers and timestamps as REST.

For example, an agent planning dinner can send one read-only `POST /api/v1/offers/batch` with ingredient requirements. The proposed limit is 50 lines. Accept a stable item ID in place of a query when the caller already knows the product.

```json
{
  "market": "DK",
  "lines": [
    {"id": "beef", "query": "hakket oksekød", "max_fat_percent": 12, "amount": 800, "unit": "g"},
    {"id": "asparagus", "query": "aspargessnitter", "amount": 2, "unit": "can"}
  ]
}
```

Return an entry for each caller-provided line ID. Allow a shopping date, area, channel, seller filters and membership preferences. Default to today in the selected market and public prices. Use a consistent snapshot for the whole request.

| Example outcome | What an agent can conclude |
| --- | --- |
| One 800 g pack costs 7,695 øre, or 96.19 kr./kg rounded | Buying enough beef costs 76.95 kr. even if a recipe uses only part of the pack. |
| The asparagus listing gives a weight but the container is unknown | Return candidates marked `ambiguous`. Ask whether jars are acceptable or leave the line unresolved. |
| A seller has no comparable price for an ingredient | Return `no_match` or `stale` with the last observation when available. The meal price is incomplete. |

For matched offers include stable item and listing IDs, seller, channel, branch or zone if known, package measurements, required pack count, price in minor units, currency, deposit, conditions, validity, source link, observation time and freshness. Separate confirmed future prices from offers usable on the shopping date. Preserve the distinction between price and stock.

Batch reads return candidates. Use the [basket quote](architecture.md#interfaces-and-operation) for joint discounts, minimum orders, fees and store combinations once supported. For dataset-scale work, direct clients to dated exports where redistribution is allowed.

## Share retailer work across clients

Use PostgreSQL as the shared record of observations and refresh state. A process-local cache alone cannot coordinate multiple API replicas, workers and scheduled imports.

1. **Read locally.** Search, batch offers, history, quotes and check-status polling read the index. Serve fresh observations immediately. Label stale evidence with its original timestamp. Never advance freshness on a cache hit.
2. **Prefer catalogue updates.** Import each available catalogue once per source schedule. Reuse all covered listings for subsequent checks. For sources with partial catalogues, an explicit barcode check can discover an eligible listing, verify the returned identifier and enrol it for future refreshes.
3. **Identify the retailer request.** Key work by source, market, seller, channel, relevant branch or zone, price eligibility and retailer SKU or validated barcode. Resolve known aliases to the same listing. Search wording, requested portions and client identity do not split identical retailer work. Keep different pack codes and genuinely different price scopes separate.
4. **Claim work atomically.** Use a unique refresh key and a time-limited lease in PostgreSQL. Recheck coverage and freshness before fetching. Join an existing check when one is pending. A scheduled import covering the same scope should satisfy waiting checks first. Recheck any gaps after it completes. Recover abandoned leases and reject older responses that arrive late.
5. **Respect source capacity.** Limit concurrency and request rate across all workers per upstream service, including adapters sharing a backend. Stagger jobs, honour retry delays, back off on failures and pause a failing source. Keep per-client limits on batches and new checks so many distinct misses cannot overload a retailer. Public callers cannot force a refresh or supply an upstream URL.

### Initial freshness policy

Tune these beta defaults per source using observed changes, documented limits and collection cost.

| Situation | Proposed behaviour |
| --- | --- |
| Full catalogue | Start with one scheduled import per day. Use published validity windows to activate known price changes locally. |
| Individual lookup | Reuse a successful check for 60 minutes. Concurrent checks share a pending job. A scan during the reuse window reads the result. |
| Verified miss | Cache for 15 minutes within that source and scope. A new matching import clears the miss immediately. |
| Timeout or rate limit | Preserve the previous observation and its age. Defer retries under the shared source budget. Never record a miss or extend an expired deal. |

Expire computed results at the next applicable offer boundary or earlier on an import, correction or eligibility change. Recompute from the index. If an offer ends during the hour and no replacement is known, report the gap. A cache entry cannot extend a promotion. Keep private basket responses out of shared HTTP caches while reusing public ingredient prices.

## Acceptance tests

Use a fake retailer and a controlled clock. Count actual outbound requests across workers as well as jobs queued.

- Ten searches for Monster in an hour, including spelling variants and a batch request, cause zero outbound calls. With fresh catalogue coverage, ten barcode checks also cause zero.
- For one uncovered barcode at one supported seller with a single-request lookup, ten simultaneous scans across two API processes produce one successful retailer call. Subsequent scans within the hour reuse it. A different branch with independent pricing cannot inherit that result.
- Ten checks for an absent code within 15 minutes produce one successful lookup with no match. A timeout instead preserves the prior price as stale and respects backoff.
- A noon offer expiry removes the sale from quotes at noon even if it was cached at 11:55. A known successor appears immediately without fetching.
- A batch with an unresolved line returns the other lines and identifies the gap. It never presents the partial sum as a complete meal cost.

Track outbound calls by source, checks satisfied locally, coalesced checks, stale result rates, throttling and queue age. Compare them with client traffic to verify that popular items stay cheap to serve.
