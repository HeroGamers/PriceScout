<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { onMount } from "svelte";
  import {
    validCode,
    localCode,
    checkCode,
    checkSources,
    missingStores,
    scanPrices,
  } from "./barcode.js";
  import { channel as rowChannel, onlineStores } from "./filters.js";
  import { amount, money } from "./search.js";
  import ScanBarcode from "@lucide/svelte/icons/scan-barcode";
  import Search from "@lucide/svelte/icons/search";
  let {
    code,
    indexed,
    stores,
    channel,
    day,
    retailers,
    dates,
    onopen,
    onscan,
    takeScan,
    autoCheck,
    areas,
    visible,
    portable,
    onfound,
    onreset,
    locations = [],
    here = true,
    onarea,
  } = $props();
  const found = $derived(indexed.length > 0);
  const external = $derived(!portable && validCode(code) && !localCode(code));
  let status = $state("");
  let shops = $state.raw({});
  let result = $state.raw(null);
  let acrossStores = $state(false);
  const prices = $derived.by(() => {
    if (!acrossStores && !result?.branches?.length) return [];
    const matches = scanPrices(code, indexed, result, day);
    // In ordinary search, catalogue rows already appear below this section.
    return acrossStores ? matches : matches.filter((row) => row.branchId);
  });
  const localPrices = $derived(
    acrossStores ? scanPrices(code, indexed, null, day, true) : [],
  );
  const differentSizes = $derived(
    new Set(
      [...prices, ...localPrices]
        .filter((r) => r.qty && r.unit)
        .map((r) => [r.qty, r.unit, r.minimumUnits || 1].join("/")),
    ).size > 1,
  );
  const coverage = $derived.by(() => {
    const list = { ...result?.coverage };
    if (acrossStores) {
      for (const row of prices) list[row.store] ??= "indexed";
    }
    return Object.entries(list);
  });
  const missing = $derived(
    acrossStores && autoCheck
      ? missingStores(
          shops,
          indexed,
          Object.keys(shops),
          onlineStores,
          "all",
          day,
        )
      : missingStores(shops, indexed, stores, onlineStores, channel, day),
  );
  const controller = new AbortController();
  onMount(() => {
    acrossStores = takeScan(code) && validCode(code) && !localCode(code);
    if (external) loadSources();
    return () => controller.abort();
  });
  async function loadSources() {
    try {
      if (acrossStores && autoCheck) status = "loading";
      const info = await checkSources();
      if (controller.signal.aborted) return;
      shops = info;
      status = "";
      if (acrossStores && autoCheck && missing.length) await check();
    } catch {
      if (!controller.signal.aborted) status = "unavailable";
    }
  }
  const messages = {
    loading: "Checking barcode…",
    pending: "Lookup in progress. Try again shortly.",
    busy: "Daily limit reached or source busy. Try again later.",
    no_match: "No verified price for this barcode at the checked stores.",
    sold_out: "Sold out online at the last stock check.",
    unavailable: "Could not fetch prices. Local search remains available.",
    found: "Prices found. We’ll check again during future updates.",
    indexed: "This item is already in the catalogue.",
    unsupported: "No selected stores support barcode checks.",
  };
  const labels = {
    pending: "Checking barcode…",
    found: "Price found",
    no_match: "No verified price",
    sold_out: "Sold out online",
    indexed: "Already listed",
    busy: "Try later",
    unavailable: "Unavailable",
    unsupported: "Unavailable",
  };
  async function check() {
    if (!missing.length || status === "loading") return;
    status = "loading";
    try {
      const batch = await checkCode(
        code,
        controller.signal,
        found,
        missing,
        (update) => {
          if (!controller.signal.aborted) result = update;
        },
      );
      if (controller.signal.aborted) return;
      result = batch;
      status = batch.status;
      if (batch.items?.length) onfound(batch);
    } catch {
      if (!controller.signal.aborted) status = "unavailable";
    }
  }
</script>

