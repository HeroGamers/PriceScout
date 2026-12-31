<script>
  import { translate } from "./language.svelte.js";
  import { untrack } from "svelte";
  import Plus from "@lucide/svelte/icons/plus";
  import Share from "./Share.svelte";
  import { money, containerName } from "./search.js";
  import { amount } from "./display.js";
  import {
    packOptions,
    packAddition,
    eligiblePack,
    packFlyers,
    packTotals,
    namedDrink,
    piecePath,
  } from "./packs.js";
  let {
    request,
    items,
    stores,
    retailers,
    onselect,
    cart,
    done,
    index,
    settings,
    onapply,
    fees = {},
    linkOrigin = "",
    onpieces = null,
    anchor = null,
  } = $props();
  // The keyed parent supplies the initial state for a new search. Preserve
  // the shopper's choice when prices and volumes change inside the panel.
  let expanded = $state(untrack(() => request.open));
  let count = $state(0);
  let more = $state(false);
  let volume = $state(0);
  const uid = $props.id();
  let packaging = $state(untrack(() => request.initialContainer || ""));
  const ml = $derived(request.volumes.includes(volume) ? volume : request.ml);
  const target = $derived(
    count ||
      (!request.explicitCount && request.volumes.length > 1
        ? ml === request.ml
          ? request.count
          : ml === 330
            ? 24
            : 2
        : request.count),
  );
  const choices = $derived(
    items.filter(
      (i) => stores.includes(i.store) && eligiblePack(i, request.family, ml),
    ),
  );
  const types = $derived(
    new Set(choices.map((i) => i.container).filter(Boolean)),
  );
  // Keep the requested packaging even if local filters leave no offers.
  const current = $derived(request.container || packaging);
  const ads = $derived(
    packFlyers(
      current ? items.filter((i) => i.container === current) : items,
      stores,
      request.family,
      ml,
      target,
    ),
  );
  const eligible = $derived(
    current ? choices.filter((i) => i.container === current) : choices,
  );
  const prices = $derived(
    packTotals(packOptions(eligible, target, request.family, ml), fees),
  );
  const includesFees = $derived(prices.some((p) => p.fee));
  const representative = $derived(
    linkOrigin ? prices[0]?.parts[0]?.i || eligible[0] : null,
  );
  const url = $derived(
    representative && namedDrink(representative)
      ? linkOrigin +
          piecePath(representative, { count: target, container: current })
      : "",
  );
  const visible = $derived(
    prices
      .slice(0, more ? prices.length : 1)
      .map((plan) =>
        packAddition(plan, cart, done, index, settings, translate),
      ),
  );
  const cheapestSingle = $derived(
    prices.find((p) => p.parts.length === 1 && p.parts[0].i.pieces === 1),
  );
  const cheapestMulti = $derived(
    prices.find((p) => p.parts.some((c) => c.i.pieces > 1)),
  );
  const saving = $derived(
    cheapestSingle && cheapestMulti
      ? cheapestSingle.total - cheapestMulti.total
      : null,
  );
  const label = (p) =>
    p.parts
      .map(({ i, n }) =>
        i.pieces === 1
          ? singleText(n)
          : n + " × " + i.pieces + translate("-pack"),
      )
      .join(" + ");
  const singleText = (n) =>
    n === 1 ? translate("1 single") : n + translate(" singles");
</script>

<details
  class={onpieces ? "piece-detail" : "packs"}
  name={onpieces ? "drink-calculation-" + anchor.id : undefined}
  bind:open={expanded}
  ontoggle={(e) =>
    e.currentTarget.isConnected &&
    onpieces?.(
      e.currentTarget.open ? { count: target, container: current } : null,
    )}
