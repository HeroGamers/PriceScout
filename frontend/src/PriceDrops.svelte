<script>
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
  <section aria-label="Tidligere prisfald" class="drops">
    <h4>Tidligere prisfald <small>Seneste 365 dage</small></h4>
    {#if cross}
      {#each known as row}
        <div class="line">
          <span>
            {stores[row.store]}<small>{row.drops.count} prisfald</small>
          </span><strong>Typisk {money(row.drops.typical_low)} kr.</strong>
        </div>
      {/each}
    {:else if offer}
      <p>
        Ved {offer.count} afsluttede prisfald var den typiske lave pris
        <b>{money(offer.typical_low)} kr.</b>
        {#if delta}Prisen nu er <b>
            {money(Math.abs(delta))} kr. {delta < 0 ? "lavere" : "højere"}
          </b>.
        {:else}Prisen nu er den samme.{/if}
      </p>
      <p>
        Seneste fald begyndte {fmt(offer.last_start)}. Der gik typisk {String(
          offer.median_interval_days,
        ).replace(".", ",")} dage mellem prisfaldene.
      </p>
      {#if offer.estimate}
        <p class="estimate">
          <strong>
            Muligt prisfald · {fmt(offer.estimate.from)} – {fmt(
              offer.estimate.through,
            )}
          </strong>
          Skøn ud fra gentagne prisfald. Butikken har ikke bekræftet et tilbud.
        </p>
      {/if}
    {/if}
    <details>
      <summary>Sådan finder vi prisfaldene</summary>
      <p>
        Vi måler fald på mindst 15 % efterfulgt af en stigning til mindst 95 %
        af udgangsprisen inden for 35 dage. Den typiske lave pris er medianen af
        periodernes laveste priser. Vi kræver fem afsluttede fald hos samme
        butik i det seneste år. Tallene bygger på registrerede prisændringer.
        Der kan mangle perioder.
      </p>
      {#if offer?.estimate}<p>
          Et skøn kræver mindst syv fald. Af de seneste seks til otte mellemrum
          må højst ét afvige mere end tre dage fra det typiske mellemrum.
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
    background: #fff2d6;
    color: #604715;
    border-radius: 12px;
  }
  .estimate strong {
    display: block;
  }
</style>
