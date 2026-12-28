<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { money, lineTitle, amount } from "./search.js";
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
    lines.length && !missing.length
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
      {translate("Prisændringer")}{#if changes.length === 1}
        · {shortDate(changes[0].day)}{/if}
      <span>
        {changes.length > 1 ? changes.length + " " + translate("datoer") : ""}
      </span>
    </summary>
    {#each changes as group}
      <div class="date-heading">
        <strong>{shortDate(group.day)}</strong>
        <strong>
          {group.total === null
            ? translate("Delvis pris")
            : money(group.total) + " kr."}
        </strong>
      </div>
      {#if group.unknown}
        <small>{translate("Uden bekræftet pris")} · {group.unknown}</small>
      {:else}
        <small>
          {translate("Resterende varer inkl. tillæg, før pant")} · {translate(
            "Nu",
          )}
          {money(group.total - group.delta)} kr.
        </small>
        {#if group.fee}<small>
            {translate("Tillæg")} · {money(group.fee)} kr.
          </small>{/if}
        {#if group.deposit}<small>
            {translate("Med kendt pant")} · {money(group.total + group.deposit)} kr.
          </small>{/if}
      {/if}
      {#if group.changes.length}<p>
          {translate("Ændring for kendte priser")} · {group.delta > 0
            ? "+"
            : ""}{money(group.delta)} kr.
        </p>{/if}
      {#each group.expired as row}
        <small>
          {translate("Udløber")}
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
            <small>{translate("Nu")} {money(current.total)} kr.</small>
            {money(next.total)} kr.
          </strong>
        </div>
      {/each}
    {/each}
    <p>
      {translate(
        "Samme varer og butikker. Vi viser kun en samlet pris, når alle resterende varer har en bekræftet pris på datoen.",
      )}
    </p>
  </details>
{/if}

<details class="packs compare-cart">
  <summary>
    {translate("Sammenlign kurven")}{#if save > 0}<span>
        {translate("Spar")}
        {money(save)} kr.
      </span>{/if}
  </summary>
  <div class="plans">
    {#each plans as plan}
      <div class="plan">
        <div class="line">
          <span>
            {plan.kind === "single"
              ? retailers[plan.store]
              : plan.kind === "pair"
                ? translate("To butikker")
                : Object.keys(fees).length
                  ? translate("Fordelt indkøb")
                  : translate("Billigst pr. vare")}
            {#if !plan.store}<small>
                {plan.sellers.map((k) => retailers[k]).join(" + ")}
              </small>{/if}
          </span>
          <strong>{money(plan.total)} kr.</strong>
        </div>
        {#if plan.fee}
          <small>
            {money(plan.subtotal)}
            {translate("kr. i varer +")}
            {money(plan.fee)}
            {translate("kr. i tillæg")}
          </small>
        {/if}
        {#if plan.deposit}
          <small>
            {translate("Med kendt pant")}
            {money(plan.total + plan.deposit)} kr.
          </small>
        {/if}
        {#if !plan.store}
          {#each plan.rows as r}
            <small>
              {retailers[r.row.store]} · {r.n} × {lineTitle(r.row)}
              {amount(r.row)} · {money(r.price)} kr.
            </small>
          {/each}
        {/if}
        {#if differs(plan)}
          <button
            class="pill"
            onclick={() => onapply(cartFor(plan))}
            aria-label={translate("Brug kurv fra ") +
              plan.sellers.map((k) => retailers[k]).join(" og ")}
          >
            {plan.total < total
              ? translate("Spar ") + money(total - plan.total) + " kr."
              : translate("Brug denne kurv")}
            <ArrowRight size={15} />
          </button>
        {/if}
      </div>
    {:else}
      <p>{translate("Ingen sikker sammenligning for hele kurven.")}</p>
    {/each}
  </div>
  <p>
    {translate(
      "Kun valgte butikker med hele kurven. Samme vare eller stregkode. Købte varer bliver i den valgte butik.",
    )}
    {Object.keys(fees).length
      ? translate("Besparelsen er med dine tillæg, før pant. Tjek minimumskøb.")
      : translate("Vi sammenligner før pant og fragt.")}
  </p>
  {#if plans[0]?.limited}<p class="notice">
      {translate("Kun nogle af de mulige fordelinger er sammenlignet.")}
    </p>{/if}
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