>
  <summary>
    <span>
      {onpieces ? translate("Singles or packs?") : request.label} · {ml === 1500
        ? translate("1.5 l")
        : ml + " ml"}{request.container === "bottle"
        ? translate(" · Bottle")
        : request.container === "can"
          ? translate(" · Can")
          : ""}
    </span>
    <span class="hint">
      {onpieces
        ? target + translate(" pcs.")
        : translate("Singles or packs?")}{#if prices.length}{" "}
        {money(prices[0].total / target)}
        {translate("kr. each for known variant")}{/if}
    </span>
  </summary>
  {#if onpieces}
    <p>
      {request.label}
      {translate("· Choose individual drinks, including those sold in packs.")}
    </p>
  {/if}
  {#if request.volumes.length > 1}
    <div class="row">
      <label for="volume">{translate("Each")}</label>
      <select
        id="volume"
        aria-label={translate("Volume per item")}
        value={ml}
        onchange={(e) => {
          volume = Number(e.currentTarget.value);
          packaging = "";
          more = false;
        }}
      >
        {#each request.volumes as v}
          <option value={v}>
            {v === 1500 ? translate("1.5 l") : v + " ml"}
          </option>
        {/each}
      </select>
    </div>
  {/if}
  {#if !request.container && (types.size > 1 || current)}
    <div class="row">
      <label for={uid + "-pack-type"}>{translate("Packaging")}</label>
      <select
        id={uid + "-pack-type"}
        value={current}
        onchange={(e) => {
          packaging = e.currentTarget.value;
          more = false;
          onpieces?.({ count: target, container: packaging });
        }}
      >
        <option value="">{translate("All")}</option>
        <option value="can">{translate("Cans")}</option>
        <option value="bottle">{translate("Bottles")}</option>
      </select>
    </div>
  {/if}
  <div class="row">
    <label for={uid + "-piece-count"}>{translate("How many?")}</label>
    <select
      id={uid + "-piece-count"}
      aria-label={request.family.startsWith("monster ")
        ? translate("Number of cans")
        : translate("Quantity")}
      value={target}
      onchange={(e) => {
        count = Number(e.currentTarget.value);
        more = false;
        onpieces?.({ count, container: current });
      }}
    >
      {#each Array.from({ length: 48 }, (_, k) => k + 1) as n}
        <option value={n}>
          {n}
          {request.family.startsWith("monster ")
            ? n === 1
              ? translate("can")
              : translate("cans")
            : translate("pcs.")}
        </option>
      {/each}
    </select>
  </div>
  {#if saving !== null}
    <p>
      {#if saving === 0}{translate("Singles and packs cost the same.")}
      {:else}<b>
          {saving > 0 ? translate("Pack") : translate("Singles")}
          {translate("save")}
          {money(Math.abs(saving))} kr.
        </b>{/if}
      {singleText(target)}
      {translate("from")}
      {money(cheapestSingle.total)}
      {translate("kr. at")}
      {retailers[cheapestSingle.store]}.
    </p>
  {/if}
  {#each visible as { plan, next, reason, change }}
    <div class="option">
      <div class="parts">
        <strong>{retailers[plan.store]}</strong>
        {#each plan.parts as part}
          <button
            disabled={part.i.id === anchor?.id}
            onclick={() => onselect(part.i)}
            aria-label={translate("See ") +
              amount(part.i) +
              translate(" at ") +
              retailers[plan.store]}
          >
            {part.i.pieces === 1
              ? singleText(part.n)
              : part.i.minimumUnits
                ? part.n + " × " + part.i.pieces + translate(" units (min.)")
                : part.n + " × " + part.i.pieces + translate("-pack")}{part.i
              .member
              ? translate(" · Member")
              : ""}
          </button>
          {#if !request.container && !request.family.startsWith("monster ") && part.i.container}<small>
              {translate(containerName(part.i))}
            </small>{/if}
          {#if part.i.preorder}<small>
              {translate("Preorder")}
            </small>{/if}
        {/each}
      </div>
      <div class="values">
        <strong>{money(plan.total)} kr.</strong><span>
          {money(plan.total / target)}
          {translate("kr./item")}
        </span>
        {#if plan.fee}<span>
            {translate("Including")}
            {money(plan.fee)}
            {translate("kr. in fees")}
          </span>{/if}
        <span>
          {plan.pant === null
            ? translate("Unknown deposit")
            : plan.pant === 0
              ? translate("No Danish deposit")
              : "+ " + money(plan.pant) + translate(" kr. deposit")}
        </span>
        {#if plan.pant > 0}<span class="checkout">
            {money(plan.checkout)}
            {translate("kr. incl. deposit")}
          </span>{/if}
        {#if plan.parts.some((part) => part.i.expectedDeposit)}<small>
            {translate("Check deposit")}
          </small>
        {:else if plan.parts.some((part) => part.i.depositSource === "pant-rate")}<small>
            {translate("Estimated deposit")}
          </small>{/if}
      </div>
      <button
        class="add"
        disabled={!next}
        aria-label={translate("Put ") +
          label(plan) +
          translate(" from ") +
          retailers[plan.store] +
          translate(" in the basket")}
        onclick={() => next && onapply(next)}
      >
        <Plus size={17} />
      </button>
    </div>
    {#if !next}<small>{reason} {translate("· Check basket.")}</small>
    {:else if change !== plan.total}<small>
        {translate("Including your basket changes the price by")}
        {money(change)}
        {translate(
          "kr. before deposit. Discounts and limits apply to the combined quantity.",
        )}
      </small>{/if}
  {:else}
    <p>
      {translate("No known combination of exactly")}
      {target}
      {translate("units at one store.")}
    </p>
  {/each}
  {#if prices.length > 1}<button
      class="more-prices"
      aria-expanded={more}
      onclick={() => (more = !more)}
    >
      {more
        ? translate("Show fewer")
        : translate("Show all ") + prices.length + translate(" options")}
    </button>{/if}
  {#if url}
    <div class="pack-share">
      {#key url}
        <Share
          comparison
          title={target +
            " × " +
            request.label +
            " · " +
            ml +
            " ml · PriceScout"}
          {url}
        />
      {/key}
    </div>
  {/if}
  <small>
    {#if includesFees}{translate(
        "Sorted before deposits. Fees counted once per new store.",
      )}{:else}{translate("Sorted before deposits and delivery.")}{/if}
    {translate(
      "One store at a time. Known variant and quantity only. Tap a pack to view it.",
    )}
  </small>
  {#if ads.length}
    <section class="adverts" aria-label={translate("Flyers")}>
      <strong>{translate("In flyer · Check variant")}</strong>
      {#each ads as group}
        <div>
          <strong>
            {target}
            {translate("for")}
            {money(group[0].price)} kr.
          </strong>
          {#if group[0].member}
            {translate("· Member")}{/if}
          <small>
            {money(group[0].price / target)}
            {translate("kr./item")}
            {#if group[0].deposit}
              · + {money(group[0].deposit)} {translate("kr. deposit")}{:else}
              {translate("· Unknown deposit")}{/if}
          </small>
          <div class="sources">
            {#each group as i}
              <button
                onclick={() => onselect(i)}
                aria-label={translate("See offers from ") + retailers[i.store]}
              >
                {retailers[i.store]}
              </button>
            {/each}
          </div>
        </div>
      {/each}
    </section>
  {/if}
</details>

<style>
  .pack-share {
    display: flex;
    justify-content: center;
    flex-wrap: wrap;
    position: relative;
    gap: 6px;
    margin: 10px 0;
  }
  .piece-detail {
    margin-top: 12px;
    border: 1px solid var(--line);
    border-radius: 13px;
    padding: 10px 12px;
    font-size: 14px;
    min-width: 0;
  }
  .piece-detail summary {
    font-size: 14px;
    color: var(--green);
    padding: 4px 0;
  }
  .piece-detail .row {
    margin: 0;
  }
  .piece-detail .hint {
    margin-left: 16px;
  }
  .piece-detail:not([open]) .hint {
    display: none;
  }
  .piece-detail .parts button:disabled {
    color: var(--grey);
    text-decoration: none;
    cursor: default;
  }
  .adverts {
    margin-top: 12px;
    background: var(--caution, #fff7e2);
    border: 1px solid var(--caution-line, #f1e4c7);
    border-radius: 12px;
    color: var(--caution-text, #59451a);
    font-size: 13px;
    padding: 10px 12px;
  }
  .adverts > div {
    margin-top: 6px;
  }
  .adverts small {
    color: var(--caution-text, #725d2c);
  }
  .sources {
    display: flex;
    flex-wrap: wrap;
    column-gap: 14px;
  }
  .sources button {
    color: var(--green);
    text-decoration: underline;
    text-underline-offset: 3px;
    min-height: 34px;
  }
  summary {
    font-size: 15px;
    cursor: pointer;
    font-weight: 650;
  }
  summary span:first-child {
    margin-left: 3px;
  }
  .hint {
    display: block;
    font-size: 12px;
    color: var(--green);
    margin: 4px 0 0 16px;
    font-weight: 550;
  }
  .row {
    padding-top: 12px;
    font-size: 14px;
  }
  p {
    font-size: 13px;
    margin: 9px 0;
  }
  .option {
    display: flex;
    align-items: center;
    gap: 8px;
    border-top: 1px solid var(--outline, #cde2d6);
    padding: 10px 0;
  }
  .option:first-of-type {
    margin-top: 8px;
  }
  .parts {
    min-width: 0;
    flex: 1;
  }
  .parts strong,
  .values strong {
    display: block;
    font-size: 14px;
    overflow-wrap: anywhere;
  }
  .parts button {
    display: block;
    font-size: 13px;
    text-decoration: underline;
    text-underline-offset: 2px;
    padding: 4px 0;
    text-align: left;
    color: var(--green);
  }
  .values {
    white-space: nowrap;
    text-align: right;
  }
  .values span {
    font-size: 11px;
    color: var(--grey);
    display: block;
  }
  .values .checkout {
    font-weight: 600;
    color: var(--green);
  }
  .add {
    background: var(--green);
    color: var(--on-accent);
    display: grid;
    place-items: center;
    width: 38px;
    height: 38px;
    border-radius: 50%;
    flex: none;
  }
  .add:disabled {
    opacity: 0.5;
  }
  .more-prices {
    width: 100%;
    padding: 10px 0;
    color: var(--green);
    font-size: 13px;
    font-weight: 650;
  }
  small {
    display: block;
    font-size: 11px;
    line-height: 1.55;
  }
  @media (max-width: 380px) {
    .packs {
      padding: 12px;
    }
    .option {
      gap: 6px;
    }
  }
</style>
