<script>
  import { translate } from "./language.svelte.js";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import CalendarDays from "@lucide/svelte/icons/calendar-days";
  import History from "./History.svelte";
  import { amount, money, unit } from "./search.js";
  import { eligible, channel } from "./filters.js";
  import { offerOrder, announcedSaving, productName } from "./products.js";
  import { changes, priorLows } from "./history.js";
  let {
    rows,
    settings,
    stores,
    retailers,
    day,
    date,
    href,
    onselect,
    picture,
    step,
    view = $bindable(),
  } = $props();
  const base = $derived({ ...settings, channel: "all", onlyOffers: false });
  const all = $derived(rows.filter((r) => eligible(r, base)));
  const mine = $derived(
    all.filter((r) => stores.has(r.store) && eligible(r, settings)),
  );
  const active = $derived(view === "all" ? all : mine);
  const now = $derived.by(() => {
    const current = active.filter((r) => !r.upcoming);
    const duplicates = new Set(
      current.map((r) => r.storeMatch).filter(Boolean),
    );
    return current.filter((r) => !duplicates.has(r.id)).sort(offerOrder);
  });
  const upcoming = $derived(active.filter((r) => r.upcoming));
  const best = $derived(now[0]);
  const vendors = $derived([...new Set(now.map((i) => i.store))]);
  const options = $derived(
    vendors.map((id) => now.filter((r) => r.store === id)),
  );
  const lead = $derived(
    announcedSaving(now, upcoming, view === "all" ? base : settings, day),
  );
  const history = $derived(
    options
      .map((group) => group.find((r) => !r.flyer && changes(r).length))
      .filter(Boolean),
  );
  const lows = $derived(priorLows(now, day));
  const reference = $derived(lows.findLast((r) => r.dates >= 3));
  const usual = $derived(
    history
      .filter((r) => r.drops?.window_365_ends === day)
      .sort((a, b) => a.drops.typical_low - b.drops.typical_low)[0],
  );
  const excluded = $derived(all.some((i) => !mine.includes(i)));
  const heading = $derived(best || all[0] || rows[0]);
  let chart = $state();
</script>

