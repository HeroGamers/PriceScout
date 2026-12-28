<script>
  import { translate } from "./language.svelte.js";
  import { money } from "./search.js";
  import Trash from "@lucide/svelte/icons/trash-2";
  let { rows, retailers, date, onremove, onsearch = null } = $props();
  let max = $state(6);
</script>

{#each rows.slice(0, max) as row}
  <div class="observation">
    <div>
      {#if onsearch}
        <button class="name" onclick={() => onsearch(row.code)}>
          {row.title || row.code}
        </button>
      {/if}
      <strong>
        {retailers[row.store] || row.store} · {money(row.total)} kr.
      </strong>
      <small>
        {date(row.day)} · {row.packs}
        {row.packs === 1 ? translate("pakke") : translate("pakker")}
        {row.packs > 1
          ? " · " + money(row.total / row.packs) + translate(" kr./pk.")
          : ""}
      </small>
    </div>
    <button
      class="remove"
      aria-label={translate("Slet hyldepris hos ") +
        (retailers[row.store] || row.store) +
        " " +
        date(row.day)}
      onclick={() => onremove(row)}
    >
      <Trash size={16} />
    </button>
  </div>
{/each}
{#if rows.length > max}
  <button class="pill" onclick={() => (max += 12)}>
    {translate("Vis flere hyldepriser")}
  </button>
{/if}

<style>
  .observation {
    border-top: 1px solid var(--line);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 9px 0;
    font-size: 14px;
    line-height: 1.55;
    overflow-wrap: anywhere;
  }
  .name {
    color: var(--green);
    display: block;
    text-align: left;
    padding: 5px 0;
    text-decoration: underline;
    text-underline-offset: 3px;
  }
  .remove {
    flex: 0 0 42px;
    min-height: 42px;
    display: grid;
    place-items: center;
    color: var(--grey);
  }
  .remove:hover {
    color: var(--alert, #b13628);
  }
  strong,
  small {
    display: block;
  }
  small {
    font-size: 12px;
    color: var(--grey);
  }
</style>
