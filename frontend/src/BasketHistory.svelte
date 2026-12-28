<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { amount, lineTitle, money } from "./search.js";
  import { basketHistory } from "./basket.js";
  import ChevronDown from "@lucide/svelte/icons/chevron-down";
  let { lines, cart, stores, byCode, settings, day, subtotal, retailers } =
    $props();
  let days = $state(365);
  let detail = $state("");
  const chosen = $derived(basketHistory(lines, cart, day, days));
  const cross = $derived(
    basketHistory(lines, cart, day, days, { stores, byCode, settings }),
  );
  const multi = $derived(lines.length > 1);
  const fmt = (stamp) =>
    new Date(stamp + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  const label = (row) =>
    [lineTitle(row), amount(row)].filter(Boolean).join(" · ");
</script>

{#snippet result(key, title, report)}
  <div class="historic">
    <strong>{translate(title)}</strong>
    <div class="entry">
      <span>
        {multi ? translate("Hver vare billigst") : translate("Laveste pris")}
      </span>
      <b>
        {report.independent
          ? money(report.independent.total) + " kr."
          : translate("Ukendt")}
      </b>
    </div>
    {#if multi}
      <div class="entry">
        <span>{translate("Lavest samme dag")}</span>
        <b>
          {report.common
            ? money(report.common.total) + " kr."
            : translate("Ukendt")}
        </b>
      </div>
      {#if report.common}
        <small>
          {fmt(report.common.day)} · {report.sharedDays}
          {report.sharedDays === 1
            ? translate("fælles dato")
            : translate("fælles datoer")}
        </small>
      {:else if report.independent}
        <small>
          {translate("Ingen fælles dato med priser på alle varer.")}
        </small>
      {/if}
    {/if}
    {#if report.missing.length}
      <p>
        {translate("Der mangler registreringer for")}
        {report.missing.map(lineTitle).join(", ")}.
      </p>
    {:else}
      <button
        aria-expanded={detail === key}
        aria-label={translate("Se prisgrundlag · ") + title}
        onclick={() => (detail = detail === key ? "" : key)}
      >
        {detail === key
          ? translate("Skjul priser")
          : translate("Se priser og datoer")}
        <ChevronDown size={16} />
      </button>
      {#if detail === key}
        <div class="basis">
          {#each report.independent.lines as point, j}
            <div>
              <strong>{label(point.current)}</strong>
              <span>
                {point.packs} × {money(point.price)} kr. · {retailers[
                  point.row.store
                ]} · {fmt(point.day)}
              </span>
              {#if multi && report.common}
                <span>
                  {translate("Fælles dato ·")}
                  {point.packs} × {money(report.common.lines[j].price)} kr. · {retailers[
                    report.common.lines[j].row.store
                  ]}
                </span>
              {/if}
            </div>
          {/each}
        </div>
      {/if}
    {/if}
  </div>
{/snippet}

<section aria-label={translate("Kurvens prishistorik")}>
  <div class="period">
    <strong>{translate("Historisk laveste")}</strong>
    <select aria-label={translate("Historisk periode")} bind:value={days}>
      {#each [30, 60, 120, 365] as n}<option value={n}>
          {n}
          {translate("dage")}
        </option>{/each}
    </select>
  </div>
  <div class="entry today">
    <span>{translate("Din kurv nu")}</span><strong>
      {money(subtotal)} kr.
    </strong>
  </div>
  <div class="columns">
    {@render result("chosen", "Kurvens butikker", chosen)}
    {@render result("cross", "På tværs af butikker", cross)}
  </div>
  <p>
    {#if multi}
      {translate(
        "Den laveste pris for hver vare kan være fra forskellige dage. Samme dag kræver en registrering for alle varer på én dato.",
      )}
    {/if}
    {translate(
      "Vi har kun registrerede prisændringer. Der kan mangle dage. På tværs følger vi samme vare eller stregkode i de valgte butikker. Alle beløb er før pant og tillæg. Kun dagens beløb tager højde for kendte købsgrænser og mængderabatter.",
    )}
  </p>
</section>

<style>
  section {
    border-top: 1px solid var(--line);
    padding-top: 14px;
    margin-top: 14px;
  }
  .period,
  .entry {
    display: flex;
    gap: 6px;
    justify-content: space-between;
    align-items: baseline;
  }
  .period {
    align-items: center;
    flex-wrap: wrap;
  }
  select {
    border: 1px solid var(--line);
    background: var(--surface);
    padding: 8px;
    border-radius: 11px;
    font-size: 14px;
    min-height: 40px;
  }
  .entry {
    font-size: 14px;
    margin-top: 7px;
  }
  .entry b,
  .entry strong {
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .today {
    margin: 10px 0;
    font-size: 15px;
  }
  .columns {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 290px), 1fr));
    gap: 10px;
  }
  .historic {
    border: 1px solid var(--line);
    background: var(--surface);
    padding: 14px;
    border-radius: 14px;
    overflow-wrap: anywhere;
  }
  small,
  p,
  .basis {
    font-size: 13px;
    line-height: 1.55;
    color: var(--subtext, #486258);
  }
  small {
    display: block;
    margin-top: 6px;
  }
  p {
    margin: 10px 0 0;
  }
  button {
    color: var(--green);
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 8px 0;
    margin-top: 5px;
    font-size: 14px;
    min-height: 40px;
  }
  button[aria-expanded="true"] :global(svg) {
    transform: rotate(180deg);
  }
  .basis div {
    padding: 8px 0;
    border-top: 1px solid var(--line);
  }
  .basis span {
    display: block;
  }
  @media (max-width: 365px) {
    .entry {
      font-size: 13px;
      flex-wrap: wrap;
    }
    .historic {
      padding: 10px;
    }
  }
</style>
