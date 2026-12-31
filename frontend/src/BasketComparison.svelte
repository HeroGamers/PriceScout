<script>
  import Route from "@lucide/svelte/icons/route";
  import SlidersHorizontal from "@lucide/svelte/icons/sliders-horizontal";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import ChevronDown from "@lucide/svelte/icons/chevron-down";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import Check from "@lucide/svelte/icons/check";
  import { translate as t } from "./language.svelte.js";
  import { money } from "./search.js";
  import { packLabel } from "./display.js";
  import { channel } from "./filters.js";
  import { compareBasket } from "./basketComparison.js";
  import { cartFor, storeChoices } from "./basket.js";
  import StoreOptions from "./StoreOptions.svelte";

  let {
    lines,
    cart,
    done,
    stores,
    table,
    settings,
    fees,
    retailers,
    onapply,
    onfilters,
    onselect,
  } = $props();
  let open = $state(true);
  let preferred = $state("");
  let selectedId = $state(1);
  let swaps = $state({});
  let showItems = $state(false);
  const report = $derived(
    compareBasket(lines, cart, done, stores, table, settings, fees, swaps),
  );
  const shop = $derived(
    report.coverage.find((s) => s.store === preferred) ||
      report.coverage.find((s) => s.store === report.currentStore && s.plan) ||
      report.coverage[0],
  );
  const choices = $derived(storeChoices(report.plans, shop?.store));
  const selected = $derived(
    choices.find((c) => c.id === selectedId && c.plan) || choices[0],
  );
  const plan = $derived(selected.plan);
  const compact = $derived(plan?.rows.length > 6);
  const same = $derived(plan && plan.rows.every((r) => cart[r.row.id] === r.n));
  const limited = $derived(report.plans[0]?.limited);
  const terms = (item) =>
    [
      item.member && t("Member price"),
      item.flyer && t("Check flyer"),
      item.variants && t("Check variant"),
      item.limited && t("Selected stores only"),
      item.limit && t("Max. ") + item.limit + " " + t("at this price"),
    ]
      .filter(Boolean)
      .join(" · ");
  const storeLabel = (s) =>
    [
      retailers[s.store],
      s.plan
        ? money(s.plan.total) + " kr."
        : s.matches +
          "/" +
          report.groups.length +
          (s.possible ? "" : " " + t("items")),
      s.possible &&
        s.possible +
          " " +
          (s.possible === 1 ? t("substitute") : t("substitutes")),
    ]
      .filter(Boolean)
      .join(" · ");
  function pick(store) {
    preferred = store;
    selectedId = 1;
  }
  function approve(item, id) {
    preferred = shop.store;
    swaps[item.id] = { ...swaps[item.id], [shop.store]: id };
  }
  function apply() {
    onapply({ ...report.fixed, ...cartFor(plan) });
    swaps = {};
  }
</script>

