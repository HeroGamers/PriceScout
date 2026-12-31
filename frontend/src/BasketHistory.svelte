<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { lineTitle, money } from "./search.js";
  import { amount } from "./display.js";
  import { basketHistory } from "./basket.js";
  import ChevronDown from "@lucide/svelte/icons/chevron-down";
  let { lines, cart, stores, byCode, settings, day, subtotal, retailers } =
    $props();
  let days = $state(365);
  let detail = $state("");
  const chosen = $derived(basketHistory(lines, cart, day, days));
  const cross = $derived(
    basketHistory(lines, cart, day, days, { stores, byCode, settings }),
  );
  const multi = $derived(lines.length > 1);
  const fmt = (stamp) =>
    new Date(stamp + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  const label = (row) =>
    [lineTitle(row), amount(row)].filter(Boolean).join(" · ");
</script>

{#snippet result(key, title, report)}
  <div class="historic">
    <strong>{translate(title)}</strong>
    <div class="entry">
      <span>
        {multi ? translate("Lowest per item") : translate("Lowest price")}
      </span>
      <b>
        {report.independent
          ? money(report.independent.total) + " kr."
          : translate("Unknown")}
      </b>
    </div>
    {#if multi}
      <div class="entry">
        <span>{translate("Same-day low")}</span>
        <b>
          {report.common
            ? money(report.common.total) + " kr."
            : translate("Unknown")}
        </b>
      </div>
      {#if report.common}
        <small>
          {fmt(report.common.day)} · {report.sharedDays}
          {report.sharedDays === 1
            ? translate("shared date")
            : translate("shared dates")}
        </small>
      {:else if report.independent}
        <small>
          {translate("No common date with prices for every item.")}
        </small>
      {/if}
    {/if}
    {#if report.missing.length}
      <p>
        {translate("Missing observations for")}
        {report.missing.map(lineTitle).join(", ")}.
      </p>
    {:else}
      <button
        aria-expanded={detail === key}
        aria-label={translate("View evidence · ") + translate(title)}
        onclick={() => (detail = detail === key ? "" : key)}
      >
        {detail === key
          ? translate("Hide prices")
          : translate("View prices and dates")}
        <ChevronDown size={16} />
      </button>
      {#if detail === key}
        <div class="basis">
          {#each report.independent.lines as point, j}
            <div>
              <strong>{label(point.current)}</strong>
              <span>
                {point.packs} × {money(point.price)} kr. · {retailers[
                  point.row.store
                ]} · {fmt(point.day)}
              </span>
              {#if multi && report.common}
                <span>
                  {translate("Shared date ·")}
                  {point.packs} × {money(report.common.lines[j].price)} kr. · {retailers[
                    report.common.lines[j].row.store
                  ]}
                </span>
              {/if}
            </div>
          {/each}
        </div>
      {/if}
    {/if}
  </div>
{/snippet}

<section aria-label={translate("Basket price history")}>
  <div class="period">
    <strong>{translate("Historical low")}</strong>
    <select aria-label={translate("History period")} bind:value={days}>
      {#each [30, 60, 120, 365] as n}<option value={n}>
          {n}
          {translate("days")}
        </option>{/each}
    </select>
  </div>
  <div class="entry today">
    <span>{translate("Basket now")}</span><strong>
      {money(subtotal)} kr.
    </strong>
  </div>
  <div class="columns">
    {@render result("chosen", "Basket stores", chosen)}
    {@render result("cross", "Across stores", cross)}
  </div>
  <p>
    {#if multi}
      {translate(
        "Individual lows can come from different days. Same-day comparisons require all items recorded on one date.",
      )}
    {/if}
    {translate(
      "Only recorded price changes are available. Dates may be missing. We track the same item or barcode across selected stores. Amounts exclude deposits and fees. Only today’s total accounts for known limits and volume discounts.",
    )}
  </p>
</section>

<style>
  section {
    border-top: 1px solid var(--line);
    padding-top: 14px;
    margin-top: 14px;
  }
  .period,
  .entry {
    display: flex;
    gap: 6px;
    justify-content: space-between;
    align-items: baseline;
  }
  .period {
    align-items: center;
    flex-wrap: wrap;
  }
  select {
    border: 1px solid var(--line);
    background: var(--surface);
    padding: 8px;
    border-radius: 11px;
    font-size: 14px;
    min-height: 40px;
  }
  .entry {
    font-size: 14px;
    margin-top: 7px;
  }
  .entry b,
  .entry strong {
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .today {
    margin: 10px 0;
    font-size: 15px;
  }
  .columns {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 290px), 1fr));
    gap: 10px;
  }
  .historic {
    border: 1px solid var(--line);
    background: var(--surface);
    padding: 14px;
    border-radius: 14px;
    overflow-wrap: anywhere;
  }
  small,
  p,
  .basis {
    font-size: 13px;
    line-height: 1.55;
    color: var(--subtext, #486258);
  }
  small {
    display: block;
    margin-top: 6px;
  }
  p {
    margin: 10px 0 0;
  }
  button {
    color: var(--green);
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 8px 0;
    margin-top: 5px;
    font-size: 14px;
    min-height: 40px;
  }
  button[aria-expanded="true"] :global(svg) {
    transform: rotate(180deg);
  }
  .basis div {
    padding: 8px 0;
    border-top: 1px solid var(--line);
  }
  .basis span {
    display: block;
  }
  @media (max-width: 365px) {
    .entry {
      font-size: 13px;
      flex-wrap: wrap;
    }
    .historic {
      padding: 10px;
    }
  }
</style>
