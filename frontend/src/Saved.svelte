<script>
  import { translate } from "./language.svelte.js";
  import { money, lineTitle, amount } from "./search.js";
  import TargetPrice from "./TargetPrice.svelte";
  import Heart from "@lucide/svelte/icons/heart";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import Check from "@lucide/svelte/icons/check";
  let {
    rows,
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
      "Tryk på hjertet ved en vare for at gemme den. Du kan også vælge en pris, du gerne vil købe den til.",
    )}
  </p>
{:else}
  <p class="note">
    {translate(
      "Priser for én pakke før pant og fragt. Prisønsker følger den gemte vare og samme stregkode i dine valgte butikker. De tjekkes her på enheden, når du bruger PriceScout.",
    )}
  </p>
  {#if hitCount}
    <div class="summary">
      <button
        class={["pill", { active: !onlyHits }]}
        aria-pressed={!onlyHits}
        onclick={() => (onlyHits = false)}
      >
        {translate("Alle")}
        {rows.length}
      </button>
      <button
        class={["pill", { active: onlyHits }]}
        aria-pressed={onlyHits}
        onclick={() => (onlyHits = true)}
      >
        {translate("Prisønske nået ·")}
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
                    ? translate(" · Medlem")
                    : item.online
                      ? " · Online"
                      : ""}
                </small>
                <strong>{lineTitle(item)}</strong>
                <small>
                  {amount(item)}{item.upcoming
                    ? translate(" · Fra ") + shortDate(item.starts)
                    : item.stale
                      ? translate(" · Ældre pris")
                      : ""}
                </small>
                {#if !item.stale}
                  <b>
                    {item.fromPrice ? translate("Fra ") : ""}{money(item.price)} kr.
                  </b>
                {/if}
              </span>
            </a>
          {:else}
            <div class="lost">
              <small>
                {before?.seller || translate("Gemt vare")}
                {before?.size || ""}
              </small>
              <strong>{before?.title || id}</strong>
              <small>
                {changed
                  ? translate("Pakningen eller varen er ændret.")
                  : translate("Ikke længere i kataloget.")}
              </small>
            </div>
          {/if}
          <div class="original-controls">
            <button
              class="pill unlike"
              aria-label={translate("Fjern fra gemte")}
              onclick={() => toggle({ id })}
            >
              <Heart size={17} fill="currentColor" />
            </button>
            {#if item}<div
                role="group"
                aria-label={translate("Kurv · ") + stores[item.store]}
              >
                {@render step(item)}
              </div>{/if}
          </div>
        </div>
        {#if delta}
          <small class={{ cheaper: delta < 0 }}>
            {money(Math.abs(delta))} kr. {delta < 0
              ? translate("billigere")
              : translate("dyrere")}
            {translate("hos")}
            {stores[item.store]}
            {translate("siden")}
            {shortDate(before.day)}.
          </small>
        {/if}
        {#if hit}<span class="reached">
            <Check size={16} />{translate("Prisønske nået hos")}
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
                <small>{translate("Laveste pris · Samme stregkode")}</small>
                {stores[best.store]}{best.member
                  ? translate(" · Medlem")
                  : best.online
                    ? " · Online"
                    : ""}
              </span>
              <b>{money(best.price)} kr.</b><ChevronRight size={16} />
            </a>
            <div
              role="group"
              aria-label={translate("Kurv · ") + stores[best.store]}
            >
              {@render step(best)}
            </div>
          </div>
        {:else if !best && item && !item.upcoming}
          <small>
            {translate("Ingen sikker sammenligningspris med dine filtre.")}
          </small>
        {/if}
        {#if next}
          <a
            class="choice"
            href={href(next.row)}
            onclick={(e) => openProduct(e, next.row)}
          >
            <span>
              <small>{translate("Fra")} {shortDate(next.starts)}</small>{stores[
                next.row.store
              ]}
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
              ? translate("Find samme stregkode")
              : translate("Søg på navnet")}
          </button>
        {/if}
        <div class="actions">
          {#if (item || before?.codes.length) && !item?.variants && !item?.fromPrice && !item?.groupOffer && !item?.variableWeight && !item?.sizeConflict}
            <TargetPrice {target} onchange={(value) => setTarget(id, value)} />
          {:else if item?.groupOffer || item?.variants}<small>
              {translate("Avispris · Tjek variant")}
            </small>{/if}
        </div>
      </article>
    {/each}
  </div>
  {#if filtered.length > max}<button
      class="solid more"
      onclick={() => (max += 40)}
    >
      {translate("Vis flere")}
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
