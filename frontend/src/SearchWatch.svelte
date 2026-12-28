<script>
  import { translate as t } from "./language.svelte.js";
  import { desiredPrice } from "./watch.js";

  import Bell from "@lucide/svelte/icons/bell";
  let { rule, onchange, editing = false } = $props();
  let open = $state(false);
  let draft = $state(""),
    unit = $state("pack"),
    invalid = $state(false);
  function edit() {
    unit = rule.unit || "pack";
    draft = rule.target ? (rule.target / 100).toFixed(2).replace(".", ",") : "";
    invalid = false;
    open = true;
  }
</script>

{#if open}
  <form
    class="check-log"
    onsubmit={(e) => {
      e.preventDefault();
      const target = draft.trim() ? desiredPrice(draft) : null;
      if (draft.trim() && !target) {
        invalid = true;
        return;
      }
      onchange({ ...rule, unit, target });
      open = false;
    }}
  >
    <strong>{t("Følg søgning")} · {rule.q}</strong>
    <p>
      {t(
        "Bruger dine valgte butikker og dit område. Kun sikre pakkepriser før pant og fragt. Lad prisen stå tom for at følge alle fund.",
      )}
    </p>
    <div>
      <input
        aria-label={t("Makspris i kr.")}
        placeholder={t("Makspris i kr.")}
        inputmode="decimal"
        maxlength="8"
        bind:value={draft}
        aria-invalid={invalid}
        oninput={() => (invalid = false)}
      />
      <select aria-label={t("Prisenhed")} bind:value={unit}>
        <option value="pack">{t("Pr. pakke")}</option>
        <option value="kg">{t("Pr. kg")}</option>
        <option value="l">{t("Pr. liter")}</option>
        <option value="piece">{t("Pr. stk.")}</option>
      </select>
    </div>
    {#if invalid}<p role="alert">
        {t("Brug en positiv pris med højst to decimaler.")}
      </p>{/if}
    <div>
      <button class="pill primary">{t("Gem søgning")}</button>
      <button class="pill" type="button" onclick={() => (open = false)}>
        {t("Annullér")}
      </button>
      {#if rule.unit}<button
          class="pill"
          type="button"
          onclick={() => {
            onchange(null);
            open = false;
          }}
        >
          {t("Fjern")}
        </button>{/if}
    </div>
  </form>
{:else}
  <button class="watch-link" onclick={edit}>
    <Bell size={15} />{editing
      ? t("Redigér")
      : rule.unit
        ? t("Følger søgning")
        : t("Følg søgning")}
  </button>
{/if}

<style>
  .watch-link {
    font-size: 13px;
    color: var(--green);
    padding: 10px 0;
  }
  form div {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
    margin: 10px 0;
  }
  input {
    border: 1px solid var(--outline, #bacdc3);
    border-radius: 14px;
    padding: 10px;
    flex: 1;
    min-width: 105px;
    width: 110px;
    font-size: 16px;
  }
  select {
    max-width: 100%;
  }
</style>
