<script>
  import { translate } from "./language.svelte.js";
  import { untrack } from "svelte";
  import { amount, money } from "./search.js";
  import { specific, quantityPrices } from "./timing.js";
  import { channel } from "./filters.js";
  import { codeMatch } from "./comparison.js";
  import Minus from "@lucide/svelte/icons/minus";
  import Plus from "@lucide/svelte/icons/plus";
  let {
    item,
    same,
    future,
    cart,
    index,
    settings,
    fees,
    stores,
    retailers,
    day,
    shortDate,
    onapply,
    onselect,
    initialPacks,
    onquantity,
  } = $props();
  // Only share a number the shopper entered or received. Never copy a
  // private basket count into a product link when opening the panel.
  let explicit = $state(untrack(() => !!initialPacks));
  let open = $state(untrack(() => explicit));
  let n = $state(
    untrack(() => initialPacks || cart[item.id] || item.bundle?.count || 2),
  );
  function choose(value) {
    n = value;
    explicit = true;
    onquantity(valid ? n : 0);
  }
  let physicalOnly = $state(false);
  const price = (packs, filters = settings) =>
    quantityPrices(item, same, future, packs, day, stores, filters, fees);
  const single = $derived(price(1));
  const mixed = $derived(
    settings.channel === "all" &&
      single.now.some((c) => channel(c.row) === "store") &&
      single.now.some((c) => channel(c.row) === "online"),
  );
  const prices = $derived(
    price(
      n,
      physicalOnly && mixed ? { ...settings, channel: "store" } : settings,
    ),
  );
  const split = $derived(prices.split);
  const withFees = $derived(
    single.now.some((c) => c.fee) || prices.announced.some((c) => c.fee),
  );
  const futureRows = $derived(
    prices.announced.map((offer) => ({
      offer,
      current: prices.now.find((p) => p.row.id === offer.row.id),
    })),
  );
  const valid = $derived(Number.isInteger(n) && n >= 1 && n <= 999);
  const inCart = $derived(
    Object.keys(cart).some(
      (k) =>
        k === item.id || (Object.hasOwn(index, k) && codeMatch(item, index[k])),
    ),
  );
  const include = $derived(
    specific(item) &&
      (explicit || single.now.length || single.announced.length),
  );
  function applySplit() {
    if (!split || inCart) return;
    const next = { ...cart };
    for (const { row, packs } of split.lines) next[row.id] = packs;
    onapply(next);
  }
</script>

