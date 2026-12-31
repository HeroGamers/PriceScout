<script>
  import { translate as t, dateLocale } from "./language.svelte.js";
  import { money, lineTitle } from "./search.js";
  import { amount } from "./display.js";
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
  let start = $state(""),
    until = $state(""),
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
      from: start || day,
      deadline: until || (start > shift(day, 6) ? start : shift(day, 6)),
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
          t(report.complete ? "Plan shopping" : "Subtotal") +
            " · " +
            money(plan.total) +
            " kr. " +
            t("before deposit"),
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
                (line.member
                  ? " · " + (line.memberProgram || t("Member price"))
                  : "") +
                (line.confidence === "flyer"
                  ? " · " + t("Flyer price · check the pack")
                  : ""),
            ),
            t("Fees") +
              " " +
              money(trip.fee) +
              " kr. · " +
              t("Known deposits") +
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
    ["recommended", "Recommended"],
    ["today", "Today"],
    ["cheapest", "Cheapest"],
    ["fewest_trips", "Fewest trips"],
  ];
  const decision = { buy_now: "Buy now", wait: "Wait", flexible: "Flexible" };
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
      error = "Could not calculate a plan. Check dates and connection.";
    } finally {
      busy = false;
    }
  }
</script>

{#if pending.length || draft.trim()}
  <details class="packs trip-planner">
    <summary><Calendar size={17} />{t("Plan shopping")}</summary>
    {#if pending.length && draft.trim()}
      <label>
        <input type="checkbox" bind:checked={useDraft} />{t(
          "Use my typed list instead of the basket",
        )}
      </label>
    {/if}
    <p>
      {byQuery
        ? t(
            "Find alternatives for items on your list. Check the selected products.",
          )
        : t(
            "Compare remaining items across selected stores using the same listing or barcode.",
          )}
    </p>
    <form
      onsubmit={(e) => {
        e.preventDefault();
        calculate();
      }}
    >
      <label>
        {t("Shop from")}<input
          type="date"
          min={day}
          max={shift(day, 13)}
          value={start || day}
          onchange={(e) => {
            start = e.currentTarget.value;
            if (until && until < start) until = start;
          }}
          required
        />
      </label>
      <label>
        {t("Shop by")}<input
          type="date"
          min={start || day}
          max={shift(day, 13)}
          value={until || (start > shift(day, 6) ? start : shift(day, 6))}
          onchange={(e) => (until = e.currentTarget.value)}
          required
        />
      </label>
      <label>
        {t("Budget (kr.)")}<input
          type="number"
          placeholder={t("Optional")}
          min="0"
          max="99999.99"
          step="0.01"
          bind:value={budget}
        />
      </label>
      <label>
        {t("Max. stores")}<select bind:value={shops}>
          {#each [1, 2, 3] as n}<option value={n}>{n}</option>{/each}
        </select>
      </label>
      <label>
        {t("Max. trips")}<select bind:value={trips}>
          {#each [1, 2, 3] as n}<option value={n}>{n}</option>{/each}
        </select>
      </label>
      <label class="wide">
        {t("Minimum saving per extra trip (kr.)")}<input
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
          "Each store visit counts as a trip with its own fee. Prices and budget exclude deposits.",
        )}
      </small>
      <button
        class="pill primary wide"
        disabled={busy ||
          !stores.length ||
          (!byQuery && pending.length > 50) ||
          !!parsed?.error}
      >
        {busy ? t("Calculating…") : t("Compare trips")}
      </button>
    </form>
    {#if parsed?.error}<p>
        {t(parsed.error)}
        {parsed.invalidLine || ""}
      </p>{:else if !byQuery && pending.length > 50}<p>
        {t("Use up to 50 items.")}
      </p>{/if}
    {#if error && payload === submitted}<p role="alert">{t(error)}</p>{/if}
    {#if report}
      {#if report.search_limited}<p class="notice">
          {t("Limited search. Other plans may cost less.")}
        </p>{/if}
      {#if !report.complete}
        <p class="notice">
          {t("No complete plan. Check items, stores and dates.")}
        </p>
        {#each report.missing as m}
          <small>
            {t("Without a confirmed price")} · {byQuery
              ? parsed.lines[+m.id - 1].query
              : index[pending[+m.id - 1]]?.name || pending[+m.id - 1]}
          </small>
          {#each m.review_only as lead}
            <small>
              {t("Check packaging")} ·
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
            {t(report.complete ? "Total" : "Subtotal")} · {money(plan.total)} kr.
          </strong>
          <small>
            {t("Fees")}
            {money(plan.fee_total)} kr. · {t("Known deposits")} +{money(
              plan.known_deposit,
            )} kr.
          </small>
          {#if report.complete && budget != null && plan.total > Math.round(budget * 100)}<p>
              {t("Over budget")} · {money(
                plan.total - Math.round(budget * 100),
              )} kr.
            </p>{/if}
          {#if choice === "recommended" && report.saving_vs_today > 0}<strong>
              {t("Save compared with today")} · {money(report.saving_vs_today)} kr.
            </strong>{:else if report.today == null}<small>
              {t("No comparable price today.")}
            </small>{/if}
        </div>
        <details class="copy-plan">
          <summary>{t("Share shopping plan")}</summary>
          <textarea
            readonly
            rows="6"
            aria-label={t("Shopping plan")}
            bind:this={copyField}
            value={shareText}></textarea>
          <button class="pill" onclick={copyPlan}>
            {t(copied ? "Copied" : "Copy plan")}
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
                      line.member
                        ? line.memberProgram || t("Member price")
                        : "",
                      line.confidence === "flyer"
                        ? t("Flyer price · check the pack")
                        : "",
                      line.frozen ? t("Frozen") : "",
                      line.limited
                        ? t(" · Selected stores").replace(" · ", "")
                        : "",
                      line.leftover.amount
                        ? t("Left over") +
                          " " +
                          line.leftover.amount +
                          " " +
                          line.leftover.unit
                        : "",
                      line.ends && line.ends < "2099"
                        ? t("Expires") + " " + pretty(line.ends)
                        : "",
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </small>
                </span><b>{money(line.total)} kr.</b>
              </div>
            {/each}
            <small>
              {t("Total")}
              {money(trip.total)} kr. · {t("Fees")}
              {money(trip.fee)} kr. · {t("Known deposits")} +{money(
                trip.known_deposit,
              )} kr.
            </small>
            {#if trip.basket_path}<a
                href={trip.basket_path}
                target="_blank"
                rel="noreferrer"
              >
                {t("Open trip list")}
              </a>{/if}
          </section>
        {/each}
        <small>
          {t(
            "Trip links contain items and quantities. Prices refresh when opened. Check stock and shelf life.",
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
