<script>
  import { translate } from "./language.svelte.js";
  import { money } from "./search.js";
  let { item, day, stores, series, cross, fmt } = $props();
  const known = $derived(
    series
      .map((s) => s.item)
      .filter((row) => row.drops?.window_365_ends === day && !row.stale)
      .sort((a, b) => a.drops.typical_low - b.drops.typical_low),
  );
  const offer = $derived(!cross && known.length ? item.drops : null);
  const delta = $derived(offer ? item.price - offer.typical_low : null);
</script>

{#if known.length}
  <section aria-label={translate("Past price drops")} class="drops">
    <h4>
      {translate("Past price drops")}
      <small>{translate("Last 365 days")}</small>
    </h4>
    {#if cross}
      {#each known as row}
        <div class="line">
          <span>
            {stores[row.store]}<small>
              {row.drops.count}
              {translate("price drops")}
            </small>
          </span><strong>
            {translate("Typically")}
            {money(row.drops.typical_low)} kr.
          </strong>
        </div>
      {/each}
    {:else if offer}
      <p>
        {translate("Across")}
        {offer.count}
        {translate("completed price drops the typical low was")}
        <b>{money(offer.typical_low)} kr.</b>
        {#if delta}{translate("Current price is")}
          <b>
            {money(Math.abs(delta))} kr. {delta < 0
              ? translate("lower")
              : translate("higher")}
          </b>.
        {:else}{translate("Current price is the same.")}{/if}
      </p>
      <p>
        {translate("Last drop started")}
        {fmt(offer.last_start)}{translate(". Typical gap was")}
        {String(offer.median_interval_days).replace(".", ",")}
        {translate("days between price drops.")}
      </p>
      {#if offer.estimate}
        <p class="estimate">
          <strong>
            {translate("Possible price drop ·")}
            {fmt(offer.estimate.from)} – {fmt(offer.estimate.through)}
          </strong>
          {translate(
            "Estimate based on recurring drops. No offer confirmed by the store.",
          )}
        </p>
      {/if}
    {/if}
    <details>
      <summary>{translate("How we identify price drops")}</summary>
      <p>
        {translate(
          "We count drops of at least 15% that recover to 95% of the starting price within 35 days. Typical low is the median of those lows. We require five completed drops at the same store over the past year. Recorded changes may have gaps.",
        )}
      </p>
      {#if offer?.estimate}<p>
          {translate(
            "Estimates require seven drops. At most one of the last six to eight intervals may differ from the typical gap by over three days.",
          )}
        </p>{/if}
    </details>
  </section>
{/if}

<style>
  .drops {
    margin-top: 14px;
    padding: 14px;
    border: 1px solid var(--line);
    border-radius: 14px;
  }
  h4 {
    margin: 0;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 15px;
    gap: 6px;
    flex-wrap: wrap;
  }
  p,
  .line {
    font-size: 13px;
    line-height: 1.55;
    margin: 9px 0;
  }
  .line {
    margin: 0;
    padding: 9px 0;
  }
  .line small {
    display: block;
  }
  .line strong {
    white-space: nowrap;
    font-size: 13px;
  }
  small {
    font-size: 11px;
    font-weight: 450;
  }
  summary {
    font-size: 12px;
    color: var(--green);
    cursor: pointer;
    margin-top: 8px;
  }
  .estimate {
    padding: 10px;
    background: var(--caution, #fff2d6);
    color: var(--caution-text, #604715);
    border-radius: 12px;
  }
  .estimate strong {
    display: block;
  }
</style>
