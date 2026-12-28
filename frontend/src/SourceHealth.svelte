<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { weeklyFlyers } from "./filters.js";
  import { money } from "./search.js";
  let { query, stores } = $props();
  const feed = (key) =>
    ({
      dagligepriser: "Daglige Priser",
      hverdag: "Hverdag",
      etilbudsavis: "eTilbudsavis · København",
      tilbudsugen: "Tilbudsugen",
      minetilbud: "MineTilbud",
      madpris: "Madpris",
      "print-flyer": translate("Trykte tilbudsaviser"),
      "salling-flyer": "Salling · iPaper",
      "bilkatogo-live": "BilkaToGo",
      "coop-member": "Coop Medlem",
      "netto-plus": "Netto+",
      wolt: "Wolt",
      direct: translate("Butikkernes hjemmesider"),
    })[key] ||
    stores[key] ||
    key;
  let term = $state("");
  let results = $state(null);
  const number = (value) => (value || 0).toLocaleString(dateLocale());
  async function read(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error();
    return response.json();
  }
  const report = read("/api/v1/sources");
  function lookup(event) {
    event.preventDefault();
    const q = term.trim() || query.trim();
    if (q.length >= 2)
      results = read(
        "/api/v1/flyers/history?" + new URLSearchParams({ q, limit: "25" }),
      );
  }
</script>

<section>
  {#await report}
    <p>{translate("Henter…")}</p>
  {:then data}
    <small>{translate("Priser fra")} {data.snapshot_day}</small>
    <div class="figures">
      {#each [["Aktive priser", data.totals.current], ["Kommende", data.totals.upcoming], ["Ældre priser", data.totals.stale], ["Udløbne tilbud", data.expired_ads]] as [label, count]}
        <div><strong>{number(count)}</strong>{translate(label)}</div>
      {/each}
    </div>
    {#if data.collection?.failures.length}
      <p>
        {translate("Fejl ved seneste indlæsning")} ({data.collection.day}) · {data.collection.failures.join(
          ", ",
        )}
      </p>
    {/if}
    {#each data.review?.coverage_losses || [] as loss}
      <p>
        {translate("Færre priser")} · {loss.source} · {number(loss.before)} → {number(
          loss.after,
        )}
      </p>
    {/each}
    <h3>{translate("Fysiske butikker")}</h3>
    <p>
      {number(data.totals.in_store_aggregated)} / {number(data.totals.in_store)}
      {translate(
        "priser uden medlemskab kommer fra prissammenligningstjenester.",
      )}
    </p>
    <meter
      min="0"
      max={data.totals.in_store || 1}
      value={data.totals.in_store_aggregated || 0}
      aria-label={translate("Andel fra prissammenligningstjenester")}
    ></meter>
    <p>
      {translate(
        "Vi tæller priser før gruppering. Ældre priser er over tre dage gamle uden en kendt slutdato.",
      )}
    </p>
    <p>
      {translate("Priser kontrolleret i butikkernes PDF-aviser")} · {number(
        data.totals.print_verified,
      )}
    </p>
    {#each [true, false] as sellers}
      <details>
        <summary>
          {sellers ? translate("Butikker og datoer") : translate("Priskilder")}
        </summary>
        <table>
          <thead>
            <tr>
              <th>{sellers ? translate("Butik") : translate("Kilde")}</th><th>
                {translate("Nu")}
              </th><th>{translate("Kommende")}</th><th>{translate("Ældre")}</th>
            </tr>
          </thead>
          <tbody>
            {#each sellers ? data.stores : data.feeds as row}
              <tr>
                <td>
                  {#if sellers && weeklyFlyers[row.store]}
                    <a
                      href={weeklyFlyers[row.store]}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {row.name} ↗
                    </a>
                  {:else}{row.name ||
                      feed(row.source)}{/if}{#if row.date}<small>
                      {row.date}
                    </small>{/if}
                </td><td>{number(row.current)}</td><td>
                  {number(row.upcoming)}
                </td><td>{number(row.stale)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </details>
    {/each}
    <h3>{translate("Tilbudsarkiv")}</h3>
    <p>
      {translate(
        "Udløbne annoncer kan optræde flere gange. Priserne gælder ikke længere.",
      )}
    </p>
    <form onsubmit={lookup}>
      <input
        type="search"
        aria-label={translate("Søg i arkivet")}
        placeholder={query || translate("Søg i arkivet")}
        maxlength="100"
        bind:value={term}
      />
      <button class="solid" disabled={(term.trim() || query.trim()).length < 2}>
        {translate("Søg")}
      </button>
    </form>
    {#if results}
      {#await results}
        <p>{translate("Henter…")}</p>
      {:then history}
        {#each history.ads as ad}
          <article>
            <strong>{money(ad.price)} kr.</strong>
            <b>{stores[ad.store] || ad.store}</b>
            <small>{ad.starts} – {ad.ends} · {feed(ad.source)}</small>
            {ad.name}
            {#if ad.terms.member}<b>{translate("Medlemspris")}</b>{/if}
            {#if ad.terms.limit}<b>
                {translate("Maks.")}
                {ad.terms.limit}
              </b>{/if}
          </article>
        {:else}
          <p>{translate("Ingen udløbne tilbud fundet.")}</p>
        {/each}
      {:catch}<p>{translate("Kunne ikke hente data.")}</p>{/await}
    {/if}
  {:catch}<p>{translate("Kunne ikke hente data.")}</p>{/await}
</section>

<style>
  section {
    font-size: 0.92rem;
    line-height: 1.45;
    overflow-wrap: anywhere;
    padding: 0 0 1rem;
  }
  .figures {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 0.5rem;
    margin: 0.75rem 0;
  }
  .figures div {
    background: var(--light);
    padding: 0.7rem;
    border-radius: 0.9rem;
  }
  strong,
  small {
    display: block;
  }
  strong {
    font-size: 1.35rem;
    color: var(--green);
    font-variant-numeric: tabular-nums;
  }
  small,
  p {
    color: var(--grey);
  }
  meter {
    width: 100%;
    height: 1rem;
    accent-color: var(--green);
  }
  details,
  article {
    border-top: 1px solid var(--line);
    padding: 0.85rem 0;
  }
  summary {
    font-weight: 700;
    cursor: pointer;
  }
  table {
    width: 100%;
    font-size: 0.8rem;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  td,
  th {
    text-align: right;
    border-bottom: 1px solid var(--line);
    padding: 0.5rem 0.18rem;
  }
  td:first-child,
  th:first-child {
    text-align: left;
    width: 42%;
  }
  form {
    display: flex;
    gap: 0.5rem;
  }
  input {
    min-width: 0;
    flex: 1;
    background: transparent;
    color: inherit;
    border: 1px solid var(--line);
    border-radius: 0.8rem;
    font-size: 1rem;
    padding: 0.7rem;
  }
  form button {
    width: auto;
    margin: 0;
    padding: 0 1rem;
  }
  article strong {
    float: right;
    font-size: 1rem;
  }
  article b {
    display: block;
  }
</style>
