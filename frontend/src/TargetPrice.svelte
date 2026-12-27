<script>
  import { money } from "./search.js";
  import { desiredPrice } from "./watch.js";
  import Target from "@lucide/svelte/icons/target";
  let { target, onchange } = $props();
  let editing = $state(false);
  let draft = $state("");
  let invalid = $state(false);
  function start() {
    draft = target ? (target / 100).toFixed(2).replace(".", ",") : "";
    invalid = false;
    editing = true;
  }
  function save(price) {
    onchange(price);
    editing = false;
  }
</script>

{#if editing}
  <form
    onsubmit={(e) => {
      e.preventDefault();
      const price = desiredPrice(draft);
      if (!price) {
        invalid = true;
        return;
      }
      save(price);
    }}
  >
    <label>
      Prisønske i kr. før pant
      <input
        inputmode="decimal"
        bind:value={draft}
        placeholder="Fx 12,00"
        aria-invalid={invalid}
        oninput={() => (invalid = false)}
        maxlength="8"
      />
    </label>
    {#if invalid}<small role="alert">
        Brug en positiv pris med højst to decimaler.
      </small>{/if}
    <div>
      <button class="pill primary">Gem pris</button>
      <button class="pill" type="button" onclick={() => (editing = false)}>
        Annullér
      </button>
      {#if target}<button class="pill" type="button" onclick={() => save(null)}>
          Fjern prisønske
        </button>{/if}
    </div>
  </form>
{:else}
  <button class="pill wish" onclick={start}>
    <Target size={16} />
    {target ? "Prisønske · " + money(target) + " kr." : "Sæt prisønske"}
  </button>
{/if}

<style>
  .wish {
    color: var(--green);
    max-width: 100%;
    overflow-wrap: anywhere;
    margin: 4px 0;
  }
  form {
    font-size: 13px;
    font-weight: 600;
    margin: 8px 0;
    width: 100%;
  }
  label {
    display: block;
  }
  input {
    width: 100%;
    display: block;
    font-size: 16px;
    max-width: 230px;
    padding: 10px 12px;
    border: 1px solid #bacdc3;
    border-radius: 11px;
    margin: 6px 0;
    background: #fff;
  }
  input:focus {
    border-color: var(--green);
    outline: 2px solid #d5f6e8;
  }
  div {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .primary {
    color: white;
    background: var(--green);
  }
  [role="alert"] {
    color: #923b18;
    margin: 4px 0;
  }
</style>
