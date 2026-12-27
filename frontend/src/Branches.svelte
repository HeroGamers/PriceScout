<script>
  import { translate } from "./language.svelte.js";
  import MapPin from "@lucide/svelte/icons/map-pin";
  let { directory, names, physical, choose, date } = $props();
  let query = $state("");
  let applied = $state("");
  function normalize(value) {
    return value
      .toLowerCase()
      .replaceAll("ø", "oe")
      .replaceAll("å", "aa")
      .replaceAll("æ", "ae")
      .replace(/[^a-z0-9]/g, "");
  }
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
        ? translate("Kun ") + names[ids[0]] + translate(" valgt")
        : ids.length + translate(" kæder valgt");
  }
</script>

<details class="branches">
  <summary>
    <MapPin size={17} />
    {translate("Find butikker efter by eller postnummer")}
  </summary>
  <input
    aria-label={translate("Postnummer eller by")}
    type="search"
    placeholder={translate("Fx 8000 eller Aarhus")}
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
            translate(" butikker · ") +
            ids.length +
            translate(" kæder")
          : translate("Ingen registrerede butikker i området."))}
    </p>
    {#if ids.length}
      <button class="solid" onclick={() => select(ids)}>
        {translate("Vælg")}
        {ids.length === 1
          ? names[ids[0]]
          : translate("de ") + ids.length + translate(" kæder")}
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
            aria-label={translate("Vælg kæden ") + names[id]}
            onclick={() => select([id])}
          >
            {translate("Kun")}
          </button>
        </div>
      {/each}
    {/if}
  {/if}
  <small>
    {translate(
      "Du ser kædepriser. Lager og lokale priser kan variere. Kun dit valg af kæder gemmes.",
    )}
  </small>
  <small>
    {translate("Adresser ·")}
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
