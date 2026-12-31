<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { untrack } from "svelte";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import CalendarDays from "@lucide/svelte/icons/calendar-days";
  import { containerName, money } from "./search.js";
  import { amount, unit } from "./display.js";
  import { channel, sourceName } from "./filters.js";
  import { comparisonPreview, lowerPriceLeads } from "./comparison.js";
  let {
    item,
    matches,
    future,
    retailers,
    href,
    onselect,
    scope,
    onexpand,
    category,
    oncategory,
    exactFirst = false,
    initialView = null,
  } = $props();
  let more = $state(untrack(() => initialView?.more ?? false));
  let filter = $state(untrack(() => initialView?.filter ?? null));
  export function currentView() {
    return { more, filter };
  }
  const exact = $derived(filter ?? exactFirst);
  const all = $derived(
    [...matches.same, ...matches.related].sort(
      (a, b) => Number(!!a.stale) - Number(!!b.stale) || a.price - b.price,
    ),
  );
  const canFilter = $derived(matches.same.length && matches.related.length);
  const leads = $derived(lowerPriceLeads(item, matches));
  const comparisons = $derived(
    exact && canFilter ? all.filter((row) => matches.same.includes(row)) : all,
  );
  const preview = $derived(comparisonPreview(comparisons, matches.same));
  const upcoming = $derived(
    [...future.same, ...future.related].sort(
      (a, b) => a.starts.localeCompare(b.starts) || a.price - b.price,
    ),
  );
  const conflicts = $derived([...matches.conflicts, ...future.conflicts]);
  const conflictingVariant = $derived(
    item.variantConflict || conflicts.some((r) => r.variantConflict),
  );
  const conflictingStrength = $derived(
    item.strengthConflict || conflicts.some((r) => r.strengthConflict),
  );
  const start = (str) =>
    new Date(str + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
    });
</script>

