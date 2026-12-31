<script>
  import { translate } from "./language.svelte.js";
  import { departments, labels } from "./shelves.js";
  let { department, label, onchoose } = $props();
</script>

<details class="shelf-filters">
  <summary>
    {translate("Categories & labels")}
    {#if department}<span>{translate(departments[department].title)}</span>{/if}
    {#if label}<span>{translate(labels[label].title)}</span>{/if}
  </summary>
  <div class="selectors">
    <label>
      {translate("Category")}
      <select
        value={department}
        onchange={(e) => onchoose(e.currentTarget.value, label)}
      >
        <option value="">{translate("All categories")}</option>
        {#each Object.entries(departments) as [key, item]}
          <option value={key}>{translate(item.title)}</option>
        {/each}
      </select>
    </label>
    <label>
      {translate("Product label")}
      <select
        value={label}
        onchange={(e) => onchoose(department, e.currentTarget.value)}
      >
        <option value="">{translate("All labels")}</option>
        {#each Object.entries(labels) as [key, item]}
          <option value={key}>{translate(item.title)}</option>
        {/each}
      </select>
    </label>
    <button
      class="pill"
      disabled={!department && !label}
      onclick={() => onchoose("", "")}
    >
      {translate("Clear filters")}
    </button>
  </div>
  <p>
    {translate(
      "Categories use store listings and product names. Labels come from retailer markings or wording in the name. Some products lack this information.",
    )}
  </p>
</details>

<style>
  .shelf-filters {
    font-size: 14px;
    margin: 10px 0;
  }
  summary {
    cursor: pointer;
    font-weight: 600;
    padding: 10px 0;
    line-height: 1.75;
  }
  summary span {
    display: inline-block;
    margin-left: 6px;
    background: var(--surface);
    padding: 0 10px;
    border: 1px solid var(--line);
    border-radius: 24px;
  }
  .selectors {
    display: flex;
    align-items: end;
    flex-wrap: wrap;
    gap: 12px;
    margin-top: 4px;
  }
  label {
    display: grid;
    gap: 6px;
    font-weight: 600;
    flex: 1 1 190px;
    min-width: 0;
  }
  select {
    width: 100%;
    min-width: 0;
    min-height: 44px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
    color: inherit;
    font: inherit;
    padding: 8px;
  }
  p {
    line-height: 1.5;
    font-size: 13px;
    margin: 12px 0 16px;
  }
</style>
