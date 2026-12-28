<script>
  import { translate } from "./language.svelte.js";
  import { money } from "./search.js";
  import { desiredPrice } from "./watch.js";
  import Truck from "@lucide/svelte/icons/truck";

  let { fees, retailers, available, lines, onchange } = $props();
  let seller = $state("");
  let draft = $state("");
  let invalid = $state(false);
  const configured = $derived(Object.keys(fees));
  const inCart = $derived(new Set(lines.map((row) => row.store)));
  const options = $derived(
    [...new Set([...inCart, ...available, ...configured])].sort(
      (a, b) =>
        Number(inCart.has(b)) - Number(inCart.has(a)) ||
        retailers[a].localeCompare(retailers[b], "da"),
    ),
  );

  function choose(key) {
    seller = key;
    draft = fees[key] ? (fees[key] / 100).toFixed(2).replace(".", ",") : "";
    invalid = false;
  }
  function remove(key) {
    const updated = { ...fees };
    delete updated[key];
    onchange(updated);
    if (key === seller) choose("");
  }
  function save(e) {
    e.preventDefault();
    const n = desiredPrice(draft);
    if (!n || !seller) {
      invalid = true;
      return;
    }
    onchange({ ...fees, [seller]: n });
    choose("");
  }
</script>

<details class="fees">
  <summary>
    <span>
      <Truck size={18} />
      {translate("Fragt og transport")}
      {#if configured.length}<strong>{configured.length}</strong>{/if}
    </span>
  </summary>
  <p>
    {translate(
      "Sæt et beløb pr. butik for fx pakning, levering eller kørsel. Det tæller én gang i kurven og på indkøbslisten. Andre butikker får 0 kr. i tillæg.",
    )}
  </p>
  {#each configured as key}
    <div class="record">
      <button
        type="button"
        class="edit"
        aria-label={translate("Ret tillæg for ") + retailers[key]}
        onclick={() => choose(key)}
      >
        <span>{retailers[key]}</span><b>{money(fees[key])} kr.</b>
      </button>
      <button
        type="button"
        class="pill"
        aria-label={translate("Fjern tillæg for ") + retailers[key]}
        onclick={() => remove(key)}
      >
        {translate("Fjern")}
      </button>
    </div>
  {/each}
  <form onsubmit={save}>
    <select
      aria-label={translate("Butik med tillæg")}
      value={seller}
      onchange={(e) => choose(e.currentTarget.value)}
    >
      <option value="">{translate("Vælg en butik")}</option>
      {#each options as id}
        <option value={id}>
          {retailers[id]}{inCart.has(id) ? translate(" · I kurven") : ""}
        </option>
      {/each}
    </select>
    <input
      aria-label={translate("Tillæg i kr.")}
      inputmode="decimal"
      bind:value={draft}
      placeholder={translate("Fx 29,95 kr.")}
      aria-invalid={invalid}
      maxlength="8"
      oninput={() => (invalid = false)}
    />
    <button class="pill primary" disabled={!seller}>
      {translate("Gem tillæg")}
    </button>
  </form>
  {#if invalid}<small role="alert">
      {translate("Brug et positivt beløb med højst to decimaler.")}
    </small>{/if}
  {#if seller === "bilkatogo"}
    <small>
      {translate("Husk pakkeservice.")}
      <a
        href="https://support.bilkatogo.dk/hc/da/articles/115005596069-Gebyrer"
        target="_blank"
        rel="noreferrer"
      >
        {translate("Se BilkaToGos gebyrer ↗")}
      </a>
    </small>
  {:else if seller === "nemlig"}
    <small>
      {translate("Prisen varierer med adresse og tidspunkt.")}
      <a
        href="https://www.nemlig.com/kundeservice/levering"
        target="_blank"
        rel="noreferrer"
      >
        {translate("Se levering hos Nemlig ↗")}
      </a>
    </small>
  {/if}
  <small>
    {translate(
      "Gemmes kun på denne enhed og i din personlige offlinekopi. Tjek minimumskøb hos butikken.",
    )}
  </small>
</details>

<style>
  details {
    margin: 10px 0;
    border-bottom: 1px solid var(--line);
    padding: 0 2px 6px;
  }
  details[open] {
    padding-bottom: 18px;
  }
  summary {
    padding: 10px 0;
    font-size: 14px;
  }
  summary span {
    display: inline-flex;
    vertical-align: middle;
    align-items: center;
    gap: 8px;
  }
  strong {
    background: var(--light);
    color: var(--green);
    padding: 3px 8px;
    border-radius: 12px;
    font-size: 12px;
  }
  .record,
  .edit {
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 14px;
    max-width: 550px;
  }
  .edit {
    flex: 1;
    text-align: left;
    padding: 13px 0;
    justify-content: space-between;
    overflow-wrap: anywhere;
  }
  .edit b {
    white-space: nowrap;
    color: var(--green);
  }
  .edit:hover {
    text-decoration: underline;
  }
  form {
    display: grid;
    grid-template-columns: minmax(0, 1fr) max-content;
    max-width: 550px;
    gap: 8px;
    margin-top: 12px;
  }
  select,
  input {
    width: 100%;
    min-width: 0;
    height: 44px;
    font-size: 16px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 8px 10px;
  }
  select {
    grid-column: 1 / -1;
  }
  button:disabled {
    opacity: 0.6;
    cursor: default;
  }
  small {
    font-size: 13px;
    margin: 10px 0 0;
    color: var(--grey);
  }
  [role="alert"] {
    color: var(--alert, #983d26);
  }
  @media (min-width: 620px) {
    form {
      grid-template-columns: minmax(0, 1fr) 135px max-content;
    }
    select {
      grid-column: auto;
    }
  }
</style>
