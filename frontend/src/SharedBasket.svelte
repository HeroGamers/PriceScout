<script>
  import { previewBasket } from "./shareBasket.js";
  import { feeTotal } from "./basket.js";
  import { amount, lineTitle, money } from "./search.js";

  let {
    incoming,
    index,
    stores,
    settings,
    fees,
    areas,
    cart,
    done,
    onapply,
    onarea,
  } = $props();
  const plan = $derived(
    incoming && previewBasket(incoming, index, cart, done, settings),
  );
  const fee = $derived(
    plan
      ? feeTotal(
          fees,
          plan.lines.filter((l) => l.add).map((l) => l.row.store),
        )
      : 0,
  );
  const locations = $derived(
    [...new Set((plan?.lines || []).map(({ row }) => row?.area))].filter(
      (key) => key && areas[key] && key !== settings.area,
    ),
  );
</script>

{#if plan}
  <p>
    Du får de aktuelle priser. Vi supplerer kun op til antallet på listen og
    beholder dine andre varer og afkrydsninger.
  </p>
  {#each locations as key}
    <button class="pill" onclick={() => onarea(key)}>
      Vælg {areas[key].name} for at se lokale priser
    </button>
  {/each}
  {#each plan.lines as { row: i, ...line }}
    <div class={["entry", { skipped: !line.add }]}>
      <div>
        <strong>{line.count} × {i ? lineTitle(i) : "Ukendt vare"}</strong>
        <small>
          {i
            ? [
                stores[i.store],
                amount(i),
                i.member && "Medlem",
                i.variants && "Tjek variant",
              ]
                .filter(Boolean)
                .join(" · ")
            : line.id}
        </small>
        {#if line.reason}
          <small>{line.reason} · Springes over</small>
        {:else if line.add < line.count}
          <small>Tilføjer {line.add} mere</small>
        {/if}
      </div>
      {#if i && line.add}
        <div class="price">
          {money(line.price)} kr.
          {#if line.pant}<small>
              + {money(line.pant)} kr. pant
            </small>{/if}
        </div>
      {/if}
    </div>
  {/each}
  {#if plan.additions}
    <div class="summary">
      <strong>Ændring i kurven</strong>
      <strong>{money(plan.total + plan.deposit + fee)} kr.</strong>
      {#if fee}<small>Heraf dine tillæg {money(fee)} kr.</small>{/if}
      {#if plan.deposit}<small>
          Heraf kendt pant {money(plan.deposit)} kr.
        </small>{/if}
    </div>
    <p>Kun dine egne tillæg tæller med. Tjek pant og eventuel fragt.</p>
    <button class="solid" onclick={() => onapply(plan.next)}>
      Tilføj {plan.additions}
      {plan.additions === 1 ? "vare" : "varer"} til min kurv
    </button>
  {:else}
    <p class="notice">Der er ingen nye varer at tilføje.</p>
  {/if}
{:else}
  <p role="alert">
    Kurvlinket er ugyldigt eller ufuldstændigt. Din kurv er uændret.
  </p>
{/if}

<style>
  .summary {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 4px;
    padding: 14px 0 0;
    font-size: 15px;
  }
  .summary small {
    width: 100%;
    margin: 0;
    color: var(--grey);
  }
  .entry {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    padding: 14px 0;
    border-bottom: 1px solid var(--line);
    overflow-wrap: anywhere;
  }
  .skipped {
    color: var(--grey);
  }
  .price {
    flex-shrink: 0;
    text-align: right;
    font-weight: 650;
  }
  small {
    display: block;
    margin-top: 4px;
    font-weight: 450;
  }
</style>
