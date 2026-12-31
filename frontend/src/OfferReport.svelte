<script>
  import { translate as t } from "./language.svelte.js";

  let { item, day } = $props();
  const reasons = [
    ["variant", "Wrong product or variant"],
    ["size", "Wrong pack size"],
    ["price", "Incorrect price"],
    ["member", "Missing membership requirement"],
    ["expired", "Expired offer"],
  ];
  let reason = $state("variant"),
    feedback = $state(""),
    field = $state();
  // An explicit allowlist keeps search, location, basket and personal notes out.
  const report = $derived(
    JSON.stringify(
      {
        reason,
        listing: item.id,
        source: item.source || item.store,
        observed: item.sourceDay || day,
        priceOre: item.price,
      },
      null,
      2,
    ),
  );
  async function copy() {
    try {
      if (navigator.clipboard?.writeText)
        await navigator.clipboard.writeText(report);
      else {
        field.focus();
        field.select();
        if (!document.execCommand("copy")) throw Error();
      }
      feedback = "Report copied";
    } catch {
      field.focus();
      field.select();
      feedback = "Select and copy the text";
    }
  }
</script>

<details class="report">
  <summary>{t("Spot a mistake?")}</summary>
  <p>{t("Prepare a report to share. Nothing is sent automatically.")}</p>
  <select
    aria-label={t("Issue type")}
    bind:value={reason}
    onchange={() => (feedback = "")}
  >
    {#each reasons as [code, label]}<option value={code}>
        {t(label)}
      </option>{/each}
  </select>
  <textarea
    readonly
    aria-label={t("Issue report")}
    bind:this={field}
    value={report}
    rows="7"></textarea>
  <button class="pill" onclick={copy}>{t("Copy report")}</button>
  <small role="status">{t(feedback)}</small>
</details>

<style>
  .report {
    text-align: left;
    margin: 16px 0;
    font-size: 14px;
  }
  summary {
    cursor: pointer;
    color: var(--green);
    font-weight: 620;
  }
  textarea,
  select {
    width: 100%;
    margin: 8px 0;
  }
  textarea {
    resize: vertical;
    display: block;
    padding: 10px;
    color: var(--ink);
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
  }
</style>