{#snippet listing(row, additional = false)}
  <a
    class={["offer", { secondary: additional }]}
    href={href(row)}
    onclick={(e) => onselect(e, row)}
  >
    <div>
      <strong>{retailers[row.store]}</strong>
      <small>
        {row.flyer
          ? translate("Tilbudsavis")
          : channel(row) === "online"
            ? "Online"
            : translate("Butik")}{row.member
          ? translate(" · Medlem")
          : ""}{row.ends && row.ends < "2099"
          ? translate(" · Til ") + date(row.ends)
          : ""}
      </small>
      {#if row.nameMatch}<small>
          {translate("Navn og størrelse · tjek variant")}
        </small>
      {:else if !row.flyer && row.sourceDay}<small>
          {translate("Set")}
          {date(row.sourceDay)}
        </small>{/if}
      {#if row.memberOffer && !settings.member}<small>
          {row.memberOffer.program} · {money(row.memberOffer.price)} kr.
        </small>{/if}
      {#if row.limit}<small>
          {translate("Maks.")}
          {row.limit}
          {translate("til denne pris")}
        </small>{/if}
    </div>
    <div class="cost">
      <strong>{money(row.price)} kr.</strong><small>{unit(row)}</small>
    </div>
    <ChevronRight size={16} />
  </a>
{/snippet}
<section class="overview" aria-label={translate("Priser på varen")}>
  <div class="heading">
    {@render picture(heading)}
    <div>
      <h2>{productName(heading)}</h2>
      <small>
        {amount(heading)}{heading.container === "can"
          ? translate(" · Dåse")
          : heading.container === "bottle"
            ? translate(" · Flaske")
            : ""}
      </small>
    </div>
  </div>
  {#if excluded}
    <div
      class="stores"
      role="group"
      aria-label={translate("Butikker i sammenligningen")}
    >
      <button aria-pressed={view !== "all"} onclick={() => (view = "mine")}>
        {translate("Mine butikker")}
      </button>
      <button aria-pressed={view === "all"} onclick={() => (view = "all")}>
        {translate("Alle butikker")}
      </button>
    </div>
    {#if view === "all"}<small>
        {translate("Alle i dit område. Medlemsfilteret er uændret.")}
      </small>{/if}
  {/if}
  {#if best}
    <div class="best">
      <div>
        <small>
          {translate("Billigst nu ·")}
          {retailers[best.store]}{best.member ? translate(" · Medlem") : ""}
        </small>
        <strong>{money(best.price)} kr.</strong>
        <small>
          {unit(best)}{best.deposit
            ? " + " + money(best.deposit) + translate(" kr. pant")
            : ""}
        </small>
      </div>
      {@render step(best)}
    </div>
    {#if lead}
      <a
        class="deal"
        href={href(lead.row)}
        onclick={(e) => onselect(e, lead.row)}
      >
        <CalendarDays size={18} /><span>
          <b>
            {translate("Spar")}
            {money(lead.saving)} kr. {lead.days === 1
              ? translate("i morgen")
              : translate("om ") + lead.days + translate(" dage")}
          </b>
          <small>
            {retailers[lead.row.store]} · {money(lead.price)}
            {translate("kr. fra")}
            {date(lead.day)}{lead.row.member ? translate(" · Medlem") : ""}
          </small>
        </span><ChevronRight size={16} />
      </a>
    {/if}
    {#if lows.length}
      <details class="benchmark">
        <summary>
          {#if reference}
            {const difference = $derived(best.price - reference.p)}
            {#if difference === 0}{translate(
                "På niveau med laveste pris",
              )}{:else}{money(Math.abs(difference))} kr. {difference < 0
                ? translate("under")
                : translate("over")}
              {translate("laveste pris")}{/if} · {reference.days}
            {translate("dage")}
          {:else}{translate("Tidligere priser · få målinger")}{/if}
        </summary>
        <p>
          {translate(
            "Laveste registrerede pris før i dag. Kun datoer med prisændringer fra varekataloger.",
          )}
        </p>
        {#each lows as low}
          <div class="low">
            <div>
              <strong>{low.days} {translate("dage")}</strong><small>
                {retailers[low.store]} · {date(low.day)}
              </small>
            </div>
            <div class="cost">
              <strong>{money(low.p)} kr.</strong><small>
                {low.dates}
                {low.dates === 1 ? translate("dato") : translate("datoer")}
              </small>
            </div>
          </div>
        {/each}
        {#if usual}
          <p>
            {translate("Hos")}
            {retailers[usual.store]}
            {translate("faldt prisen typisk til")}
            <b>{money(usual.drops.typical_low)} kr.</b>
            {translate("ved")}
            {usual.drops.count}
            {translate("afsluttede prisfald det seneste år. Der gik typisk")}
            {Math.round(usual.drops.median_interval_days)}
            {translate("dage mellem faldene.")}
          </p>
          {#if usual.drops.estimate && !lead && usual.drops.typical_low < best.price}
            <p>
              {translate("Muligt prisfald hos")}
              {retailers[usual.store]}
              {translate("fra")}
              {date(usual.drops.estimate.from)}
              {translate("til")}
              {date(usual.drops.estimate.through)}{translate(
                ". Skøn ud fra tidligere prisfald, intet bekræftet tilbud.",
              )}
            </p>
          {/if}
        {/if}
      </details>
    {/if}
    <div class="head">
      <h3>
        {vendors.length}
        {vendors.length === 1 ? translate("butik") : translate("butikker")}
      </h3>
      {#if history.length}<button
          onclick={() => chart?.scrollIntoView({ block: "start" })}
        >
          {translate("Prishistorik ↓")}
        </button>{/if}
    </div>
    {#each options as group (group[0].store)}
      {@render listing(group[0])}
      {#if group.length > 1}
        <details>
          <summary>
            {translate("Andre priser hos")}
            {retailers[group[0].store]} · {group.length - 1}
          </summary>
          {#each group.slice(1) as row}{@render listing(row, true)}{/each}
        </details>
      {/if}
    {/each}
    {#if now.some((r) => r.flyer)}
      <p>
        {translate(
          "Avispriser er matchet på navn og størrelse. Tjek variant og lager.",
        )}
      </p>
    {/if}
    {#each [...new Set(now
          .map((r) => r.storeNotice)
          .filter(Boolean))] as note}<p>{note}</p>{/each}
    {#if history.length}
      <div bind:this={chart}>
        {#key history.map((r) => r.id).join(",")}
          <History
            item={history[0]}
            same={history.slice(1)}
            aggregate
            priceNow={best.price}
            stores={retailers}
            {day}
            onselect={(r) => onselect(null, r)}
          />
        {/key}
      </div>
    {:else}
      <p>{translate("Ingen prishistorik for de viste butikker endnu.")}</p>
    {/if}
  {:else}
    <p>
      {translate(
        "Ingen aktuelle priser med dine filtre. Tjek område, butikker og medlemspriser.",
      )}
    </p>
  {/if}
</section>

<style>
  .overview {
    padding: 8px 0 16px;
  }
  .heading,
  .best,
  .head,
  .offer,
  .deal,
  .stores {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .heading :global(.pic) {
    flex: 0 0 72px;
    height: 76px;
  }
  .heading {
    margin: 8px 0 16px;
  }
  h2,
  h3 {
    margin: 0;
    line-height: 1.24;
    overflow-wrap: anywhere;
  }
  h2 {
    font-size: 21px;
  }
  h3 {
    font-size: 16px;
  }
  .stores {
    background: var(--tint, #eef2ee);
    border-radius: 12px;
    padding: 4px;
    gap: 4px;
    margin-bottom: 8px;
  }
  .stores button {
    flex: 1;
    padding: 10px 4px;
    font-size: 13px;
    border-radius: 9px;
  }
  .stores button[aria-pressed="true"] {
    color: var(--green);
    background: var(--surface);
    box-shadow: 0 1px 3px #153d3017;
  }
  .best,
  .head {
    justify-content: space-between;
  }
  .best {
    background: var(--positive, #e8f6ef);
    border: 1px solid var(--outline, #c9e8d9);
    border-radius: 15px;
    margin-top: 12px;
    padding: 15px;
  }
  .best strong {
    display: block;
    color: var(--positive-text, #00583d);
    font-size: 29px;
    letter-spacing: -0.7px;
    margin: 4px 0;
  }
  .head {
    margin: 16px 0 2px;
  }
  .head button,
  summary {
    font-size: 13px;
    color: var(--green);
    font-weight: 600;
    cursor: pointer;
    padding: 10px 0;
  }
  .offer,
  .deal {
    text-decoration: none;
    color: inherit;
    padding: 13px 0;
    border-bottom: 1px solid var(--line);
    gap: 8px;
  }
  .offer:hover,
  .deal:hover {
    color: var(--green);
  }
  .cost {
    margin-left: auto;
    text-align: right;
    white-space: nowrap;
  }
  .offer div:first-child,
  .heading > div {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .offer strong {
    font-size: 15px;
  }
  .offer :global(svg) {
    flex: none;
  }
  small,
  p {
    font-size: 13px;
    line-height: 1.45;
    color: var(--subtext, #526960);
  }
  small {
    display: block;
  }
  p {
    margin: 12px 0 0;
  }
  .benchmark {
    border-bottom: 1px solid var(--line);
    padding: 4px 0;
  }
  .benchmark summary {
    font-weight: 600;
  }
  .low {
    display: flex;
    align-items: center;
    padding: 7px 0;
    font-size: 14px;
  }
  .secondary {
    padding-left: 12px;
  }
  .deal {
    font-size: 14px;
    color: var(--green);
  }
  .deal span {
    flex: 1;
  }
  summary {
    font-weight: 500;
  }
  @media (max-width: 360px) {
    .offer strong {
      font-size: 14px;
    }
    .offer small {
      font-size: 12px;
    }
    .heading h2 {
      font-size: 18px;
    }
    .best strong {
      font-size: 24px;
    }
  }
</style>
