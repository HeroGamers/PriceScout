<script>
  import { translate } from "./language.svelte.js";
  import Search from "@lucide/svelte/icons/search";
  import { shopGroups, shopName, onlineStores } from "./filters.js";
  let {
    stores = $bindable(),
    available,
    hits,
    term,
    upcoming,
    names,
    dates,
    totals,
    area,
    date,
    count,
    onall,
  } = $props();
  const number = new Intl.NumberFormat("da-DK");
  let query = $state("");
  let matchesOnly = $state(false);
  const hidden = $derived(
    hits
      ? available.filter((k) => hits.has(k) && !stores.includes(k)).length
      : 0,
  );
  const input = $derived(shopName(query));
  const groups = $derived(shopGroups(available));
  const filtered = $derived(
    available.filter((key) => {
      if (matchesOnly && hits && !hits.has(key)) return false;
      if (!input) return true;
      const branch = area?.branches[key] || "";
      const terms = [
        key,
        names[key],
        branch,
        ...groups.filter(({ keys }) => keys.includes(key)).map((g) => g.name),
      ];
      return terms.some((label) => shopName(label).includes(input));
    }),
  );
  function only(keys) {
    stores = [...keys];
    query = "";
  }
  function toggle(key, checked) {
    stores = checked ? [...stores, key] : stores.filter((s) => s !== key);
  }
  function source(key) {
    if (area?.branches[key])
      return area.branches[key] + translate(" · delivery excluded");
    if (onlineStores.includes(key)) return "Online · delivery excluded";
    if (
      [
        "365discount",
        "abc",
        "letkob",
        "kvickly",
        "brugsen",
        "superbrugsen",
      ].includes(key)
    )
      return "Flyer and selected offers";
    if (["lovbjerg", "bigdollar", "bilka"].includes(key)) return "Flyer";
    if (key === "lidl") return "Selected items";
    return "Catalogue";
  }
</script>

<div class="chooser">
  <div class="row">
    <h3>
      {translate("Stores")}
      <small aria-live="polite">
        {count}
        {translate("out of")}
        {available.length}
      </small>
    </h3>
    <button
      class="pill"
      onclick={() => {
        query = "";
        matchesOnly = false;
        onall();
      }}
    >
      {translate("Select all")}
    </button>
  </div>
  {#if groups.length}
    <div
      class="chips presets"
      aria-label={translate("Choose a chain group")}
      role="group"
    >
      {#each groups as group}
        <button
          aria-pressed={count === group.keys.length &&
            group.keys.every((k) => stores.includes(k))}
          onclick={() => only(group.keys)}
        >
          {group.name}
        </button>
      {/each}
    </div>
  {/if}
  {#if hits}
    <div class="summary">
      <div>
        <b>
          {hits.size}
          {hits.size === 1 ? translate("store") : translate("stores")}
        </b>
        {translate("with")}
        {upcoming ? translate("upcoming offers for") : translate("matches for")} “{term}”
        {#if hidden}<strong> · {hidden} {translate("excluded")}</strong>{/if}
      </div>
      {#if hits.size || matchesOnly}
        <label>
          <input type="checkbox" bind:checked={matchesOnly} />
          {translate("Only show stores with matches")}
        </label>
      {/if}
    </div>
  {/if}
  <label class="find">
    <Search size={16} />
    <input
      type="search"
      aria-label={translate("Find store")}
      placeholder={translate("Find store")}
      bind:value={query}
      maxlength="60"
    />
  </label>
  {#each filtered as key (key)}
    <div class="shop">
      <label>
        <input
          type="checkbox"
          value={key}
          checked={stores.includes(key)}
          onchange={(e) => toggle(key, e.currentTarget.checked)}
          disabled={count === 1 && stores.includes(key)}
        />
        <span>
          {names[key]} ·
          {#if hits}
            <span class={{ hit: hits.has(key) }}>
              {number.format(hits.get(key) || 0)}
              {translate("matches")}
            </span>
          {:else}
            {number.format(totals[key] || 0)} {translate("items")}
          {/if}
          <small>{translate(source(key))} · {date(dates[key])}</small>
        </span>
      </label>
      <button
        class="only"
        aria-label={translate("Only select ") + names[key]}
        onclick={() => only([key])}
      >
        {translate("Only")}
      </button>
    </div>
  {:else}
    <p role="status">
      {matchesOnly && !query
        ? translate("No matches. Show all stores to change your selection.")
        : translate("No stores found.")}
    </p>
  {/each}
</div>

<style>
  .chooser .row {
    margin-top: 16px;
  }
  h3 {
    margin: 0;
  }
  h3 small {
    display: inline;
    margin-left: 3px;
    white-space: nowrap;
  }
  .presets {
    justify-content: flex-start;
    margin: 4px 0 12px;
  }
  .presets button[aria-pressed="true"] {
    background: var(--light);
    border-color: #92cbb1;
    color: var(--green);
  }
  .find,
  .shop,
  .shop label,
  .summary label {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .summary {
    background: var(--light);
    border-radius: 12px;
    padding: 11px 13px;
    margin-bottom: 10px;
    font-size: 14px;
    line-height: 1.4;
    overflow-wrap: anywhere;
  }
  .summary label {
    margin: 4px 0 -7px;
    min-height: 40px;
    cursor: pointer;
  }
  .hit {
    color: var(--green);
    white-space: nowrap;
  }
  .find {
    width: 100%;
    border: 1px solid var(--line);
    padding: 10px 12px;
    border-radius: 12px;
    color: var(--grey);
  }
  .find input {
    font-size: 16px;
    width: 100%;
  }
  .find:focus-within {
    outline: 2px solid #45a688;
  }
  .shop {
    border-bottom: 1px solid var(--line);
  }
  .shop label {
    flex: 1;
    padding: 13px 0;
    cursor: pointer;
    font-weight: 580;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .shop label small {
    margin-top: 2px;
    font-size: 12px;
  }
  .shop input,
  .summary input {
    flex: none;
    width: 20px;
    height: 20px;
    margin: 0;
    accent-color: var(--green);
  }
  .only {
    font-size: 13px;
    padding: 12px 9px;
    color: var(--green);
  }
  @media (max-width: 370px) {
    .presets button {
      padding: 9px 10px;
    }
  }
</style>