<section class="store-comparison" aria-label={t("Compare stores")}>
  <div class="heading">
    <button
      class="toggle"
      type="button"
      aria-expanded={open}
      aria-controls="store-plans"
      onclick={() => (open = !open)}
    >
      <Route size={21} />
      {t("Compare stores")}
      <ChevronDown size={17} />
    </button>
    <button
      type="button"
      class="pill"
      aria-label={t("Stores")}
      onclick={onfilters}
    >
      <SlidersHorizontal size={15} /><span>{t("Stores")}</span>
    </button>
  </div>
  <div id="store-plans" hidden={!open}>
    {#if shop}
      <div class="comparison">
        <div class="options">
          <label for="one-store">{t("Buy everything at one store")}</label>
          <select
            id="one-store"
            value={shop.store}
            onchange={(e) => pick(e.currentTarget.value)}
          >
            {#each report.coverage as s}
              <option value={s.store}>{storeLabel(s)}</option>
            {/each}
          </select>
          <StoreOptions
            {choices}
            {selected}
            {retailers}
            coverage={{ ...shop, total: report.groups.length }}
            onchoose={(choice) => (selectedId = choice.id)}
          />
          {#if shop.plan && choices.length > 1}
            <p>{t("Savings compared with ")}{retailers[shop.store]}.</p>
          {:else if shop.plan && !limited}
            <p>{t("Extra stops won’t lower the price.")}</p>
          {:else if !shop.plan && !report.plans.some((p) => p.store)}
            <p>{t("No selected store has prices for the whole basket.")}</p>
          {/if}
          {#if limited}
            <p class="notice">
              {t("Only some combinations were compared.")}
            </p>
          {/if}
        </div>
        <div class="preview" aria-live="polite">
          {#if selected.id === 1 && (!plan || plan.rows.some((r) => r.replaces))}
            <div class="shop">
              <strong>{retailers[shop.store]}</strong>
              <span>{shop.matches} / {report.groups.length} {t("items")}</span>
            </div>
            {#if !plan}
              <p>
                {shop.matches === report.groups.length
                  ? t(
                      "Two lines could use the same item. Combine them or refine your search.",
                    )
                  : t("Missing prices at this store")}
              </p>
            {/if}
            {#each report.groups as group (group.rows[0].id)}
              {const item = $derived(group.rows[0])}
              {const offer = $derived(group.offers.get(shop.store))}
              {const substitutes = $derived(group.suggestions.get(shop.store))}
              {#if !offer || offer.replaces}
                <div class="gap">
                  <strong>{group.n} × {packLabel(item, true)}</strong>
                  {#if substitutes}
                    <select
                      aria-label={t("Choose a substitute for ") +
                        packLabel(item, true)}
                      value={offer?.row.id || ""}
                      onchange={(e) => approve(item, e.currentTarget.value)}
                    >
                      <option value="">{t("Choose a substitute")}</option>
                      {#each substitutes as c}
                        <option value={c.row.id}>
                          {money(c.price)} kr. · {c.n} × {packLabel(
                            c.row,
                            true,
                          )}
                          {terms(c.row)}
                        </option>
                      {/each}
                    </select>
                    {#if offer && !plan}
                      <button
                        class="item"
                        type="button"
                        onclick={() => onselect(offer.row)}
                      >
                        <span>
                          {packLabel(offer.row, true)}<small>
                            {terms(offer.row)}
                          </small>
                        </span>
                        <span>{money(offer.price)} kr.</span>
                        <ChevronRight size={14} />
                      </button>
                    {/if}
                  {:else}
                    <small>{t("No similar pack found")}</small>
                  {/if}
                </div>
              {/if}
            {/each}
            {#if shop.possible || plan?.rows.some((r) => r.replaces)}
              <p>
                {t(
                  "Only substitutes you choose count towards the total. Check the variant and ingredients.",
                )}
              </p>
            {/if}
          {/if}
          {#if plan}
            {#if compact}
              <button
                type="button"
                class="expand"
                aria-expanded={showItems}
                onclick={() => (showItems = !showItems)}
              >
                {showItems ? t("Hide products") : t("Show products")} · {plan
                  .rows.length}
                <ChevronDown size={16} />
              </button>
            {/if}
            {#each plan.sellers as store}
              {const items = $derived(
                plan.rows.filter((r) => r.row.store === store),
              )}
              {const fee = $derived(report.fees[store] || 0)}
              <div class="shop">
                <strong>
                  {retailers[store]}
                  {#if channel(items[0].row) === "online"}<small>
                      Online
                    </small>{/if}
                </strong>
                <strong>
                  {money(items.reduce((sum, item) => sum + item.price, fee))} kr.
                </strong>
              </div>
              {#each items.filter((r) => !compact || showItems || r.replaces) as r}
                <button
                  class="item"
                  type="button"
                  onclick={() => onselect(r.row)}
                >
                  <span>
                    {r.n} × {packLabel(r.row, !!r.replaces)}
                    {#if r.replaces}<small class="swap">
                        {t("Replaces ")}{packLabel(r.replaces, true)} ({retailers[
                          r.replaces.store
                        ]})
                      </small>{/if}
                    {#if terms(r.row)}<small>{terms(r.row)}</small>{/if}
                  </span>
                  <span>{money(r.price)} kr.</span>
                  <ChevronRight size={14} />
                </button>
              {/each}
              {#if fee}
                <div class="charge">
                  {t("Fees")} <span>{money(fee)} kr.</span>
                </div>
              {/if}
            {/each}
            <div class="summary">
              <div class="charge">
                <strong>{t("Total before deposits")}</strong>
                <strong>{money(plan.total)} kr.</strong>
              </div>
              {#if plan.deposit}
                <div class="charge">
                  {t("With known deposits")}
                  <span>{money(plan.total + plan.deposit)} kr.</span>
                </div>
              {/if}
            </div>
            {#if same}
              <div class="current">
                <Check size={16} />{t("Your current basket")}
              </div>
            {:else}
              <button type="button" class="solid apply" onclick={apply}>
                {plan.rows.some((r) => r.replaces)
                  ? t("Use basket with substitutes")
                  : t("Use this basket")}<ArrowRight size={16} />
              </button>
            {/if}
          {/if}
        </div>
      </div>
    {:else}
      <p>{t("No reliable comparison for the whole basket.")}</p>
    {/if}
    <p class="footnote">
      {#if Object.keys(report.fixed).length}
        {t(
          "Only items left to buy are compared. Purchased items stay in your basket.",
        )}
      {/if}
      {t(
        "Prices include your fees and exclude deposits. Only the same item, matching barcodes or substitutes you choose are included. Stock may vary.",
      )}
    </p>
  </div>
</section>

<style>
  .store-comparison {
    margin: 20px 0;
    padding: 18px 20px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 20px;
    text-align: left;
    overflow-wrap: anywhere;
    font-variant-numeric: tabular-nums;
  }
  .heading,
  .shop,
  .charge {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .toggle {
    min-height: 40px;
    text-align: left;
    font-size: 18px;
    letter-spacing: -0.035em;
    font-weight: 710;
  }
  .toggle :global(svg:first-child) {
    color: var(--green);
  }
  .toggle[aria-expanded="true"] :global(svg:last-child),
  .expand[aria-expanded="true"] :global(svg) {
    transform: rotate(180deg);
  }
  .heading .pill {
    color: var(--green);
    min-height: 40px;
  }
  .expand {
    color: var(--green);
    min-height: 40px;
    font-weight: 650;
    font-size: 14px;
  }
  .comparison {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 16px;
    margin-top: 16px;
  }
  label,
  .gap {
    font-size: 13px;
    font-weight: 600;
  }
  select {
    display: block;
    margin: 7px 0 14px;
    width: 100%;
    min-width: 0;
    min-height: 44px;
    border-radius: 12px;
    text-overflow: ellipsis;
    font-size: 14px;
  }
  .preview {
    min-width: 0;
    border-radius: 15px;
    padding: 16px;
    background: var(--tint, #f6f8f6);
    border: 1px solid var(--line);
    align-self: start;
  }
  .shop {
    margin: 14px 0 4px;
    font-size: 15px;
  }
  .shop:first-child {
    margin-top: 0;
  }
  p,
  small {
    color: var(--subtext, #53665e);
    font-size: 13px;
    margin: 10px 0 0;
    line-height: 1.5;
  }
  small {
    display: block;
    font-size: 12px;
    margin: 3px 0 0;
  }
  .gap {
    padding: 12px 0;
    border-bottom: 1px solid var(--line);
  }
  .gap select {
    margin-bottom: 0;
  }
  .item {
    width: 100%;
    text-align: left;
    justify-content: space-between;
    padding: 10px 0;
    min-height: 44px;
    border-bottom: 1px solid var(--line);
    font-weight: 470;
    font-size: 14px;
    line-height: 1.45;
  }
  .item span:first-child {
    min-width: 0;
    flex: 1;
  }
  .item :global(svg) {
    flex-shrink: 0;
    color: var(--grey);
  }
  .item .swap {
    color: var(--green);
    font-weight: 600;
  }
  .summary {
    margin-top: 14px;
  }
  .charge {
    margin: 6px 0;
    font-size: 13px;
  }
  .charge strong {
    font-size: 15px;
  }
  .apply,
  .current {
    width: 100%;
    margin-top: 15px;
    font-size: 14px;
  }
  .current {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    font-weight: 650;
    color: var(--green);
  }
  .footnote {
    margin-top: 16px;
    font-size: 12px;
  }
  @media (min-width: 800px) {
    .comparison {
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr);
      gap: 24px;
    }
  }
  @media (max-width: 540px) {
    .store-comparison,
    .preview {
      padding: 12px;
    }
    .toggle {
      font-size: 16px;
      gap: 6px;
    }
    select {
      font-size: 16px;
    }
    .comparison {
      margin-top: 10px;
      gap: 12px;
    }
    .item {
      font-size: 13px;
    }
  }
  @media (max-width: 374px) {
    .heading .pill span {
      display: none;
    }
    .heading .pill {
      padding: 10px;
    }
  }
</style>
