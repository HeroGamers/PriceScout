<script>
  import { translate } from "./language.svelte.js";
  import { amount, codeKey, money } from "./search.js";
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
    const next = saveCheck(checks, { item, code, label, store, day, quote });
    if (next === checks) return;
    message = onchange(next)
      ? "Gemt under Gemte."
      : "Kun gemt i denne fane. Browseren kan ikke gemme priser.";
  }
</script>

{#if codes.length}
  <details class="shelf">
    <summary>
      {translate("Tjek hyldepris")}{recent.length
        ? " · " + recent.length + translate(" gemt")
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
          {translate("Stregkode på pakken")}
          <select required bind:value={selectedCode}>
            <option value="">{translate("Vælg stregkode")}</option>
            {#each codes as c}<option value={c}>{c}</option>{/each}
          </select>
        </label>
      {:else}
        <p>{amount(item || {}) ? amount(item) + " · " : ""}{code}</p>
      {/if}
      <div class="price">
        <label>
          {translate("Samlet pris i kr.")}
          <input
            bind:value={price}
            maxlength="8"
            placeholder={translate("Fx 9,95")}
            inputmode="decimal"
            autocomplete="off"
            required
          />
        </label>
        <label>
          {translate("Pakker")}
          <input
            bind:value={packs}
            aria-label={translate("Pakker på hyldeskiltet")}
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
          {translate("Prisen er inkl.")}
          {money(pant)}
          {translate("kr. pant pr. pakke")}
        </label>
      {:else}
        <p>{translate("Indtast beløbet uden eventuel pant.")}</p>
      {/if}
      <div aria-live="polite">
        {#if quote}
          <div class="estimate">
            <strong>
              {money(quote.perPack)}
              {translate("kr./pk.")}{quote.rate ? " · " + quote.rate : ""}
            </strong>
            {#if quote.best}
              <b>
                {delta
                  ? money(Math.abs(delta)) +
                    " kr. " +
                    (delta < 0 ? translate("billigere") : translate("dyrere"))
                  : translate("Samme pris")}
                {delta ? translate("end") : translate("som")}
                {translate("billigste match")}
              </b>
              {#each [quote.best, quote.physical].filter(Boolean) as offer}
                <p>
                  {retailers[offer.row.store]}{channel(offer.row) === "online"
                    ? " online"
                    : ""}{offer.row.member ? translate(" · Medlem") : ""} · {money(
                    offer.total,
                  )} kr. for {packs}
                  {packs === 1 ? translate("pakke") : translate("pakker")}
                </p>
              {/each}
              <small>
                {translate(
                  "Samme stregkode i dine valgte butikker. Før pant og gebyrer.",
                )}
              </small>
            {:else if item}
              <p>
                {translate(
                  "Ingen sikker pris for det antal i dine valgte butikker.",
                )}
              </p>
            {/if}
            {#if quote.typical}
              <p>
                {translate("Typisk lav pris hos")}
                {retailers[item.store]} · {money(quote.typical)}
                {translate("kr./pk. ved tidligere prisfald.")}
              </p>
            {/if}
          </div>
        {:else if code && price}
          <small>
            {translate(
              "Brug 1–999 pakker og et positivt beløb efter pant med højst to decimaler.",
            )}
          </small>
        {/if}
      </div>
      {#if quote}
        {#if !item}
          <label>
            {translate("Varenavn (valgfrit)")}
            <input
              bind:value={label}
              maxlength="72"
              autocomplete="off"
              placeholder={translate("Fx Havregryn, 1 kg")}
            />
          </label>
        {/if}
        <label>
          {translate("Butik på hyldeskiltet")}
          <select required bind:value={store}>
            <option value="">{translate("Vælg butik")}</option>
            {#each physical as key}<option value={key}>
                {retailers[key]}
              </option>{/each}
          </select>
        </label>
        <button class="pill primary" disabled={!store || justSaved}>
          {justSaved ? translate("Hyldepris gemt") : translate("Gem hyldepris")}
        </button>
        {#if message && justSaved}<span role="status">
            {translate(message)}
          </span>{/if}
        <small>
          {translate("De seneste")}
          {shelfLimit}
          {translate(
            "gemmes kun i din browser og din personlige offlinekopi. De ændrer ikke priser eller kurv.",
          )}
        </small>
      {/if}
    </form>
    {#if recent.length}
      <h4>{translate("Dine hyldepriser før pant")}</h4>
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
