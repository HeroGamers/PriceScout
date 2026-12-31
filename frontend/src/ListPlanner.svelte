<script>
  import { translate } from "./language.svelte.js";
  import ListChecks from "@lucide/svelte/icons/list-checks";
  import ChevronDown from "@lucide/svelte/icons/chevron-down";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import { money } from "./search.js";
  import { amount, packLabel } from "./display.js";
  import { channel } from "./filters.js";
  import { readList, listOptions, listPlans, addList } from "./list.js";
  import { storeChoices } from "./basket.js";
  import StoreOptions from "./StoreOptions.svelte";

  let {
    items,
    table,
    cart,
    done,
    fees,
    settings,
    stores,
    retailers,
    draft = $bindable(""),
    onapply,
    onselect,
    onfilters,
  } = $props();
  let open = $state(false);
  let submitted = $state("");
  let pins = $state({});
  let selectedId = $state(null);
  let baseline = $state("");
  let swap = $state(-1);
  const example = $derived(
    translate("800 g minced beef max 12%\n2 l milk\n10 eggs"),
  );
  const active = $derived(open && submitted && submitted === draft);
  const options = $derived(
    active
      ? listOptions(readList(submitted), {
          items,
          table,
          cart: { ...cart },
          done,
          settings: { ...settings },
          stores,
        })
      : null,
  );
  const plans = $derived(options ? listPlans(options, pins, fees) : []);
  const singles = $derived(plans.filter((p) => p.store));
  const single = $derived(
    singles.find((p) => p.store === baseline) || singles[0],
  );
  const choices = $derived(storeChoices(plans, single?.store));
  const selected = $derived(
    choices.find((c) => c.id === selectedId && c.plan) ||
      choices.find((c) => c.best),
  );
  const plan = $derived(selected?.plan);
  const compare = $derived(plan?.rows.length > 1 && choices.length > 1);
  // “Pepsi Max” can price a can at one shop and a bottle at another.
  // Show the actual sizes beside the savings for unmeasured requests.
  const differentSizes = $derived.by(() => {
    const complete = choices.map((c) => c.plan).filter(Boolean);
    if (!compare || complete.length < 2) return [];
    return complete[0].rows.flatMap(({ line }, index) => {
      if (line.spec.qty || !["pack", "bottle", "can"].includes(line.unit))
        return [];
      const sizes = new Set(
        complete.map(
          (p) => amount(p.rows[index].row) || translate("Size unknown"),
        ),
      );
      return sizes.size > 1
        ? [line.query + " · " + [...sizes].join(" / ")]
        : [];
    });
  });
  const missing = $derived(
    options?.lines?.filter((l) => !l.choices.length) || [],
  );
  const quantity = (line) => {
    const { amount: n, unit } = line;
    if (unit === "g") return n + " g";
    if (unit === "ml")
      return n >= 1000 ? (n / 1000).toLocaleString("da-DK") + " l" : n + " ml";
    if (unit === "piece") return n + translate(" pcs.");
    if (unit === "can")
      return n + (n === 1 ? translate(" can") : translate(" cans"));
    if (unit === "bottle")
      return n + (n === 1 ? translate(" bottle") : translate(" bottles"));
    return n + (n === 1 ? translate(" pack") : translate(" packs"));
  };
  const choose = (idx, id) => {
    pins[idx] = id;
    swap = -1;
    selectedId = null;
    baseline = "";
  };
  const calculate = () => {
    pins = {};
    swap = -1;
    selectedId = null;
    baseline = "";
    submitted = draft;
  };
  const apply = () => {
    if (!plan) return;
    onapply(addList(cart, plan));
    submitted = "";
    open = false;
    window.scrollTo({ top: 0 });
  };
  const product = (c) => c.n + " × " + packLabel(c.row);
</script>

