<script>
  import { translate } from "./language.svelte.js";
  import MapPin from "@lucide/svelte/icons/map-pin";
  let { directory, names, physical, choose, date } = $props();
  let query = $state("");
  let applied = $state("");
  import { placeKey as normalize } from "./spelling.js";
  const term = $derived(normalize(query));
  const hits = $derived(
    term.length < 2
      ? []
      : directory.branches.filter(
          (b) =>
            physical.includes(b.store) &&
            (/^\d+$/.test(term) ? b.postcode : normalize(b.city)).startsWith(
              term,
            ),
        ),
  );
  const ids = $derived(
    physical.filter((id) => hits.some((b) => b.store === id)),
  );
  const groups = $derived(
    ids.map((id) => ({ id, rows: hits.filter((b) => b.store === id) })),
  );
  function select(ids) {
    choose(ids);
    applied =
      ids.length === 1
        ? translate("Only ") + names[ids[0]] + translate(" selected")
        : ids.length + translate(" chains selected");
  }
</script>

<details class="branches">
  <summary>
    <MapPin size={17} />
    {translate("Find stores by city or postcode")}
  </summary>
  <input
    aria-label={translate("Postcode or city")}
    type="search"
    placeholder={translate("E.g. 8000 or Aarhus")}
    autocomplete="off"
    maxlength="64"
    bind:value={query}
    oninput={() => (applied = "")}
  />
  {#if term.length >= 2}
    <p role="status">
      {applied ||
        (hits.length
          ? hits.length +
            translate(" stores · ") +
            ids.length +
            translate(" chains")
          : translate("No stores recorded in this area."))}
    </p>
    {#if ids.length}
      <button class="solid" onclick={() => select(ids)}>
        {translate("Choose")}
        {ids.length === 1
          ? names[ids[0]]
          : translate("the ") + ids.length + translate(" chains")}
      </button>
      {#each groups as { id, rows }}
        <div class="chain">
          <details>
            <summary>{names[id]} · {rows.length}</summary>
            {#each rows as b}<small>
                {b.street}, {b.postcode}
                {b.city}
              </small>{/each}
          </details>
          <button
            aria-label={translate("Choose chain ") + names[id]}
            onclick={() => select([id])}
          >
            {translate("Only")}
          </button>
        </div>
      {/each}
    {/if}
  {/if}
  <small>
    {translate(
      "Showing chain prices. Local prices and stock may vary. Only chain choices are saved.",
    )}
  </small>
  <small>
    {translate("Addresses ·")}
    <a href={directory.url} target="_blank" rel="noreferrer">
      {directory.source}
    </a>
    · {date(directory.day)}
  </small>
</details>

<style>
  .branches {
    margin: 10px 0 16px;
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 0 12px;
  }
  summary {
    cursor: pointer;
    font-size: 14px;
    font-weight: 600;
    padding: 13px 0;
  }
  .branches > summary {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--green);
  }
  .branches > summary::after {
    content: "+";
    margin-left: auto;
    font-size: 18px;
  }
  .branches[open] > summary::after {
    content: "−";
  }
  input {
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 10px;
    width: 100%;
    font-size: 16px;
  }
  small {
    display: block;
    margin: 8px 0 12px;
    line-height: 1.4;
    overflow-wrap: anywhere;
  }
  .solid {
    width: 100%;
    margin-bottom: 8px;
  }
  .chain {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    border-bottom: 1px solid var(--line);
  }
  .chain button {
    color: var(--green);
    padding: 12px;
    font-size: 13px;
  }
</style>
