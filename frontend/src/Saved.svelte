<script>
  import { translate } from "./language.svelte.js";
  import { money, lineTitle } from "./search.js";
  import { amount } from "./display.js";
  import TargetPrice from "./TargetPrice.svelte";
  import Heart from "@lucide/svelte/icons/heart";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import Check from "@lucide/svelte/icons/check";
  let {
    rows,
    soldOut,
    stores,
    picture,
    step,
    href,
    openProduct,
    toggle,
    setTarget,
    shortDate,
    search,
  } = $props();
  let onlyHits = $state(false);
  let max = $state(40);
  const hitCount = $derived(rows.filter((row) => row.hit).length);
  const filtered = $derived(
    onlyHits && hitCount ? rows.filter((row) => row.hit) : rows,
  );
</script>

{#if !rows.length}
  <p>
    {translate(
      "Tap the heart to save an item. You can also set a target price.",
    )}
  </p>
{:else}
  <p class="note">
    {translate(
      "Single pack prices before deposit and delivery. Targets track saved items and the same barcode at selected stores. Checked on this device when using PriceScout.",
    )}
  </p>
  {#if hitCount}
    <div class="summary">
      <button
        class={["pill", { active: !onlyHits }]}
        aria-pressed={!onlyHits}
        onclick={() => (onlyHits = false)}
      >
        {translate("All")}
        {rows.length}
      </button>
      <button
        class={["pill", { active: onlyHits }]}
        aria-pressed={onlyHits}
        onclick={() => (onlyHits = true)}
      >
        {translate("Target reached ·")}
        {hitCount}
      </button>
    </div>
  {/if}
  <div class="saved-list">
    {#each filtered.slice(0, max) as { id, item, best, before, target, next, hit, delta, changed } (id)}
      <article class={{ hit }}>
        <div class="entry">
          {#if item}
            <a
              class="item"
              href={href(item)}
              onclick={(e) => openProduct(e, item)}
            >
              {@render picture(item)}
              <span>
                <small>
                  {stores[item.store]}{item.member
                    ? translate(" · Member")
                    : item.online
                      ? " · Online"
                      : ""}
                </small>
                <strong>{lineTitle(item)}</strong>
                <small>
                  {amount(item)}{item.upcoming
                    ? translate(" · From ") + shortDate(item.starts)
                    : item.stale
                      ? translate(" · Older price")
                      : ""}
                </small>
                {#if !item.stale}
                  <b>
                    {item.fromPrice ? translate("From ") : ""}{money(
                      item.price,
                    )} kr.
                  </b>
                {/if}
              </span>
            </a>
          {:else}
            <div class="lost">
              <small>
                {before?.seller || translate("Saved item")}
                {before?.kind === "egg" ? amount(before) : before?.size || ""}
              </small>
              <strong>{before?.title || id}</strong>
              <small>
                {changed
                  ? translate("Pack or item changed.")
                  : soldOut?.[id]
                    ? translate("Sold out online") +
                      " · " +
                      shortDate(soldOut[id])
                    : translate("No longer listed.")}
              </small>
            </div>
          {/if}
          <div class="original-controls">
            <button
              class="pill unlike"
              aria-label={translate("Remove from saved")}
              onclick={() => toggle({ id })}
            >
              <Heart size={17} fill="currentColor" />
            </button>
            {#if item}<div
                role="group"
                aria-label={translate("Basket · ") + stores[item.store]}
              >
                {@render step(item)}
              </div>{/if}
          </div>
        </div>
        {#if delta}
          <small class={{ cheaper: delta < 0 }}>
            {money(Math.abs(delta))} kr. {delta < 0
              ? translate("cheaper")
              : translate("more expensive")}
            {translate("at")}
            {stores[item.store]}
            {translate("since")}
            {shortDate(before.day)}.
          </small>
        {/if}
        {#if hit}<span class="reached">
            <Check size={16} />{translate("Target reached at")}
            {stores[best.store]}
          </span>{/if}
        {#if best && best.id !== id}
          <div class="better">
            <a
              class="choice"
              href={href(best)}
              onclick={(e) => openProduct(e, best)}
            >
              <span>
                <small>{translate("Lowest price · Same barcode")}</small>
                {stores[best.store]}{best.member
                  ? translate(" · Member")
                  : best.online
                    ? " · Online"
                    : ""}
              </span>
              <b>{money(best.price)} kr.</b><ChevronRight size={16} />
            </a>
            <div
              role="group"
              aria-label={translate("Basket · ") + stores[best.store]}
            >
              {@render step(best)}
            </div>
          </div>
        {:else if !best && item && !item.upcoming}
          <small>
            {translate("No reliable comparison with these filters.")}
          </small>
        {/if}
        {#if next}
          <a
            class="choice"
            href={href(next.row)}
            onclick={(e) => openProduct(e, next.row)}
          >
            <span>
              <small>
                {translate("From")}
                {shortDate(next.starts)}
              </small>{stores[next.row.store]}
            </span>
            <b>{money(next.price)} kr.</b><ChevronRight size={16} />
          </a>
        {/if}
        {#if !item && before}
          <button
            class="pill"
            onclick={() =>
              search(before.codes[0] || before.title.slice(0, 100))}
          >
            {before.codes.length
              ? translate("Find same barcode")
              : translate("Search by name")}
          </button>
        {/if}
        <div class="actions">
          {#if (item || before?.codes.length) && !item?.variants && !item?.fromPrice && !item?.groupOffer && !item?.variableWeight && !item?.sizeConflict}
            <TargetPrice {target} onchange={(value) => setTarget(id, value)} />
          {:else if item?.groupOffer || item?.variants}<small>
              {translate("Flyer price · Check variant")}
            </small>{/if}
        </div>
      </article>
    {/each}
  </div>
  {#if filtered.length > max}<button
      class="solid more"
      onclick={() => (max += 40)}
    >
      {translate("Show more")}
    </button>{/if}
{/if}

<style>
  .note {
    font-size: 14px;
    max-width: 730px;
    line-height: 1.55;
  }
  .summary,
  .entry,
  .actions,
  .choice,
  .item,
  .reached {
    display: flex;
    gap: 8px;
    align-items: center;
  }
  .summary {
    flex-wrap: wrap;
    margin-bottom: 12px;
  }
  .active,
  .active:hover {
    background: var(--green);
    color: var(--on-accent);
  }
  .saved-list {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(345px, 100%), 1fr));
    gap: 14px;
    align-items: start;
  }
  article {
    padding: 16px;
    display: grid;
    gap: 10px;
    overflow-wrap: anywhere;
    max-width: 640px;
  }
  .hit {
    border-color: #82bfa7;
  }
  .entry {
    justify-content: space-between;
    align-items: flex-start;
  }
  .item,
  .choice {
    color: inherit;
    text-decoration: none;
    min-width: 0;
    gap: 12px;
  }
  .item :global(.pic) {
    width: 68px;
    height: 76px;
    flex-shrink: 0;
  }
  .item strong,
  .lost strong {
    display: block;
    font-size: 17px;
    line-height: 1.3;
    letter-spacing: -0.02em;
  }
  b {
    white-space: nowrap;
    display: block;
    margin: 4px 0 0;
    font-size: 18px;
    letter-spacing: -0.03em;
  }
  .unlike {
    color: var(--alert, #c73b4f);
    width: 38px;
    flex-shrink: 0;
    padding: 0;
    height: 38px;
  }
  .reached,
  .cheaper {
    color: var(--green);
    font-weight: 620;
    font-size: 13px;
  }
  .reached {
    background: var(--light);
    border-radius: 8px;
    padding: 8px 10px;
    width: fit-content;
  }
  .choice {
    padding: 11px 0 4px;
    font-size: 14px;
    font-weight: 620;
    border-top: 1px solid var(--line);
    gap: 4px;
  }
  .choice span {
    flex: 1;
  }
  .choice b {
    font-size: 16px;
  }
  .choice small {
    font-size: 12px;
  }
  a:hover {
    color: var(--green);
  }
  .actions {
    flex-wrap: wrap;
    justify-content: space-between;
  }
  .original-controls {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 10px;
  }
  .better {
    display: flex;
    align-items: center;
    padding-top: 9px;
    gap: 6px;
    border-top: 1px solid var(--line);
  }
  .better .choice {
    flex: 1;
    border: 0;
    padding: 0;
  }
  article :global(.step) {
    position: static;
    margin-left: auto;
  }
  @media (max-width: 375px) {
    article {
      padding: 12px;
    }
    .item :global(.pic) {
      width: 52px;
      height: 62px;
    }
    .item {
      gap: 8px;
    }
    .item strong {
      font-size: 15px;
    }
  }
</style>
