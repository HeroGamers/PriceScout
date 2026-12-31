<script>
  import { translate } from "./language.svelte.js";
  import { onDestroy } from "svelte";
  import { validCode, localCode, checkCode } from "./barcode.js";
  import Search from "@lucide/svelte/icons/search";
  let {
    code,
    found,
    visible,
    portable,
    onfound,
    onreset,
    locations = [],
    here = true,
    onarea,
  } = $props();
  let status = $state("");
  const controller = new AbortController();
  onDestroy(() => controller.abort());
  const messages = {
    loading: "Checking barcode…",
    pending: "Lookup in progress. Try again shortly.",
    busy: "Daily limit reached or source busy. Try again later.",
    no_match: "No current prices for this barcode at Madpris or REMA 1000.",
    unavailable: "Could not fetch prices. Local search remains available.",
    found: "Prices found. We’ll check again during future updates.",
    indexed: "This item is already in the catalogue.",
  };
  async function check() {
    status = "loading";
    try {
      const result = await checkCode(code, controller.signal, found);
      if (controller.signal.aborted) return;
      status = result.status;
      if (result.items?.length) onfound(result);
    } catch {
      status = "unavailable";
    }
  }
</script>

{#if !found || !visible || status || (!portable && validCode(code) && !localCode(code))}
  <section class="lookup" aria-label={translate("Price check")}>
    {#if !validCode(code)}
      <p>
        {translate("Check the barcode digits. Incorrect check digit.")}
      </p>
    {:else if found && !visible}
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
    {:else if localCode(code)}
      <p>
        {translate("Looks like a local code. Try searching by name.")}
      </p>
    {:else if portable}
      <p>
        {translate("No verified barcode offline. Try searching by name.")}
      </p>
    {:else}
      {#if !found}<p>
          <strong>{translate("No verified barcode in catalogue")}</strong>
        </p>{/if}
      <p>
        {translate(
          "Check other prices via Madpris and REMA 1000. We send only the number and track matches in later updates.",
        )}
      </p>
      {#if !status || ["pending", "unavailable"].includes(status)}
        <button class="solid" onclick={check}>
          <Search size={16} />{translate(
            found ? "Check price" : "Check barcode",
          )}
        </button>
      {/if}
    {/if}
    {#if status}<p role="status">{translate(messages[status])}</p>{/if}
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
    margin: 12px 0 0;
    width: 100%;
  }
</style>
