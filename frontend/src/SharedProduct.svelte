<script>
  import { translate } from "./language.svelte.js";
  import { onMount } from "svelte";
  import { money, lineTitle } from "./search.js";
  import { amount, unit } from "./display.js";
  import { marketDay } from "./calendar.js";
  import X from "@lucide/svelte/icons/x";
  let { id, close, date } = $props();
  let item = $state.raw(null);

  // The full catalogue is still loading. No cart actions or comparisons
  // are available until every listing has been indexed.
  onMount(() => {
    const controller = new AbortController();
    fetch("/api/v1/items/" + encodeURIComponent(id), {
      signal: controller.signal,
      cache: "no-store",
      priority: "high",
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((result) => {
        const row = result?.item;
        if (
          row?.id === id &&
          row.store_name &&
          result.day === marketDay() &&
          (!row.ends || row.ends >= result.day)
        )
          item = row;
      })
      .catch(() => {});
    return () => controller.abort();
  });
</script>

<section class="shared-product" aria-label={translate("Shared item")}>
  <header>
    <span>{item?.store_name || translate("Shared item")}</span>
    <button class="pill" aria-label={translate("Close item")} onclick={close}>
      <X size={18} />
    </button>
  </header>
  {#if item}
    <h1>
      {item.kind === "pepsi-max" || item.kind === "monster"
        ? lineTitle(item)
        : item.name}
    </h1>
    {#if amount(item) || item.branch}
      <p>{[amount(item), item.branch].filter(Boolean).join(" · ")}</p>
    {/if}
    {#if item.member}<p>{translate("Member price")}</p>{/if}
    {#if item.preorder}<p>{translate("Preorder required")}</p>{/if}
    {#if item.minimumUnits}<p>
        {translate("Minimum purchase of")}
        {item.minimumUnits}
        {translate("pcs.")}
      </p>{/if}
    {#if item.depositSource === "no-dk-pant"}<p>
        {translate("No Danish deposit")}
      </p>{/if}
    {#if item.expectedDeposit}<p>{translate("Check deposit at checkout")}</p>
    {:else if item.depositSource === "pant-rate"}<p>
        {translate("Estimated deposit")}
      </p>{/if}
    {#if item.upcoming}<p>
        {translate("Starts")}
        {date(item.starts)}
      </p>{/if}
    {#if item.stale}<p>{translate("Older price · Check with store")}</p>{/if}
    {#if item.variableWeight || item.variants || item.groupOffer || item.machineRead || item.sizeConflict}
      <p>{translate("Check price, variant and quantity with store.")}</p>
    {:else}
      <strong>
        {item.fromPrice ? translate("From ") : ""}{money(item.price)} kr.
      </strong>
      <p>
        {unit(item)}{item.deposit
          ? " + " + money(item.deposit) + translate(" kr. deposit")
          : ""}
      </p>
      {#if item.limit}<p>
          {translate("Max.")}
          {item.limit}
          {translate("at this price.")}
        </p>{/if}
    {/if}
    <small>
      {item.channel === "online" ? "Online · " : ""}{translate("Updated")}
      {date(item.sourceDay)}
    </small>
  {:else}
    <p>{translate("Opening item…")}</p>
  {/if}
</section>

<style>
  .shared-product {
    max-width: 470px;
    margin: 32px auto 18px;
    padding: 18px 22px;
    border-radius: 20px;
    border: 1px solid var(--line);
    background: var(--surface);
    overflow-wrap: anywhere;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: var(--green);
    font-weight: 680;
    gap: 14px;
    padding-bottom: 10px;
  }
  h1 {
    font-size: 23px;
    margin: 18px 0 6px;
    letter-spacing: -0.6px;
  }
  strong {
    display: block;
    font-size: 26px;
    margin: 16px 0 4px;
    letter-spacing: -1px;
  }
  p,
  small {
    display: block;
    color: var(--grey);
    font-size: 14px;
    line-height: 1.55;
  }
  small {
    margin-top: 16px;
    font-size: 13px;
  }
</style>
