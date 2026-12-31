<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { onMount } from "svelte";
  import { validCode, localCode, checkCode, missingStores } from "./barcode.js";
  import { onlineStores } from "./filters.js";
  import { money } from "./search.js";
  import Search from "@lucide/svelte/icons/search";
  let {
    code,
    indexed,
    stores,
    channel,
    takeScan,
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
  const missing = $derived(
    missingStores(shops, indexed, stores, onlineStores, channel),
  );
  const controller = new AbortController();
  onMount(() => {
    const scan = takeScan(code);
    if (external) loadSources(scan);
    return () => controller.abort();
  });
  async function loadSources(scan) {
    try {
      const response = await fetch("/api/v1/checks/sources", {
        signal: controller.signal,
      });
      if (!response.ok) throw Error();
      const info = await response.json();
      if (controller.signal.aborted) return;
      shops = info.stores;
      if (scan && missing.length) await check();
    } catch {
      if (!controller.signal.aborted) status = "unavailable";
    }
  }
  const messages = {
    loading: "Checking barcode…",
    pending: "Lookup in progress. Try again shortly.",
    busy: "Daily limit reached or source busy. Try again later.",
    no_match: "No verified price for this barcode at the checked stores.",
    unavailable: "Could not fetch prices. Local search remains available.",
    found: "Prices found. We’ll check again during future updates.",
    indexed: "This item is already in the catalogue.",
    unsupported: "No selected stores support barcode checks.",
  };
  const labels = {
    pending: "Checking barcode…",
    found: "Price found",
    no_match: "No verified price",
    indexed: "Already listed",
    busy: "Try later",
    unavailable: "Unavailable",
    unsupported: "Unavailable",
  };
  async function check() {
    if (!missing.length || status === "loading") return;
    status = "loading";
    try {
      const batch = await checkCode(code, controller.signal, found, missing);
      if (controller.signal.aborted) return;
      result = batch;
      status = batch.status;
      if (batch.items?.length) onfound(batch);
    } catch {
      if (!controller.signal.aborted) status = "unavailable";
    }
  }
</script>

{#if !found || !visible || status || (external && missing.length)}
  <section class="lookup" aria-label={translate("Price check")}>
    {#if !validCode(code)}
      <p>{translate("Check the barcode digits. Incorrect check digit.")}</p>
    {:else}
      {#if found && !visible}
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
        {#if !found && !result?.branches?.length}
          <p>
            <strong>{translate("No verified barcode in catalogue")}</strong>
          </p>
        {/if}
        {#if missing.length && (!status || ["pending", "unavailable", "busy"].includes(status))}
          <p>
            {translate(
              "Only missing stores are checked. Providers receive the barcode. Bilka and Netto use reference branches.",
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
    {#if status}
      <p role="status">
        {translate(
          status === "found" && !result?.scheduled
            ? "Price found"
            : messages[status],
        )}
      </p>
    {/if}
    {#if result?.branches?.length}
      <p>
        {translate(
          "In-store prices at these branches only. Check availability locally.",
        )}
      </p>
      {#each result.branches as row}
        <div class="branch">
          <div>
            <strong>{row.branch}</strong>
            <small>
              {row.name}
              {row.qty ? "· " + row.qty + " " + row.unit : ""}
            </small>
            <small>
              {new Date(row.sourceDay + "T12:00:00").toLocaleDateString(
                dateLocale(),
              )}
            </small>
          </div>
          <div>
            <strong>{money(row.price)} kr.</strong>
            {#if row.depositRequired}<small>
                {translate("Plus deposit")}
              </small>{/if}
          </div>
        </div>
      {/each}
    {/if}
    {#if result?.coverage}
      <details>
        <summary>{translate("Store results")}</summary>
        {#each Object.entries(result.coverage) as [key, state]}
          <div class="branch">
            <span>{shops[key] || key}</span><span>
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
  .lookup button {
    margin: 8px 0;
    width: 100%;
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
    flex-shrink: 0;
  }
  .branch small {
    display: block;
    line-height: 1.55;
  }
</style>
