<script>
  import { translate } from "./language.svelte.js";
  import { previewBasket } from "./shareBasket.js";
  import { feeTotal } from "./basket.js";
  import { lineTitle, money } from "./search.js";
  import { amount } from "./display.js";

  let {
    incoming,
    index,
    stores,
    settings,
    fees,
    areas,
    cart,
    done,
    onapply,
    onarea,
  } = $props();
  const plan = $derived(
    incoming && previewBasket(incoming, index, cart, done, settings, translate),
  );
  const fee = $derived(
    plan
      ? feeTotal(
          fees,
          plan.lines.filter((l) => l.add).map((l) => l.row.store),
        )
      : 0,
  );
  const locations = $derived(
    [...new Set((plan?.lines || []).map(({ row }) => row?.area))].filter(
      (key) => key && areas[key] && key !== settings.area,
    ),
  );
</script>

{#if plan}
  <p>
    {translate(
      "Uses current prices. We only top up to listed quantities and keep your other items and check marks.",
    )}
  </p>
  {#each locations as key}
    <button class="pill" onclick={() => onarea(key)}>
      {translate("Choose")}
      {areas[key].name}
      {translate("to see local prices")}
    </button>
  {/each}
  {#each plan.lines as { row: i, ...line }}
    <div class={["entry", { skipped: !line.add }]}>
      <div>
        <strong>
          {line.count} × {i ? lineTitle(i) : translate("Unknown item")}
        </strong>
        <small>
          {i
            ? [
                stores[i.store],
                amount(i),
                i.member && translate("Member"),
                i.variants && translate("Check variant"),
              ]
                .filter(Boolean)
                .join(" · ")
            : line.id}
        </small>
        {#if line.reason}
          <small>{line.reason} {translate("· Skipped")}</small>
        {:else if line.add < line.count}
          <small>{translate("Adding")} {line.add} {translate("more")}</small>
        {/if}
      </div>
      {#if i && line.add}
        <div class="price">
          {money(line.price)} kr.
          {#if line.pant}<small>
              + {money(line.pant)}
              {translate("kr. deposit")}
            </small>{/if}
        </div>
      {/if}
    </div>
  {/each}
  {#if plan.additions}
    <div class="summary">
      <strong>{translate("Basket change")}</strong>
      <strong>{money(plan.total + plan.deposit + fee)} kr.</strong>
      {#if fee}<small>
          {translate("Including your fees")}
          {money(fee)} kr.
        </small>{/if}
      {#if plan.deposit}<small>
          {translate("Including known deposits")}
          {money(plan.deposit)} kr.
        </small>{/if}
    </div>
    <p>
      {translate("Only your fees included. Check deposits and delivery.")}
    </p>
    <button class="solid" onclick={() => onapply(plan.next)}>
      {translate("Add")}
      {plan.additions}
      {plan.additions === 1 ? translate("item") : translate("items")}
      {translate("to my basket")}
    </button>
  {:else}
    <p class="notice">{translate("No new items to add.")}</p>
  {/if}
{:else}
  <p role="alert">
    {translate("Invalid or incomplete basket link. Your basket is unchanged.")}
  </p>
{/if}

<style>
  .summary {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 4px;
    padding: 14px 0 0;
    font-size: 15px;
  }
  .summary small {
    width: 100%;
    margin: 0;
    color: var(--grey);
  }
  .entry {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    padding: 14px 0;
    border-bottom: 1px solid var(--line);
    overflow-wrap: anywhere;
  }
  .skipped {
    color: var(--grey);
  }
  .price {
    flex-shrink: 0;
    text-align: right;
    font-weight: 650;
  }
  small {
    display: block;
    margin-top: 4px;
    font-weight: 450;
  }
</style>