{#if include}
  {#if single.firstLower}
    <p class="timing">
      <strong>
        {translate("Fra")}
        {shortDate(single.firstLower.row.starts)} · {money(
          single.firstLower.total,
        )}
        {translate("kr. hos")}
        {retailers[single.firstLower.row.store]}
      </strong>
      {money(single.now[0].total - single.firstLower.total)}
      {translate("kr. under laveste pris nu for én pakning før pant.")}
      {withFees
        ? translate("Dine tillæg er med.")
        : translate("Evt. fragt kommer oveni.")}
    </p>
  {/if}
  <details
    class="quantity"
    name={"drink-calculation-" + item.id}
    {open}
    ontoggle={(e) => {
      if (!e.currentTarget.isConnected) return;
      open = e.currentTarget.open;
      onquantity(open && explicit && valid ? n : 0);
    }}
  >
    <summary>{translate("Hvad koster flere?")}</summary>
    <div class="picker">
      <label for="package-count">{translate("Antal pakninger")}</label>
      <div>
        <button
          aria-label={translate("Én pakning mindre")}
          disabled={!valid || n <= 1}
          onclick={() => choose(n - 1)}
        >
          <Minus size={16} />
        </button>
        <input
          aria-label={translate("Antal pakninger")}
          id="package-count"
          bind:value={() => n, choose}
          type="number"
          step="1"
          min="1"
          max="999"
          inputmode="numeric"
        />
        <button
          aria-label={translate("Én pakning mere")}
          disabled={!valid || n >= 999}
          onclick={() => choose(n + 1)}
        >
          <Plus size={16} />
        </button>
      </div>
    </div>
    {#if !valid}
      <p>{translate("Vælg et helt antal fra 1 til 999.")}</p>
    {:else}
      {#if mixed}
        <label class="physical">
          <input type="checkbox" bind:checked={physicalOnly} />
          {translate("Kun fysiske butikker")}
        </label>
      {/if}
      <small>
        {amount(item) ? n + " × " + amount(item) + " · " : ""}
        {translate("Samme vare eller stregkode.")}
        {withFees
          ? translate("Før pant. Nye tillæg fra din kurv er medregnet.")
          : translate("Før pant og fragt.")}
        {translate("Kun oplyste rabatter og grænser.")}
      </small>
      {#if split}
        <section class="two" aria-label={translate("Fordel på to butikker")}>
          <strong>{translate("To butikker ·")} {money(split.total)} kr.</strong>
          {#each split.lines as { row, packs, total, fee } (row.id)}
            <button onclick={() => onselect(row, packs)}>
              <span>
                {packs} × {retailers[row.store]}
                {#if channel(row) === "online"}<small>Online</small>{/if}
                {#if row.member}<small>{translate("Medlem")}</small>{/if}
                {#if fee}<small>
                    {translate("Heraf")}
                    {money(fee)}
                    {translate("kr. i tillæg")}
                  </small>{/if}
              </span>
              <span>{money(total)} kr.</span>
            </button>
          {/each}
          {#if split.savings}<p>
              {translate("Spar")}
              {money(split.savings)}
              {translate("kr. i forhold til én butik.")}
            </p>{/if}
          {#if split.deposit}
            <small>
              {money(split.total + split.deposit)}
              {translate("kr. inkl. pant")}{split.lines.some(
                (q) => q.row.expectedDeposit,
              )
                ? translate(" · Tjek beløb")
                : split.lines.some((q) => q.row.depositSource === "pant-rate")
                  ? translate(" · Beregnet pant")
                  : ""}
            </small>
          {:else if split.deposit == null && split.lines.some((q) => q.row.deposit || q.row.container)}
            <small>{translate("Tjek pant i butikkerne.")}</small>
          {/if}
          {#if !inCart}
            <button class="pill" onclick={applySplit}>
              <Plus size={16} />
              {translate("Læg begge i kurven")}
            </button>
          {/if}
        </section>
      {/if}
      {#each prices.now as { row, total, above, deposit, fee } (row.id)}
        <div class="offer">
          <button class="info" onclick={() => onselect(row, explicit ? n : 0)}>
            <span>
              {retailers[row.store]}
              {#if row.member}<small>
                  {translate("Medlem")}
                </small>{:else if channel(row) === "online"}<small>
                  Online
                </small>{/if}
              {#if above}<small>
                  {above}
                  {translate("til")}
                  {money(row.over)}
                  {translate("kr. efter grænsen")}
                </small>
              {:else if row.limit}<small>
                  {translate("Maks.")}
                  {row.limit}
                  {translate("til prisen")}
                </small>
              {:else if row.bundle && n >= row.bundle.count}<small>
                  {translate("Mængderabat")}
                </small>{/if}
            </span>
            <span>
              <strong>{money(total)} kr.</strong>
              {#if fee}<small>
                  {translate("Heraf")}
                  {money(fee)}
                  {translate("kr. i tillæg")}
                </small>{/if}
              {#if deposit}<small>
                  + {money(deposit)}
                  {translate("kr. pant")}{row.expectedDeposit
                    ? translate(" · Tjek beløb")
                    : row.depositSource === "pant-rate"
                      ? translate(" · Beregnet")
                      : ""}
                </small>{/if}
            </span>
          </button>
          {#if !inCart}
            <button
              class="add"
              aria-label={translate("Læg ") +
                n +
                translate(" pakninger fra ") +
                retailers[row.store] +
                translate(" i kurven")}
              onclick={() => onapply({ ...cart, [row.id]: n })}
            >
              <Plus size={17} />
            </button>
          {/if}
        </div>
      {:else}
        <p>
          {translate("Ingen sikker pris for alle")}
          {n}
          {translate("pakninger i én butik.")}
        </p>
      {/each}
      {#if inCart}<small>
          {translate(
            "Varen er i kurven. Ret antal eller sammenlign butikker der.",
          )}
        </small>{/if}
      {#if prices.announced.length}
        <h4>{translate("Annoncerede priser")}</h4>
        {#each futureRows as { offer, current }}
          <div class="later">
            <span>
              {retailers[offer.row.store]} · {shortDate(offer.row.starts)}{offer
                .row.member
                ? translate(" · Medlem")
                : ""}
            </span>
            <span>
              {money(offer.total)} kr.
              {#if offer.fee}<small>
                  {translate("Heraf")}
                  {money(offer.fee)}
                  {translate("kr. i tillæg")}
                </small>{/if}
              {#if current && current.total !== offer.total}
                <small>
                  {money(Math.abs(offer.total - current.total))} kr. {offer.total <
                  current.total
                    ? translate("mindre")
                    : translate("mere")}
                  {translate("end nu")}
                </small>
              {/if}
            </span>
          </div>
        {/each}
      {/if}
    {/if}
  </details>
{/if}

<style>
  .quantity {
    margin-top: 12px;
    padding: 10px 12px;
    border: 1px solid var(--line);
    border-radius: 13px;
    font-size: 14px;
  }
  .physical {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    min-height: 40px;
    font-weight: 550;
  }
  .physical input {
    width: 18px;
    height: 18px;
    margin: 0;
    accent-color: var(--green);
  }
  .two {
    border-radius: 12px;
    padding: 12px;
    margin: 10px 0;
    background: var(--light);
  }
  .two strong {
    color: var(--green);
  }
  .two button:not(.pill) {
    justify-content: space-between;
    width: 100%;
    text-align: left;
    font-size: 13px;
    min-height: 38px;
  }
  .two button span:first-child {
    overflow-wrap: anywhere;
    min-width: 0;
  }
  .two button span:last-child {
    flex-shrink: 0;
  }
  .two .pill {
    margin: 10px 0 0;
    width: 100%;
    min-height: 38px;
  }
  .quantity .two p,
  .two small {
    color: var(--ink);
  }
  summary {
    font-size: 14px;
    color: var(--green);
    font-weight: 640;
    cursor: pointer;
    padding: 4px 0;
  }
  .picker,
  .picker div,
  .offer,
  .info,
  .later {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .picker {
    margin: 12px 0 8px;
    flex-wrap: wrap;
  }
  .picker div {
    gap: 0;
    border: 1px solid var(--line);
    border-radius: 10px;
  }
  .picker button,
  .add {
    color: var(--green);
    width: 35px;
    height: 36px;
    border-radius: 12px;
  }
  button:disabled {
    opacity: 0.42;
  }
  input {
    font-size: 16px;
    text-align: center;
    width: 44px;
    appearance: textfield;
    padding: 4px 0;
  }
  input::-webkit-inner-spin-button,
  input::-webkit-outer-spin-button {
    appearance: none;
  }
  .add {
    background: var(--light);
    flex-shrink: 0;
  }
  .info {
    flex: 1;
    min-width: 0;
    font-size: 14px;
    text-align: left;
    padding-block: 10px;
  }
  .offer {
    border-bottom: 1px solid var(--line);
  }
  .offer:last-of-type {
    border-bottom: 0;
  }
  .info span:first-child,
  .later span:first-child {
    overflow-wrap: anywhere;
    min-width: 0;
  }
  .info span:last-child,
  .later span:last-child {
    text-align: right;
    flex-shrink: 0;
  }
  .later {
    font-size: 13px;
    padding: 5px 0;
    align-items: start;
  }
  h4 {
    margin: 14px 0 6px;
  }
  small,
  .quantity p,
  .timing {
    font-weight: 450;
    color: var(--grey);
    display: block;
    font-size: 12px;
    line-height: 1.45;
  }
  .timing {
    margin-top: 10px;
    background: var(--light);
    border-radius: 12px;
    padding: 12px 14px;
  }
  .timing strong {
    display: block;
    color: var(--green);
    font-size: 14px;
  }
</style>
