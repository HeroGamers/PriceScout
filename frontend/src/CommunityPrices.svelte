<script>
  import { translate } from "./language.svelte.js";
  import { money } from "./search.js";
  import { sightings } from "./community.js";
  let { index, codes, datestamp } = $props();
  const prices = $derived(sightings(index, codes));
</script>

{#if prices.length}
  <details class="community">
    <summary>
      Open Prices · {prices.length}
      {prices.length === 1
        ? translate("prisobservation")
        : translate("prisobservationer")}
    </summary>
    <p>
      {translate(
        "Indberettet af andre for samme stregkode. Viser alle områder og butikker, uanset dine filtre. Pant og vilkår kan variere. Indgår ikke i kurven eller prishistorikkens beregninger.",
      )}
    </p>
    {#each prices as r (r.id)}
      <div class="observation">
        <span>
          {r.store}
          <small>
            {r.city ? r.city + " · " : ""}{datestamp(r.date)}{r.discounted
              ? translate(" · Tilbud")
              : ""}
          </small>
        </span>
        <strong>{money(r.price)} kr.</strong>
      </div>
    {/each}
    <small>
      <a
        href="https://prices.openfoodfacts.org/"
        target="_blank"
        rel="noreferrer"
      >
        Open Food Facts Open Prices
      </a>
      ·
      <a
        href="https://opendatacommons.org/licenses/odbl/1-0/"
        target="_blank"
        rel="noreferrer"
      >
        ODbL 1.0
      </a>
      ·
      <a
        href="https://www.openstreetmap.org/copyright"
        target="_blank"
        rel="noreferrer"
      >
        {translate("© OpenStreetMap-bidragydere")}
      </a>
    </small>
  </details>
{/if}

<style>
  .community {
    font-size: 14px;
    margin: 12px 0;
    color: var(--ink);
    border: 1px solid var(--line);
    border-radius: 13px;
    background: var(--surface);
    padding: 0 12px;
  }
  summary {
    padding: 14px 0;
    line-height: 1.55;
  }
  p,
  small {
    font-size: 12px;
    color: var(--grey);
    line-height: 1.55;
  }
  .observation {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 10px 0;
    border-bottom: 1px solid var(--line);
    overflow-wrap: anywhere;
  }
  strong {
    white-space: nowrap;
  }
  .community > small {
    margin: 12px 0;
  }
</style>
