<script>
  import { translate as t, dateLocale } from "./language.svelte.js";
  import { money, amount, lineTitle } from "./search.js";
  import { readList } from "./list.js";
  import Calendar from "@lucide/svelte/icons/calendar";
  let { cart, done, settings, day, stores, fees, draft, index } = $props();
  const shift = (d, n) =>
    new Date(Date.parse(d) + 86400000 * n).toISOString().slice(0, 10);
  const pretty = (d) =>
    new Date(d + "T12:00:00").toLocaleDateString(dateLocale(), {
      weekday: "short",
      day: "numeric",
      month: "short",
    });
  let until = $state(""),
    trips = $state(2),
    shops = $state(2),
    minimum = $state(0),
    budget = $state(),
    useDraft = $state(false);
  let busy = $state(false),
    error = $state(""),
    result = $state(null),
    submitted = $state(""),
    choice = $state("recommended");
  const pending = $derived(Object.keys(cart).filter((k) => !done.includes(k)));
  const byQuery = $derived(draft.trim() && (useDraft || !pending.length));
  const parsed = $derived(byQuery ? readList(draft) : null);
  const payload = $derived(
    JSON.stringify({
      from: day,
      deadline: until || shift(day, 6),
      max_stores: shops,
      max_trips: trips,
      minimum_trip_saving: Math.round(minimum * 100),
      budget: budget == null ? null : Math.round(budget * 100),
      stores,
      channel: settings.channel,
      area: settings.area,
      member: settings.member,
      only_offers: settings.onlyOffers,
      store_fees: fees,
      items: byQuery
        ? parsed.lines?.map(({ query, amount, unit }) => ({
            query,
            amount,
            unit,
          }))
        : pending.map((k) => ({ item_id: k, amount: cart[k] })),
    }),
  );
  const report = $derived(payload === submitted ? result : null);
  const plan = $derived(report?.plans[report[choice]]);
  const shareText = $derived(
    plan
      ? [
          t(report.complete ? "Planlæg indkøb" : "Delsum") +
            " · " +
            money(plan.total) +
            " kr. " +
            t("før pant"),
          ...plan.trips.flatMap((trip) => [
            "",
            trip.day +
              " · " +
              trip.store_name +
              " · " +
              money(trip.total) +
              " kr.",
            ...trip.lines.map(
              (line) =>
                line.packs +
                " × " +
                line.name +
                " " +
                amount(line) +
                " · " +
                money(line.total) +
                " kr." +
                (line.member ? " · " + t("Medlemspris") : ""),
            ),
            t("Tillæg") +
              " " +
              money(trip.fee) +
              " kr. · " +
              t("Kendt pant") +
              " +" +
              money(trip.known_deposit) +
              " kr.",
            trip.basket_path ? window.location.origin + trip.basket_path : "",
          ]),
        ].join("\n")
      : "",
  );
  let copyField = $state(),
    copied = $state(false);
  async function copyPlan() {
    copyField.select();
    try {
      if (navigator.clipboard?.writeText)
        await navigator.clipboard.writeText(shareText);
      else if (!document.execCommand("copy")) return;
      copied = true;
    } catch {
      copyField.select();
    }
  }
  const modes = [
    ["recommended", "Anbefalet"],
    ["today", "I dag"],
    ["cheapest", "Billigst"],
    ["fewest_trips", "Færrest ture"],
  ];
  const decision = { buy_now: "Køb nu", wait: "Vent", flexible: "Fleksibel" };
  async function calculate() {
    copied = false;
    busy = true;
    error = "";
    result = null;
    submitted = payload;
    choice = "recommended";
    try {
      const response = await fetch("/api/v1/baskets/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: submitted,
      });
      if (!response.ok) throw Error();
      result = await response.json();
    } catch {
      error = "Planen kunne ikke beregnes. Tjek datoer og forbindelse.";
    } finally {
      busy = false;
    }
  }
</script>

