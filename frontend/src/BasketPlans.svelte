<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { money, lineTitle } from "./search.js";
  import { amount } from "./display.js";
  import { baskets, cartFor, distinctPlans } from "./basket.js";
  import BasketHistory from "./BasketHistory.svelte";
  import { datedBaskets } from "./timing.js";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  let {
    lines,
    cart,
    done,
    missing,
    stores,
    byCode,
    settings,
    day,
    total,
    subtotal,
    fees,
    retailers,
    onapply,
  } = $props();
  const changes = $derived(
    datedBaskets(lines, cart, done, day, fees, missing, settings),
  );
  const shortDate = (stamp) =>
    new Date(stamp + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
    });
  const plans = $derived(
    lines.length === 1 && !missing.length
      ? distinctPlans(
          baskets(lines, cart, stores, byCode, settings, done, fees),
        )
      : [],
  );
  const save = $derived(plans.length ? total - plans[0].total : 0);
  const differs = (plan) => plan.rows.some((r) => cart[r.row.id] !== r.n);
</script>

{#if changes.length}
  <details class="packs dated-costs">
    <summary>
      {translate("Price changes")}{#if changes.length === 1}
        · {shortDate(changes[0].day)}{/if}
      <span>
        {changes.length > 1 ? changes.length + " " + translate("dates") : ""}
      </span>
    </summary>
    {#each changes as group}
      <div class="date-heading">
        <strong>{shortDate(group.day)}</strong>
        <strong>
          {group.total === null
            ? translate("Partial pricing")
            : money(group.total) + " kr."}
        </strong>
      </div>
      {#if group.unknown}
        <small>
          {translate("Without a confirmed price")} · {group.unknown}
        </small>
      {:else}
        <small>
          {translate("Remaining items including fees, before deposits")} · {translate(
            "Now",
          )}
          {money(group.total - group.delta)} kr.
        </small>
        {#if group.fee}<small>
            {translate("Fees")} · {money(group.fee)} kr.
          </small>{/if}
        {#if group.deposit}<small>
            {translate("With known deposits")} · {money(
              group.total + group.deposit,
            )} kr.
          </small>{/if}
      {/if}
      {#if group.changes.length}<p>
          {translate("Change for confirmed prices")} · {group.delta > 0
            ? "+"
            : ""}{money(group.delta)} kr.
        </p>{/if}
      {#each group.expired as row}
        <small>
          {translate("Expires")}
          {shortDate(row.ends)} · {lineTitle(row)} · {retailers[row.store]}
        </small>
      {/each}
      {#each group.changes as { current, next }}
        <div class="line">
          <span>
            {current.packs} × {lineTitle(current.row)}
            <small>
              {retailers[current.row.store]} · {amount(current.row)}
            </small>
          </span>
          <strong>
            <small>{translate("Now")} {money(current.total)} kr.</small>
            {money(next.total)} kr.
          </strong>
        </div>
      {/each}
    {/each}
    <p>
      {translate(
        "Same items and stores. A total appears only when every remaining item has a confirmed price on that date.",
      )}
    </p>
  </details>
{/if}

<details class="packs compare-cart">
  <summary>
    {lines.length > 1 && !missing.length
      ? translate("Basket price history")
      : translate("Compare basket")}{#if save > 0}<span>
        {translate("Save")}
        {money(save)} kr.
      </span>{/if}
  </summary>
  {#if lines.length === 1 || missing.length}
    <div class="plans">
      {#each plans as plan}
        <div class="plan">
          <div class="line">
            <span>
              {retailers[plan.store]}
            </span>
            <strong>{money(plan.total)} kr.</strong>
          </div>
          {#if plan.fee}
            <small>
              {money(plan.subtotal)}
              {translate("kr. in goods +")}
              {money(plan.fee)}
              {translate("kr. in fees")}
            </small>
          {/if}
          {#if plan.deposit}
            <small>
              {translate("With known deposits")}
              {money(plan.total + plan.deposit)} kr.
            </small>
          {/if}
          {#if differs(plan)}
            <button
              class="pill"
              onclick={() => onapply(cartFor(plan))}
              aria-label={translate("Use basket from ") +
                plan.sellers.map((k) => retailers[k]).join(" og ")}
            >
              {plan.total < total
                ? translate("Save ") + money(total - plan.total) + " kr."
                : translate("Use this basket")}
              <ArrowRight size={15} />
            </button>
          {/if}
        </div>
      {:else}
        <p>{translate("No reliable comparison for the whole basket.")}</p>
      {/each}
    </div>
    <p>
      {translate(
        "Only selected stores with all items. Same item or barcode. Purchased items stay at their chosen store.",
      )}
      {Object.keys(fees).length
        ? translate(
            "Savings include your fees before deposits. Check minimum orders.",
          )
        : translate("Comparison excludes deposits and shipping.")}
    </p>
    {#if plans[0]?.limited}<p class="notice">
        {translate("Only some combinations were compared.")}
      </p>{/if}
  {/if}
  {#if lines.length && !missing.length}
    <BasketHistory
      {lines}
      {cart}
      {stores}
      {byCode}
      {settings}
      {day}
      {subtotal}
      {retailers}
    />
  {/if}
</details>

<style>
  .date-heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .dated-costs .line > strong {
    text-align: right;
  }
  .date-heading {
    margin-top: 16px;
    font-size: 14px;
  }
  .compare-cart summary {
    line-height: 1.55;
  }
  summary span {
    display: inline-block;
    color: var(--green);
    font-size: 13px;
    margin-left: 12px;
  }
  .plans {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 290px), 1fr));
    gap: 10px;
    margin-top: 12px;
  }
  .plan {
    background: var(--surface);
    border: 1px solid var(--outline, #dfeae3);
    padding: 12px 14px;
    border-radius: 14px;
  }
  .plan .line {
    padding: 0;
    border-bottom: 0;
    font-size: 14px;
  }
  .line strong {
    white-space: nowrap;
  }
  .plan small {
    font-size: 12px;
    margin: 6px 0;
  }
  .plan button {
    color: var(--green);
    margin-top: 12px;
  }
  .compare-cart p {
    margin: 12px 0;
    font-size: 13px;
  }
</style>
