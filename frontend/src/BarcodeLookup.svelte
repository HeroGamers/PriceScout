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
    loading: "Tjekker stregkoden …",
    pending: "Et opslag er allerede i gang. Prøv igen om lidt.",
    busy: "Dagens grænse for opslag er nået, eller kilden er optaget. Prøv senere.",
    no_match:
      "Ingen aktuelle priser med den stregkode hos Madpris eller REMA 1000.",
    unavailable:
      "Kunne ikke hente priser. Du kan stadig søge i det lokale katalog.",
    found: "Priser fundet. Vi tjekker varen igen ved kommende opdateringer.",
    indexed: "Varen findes allerede i kataloget.",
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
  <section class="lookup" aria-label={translate("Pristjek")}>
    {#if !validCode(code)}
      <p>
        {translate("Tjek cifrene i stregkoden. Kontrolcifret passer ikke.")}
      </p>
    {:else if found && !visible}
      <p>{translate("Vi fandt varen uden for dine valgte filtre.")}</p>
      {#if here}<button class="pill" onclick={onreset}>
          {translate("Vis alle butikker og priser")}
        </button>{/if}
      {#each locations as [key, details]}
        <button class="pill" onclick={() => onarea(key)}>
          {translate("Se priser i")}
          {details.name}
        </button>
      {/each}
    {:else if localCode(code)}
      <p>
        {translate(
          "Det ligner en lokal varekode. Prøv at søge på varens navn.",
        )}
      </p>
    {:else if portable}
      <p>
        {translate(
          "Ingen sikker stregkode i offlinekopien. Prøv at søge på varens navn.",
        )}
      </p>
    {:else}
      {#if !found}<p>
          <strong>{translate("Ingen sikker stregkode i kataloget")}</strong>
        </p>{/if}
      <p>
        {translate(
          "Tjek andre priser via Madpris og REMA 1000. Vi sender kun nummeret og følger fundne varer ved senere opdateringer.",
        )}
      </p>
      {#if !status || ["pending", "unavailable"].includes(status)}
        <button class="solid" onclick={check}>
          <Search size={16} />{translate(
            found ? "Tjek pris" : "Tjek stregkode",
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