{#snippet listing(row, reason)}
  <a class="line" href={href(row)} onclick={(e) => onselect(e, row)}>
    <span>
      <span class={"dot " + row.store}></span>{retailers[row.store]}
      {#if row.member}<span class="tag">{translate("Member")}</span>{/if}
      {#if row.stale}<span class="tag">
          {translate("Older price ·")}
          {start(row.sourceDay)}
        </span>{/if}
      {#if row.memberOffer}<small class="bundle">
          {row.memberOffer.program} · {money(row.memberOffer.price)} kr.
        </small>{/if}
      <small>
        {row.picturedVariant
          ? translate("Pictured in flyer · check variant")
          : row.flyer || row.groupOffer
            ? translate("Flyer · check variant")
            : translate(reason)}
        {#if row.upcoming}
          {translate("· From")}
          {start(row.starts)}{:else if channel(row) === "online"}
          · Online{/if}
        {#if row.limit}
          {translate("· Max.")} {row.limit}{/if}
        {#if row.preorder}
          {translate("· Preorder")}{/if}
      </small>
      {#if row.container && (row.container !== item.container || row.pieceSize !== item.pieceSize)}
        <small>
          {row.container !== item.container && item.container
            ? translate("Different packaging · ")
            : ""}{translate(containerName(row))}
        </small>
      {/if}
      {#if row.qty !== item.qty || row.pieces !== item.pieces}<small>
          {amount(row) || row.name.split(" · ")[0]}
        </small>{/if}
      {#each leads.filter((lead) => lead.offer === row && lead.observed !== item) as lead}
        <small class="note">
          {translate("Barcode price")}
          {money(lead.observed.price)}
          {translate("kr. · Check variant")}
        </small>
      {/each}
    </span>
    <span class="values">
      <strong>{money(row.price)} kr.</strong><small>{unit(row)}</small>
    </span>
    <ChevronRight size={16} />
  </a>
{/snippet}
{#if comparisons.length || matches.packs.length || upcoming.length || future.packs.length || conflicts.length || scope || category}
  <section aria-label={translate("Compare prices")}>
    {#if scope}
      <div class="scope">
        <small>{scope}</small>
        <button class="pill" onclick={onexpand}>
          {translate("Show all stores")}
        </button>
      </div>
    {/if}
    {#if upcoming.length}
      <h3><CalendarDays size={17} /> {translate("Upcoming offers")}</h3>
      {#each upcoming as row (row.id)}
        {@render listing(
          row,
          future.same.includes(row) ? "Same barcode" : "Name and size",
        )}
      {/each}
    {/if}
    {#if comparisons.length}
      <h3>
        {item.upcoming
          ? translate("Prices now")
          : translate("Other prices")}{item.qty
          ? " · " + amount(item)
          : ""}{#if !canFilter}<small>{comparisons.length}</small>{/if}
      </h3>
      {#if canFilter}
        <div
          class="comparison-switch"
          role="group"
          aria-label={translate("Cross-store matches")}
        >
          <button
            aria-pressed={!exact}
            onclick={() => {
              filter = false;
              more = false;
            }}
          >
            {translate("All")}
            {all.length}
          </button>
          <button
            aria-pressed={exact}
            onclick={() => {
              filter = true;
              more = false;
            }}
          >
            {translate("Same barcode")}
            {matches.same.length}
          </button>
        </div>
      {/if}
      {#each leads as { observed, offer } (observed.id)}
        {#if (canFilter && exact) || observed === item}
          <a
            class="lead"
            href={href(offer)}
            onclick={(e) => onselect(e, offer)}
          >
            <span>
              <strong>
                {translate("Possible lower price at")}
                {retailers[offer.store]}
              </strong>
              <small>
                {sourceName(offer, retailers)} · {start(offer.sourceDay)} · {money(
                  offer.price,
                )} kr.
                {#if offer.limit}
                  {translate("· Max.")} {offer.limit}{/if}
              </small>
              <small>
                {sourceName(observed, retailers)} · {start(observed.sourceDay)} ·
                {money(observed.price)}
                {translate("kr. with barcode")}
              </small>
              <small class="note">
                {translate("Check variant and terms before buying")}
              </small>
            </span>
            <ChevronRight size={17} />
          </a>
        {/if}
      {/each}
      {#each more ? comparisons : preview as row (row.id)}
        {@render listing(
          row,
          matches.same.includes(row) ? "Same barcode" : "Name and size",
        )}
      {/each}
      {#if comparisons.length > preview.length}
        <button
          class="expand"
          aria-expanded={more}
          onclick={() => (more = !more)}
        >
          {more
            ? translate("Show fewer prices")
            : translate("Show all ") +
              comparisons.length +
              translate(" prices")}
        </button>
      {/if}
      {#if matches.related.length && !(canFilter && exact)}<p>
          {translate(
            "Possible name and size matches. Check variant and packaging.",
          )}
        </p>{/if}
    {/if}
    {#if conflicts.length}
      <details class="conflicts">
        <summary>
          {conflictingVariant
            ? translate("Check variant")
            : conflictingStrength
              ? translate("Check alcohol content")
              : translate("Check pack size")} ·
          {conflicts.length}
        </summary>
        <p>
          {translate("Same barcode with conflicting information about")}
          {conflictingVariant
            ? translate("the variant")
            : conflictingStrength
              ? translate("alcohol content")
              : translate("the packaging")}{translate(
            ". These prices cannot replace basket items.",
          )}
        </p>
        {#each conflicts as row (row.id)}
          {@render listing(
            row,
            conflictingVariant
              ? row.name.split(" · ")[0]
              : conflictingStrength
                ? "Check the label"
                : "Uncertain pack",
          )}
        {/each}
      </details>
    {/if}
    {#if matches.packs.length}
      <details>
        <summary>
          {translate("Other sizes ·")}
          {matches.packs.length}
        </summary>
        {#each matches.packs as row (row.id)}
          {@render listing(row, "Other size")}
        {/each}
      </details>
    {/if}
    {#if future.packs.length}
      <details>
        <summary>
          {translate("Upcoming offers in other sizes ·")}
          {future.packs.length}
        </summary>
        {#each future.packs as row (row.id)}
          {@render listing(row, "Other size")}
        {/each}
      </details>
    {/if}
    {#if category}
      <button class="category" onclick={oncategory}>
        <span>
          <small>
            {translate("Compare")}
            {translate(category.unit)}
          </small>{translate("All items ·")}
          {translate(category.name)}
        </span>
        <ChevronRight size={17} />
      </button>
    {/if}
  </section>
{/if}

<style>
  .scope,
  .category {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: var(--tint, #f3f8f6);
    padding: 11px 12px;
    border-radius: 12px;
    color: var(--green);
    font-size: 14px;
  }
  .scope {
    margin: 10px 0;
    flex-wrap: wrap;
  }
  .category {
    margin: 14px 0 0;
    width: 100%;
    text-align: left;
    font-weight: 600;
  }
  .category small {
    font-size: 12px;
    margin: 0 0 2px;
  }
  .line {
    text-align: left;
    color: inherit;
    text-decoration: none;
    font-weight: 610;
    font-size: 14px;
    padding: 11px 0;
  }
  .lead {
    display: flex;
    align-items: center;
    justify-content: space-between;
    text-decoration: none;
    font-size: 13px;
    color: var(--caution-text, #543c0e);
    background: var(--caution, #fff6df);
    padding: 11px 12px;
    border-radius: 12px;
    margin: 10px 0;
  }
  .lead :global(svg) {
    flex-shrink: 0;
  }
  .lead:hover strong {
    text-decoration: underline;
  }
  .lead small,
  .note {
    color: var(--caution-text, #715115);
  }
  .line:hover {
    color: var(--green);
    background: var(--tint, #f6faf8);
  }
  .comparison-switch {
    display: flex;
    gap: 5px;
    flex-wrap: wrap;
    margin: 12px 0 5px;
  }
  .comparison-switch button {
    padding: 9px 13px;
    font-size: 12px;
    border-radius: 20px;
    border: 1px solid var(--line);
  }
  .comparison-switch button[aria-pressed="true"] {
    border-color: var(--green);
    background: var(--green);
    color: var(--on-accent);
  }
  @media (min-width: 860px) {
    section {
      grid-area: offers;
      border-left: 1px solid var(--line);
      padding-left: 26px;
      min-width: 0;
    }
    section > h3:first-child {
      margin-top: 0;
    }
  }
  .values {
    margin-left: auto;
    text-align: right;
    white-space: nowrap;
  }
  .line :global(svg) {
    flex-shrink: 0;
  }
  .dot {
    display: inline-block;
    margin-right: 6px;
  }
  .tag {
    font-size: 11px;
    border-radius: 6px;
    background: var(--caution, #fff2d6);
    padding: 2px 6px;
  }
  small {
    display: block;
    font-size: 11px;
    margin-top: 3px;
    font-weight: 450;
  }
  h3 {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 22px 0 7px;
    font-size: 16px;
  }
  h3 small {
    font-size: 13px;
    font-weight: 600;
    margin: 0;
  }
  p {
    font-size: 13px;
    margin: 9px 0;
  }
  summary,
  .expand {
    color: var(--green);
    font-size: 14px;
    padding: 10px 0;
  }
  .expand {
    margin: 4px 0;
    width: 100%;
    background: var(--tint, #eef6f1);
    border-radius: 12px;
  }
</style>
