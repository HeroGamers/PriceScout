<script>
  import { translate as t } from "./language.svelte.js";
  import { lineTitle, money } from "./search.js";
  import { amount } from "./display.js";
  import { storeOptions } from "./retailers.js";
  import ShoppingCart from "@lucide/svelte/icons/shopping-cart";
  import ExternalLink from "@lucide/svelte/icons/external-link";
  let { lines, cart, done, index, stores, byCode, settings, retailers } =
    $props();
  let selected = $state("");
  const results = $derived(
    storeOptions({ lines, cart, done, stores, byCode, settings }),
  );
  const current = $derived(
    results.find((option) => option.store === selected) ?? results[0],
  );
</script>

{#if current}
  <details class="online">
    <summary><ShoppingCart size={17} />{t("Shop online")}</summary>
    {#if results.length > 1}
      <div class="choices" role="group" aria-label={t("Choose a store")}>
        {#each results as option}
          <button
            class="pill"
            aria-pressed={option.store === current.store}
            onclick={() => (selected = option.store)}
          >
            {retailers[option.store]} · {option.matched}/{option.requested}
          </button>
        {/each}
      </div>
    {/if}
    <div class="heading" aria-live="polite">
      <strong>
        {retailers[current.store]} · {current.matched}/{current.requested}
        {t("lines matched")}
      </strong>
      <strong>{money(current.subtotal)} kr.</strong>
    </div>
    <ul>
      {#each current.entries as { row, n, price }}
        <li>
          <span>
            {n} × {lineTitle(row)}<small>
              {amount(row)}{row.member ? t(" · Member") : ""}
            </small>
          </span><span>{money(price)} kr.</span>
        </li>
      {/each}
    </ul>
    <p>
      {t(
        "Only matching packs are included. Prices exclude deposits and fees. Check stock and totals at the store.",
      )}
    </p>
    {#if current.excluded.length}
      <div class="omitted">
        <strong>{t("Not included")}</strong>
        <ul>
          {#each current.excluded as id}<li>
              <span>{cart[id]} × {index[id] ? lineTitle(index[id]) : id}</span>
            </li>{/each}
        </ul>
      </div>
    {/if}
    {#if current.link}
      <p>
        {current.store === "nemlig"
          ? t(
              "Nemlig will receive the product numbers and quantities above. Review them before adding to your existing basket.",
            )
          : t(
              "BilkaToGo will receive the product numbers. Choose the quantities there and add the items yourself.",
            )}
      </p>
      <a rel="noopener noreferrer" target="_blank" href={current.link}>
        {t(
          current.store === "nemlig" ? "Review at Nemlig" : "View at BilkaToGo",
        )}<ExternalLink size={16} />
      </a>
    {:else}
      <p>
        {t(
          "Check duplicate products or reduce the basket to 50 lines to open the store.",
        )}
      </p>
    {/if}
  </details>
{/if}

<style>
  .online {
    margin: 14px 0;
    font-size: 14px;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 0 16px;
    overflow-wrap: anywhere;
  }
  summary,
  .choices,
  .heading,
  li,
  a {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  summary {
    cursor: pointer;
    font-size: 15px;
    font-weight: 650;
    padding: 14px 0;
  }
  .choices,
  .heading {
    margin: 6px 0 12px;
    flex-wrap: wrap;
  }
  .heading,
  li {
    justify-content: space-between;
  }
  li {
    padding: 7px 0;
    align-items: flex-start;
  }
  li span + span {
    white-space: nowrap;
  }
  small,
  p {
    display: block;
    color: var(--grey);
    line-height: 1.55;
  }
  ul {
    margin: 0;
    padding: 0;
  }
  p {
    margin: 10px 0;
  }
  .choices button[aria-pressed="true"],
  a {
    background: var(--green);
    color: var(--on-accent);
  }
  a {
    font-weight: 650;
    justify-content: center;
    text-decoration: none;
    padding: 12px 16px;
    border-radius: 22px;
    width: fit-content;
    margin: 12px 0 16px;
  }
  .omitted {
    border-left: 3px solid var(--line);
    padding-left: 12px;
    margin: 12px 0;
  }
</style>
