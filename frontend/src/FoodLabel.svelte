<script>
  import { onDestroy } from "svelte";
  import { translate, dateLocale } from "./language.svelte.js";
  import { labelEvidence, labels } from "./shelves.js";
  let { item, date } = $props();
  let label = $state.raw(null);
  let state = $state("");
  const controller = new AbortController();
  onDestroy(() => controller.abort());
  const nutrients = [
    ["energy-kcal_100g", "Energy", "kcal"],
    ["fat_100g", "Fat", "g"],
    ["saturated-fat_100g", "Saturated fat", "g"],
    ["carbohydrates_100g", "Carbohydrates", "g"],
    ["sugars_100g", "Sugars", "g"],
    ["fiber_100g", "Fibre", "g"],
    ["proteins_100g", "Protein", "g"],
    ["salt_100g", "Salt", "g"],
  ];
  const marks = $derived(
    Object.keys(labels).filter(
      (key) => labelEvidence(item, key) === "retailer",
    ),
  );
  function tags(list) {
    return (
      list
        ?.map((tag) => {
          const name = tag.replace(/^[a-z]{2}:/, "").replaceAll("-", " ");
          return tag.startsWith("en:") ? translate(name) : name;
        })
        .join(", ") || translate("Unknown")
    );
  }
  async function load() {
    if (state === "loading" || label) return;
    state = "loading";
    try {
      const response = await fetch(
        "/api/v1/items/" + encodeURIComponent(item.id) + "/label",
        { signal: controller.signal },
      );
      if (!response.ok) throw Error();
      const payload = await response.json();
      if (payload.id !== item.id) throw Error();
      label = payload;
      state = "ready";
    } catch {
      if (!controller.signal.aborted) state = "failed";
    }
  }
</script>

<details
  class="food-label"
  ontoggle={(event) => {
    if (event.currentTarget.open) load();
  }}
>
  <summary>{translate("Ingredients & nutrition")}</summary>
  {#if marks.length}
    <p>
      {translate("Retailer label")} · {marks
        .map((key) => translate(labels[key].title))
        .join(" · ")}
    </p>
  {/if}
  {#if state === "loading"}
    <p role="status">{translate("Looking for label information…")}</p>
  {:else if state === "failed"}
    <p role="status">{translate("Label information could not be loaded.")}</p>
    <button class="pill" onclick={load}>{translate("Retry")}</button>
  {:else if label}
    {#if label.status === "unknown"}
      <p>
        {translate(
          "No cached ingredient or nutrition information for this pack.",
        )}
      </p>
    {:else}
      {#if label.declaration}
        <h3>{translate("Product declaration")} · {label.declaration_source}</h3>
        <p>{label.declaration}</p>
        {#if label.emphasised_terms?.length}
          <p>
            <b>{translate("Highlighted by the retailer")}</b> · {label.emphasised_terms.join(
              ", ",
            )}
          </p>
        {/if}
      {:else}
        <p>{translate("Ingredient list unavailable.")}</p>
      {/if}
      {#if label.nutrition && label.nutrition_basis}
        <table>
          <caption>
            {translate(
              label.nutrition_basis === "100ml"
                ? "Nutrition per 100 ml"
                : "Nutrition per 100 g",
            )} · Open Food Facts
          </caption>
          <tbody>
            {#each nutrients as [key, title, unit]}
              {#if label.nutrition[key] != null}
                <tr>
                  <th scope="row">{translate(title)}</th>
                  <td>
                    {label.nutrition_modifiers?.[key] || ""}{label.nutrition[
                      key
                    ].toLocaleString(dateLocale(), {
                      maximumFractionDigits: 8,
                    })}
                    {unit}
                  </td>
                </tr>
              {/if}
            {/each}
          </tbody>
        </table>
      {:else}
        <p>
          {translate(
            "Nutrition figures or their reference quantity are unavailable.",
          )}
        </p>
      {/if}
      {#if label.matched_code}
        <p>
          <b>{translate("Allergens")}</b> · {tags(label.allergens)}<br />
          <b>{translate("Possible traces")}</b> · {tags(label.traces)}
        </p>
      {/if}
      {#each label.sources as source}
        <small>
          <a href={source.url} target="_blank" rel="noreferrer">
            {source.name} ↗
          </a>
          {#if source.licence}
            · {source.licence}{/if}
          {#if source.date}
            · {date(source.date)}{:else if Number.isFinite(source.modified)}
            · {new Date(source.modified * 1000).toLocaleDateString(
              dateLocale(),
            )}{/if}
        </small>
      {/each}
    {/if}
    <p>
      {translate(
        "Check the package for allergens and changes. Missing information does not mean allergen-free.",
      )}
    </p>
  {/if}
</details>

<style>
  .food-label {
    border-block: 1px solid var(--line);
    margin: 14px 0;
    scroll-margin-top: 76px;
    font-size: 14px;
    line-height: 1.55;
    overflow-wrap: anywhere;
  }
  summary {
    cursor: pointer;
    min-height: 44px;
    font-weight: 650;
    padding: 11px 0;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 14px;
  }
  p {
    margin: 0 0 12px;
  }
  small {
    display: block;
    margin: 6px 0;
  }
  button {
    margin-bottom: 12px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px;
  }
  caption {
    text-align: left;
    font-weight: 650;
    margin-bottom: 4px;
  }
  td,
  th {
    font-weight: 400;
    text-align: left;
    border-bottom: 1px solid var(--line);
    padding: 4px 0;
  }
  td {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
</style>