<section class="planner" aria-label={translate("Price a list")}>
  <button
    class="toggle"
    aria-expanded={open}
    aria-controls="list-form"
    onclick={() => (open = !open)}
  >
    <span class="icon"><ListChecks size={21} /></span>
    <span>
      {translate("Price a list")}<small>
        {translate("Compare your entire shop across brands")}
      </small>
    </span>
    <ChevronDown size={18} />
  </button>
  <div id="list-form" hidden={!open}>
    {#if open}
      <div class="columns">
        <div>
          <div class="tools">
            <label for="draft">{translate("One item per line")}</label>
            {#if !draft.trim()}<button
                type="button"
                class="link"
                onclick={() => {
                  draft = example;
                  calculate();
                }}
              >
                {translate("Try a list")}
              </button>
            {:else}<button
                type="button"
                class="link"
                onclick={() => {
                  draft = "";
                  submitted = "";
                }}
              >
                {translate("Clear list")}
              </button>{/if}
          </div>
          <textarea
            id="draft"
            rows="5"
            autocomplete="off"
            maxlength="3000"
            spellcheck="false"
            placeholder={example}
            bind:value={draft}
            oninput={() => (submitted = "")}></textarea>
          <small>
            {translate(
              "Put the amount first. “2 l milk” can mean two 1 litre cartons. Type “milk 1 l” for a specific pack size.",
            )}
          </small>
          <div class="actions">
            <button type="button" class="pill" onclick={onfilters}>
              {translate("Stores")}
            </button>
            <button
              type="button"
              class="solid"
              disabled={!draft.trim()}
              onclick={calculate}
            >
              {translate("Calculate prices")}
            </button>
          </div>
          <small>
            {translate(
              "Uses your filters. No list saved on server. Up to 30 lines.",
            )}
          </small>
        </div>
        {#if options}
          <div class="result" aria-live="polite">
            {#if options.error}
              <p class="notice">
                {translate(options.error)}
                {options.invalidLine || ""}
              </p>
            {:else if missing.length}
              <strong>{translate("Missing prices")}</strong>
              <p>
                {translate(
                  "No reliable price for this quantity. Edit the item or select more stores.",
                )}
              </p>
              {#each missing as line}
                <small class="miss">{quantity(line)} · {line.query}</small>
              {/each}
            {:else if !plan}
              <strong>{translate("Overlapping items")}</strong>
              <p>
                {translate(
                  "Two lines could use the same item. Combine them or refine your search.",
                )}
              </p>
              <button type="button" class="pill" onclick={calculate}>
                {translate("Reset choices")}
              </button>
            {:else}
              <div class="headline">
                <strong>
                  {Object.keys(cart).length
                    ? translate("Extra in basket")
                    : translate("List total")}
                </strong>
                <strong>{money(plan.total)} kr.</strong>
              </div>
              {#if plan.fee}
                <small>
                  {money(plan.subtotal)}
                  {translate("kr. in goods +")}
                  {money(plan.fee)}
                  {translate("kr. in new fees")}
                </small>
              {/if}
              {#if plan.limited}<p class="notice">
                  {translate("Only some combinations were compared.")}
                </p>{/if}
              {#if plan.deposit}
                <small>
                  + {money(plan.deposit)}{translate(" kr. deposit")}
                </small>
              {/if}
              {#if singles.length > 1}
                <label for="list-store">
                  {translate("Buy everything at one store")}
                </label>
                <select
                  id="list-store"
                  value={single.store}
                  onchange={(e) => {
                    baseline = e.currentTarget.value;
                    selectedId = 1;
                    swap = -1;
                  }}
                >
                  {#each singles as p}
                    <option value={p.store}>
                      {retailers[p.store]} · {money(p.total)} kr.
                    </option>
                  {/each}
                </select>
              {:else if !single}<small>
                  {translate("No single store covers the list.")}
                </small>{/if}
              {#if compare}
                <div class="store-options">
                  <StoreOptions
                    {choices}
                    {selected}
                    {retailers}
                    onchoose={(choice) => {
                      selectedId = choice.id;
                      swap = -1;
                    }}
                  />
                </div>
                {#if single}
                  <small>
                    {translate("Savings compared with ")}{retailers[
                      single.store
                    ]}.
                  </small>
                {/if}
                {#if differentSizes.length}
                  <div class="notice sizes">
                    <strong>{translate("Pack sizes vary by plan")}</strong>
                    {#each differentSizes as sizes}
                      <div>{sizes}</div>
                    {/each}
                    {translate(
                      "For a specific size, put it after the product name.",
                    )}
                  </div>
                {/if}
              {/if}
              {#each plan.rows as c, idx}
                <div class="choice">
                  <small class="requested">
                    {quantity(c.line)} · {c.line.query}
                  </small>
                  <button
                    class="choice-product"
                    onclick={() => onselect(c.row)}
                  >
                    <span>
                      {product(c)}
                      <small>
                        {retailers[c.row.store]}{channel(c.row) === "online"
                          ? " · Online"
                          : ""}{c.row.member ? translate(" · Member") : ""}{c
                          .row.flyer
                          ? translate(" · Check flyer")
                          : ""}{c.row.limited
                          ? translate(" · Selected stores")
                          : ""}
                      </small>
                    </span>
                    <span>{money(c.price)} kr.</span><ChevronRight size={14} />
                  </button>
                  {#if options.lines[idx].choices.length > 1}
                    <button
                      class="link"
                      aria-label={translate("Change ") + c.line.query}
                      aria-expanded={swap === idx}
                      onclick={() => (swap = swap === idx ? -1 : idx)}
                    >
                      {swap === idx
                        ? translate("Close choices")
                        : pins[idx]
                          ? translate("Selected item · Change")
                          : translate("Change item")}
                    </button>
                    {#if swap === idx}
                      <select
                        aria-label={translate("Choose item for ") +
                          c.line.query}
                        value={pins[idx] || ""}
                        onchange={(e) => choose(idx, e.currentTarget.value)}
                      >
                        <option value="">
                          {translate("Choose automatically")}
                        </option>
                        {#each options.lines[idx].choices as alt}
                          <option value={alt.row.id}>
                            {retailers[alt.row.store]} · {product(alt)} · {money(
                              alt.price,
                            )} kr.
                          </option>
                        {/each}
                      </select>
                    {/if}
                  {/if}
                </div>
              {/each}
              <small>
                {translate(
                  "Check variants, quantities and minimum orders. One pack size per line. Total excludes deposits and includes only your fees for new stores.",
                )}
              </small>
              <button type="button" class="solid apply" onclick={apply}>
                {translate("Add list to basket")}
              </button>
            {/if}
          </div>
        {/if}
      </div>
    {/if}
  </div>
</section>

<style>
  .planner {
    margin: 20px auto;
    border: 1px solid var(--line);
    border-radius: 18px;
    background: var(--surface);
    text-align: left;
  }
  .toggle {
    display: flex;
    width: 100%;
    padding: 15px;
    text-align: left;
    gap: 12px;
  }
  .toggle > span + span {
    flex: 1;
    min-width: 0;
  }
  .toggle[aria-expanded="true"] :global(svg:last-child:not(.icon svg)) {
    transform: rotate(180deg);
  }
  .icon {
    display: grid;
    place-items: center;
    color: var(--green);
    background: var(--light);
    border-radius: 12px;
    width: 39px;
    height: 39px;
  }
  small {
    font-size: 12px;
    line-height: 1.55;
  }
  .columns {
    padding: 0 16px 18px;
    display: grid;
    gap: 20px;
  }
  .columns > div {
    min-width: 0;
  }
  .tools,
  .actions,
  .headline {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .tools,
  label,
  .link {
    font-size: 13px;
    font-weight: 625;
  }
  .actions {
    margin: 12px 0;
  }
  .actions .solid {
    flex: 1;
  }
  .link {
    color: var(--green);
    padding: 9px 0;
    text-decoration: underline;
    text-underline-offset: 3px;
  }
  .toggle small {
    margin-top: 3px;
  }
  .link:hover {
    text-decoration: none;
  }
  .solid:disabled {
    opacity: 0.55;
  }
  textarea {
    padding: 14px;
    border: 1px solid var(--outline, #c8d6cf);
    width: 100%;
    min-width: 0;
    max-width: 100%;
    margin: 4px 0 7px;
    resize: vertical;
    border-radius: 13px;
    font: inherit;
    font-size: 16px;
    line-height: 1.6;
    color: inherit;
    background: var(--tint, #fbfcfa);
  }
  .headline {
    font-size: 16px;
    margin-bottom: 5px;
  }
  .headline strong:last-child {
    font-size: 21px;
  }
  .result {
    border-top: 1px solid var(--line);
    padding-top: 16px;
    overflow-wrap: anywhere;
  }
  .choice {
    padding: 13px 0 4px;
    border-top: 1px solid var(--line);
    margin-top: 10px;
  }
  .choice-product {
    width: 100%;
    text-align: left;
    font-size: 14px;
    gap: 8px;
  }
  .choice-product > span:first-child {
    min-width: 0;
    flex: 1;
  }
  .choice-product > span:nth-child(2) {
    white-space: nowrap;
  }
  .choice-product :global(svg) {
    flex-shrink: 0;
  }
  .choice-product small {
    margin-top: 4px;
  }
  .requested {
    margin-bottom: 5px;
  }
  .store-options {
    margin: 12px 0;
  }
  .sizes {
    font-size: 13px;
    line-height: 1.5;
    margin-top: 10px;
  }
  .result label {
    display: block;
    margin-top: 12px;
  }
  .result #list-store {
    min-height: 44px;
    margin-top: 7px;
  }
  .result select {
    display: block;
    width: 100%;
    margin: 12px 0;
    border-radius: 12px;
    text-overflow: ellipsis;
    min-width: 0;
  }
  .miss {
    margin: 8px 0;
    color: var(--caution-text, #764900);
  }
  .apply {
    width: 100%;
    margin-top: 14px;
  }
  @media (min-width: 810px) {
    .columns {
      grid-template-columns: minmax(0, 0.9fr) minmax(0, 1fr);
      padding: 6px 24px 24px;
      gap: 28px;
    }
    .columns > div:only-child {
      grid-column: span 2;
      max-width: 680px;
      width: 100%;
    }
    .result {
      border-top: 0;
      border-left: 1px solid var(--line);
      padding: 0 0 0 28px;
    }
  }
</style>
