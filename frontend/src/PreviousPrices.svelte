<script>
  import { onDestroy } from "svelte";
  import { translate } from "./language.svelte.js";
  import { checkCode } from "./barcode.js";
  let { query, shops, labels, date, money, onfound, search } = $props();
  const controller = new AbortController();
  onDestroy(() => controller.abort());
  let state = $state("");
  let rows = $state([]);
  let pending = $state("");
  let results = $state({});
  const groups = $derived([...Map.groupBy(rows, (r) => r.code)]);
  async function history() {
    state = "loading";
    try {
      const r = await fetch(
        "/api/v1/previous?" +
          new URLSearchParams({ q: query, stores: shops.join(",") }),
        { signal: controller.signal },
      );
      if (!r.ok) throw Error();
      rows = (await r.json()).items;
      state = "ready";
    } catch {
      state = "error";
    }
  }
  async function refresh(code) {
    pending = code;
    try {
      const result = await checkCode(code, controller.signal, true);
      if (controller.signal.aborted) return;
      if (result.status === "found" && result.items.length) {
        results[code] = result.items.some((row) => shops.includes(row.store))
          ? "found"
          : "missing";
        onfound(result);
      } else results[code] = result.status === "no_match" ? "missing" : "error";
    } catch {
      results[code] = "error";
    } finally {
      pending = "";
    }
  }
</script>

{#if shops.length}
  <section class="previous" aria-live="polite">
    {#if state === "ready" && groups.length}
      <h3>{translate("Tidligere priser")}</h3>
      <p>
        {translate(
          "Historiske priser i valgte butikker. Lagerstatus ukendt. Ved pristjek sender vi kun stregkoden til REMA 1000 og Madpris.",
        )}
      </p>
      {#each groups as [code, prices] (code)}
        <div class="past">
          <strong>{prices[0].name}</strong>
          <small>{code}</small>
          {#each prices as price}
            <div class="record">
              <span>{labels[price.store]} · {date(price.day)}</span><b>
                {money(price.price)} kr.
              </b>
            </div>
          {/each}
          {#if results[code] === "found"}
            <button class="pill" onclick={() => search(code)}>
              {translate("Vis aktuelle priser")}
            </button>
          {:else if results[code] === "missing"}
            <p>{translate("Ingen ny pris fundet i dine butikker.")}</p>
          {:else}
            <button
              class="pill"
              disabled={!!pending}
              onclick={() => refresh(code)}
            >
              {translate(
                pending === code ? "Tjekker stregkoden …" : "Tjek pris",
              )}
            </button>
            {#if results[code] === "error"}<p>
                {translate(
                  "Pristjek er midlertidigt utilgængeligt. Prøv igen senere.",
                )}
              </p>{/if}
          {/if}
        </div>
      {/each}
    {:else if state === "ready"}
      <p>{translate("Ingen tidligere priser med stregkode fundet.")}</p>
    {:else}
      <button class="pill" disabled={state === "loading"} onclick={history}>
        {translate(
          state === "loading"
            ? "Henter tidligere priser …"
            : "Søg i tidligere priser",
        )}
      </button>
      {#if state === "error"}<p>
          {translate("Kunne ikke hente tidligere priser.")}
        </p>{/if}
    {/if}
  </section>
{/if}

<style>
  .previous {
    max-width: 620px;
    margin: 18px auto;
  }
  .past {
    padding: 16px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    margin: 12px 0;
  }
  .record {
    display: flex;
    justify-content: space-between;
    gap: 8px;
    font-size: 14px;
    margin: 6px 0;
  }
  b {
    white-space: nowrap;
  }
  small,
  p {
    color: var(--grey);
    line-height: 1.55;
    font-size: 13px;
  }
  small {
    display: block;
    margin: 4px 0 12px;
  }
  button {
    margin-top: 8px;
  }
</style>
