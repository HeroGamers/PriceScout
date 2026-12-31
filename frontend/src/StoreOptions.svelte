<script>
  import { translate as t } from "./language.svelte.js";
  import { money } from "./search.js";
  import Check from "@lucide/svelte/icons/check";
  import ChevronDown from "@lucide/svelte/icons/chevron-down";

  let { choices, selected, retailers, coverage = null, onchoose } = $props();
  let expanded = $state(false);
  const stores = (count) =>
    count + " " + (count === 1 ? t("store") : t("stores"));
  const extra = $derived(choices.some((c) => c.extra));
</script>

<div class="options" role="group" aria-label={t("Number of stores")}>
  {#each choices as choice (choice.id)}
    {const { count, plan, best, saving } = $derived(choice)}
    {const active = $derived(choice === selected)}
    {const canReview = $derived(choice.id === 1 && coverage)}
    {const substitutes = $derived(plan?.rows.filter((r) => r.replaces).length)}
    {#if !choice.extra || expanded || active}
      <button
        type="button"
        class="option"
        aria-pressed={active}
        disabled={!plan && !canReview}
        onclick={() => onchoose(choice)}
      >
        <span class="mark" aria-hidden="true">
          {#if active}<Check size={14} strokeWidth={3} />{/if}
        </span>
        <span class="names">
          <span class="label">
            {stores(count)}
            {#if best}
              <span class="badge">
                {plan.limited ? t("Lowest found") : t("Cheapest")}
              </span>
            {/if}
          </span>
          {#if plan}
            <small>{plan.sellers.map((s) => retailers[s]).join(" + ")}</small>
            {#if substitutes}
              <small class="saving">
                {substitutes}
                {substitutes === 1 ? t("substitute") : t("substitutes")}
              </small>
            {/if}
          {:else if canReview}
            <small>{retailers[coverage.store]}</small>
          {/if}
        </span>
        <span class="price">
          {#if plan}
            <strong>{money(plan.total)} kr.</strong>
            {#if saving !== null}
              <small class="saving">
                {saving ? t("Save ") + money(saving) + " kr." : t("Same price")}
              </small>
            {/if}
          {:else if canReview}
            <span class="incomplete">
              {coverage.matches} / {coverage.total}
              {t("items")}
            </span>
          {:else}
            <small>{t("No full price")}</small>
          {/if}
        </span>
      </button>
    {/if}
  {/each}
  {#if extra}
    <button
      class="more-options"
      type="button"
      aria-expanded={expanded}
      onclick={() => (expanded = !expanded)}
    >
      {expanded ? t("Fewer options") : t("More options")}
      <ChevronDown size={16} />
    </button>
  {/if}
</div>

<style>
  .options {
    display: grid;
    gap: 8px;
    grid-template-columns: minmax(0, 1fr);
    font-variant-numeric: tabular-nums;
  }
  .option {
    justify-content: flex-start;
    background: var(--surface);
    border: 1px solid var(--outline, #d6e1da);
    border-radius: 14px;
    padding: 12px;
    text-align: left;
    gap: 10px;
    min-height: 60px;
    font-size: 14px;
    color: var(--ink);
  }
  .option:disabled {
    min-height: 46px;
    background: transparent;
    border-style: dashed;
    color: var(--grey);
    cursor: default;
  }
  .mark {
    display: grid;
    place-items: center;
    border-radius: 50%;
    width: 18px;
    height: 18px;
    flex-shrink: 0;
    border: 1px solid var(--grey);
  }
  .option[aria-pressed="true"],
  .option:enabled:hover {
    border-color: var(--green);
    background: var(--positive, #f1faf5);
  }
  .option[aria-pressed="true"] {
    box-shadow: inset 0 0 0 1px var(--green);
  }
  .option[aria-pressed="true"] .mark {
    background: var(--green);
    border-color: var(--green);
    color: var(--on-accent);
  }
  .names {
    min-width: 0;
    flex: 1;
    overflow-wrap: anywhere;
  }
  .label {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 4px 8px;
    font-weight: 680;
  }
  .badge {
    padding: 3px 7px;
    border-radius: 8px;
    font-size: 11px;
    font-weight: 680;
    color: var(--green);
    background: var(--light);
  }
  .price {
    text-align: right;
    max-width: 51%;
    overflow-wrap: anywhere;
  }
  .price strong {
    font-size: 16px;
    letter-spacing: -0.02em;
  }
  .option small,
  .incomplete {
    display: block;
    font-weight: 470;
    font-size: 12px;
    line-height: 1.4;
    margin: 3px 0 0;
    color: var(--subtext, #53665e);
  }
  .price .saving,
  .more-options {
    color: var(--green);
    font-weight: 640;
  }
  .incomplete {
    color: var(--caution-text, #825206);
    font-weight: 650;
  }
  .more-options {
    font-size: 13px;
    min-height: 40px;
  }
  .more-options[aria-expanded="true"] :global(svg) {
    transform: rotate(180deg);
  }
  @media (max-width: 420px) {
    .option {
      padding: 10px;
      gap: 8px;
    }
    .price strong {
      font-size: 15px;
    }
  }
</style>
