<script>
  import { translate } from "./language.svelte.js";
  import { codeKey, money } from "./search.js";
  import { amount } from "./display.js";
  import { channel } from "./filters.js";
  import {
    knownPant,
    saveCheck,
    shelfCodes,
    shelfQuote,
    shelfLimit,
  } from "./shelf.js";
  import CheckLog from "./CheckLog.svelte";
  let {
    item = null,
    scan = "",
    same = [],
    stores,
    retailers,
    physical,
    day,
    date,
    settings,
    checks,
    onchange,
    onremove,
  } = $props();
  let price = $state("");
  let label = $state("");
  let store = $state("");
  let selectedCode = $state("");
  let includesPant = $state(false);
  let packs = $state(1);
  let message = $state("");
  const codes = $derived(shelfCodes(item, scan));
  const code = $derived(
    codes.length === 1
      ? codes[0]
      : codes.includes(selectedCode)
        ? selectedCode
        : "",
  );
  const pant = $derived(knownPant(item));
  const recent = $derived(
    code ? checks.filter((entry) => codeKey(code) === codeKey(entry.code)) : [],
  );
  const quote = $derived(
    shelfQuote({
      item,
      code,
      same,
      price,
      packs,
      includesPant,
      day,
      stores,
      settings,
      translate,
    }),
  );
  const delta = $derived(quote?.best ? quote.total - quote.best.total : 0);
  const justSaved = $derived(
    !!store &&
      quote &&
      recent.some(
        (entry) =>
          entry.store === store &&
          entry.day === day &&
          entry.total === quote.total &&
          entry.packs === packs,
      ),
  );
  function save() {
    const next = saveCheck(checks, {
      item,
      code,
      label,
      store,
      day,
      quote,
      translate,
    });
    if (next === checks) return;
    message = onchange(next)
      ? "Saved under Saved."
      : "Saved in this tab only. Browser storage unavailable.";
  }
</script>