{#if acrossStores || !found || !visible || status || (external && missing.length)}
  <section class="lookup" aria-label={translate("Price check")}>
    {#if acrossStores}
      <div class="scan-heading">
        <h2>
          {translate("All stores")}
          <small>
            {new Set([...prices, ...localPrices].map((row) => row.store)).size}
          </small>
        </h2>
        <button class="pill" onclick={onscan}>
          <ScanBarcode size={16} />{translate("Scan again")}
        </button>
      </div>
    {/if}
    {#if !validCode(code)}
      <p>{translate("Check the barcode digits. Incorrect check digit.")}</p>
    {:else}
      {#if found && !visible && !prices.length && !localPrices.length}
        <p>{translate("Item found outside your filters.")}</p>
        {#if here}<button class="pill" onclick={onreset}>
            {translate("Show all stores and prices")}
          </button>{/if}
        {#each locations as [key, details]}
          <button class="pill" onclick={() => onarea(key)}>
            {translate("See prices in")}
            {details.name}
          </button>
        {/each}
      {/if}
      {#if !found && localCode(code)}
        <p>{translate("Looks like a local code. Try searching by name.")}</p>
      {:else if !found && portable}
        <p>
          {translate("No verified barcode offline. Try searching by name.")}
        </p>
      {:else if external}
        {#if !found && !prices.length && !acrossStores}
          <p>
            <strong>{translate("No verified barcode in catalogue")}</strong>
          </p>
        {/if}
        {#if status === "unavailable" && !Object.keys(shops).length}
          <button class="pill" onclick={loadSources}>
            {translate("Retry")}
          </button>
        {:else if missing.length && (!status || ["pending", "unavailable", "busy"].includes(status))}
          <p>
            {translate(
              "We only check stores with missing prices. External services receive the barcode.",
            )}
          </p>
          <details>
            <summary>{translate("Stores to check")} · {missing.length}</summary>
            <p>{missing.map((key) => shops[key]).join(" · ")}</p>
          </details>
          <button class="solid" onclick={check}>
            <Search size={16} />{translate(
              found ? "Check missing stores" : "Check barcode",
            )}
          </button>
        {:else if !status && !missing.length && Object.keys(shops).length && !found}
          <p>{translate(messages.unsupported)}</p>
        {/if}
      {/if}
    {/if}
    {#if status && !(acrossStores && (prices.length || localPrices.length) && ["found", "indexed", "no_match"].includes(status))}
      <p role="status">
        {translate(
          status === "found" && !result?.scheduled
            ? "Price found"
            : messages[status],
        )}
        {#if status === "loading" && coverage.length}
          {coverage.filter(([, state]) => state !== "pending").length} / {coverage.length}
        {/if}
      </p>
    {/if}
    {#if prices.length || localPrices.length}
      {#if differentSizes}
        <p>
          {translate(
            "Stores report different sizes for this barcode. Check the pack before comparing.",
          )}
        </p>
      {/if}
      {#snippet priceRow(row)}
        {const entry = $derived(indexed.find((i) => i.id === row.id))}
        {const observed = $derived(row.sourceDay || dates[row.store])}
        <div class="branch">
          <div>
            {#if entry}
              <button class="store" onclick={() => onopen(entry)}>
                {retailers[row.store] || row.store}
              </button>
            {:else}
              <strong>
                {shops[row.store] || retailers[row.store] || row.store}
              </strong>
            {/if}
            <small>
              {row.name}
              {amount(row, translate) ? "· " + amount(row, translate) : ""}
            </small>
            <small>
              {#if row.area}{areas?.[row.area]?.name || row.area} ·
              {/if}
              {rowChannel(row) === "online"
                ? translate("Online · delivery excluded")
                : translate("In store")}
              {#if observed}
                · {new Date(observed + "T12:00:00").toLocaleDateString(
                  dateLocale(),
                )}{/if}
            </small>
            {#if row.limit}<small>{translate("Max.")} {row.limit}</small>{/if}
            {#if row.minimumUnits}<small>
                {translate("Minimum purchase of")}
                {row.minimumUnits}
              </small>{/if}
            {#if row.bundle}<small>
                {row.bundle.count}
                {translate("for")}
                {money(row.bundle.price)} kr.
              </small>{/if}
            {#if row.limited}<small>
                {translate("Limited availability")}
              </small>{/if}
          </div>
          <div>
            {#if row.member}<small>
                {row.memberProgram || translate("Member price")}
              </small>{/if}
            <strong>
              {row.fromPrice ? translate("From ") : ""}{money(row.price)} kr.
            </strong>
            {#if row.deposit || row.depositRequired}<small>
                {translate("Plus deposit")}
                {row.deposit ? money(row.deposit) + " kr." : ""}
              </small>{/if}
            {#if row.cataloguePrice}
              <small>
                {translate("Catalogue price")}
                <span class="catalogue-amount">
                  {money(row.cataloguePrice)} kr.
                </span>
              </small>
            {/if}
          </div>
        </div>
      {/snippet}
      {#each prices as row}
        {@render priceRow(row)}
      {/each}
      {#if prices.some((row) => rowChannel(row) === "store")}
        <p>{translate("Prices may differ at your local store.")}</p>
      {/if}
      {#if localPrices.length}
        <details class="local-prices" open={!prices.length}>
          <summary>
            {translate("Local delivery & pickup")} · {localPrices.length}
          </summary>
          <p>{translate("Check pickup, delivery area and fees.")}</p>
          {#each localPrices as row}
            {@render priceRow(row)}
          {/each}
        </details>
      {/if}
    {/if}
    {#if coverage.length}
      <details>
        <summary>{translate("Store results")} · {coverage.length}</summary>
        {#each coverage as [key, state]}
          <div class="branch">
            <span>{shops[key] || retailers[key] || key}</span><span>
              {translate(labels[state])}
            </span>
          </div>
        {/each}
      </details>
    {/if}
  </section>
{/if}

<style>
  .lookup {
    padding: 16px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    margin: 12px 0;
  }
  .lookup p {
    margin: 0 0 8px;
    line-height: 1.55;
    font-size: 14px;
  }
  .lookup p:last-child {
    margin: 0;
  }
  .lookup > button {
    margin: 8px 0;
    width: 100%;
  }
  .scan-heading {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    justify-content: space-between;
    margin-bottom: 10px;
  }
  .scan-heading h2 {
    font-size: 18px;
  }
  button.store {
    font: inherit;
    font-weight: 700;
    text-decoration: underline;
    text-underline-offset: 3px;
    min-height: 28px;
    text-align: left;
    padding: 0;
  }
  .lookup details {
    font-size: 14px;
    margin: 4px 0;
  }
  .lookup summary {
    cursor: pointer;
    padding: 8px 0;
    font-weight: 600;
  }
  .branch {
    border-top: 1px solid var(--line);
    padding: 10px 0;
    display: flex;
    justify-content: space-between;
    gap: 12px;
    font-size: 14px;
    overflow-wrap: anywhere;
  }
  .branch > :last-child {
    text-align: right;
    max-width: 46%;
    flex-shrink: 0;
    font-variant-numeric: tabular-nums;
  }
  .branch small {
    display: block;
    line-height: 1.55;
  }
  .catalogue-amount {
    white-space: nowrap;
  }
</style>
