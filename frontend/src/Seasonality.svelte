<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import { untrack } from "svelte";
  import { monthlyDrops } from "./seasonality.js";
  import { money } from "./search.js";

  let { item, day, fmt } = $props();
  const result = $derived(monthlyDrops(item, day));
  const names = $derived(
    Array.from({ length: 12 }, (_, month) =>
      new Date(2020, month, 1).toLocaleString(dateLocale(), { month: "long" }),
    ),
  );
  const monthOf = (stamp) => Number(stamp.slice(5, 7)) - 1;
  let month = $state(untrack(() => monthOf(day)));
  const byMonth = $derived(
    names.map(
      (_, n) => result?.months.filter((m) => monthOf(m.month) === n) || [],
    ),
  );
  const short = (stamp) =>
    names[monthOf(stamp)].slice(0, 3) + ". " + stamp.slice(0, 4);
  const title = (n) => names[n].charAt(0).toUpperCase() + names[n].slice(1);
  const count = (m) =>
    m.records
      ? m.starts.length + translate(" fald")
      : translate("ingen registreringer");
</script>

{#if result}
  <details class="season">
    <summary>{translate("Prisfald måned for måned")}</summary>
    <p>
      {result.count}
      {translate("afsluttede prisfald fra")}
      {short(result.from)}
      {translate("til")}
      {short(result.through)}{translate(
        ". Vælg en måned for at se datoer og laveste priser.",
      )}
    </p>
    <div role="group" class="months" aria-label={translate("Vælg måned")}>
      {#each byMonth as pair, n}
        <button
          aria-pressed={month === n}
          aria-label={title(n) +
            " · " +
            pair.map((m) => m.month.slice(0, 4) + " " + count(m)).join(" · ")}
          onclick={() => (month = n)}
        >
          {title(n).slice(0, 3)}
          <span>
            {#each pair as m}
              <b class={{ fall: m.starts.length > 0, unknown: !m.records }}>
                {m.records ? m.starts.length : "–"}
              </b>
            {/each}
          </span>
        </button>
      {/each}
    </div>
    <small>
      {translate(
        "Antal fald i de to år, ældste først. En streg betyder, at vi mangler registreringer.",
      )}
    </small>
    <div class="chosen" aria-live="polite">
      {#each byMonth[month] as entry}
        <div>
          <strong>{title(month)} {entry.month.slice(0, 4)}</strong>
          <span>{entry.records ? count(entry) : translate("Ingen data")}</span>
        </div>
        {#each entry.starts as event}
          <div class="event">
            <span>{translate("Fra")} {fmt(event.day, false)}</span>
            <b>{translate("Lavest")} {money(event.low)} kr.</b>
          </div>
        {/each}
      {/each}
    </div>
    <small>
      {translate(
        "Hvert fald tæller i den måned, det begyndte. Vi ser på 24 hele måneder med mindst 35 dage til at registrere en efterfølgende stigning. Der kan mangle priser. Tidligere fald garanterer ikke et nyt tilbud.",
      )}
    </small>
  </details>
{/if}

<style>
  .season {
    margin: 14px 0;
    border-radius: 14px;
    border: 1px solid var(--line);
    padding: 13px;
    font-size: 14px;
  }
  summary {
    cursor: pointer;
    font-weight: 650;
    color: var(--green);
    padding: 3px 0;
  }
  p {
    margin: 12px 0;
    font-size: 13px;
    line-height: 1.55;
  }
  .months {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 5px;
    margin: 12px 0 8px;
  }
  button {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    padding: 7px 2px;
    gap: 4px;
    border-radius: 11px;
    border: 1px solid var(--line);
    font-size: 13px;
    font-weight: 650;
  }
  button[aria-pressed="true"] {
    border-color: var(--green);
    background: var(--green);
    color: var(--on-accent);
  }
  button span {
    display: flex;
    gap: 3px;
    align-items: center;
  }
  button b {
    display: grid;
    place-items: center;
    background: var(--tint, #edf0ee);
    color: var(--subtext, #52655e);
    border-radius: 5px;
    width: 19px;
    height: 20px;
    font-size: 12px;
    font-weight: 550;
  }
  button b.fall {
    background: var(--positive, #cdf1df);
    color: var(--positive-text, #04533f);
    font-weight: 750;
  }
  button b.unknown {
    background: transparent;
    color: inherit;
  }
  .chosen {
    margin: 12px 0 10px;
  }
  .chosen div {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 4px;
    padding-top: 9px;
    border-top: 1px solid var(--line);
    font-size: 13px;
    margin: 9px 0 6px;
  }
  .chosen .event {
    color: var(--grey);
    margin: 2px 0;
    border: 0;
    padding: 2px 0;
  }
  .event b {
    font-weight: 600;
    color: var(--ink);
  }
  small {
    display: block;
    color: var(--grey);
    font-size: 12px;
    line-height: 1.52;
  }
  @media (max-width: 350px) {
    .season {
      padding: 10px;
    }
    button b {
      width: 17px;
    }
  }
</style>