{#if codes.length}
  <details class="shelf">
    <summary>
      {translate("Check shelf price")}{recent.length
        ? " · " + recent.length + translate(" saved")
        : ""}
    </summary>
    <form
      oninput={() => (message = "")}
      onsubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      {#if codes.length > 1}
        <label>
          {translate("Barcode on pack")}
          <select required bind:value={selectedCode}>
            <option value="">{translate("Choose barcode")}</option>
            {#each codes as c}<option value={c}>{c}</option>{/each}
          </select>
        </label>
      {:else}
        <p>{amount(item || {}) ? amount(item) + " · " : ""}{code}</p>
      {/if}
      <div class="price">
        <label>
          {translate("Total in kr.")}
          <input
            bind:value={price}
            maxlength="8"
            placeholder={translate("E.g. 9.95")}
            inputmode="decimal"
            autocomplete="off"
            required
          />
        </label>
        <label>
          {translate("Packs")}
          <input
            bind:value={packs}
            aria-label={translate("Packs on shelf label")}
            type="number"
            step="1"
            min="1"
            max="999"
            inputmode="numeric"
            required
          />
        </label>
      </div>
      {#if pant}
        <label class="pant">
          <input type="checkbox" bind:checked={includesPant} />
          {translate("Price includes")}
          {money(pant)}
          {translate("kr. deposit per pack")}
        </label>
      {:else}
        <p>{translate("Enter price excluding deposit.")}</p>
      {/if}
      <div aria-live="polite">
        {#if quote}
          <div class="estimate">
            <strong>
              {money(quote.perPack)}
              {translate("kr./pack")}{quote.rate ? " · " + quote.rate : ""}
            </strong>
            {#if quote.best}
              <b>
                {delta
                  ? money(Math.abs(delta)) +
                    " kr. " +
                    (delta < 0
                      ? translate("cheaper")
                      : translate("more expensive"))
                  : translate("Same price")}
                {delta ? translate("than") : translate("as")}
                {translate("cheapest match")}
              </b>
              {#each [quote.best, quote.physical].filter(Boolean) as offer}
                <p>
                  {retailers[offer.row.store]}{channel(offer.row) === "online"
                    ? " online"
                    : ""}{offer.row.member ? translate(" · Member") : ""} · {money(
                    offer.total,
                  )} kr. for {packs}
                  {packs === 1 ? translate("pack") : translate("packs")}
                </p>
              {/each}
              <small>
                {translate(
                  "Same barcode at your selected stores. Before deposit and fees.",
                )}
              </small>
            {:else if item}
              <p>
                {translate(
                  "No reliable price for this quantity at selected stores.",
                )}
              </p>
            {/if}
            {#if quote.typical}
              <p>
                {translate("Typical low at")}
                {retailers[item.store]} · {money(quote.typical)}
                {translate("kr./pack during past drops.")}
              </p>
            {/if}
          </div>
        {:else if code && price}
          <small>
            {translate(
              "Use 1–999 packs and a positive amount after deposit with up to two decimals.",
            )}
          </small>
        {/if}
      </div>
      {#if quote}
        {#if !item}
          <label>
            {translate("Product name (optional)")}
            <input
              bind:value={label}
              maxlength="72"
              autocomplete="off"
              placeholder={translate("E.g. Havregryn, 1 kg")}
            />
          </label>
        {/if}
        <label>
          {translate("Store on shelf label")}
          <select required bind:value={store}>
            <option value="">{translate("Choose store")}</option>
            {#each physical as key}<option value={key}>
                {retailers[key]}
              </option>{/each}
          </select>
        </label>
        <button class="pill primary" disabled={!store || justSaved}>
          {justSaved
            ? translate("Shelf price saved")
            : translate("Save shelf price")}
        </button>
        {#if message && justSaved}<span role="status">
            {translate(message)}
          </span>{/if}
        <small>
          {translate("Latest")}
          {shelfLimit}
          {translate(
            "are saved only in your browser and personal offline copy. Prices and basket stay unchanged.",
          )}
        </small>
      {/if}
    </form>
    {#if recent.length}
      <h4>{translate("Your shelf prices before deposit")}</h4>
      <CheckLog rows={recent} {retailers} {date} {onremove} />
    {/if}
  </details>
{/if}

<style>
  .shelf {
    border: 1px solid var(--line);
    margin: 10px 0;
    border-radius: 13px;
    padding: 9px 12px;
    font-size: 14px;
    background: var(--surface);
    line-height: 1.45;
  }
  summary {
    color: var(--green);
    font-weight: 640;
    padding: 4px 0;
    cursor: pointer;
  }
  .price {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 78px;
    gap: 10px;
  }
  form {
    display: grid;
    gap: 10px;
    grid-template-columns: minmax(0, 1fr);
    margin: 8px 0 4px;
  }
  input:not([type="checkbox"]),
  select {
    margin-top: 4px;
    width: 100%;
    min-width: 0;
    border: 1px solid var(--outline, #b7c7c1);
    border-radius: 10px;
    display: block;
    padding: 10px 8px;
    font-size: 16px;
    height: 44px;
  }
  .pant {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 34px;
  }
  input[type="checkbox"] {
    accent-color: var(--green);
    width: 18px;
    height: 18px;
    flex: none;
  }
  input:focus-visible,
  select:focus-visible {
    outline: 2px solid var(--green);
    outline-offset: 1px;
  }
  form label {
    font-weight: 570;
  }
  .estimate {
    padding: 12px;
    border-radius: 11px;
    background: var(--positive, #edf8f1);
  }
  .estimate b,
  strong,
  small {
    display: block;
  }
  .estimate b {
    color: var(--green);
    margin: 6px 0;
  }
  .estimate p + p {
    margin-top: 5px;
  }
  .estimate small {
    margin: 4px 0 8px;
  }
  small {
    color: var(--subtext, #465f56);
    font-size: 13px;
  }
  button:disabled {
    background: var(--line);
    color: var(--subtext, #466257);
    cursor: default;
  }
  h4 {
    margin: 15px 0 9px;
  }
</style>