{#if pending.length || draft.trim()}
  <details class="packs trip-planner">
    <summary><Calendar size={17} />{t("Planlæg indkøb")}</summary>
    {#if pending.length && draft.trim()}
      <label>
        <input type="checkbox" bind:checked={useDraft} />{t(
          "Brug min skrevne liste i stedet for kurven",
        )}
      </label>
    {/if}
    <p>
      {byQuery
        ? t(
            "Søg efter alternativer til varerne på listen. Tjek de valgte produkter.",
          )
        : t(
            "Sammenlign resten af kurven i dine valgte butikker. Kun samme vare eller stregkode.",
          )}
    </p>
    <form
      onsubmit={(e) => {
        e.preventDefault();
        calculate();
      }}
    >
      <label>
        {t("Sidste indkøbsdag")}<input
          type="date"
          min={day}
          max={shift(day, 13)}
          value={until || shift(day, 6)}
          onchange={(e) => (until = e.currentTarget.value)}
          required
        />
      </label>
      <label>
        {t("Budget (kr.)")}<input
          type="number"
          placeholder={t("Valgfrit")}
          min="0"
          max="99999.99"
          step="0.01"
          bind:value={budget}
        />
      </label>
      <label>
        {t("Maks. butikker")}<select bind:value={shops}>
          {#each [1, 2, 3] as n}<option value={n}>{n}</option>{/each}
        </select>
      </label>
      <label>
        {t("Maks. ture")}<select bind:value={trips}>
          {#each [1, 2, 3] as n}<option value={n}>{n}</option>{/each}
        </select>
      </label>
      <label class="wide">
        {t("Mindste besparelse pr. ekstra tur (kr.)")}<input
          type="number"
          required
          min="0"
          max="99999.99"
          step="0.01"
          bind:value={minimum}
        />
      </label>
      <small class="wide">
        {t(
          "Hvert butiksbesøg tæller som én tur med eget tillæg. Priser og budget er før pant.",
        )}
      </small>
      <button
        class="pill primary wide"
        disabled={busy ||
          !stores.length ||
          (!byQuery && pending.length > 50) ||
          !!parsed?.error}
      >
        {busy ? t("Beregner…") : t("Sammenlign ture")}
      </button>
    </form>
    {#if parsed?.error}<p>
        {t(parsed.error)}
      </p>{:else if !byQuery && pending.length > 50}<p>
        {t("Brug højst 50 varer.")}
      </p>{/if}
    {#if error && payload === submitted}<p role="alert">{t(error)}</p>{/if}
    {#if report}
      {#if report.search_limited}<p class="notice">
          {t("Begrænset søgning. Der kan være billigere muligheder.")}
        </p>{/if}
      {#if !report.complete}
        <p class="notice">
          {t("Ingen komplet plan. Tjek varer, butikker og datoer.")}
        </p>
        {#each report.missing as m}
          <small>
            {t("Uden bekræftet pris")} · {byQuery
              ? parsed.lines[+m.id - 1].query
              : index[pending[+m.id - 1]]?.name || pending[+m.id - 1]}
          </small>
          {#each m.review_only as lead}
            <small>
              {t("Tjek emballagen")} ·
              <a
                href={"/?item=" + encodeURIComponent(lead.item_id)}
                target="_blank"
                rel="noreferrer"
              >
                {lead.name}
              </a>
            </small>
          {/each}
        {/each}
      {/if}
      {#if plan}
        <div class="options">
          {#each modes as [key, label]}
            {#if report[key] != null}<button
                class="pill"
                aria-pressed={choice === key}
                onclick={() => {
                  choice = key;
                  copied = false;
                }}
              >
                {t(label)} · {money(report.plans[report[key]].total)} kr.
              </button>{/if}
          {/each}
        </div>
        <div class="summary">
          <strong>
            {t(report.complete ? "I alt" : "Delsum")} · {money(plan.total)} kr.
          </strong>
          <small>
            {t("Tillæg")}
            {money(plan.fee_total)} kr. · {t("Kendt pant")} +{money(
              plan.known_deposit,
            )} kr.
          </small>
          {#if report.complete && budget != null && plan.total > Math.round(budget * 100)}<p>
              {t("Over budget")} · {money(
                plan.total - Math.round(budget * 100),
              )} kr.
            </p>{/if}
          {#if choice === "recommended" && report.saving_vs_today > 0}<strong>
              {t("Spar i forhold til i dag")} · {money(report.saving_vs_today)} kr.
            </strong>{:else if report.today == null}<small>
              {t("Ingen sammenlignelig pris i dag.")}
            </small>{/if}
        </div>
        <details class="copy-plan">
          <summary>{t("Del indkøbsplan")}</summary>
          <textarea
            readonly
            rows="6"
            aria-label={t("Indkøbsplan")}
            bind:this={copyField}
            value={shareText}></textarea>
          <button class="pill" onclick={copyPlan}>
            {t(copied ? "Kopieret" : "Kopiér plan")}
          </button>
        </details>
        {#each plan.trips as trip}
          <section>
            <strong>{pretty(trip.day)} · {trip.store_name}</strong>
            {#each trip.lines as line}
              <div class="line">
                <span>
                  {line.packs} × {lineTitle(index[line.item_id] || line)}
                  <small>
                    {[
                      amount(line),
                      t(decision[line.decision]),
                      line.member ? t("Medlemspris") : "",
                      line.frozen ? t("Frost") : "",
                      line.limited
                        ? t(" · Udvalgte butikker").replace(" · ", "")
                        : "",
                      line.leftover.amount
                        ? t("Tilovers") +
                          " " +
                          line.leftover.amount +
                          " " +
                          line.leftover.unit
                        : "",
                      line.ends && line.ends < "2099"
                        ? t("Udløber") + " " + pretty(line.ends)
                        : "",
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </small>
                </span><b>{money(line.total)} kr.</b>
              </div>
            {/each}
            <small>
              {t("I alt")}
              {money(trip.total)} kr. · {t("Tillæg")}
              {money(trip.fee)} kr. · {t("Kendt pant")} +{money(
                trip.known_deposit,
              )} kr.
            </small>
            {#if trip.basket_path}<a
                href={trip.basket_path}
                target="_blank"
                rel="noreferrer"
              >
                {t("Åbn turliste")}
              </a>{/if}
          </section>
        {/each}
        <small>
          {t(
            "Turlinks indeholder varer og antal. Priser genberegnes ved åbning. Tjek lager og holdbarhed.",
          )}
        </small>
      {/if}
    {/if}
  </details>
{/if}

<style>
  @media (min-width: 840px) {
    .trip-planner form {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    form label.wide {
      grid-column: span 2;
    }
    form button.wide {
      grid-column: 3/5;
      grid-row: 2;
      align-self: end;
    }
  }
  .trip-planner > summary :global(svg) {
    margin-right: 6px;
    vertical-align: middle;
  }
  .copy-plan {
    margin-bottom: 14px;
  }
  textarea {
    width: 100%;
    margin: 8px 0;
    padding: 10px;
    font: inherit;
    color: inherit;
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
  }
  form {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
    margin: 12px 0;
  }
  label,
  small {
    display: block;
    color: var(--grey);
    font-size: 13px;
    line-height: 1.5;
  }
  input:not([type="checkbox"]),
  select {
    display: block;
    min-width: 0;
    width: 100%;
    margin-top: 5px;
    border: 1px solid var(--line);
    border-radius: 11px;
    background: var(--surface);
    color: inherit;
    padding: 9px;
    font-size: 16px;
  }
  .wide {
    grid-column: 1/-1;
  }
  .options {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 12px 0;
  }
  .options button[aria-pressed="true"],
  a {
    color: var(--green);
    font-weight: 750;
    border-color: var(--green);
  }
  section,
  .summary {
    padding: 14px 0;
    border-top: 1px solid var(--line);
    overflow-wrap: anywhere;
  }
  .line b {
    white-space: nowrap;
    font-size: 14px;
  }
  a {
    display: inline-block;
    margin-top: 8px;
    font-size: 14px;
  }
  @media (max-width: 390px) {
    form label:first-child,
    form label:nth-child(2) {
      grid-column: 1/-1;
    }
  }
</style>
