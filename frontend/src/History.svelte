<script>
  import { translate, dateLocale } from "./language.svelte.js";
  import PriceDrops from "./PriceDrops.svelte";
  import Seasonality from "./Seasonality.svelte";
  import { money, gauge } from "./search.js";
  import { amount } from "./display.js";
  import {
    recentChanges,
    priceFrequency,
    isoDay,
    chartLayout,
    nearestDate,
    observedLows,
  } from "./history.js";
  let {
    item: primary,
    same,
    stores,
    day,
    onselect,
    aggregate = false,
    priceNow = null,
  } = $props();
  let selectedStore = $state("");
  const item = $derived(same.find((r) => r.id === selectedStore) || primary);
  let days = $state(365),
    crossOnly = $state(false),
    pos = $state(1000);
  const colours = [
    "var(--series-1, #007455)",
    "var(--series-2, #5254c7)",
    "var(--series-3, #bf581e)",
    "var(--series-4, #b22b67)",
    "var(--series-5, #1683a0)",
    "var(--series-6, #785331)",
    "var(--series-7, #464855)",
  ];
  const fmt = (d, full = true) =>
    new Date(d + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
      year: full ? "numeric" : undefined,
    });
  const candidates = $derived(
    [primary, ...same].filter((i) => !i.upcoming && !i.flyer),
  );
  const cross = $derived(
    aggregate ? !selectedStore && candidates.length > 1 : crossOnly,
  );
  const scope = $derived(cross ? candidates : [item]);
  const series = $derived(
    scope.map((i, n) => ({
      item: i,
      colour: colours[n % colours.length],
      points: recentChanges(i, day, days),
    })),
  );
  const points = $derived(cross ? observedLows(series) : series[0].points);
  const layout = $derived(chartLayout(series));
  const focus = $derived(nearestDate(layout, pos / 1000));
  const comparisonPrice = $derived(
    aggregate && !selectedStore && priceNow != null ? priceNow : item.price,
  );
  const frequency = $derived(priceFrequency(scope, day, comparisonPrice));
  const meter = $derived(gauge(points, comparisonPrice));
  const delta = $derived(
    meter?.mid
      ? Math.round((100 * (comparisonPrice - meter.mid)) / meter.mid)
      : 0,
  );
  const currentLabel = $derived(
    cross ? "Lowest recorded price per date" : stores[item.store],
  );
  const uncertain = $derived(
    !cross && item.legacyHistory?.length ? item.legacyHistory : [],
  );
</script>

<section class="trend" aria-label={translate("Price history")}>
  <div class="top">
    <h3>{translate("Price history")}</h3>
    {#if aggregate && candidates.length > 1}
      <select
        aria-label={translate("Compare history")}
        bind:value={selectedStore}
        onchange={() => (pos = 1000)}
      >
        <option value="">
          {translate("Across stores ·")}
          {candidates.length}
        </option>
        {#each candidates as row}<option value={row.id}>
            {stores[row.store]}
          </option>{/each}
      </select>
    {:else if candidates.length > 1}
      <select
        aria-label={translate("Compare history")}
        bind:value={crossOnly}
        onchange={() => (pos = 1000)}
      >
        <option value={false}>{stores[item.store]}</option>
        <option value={true}>
          {translate("Across stores ·")}
          {candidates.length}
        </option>
      </select>
    {/if}
  </div>
  {#if aggregate}
    <p>
      {cross
        ? translate(
            "Lowest recorded price by date. Each colour represents a store.",
          )
        : stores[item.store] + translate(" · Recorded price changes.")}
      {translate("Flyer prices without barcodes are excluded from the chart.")}
    </p>
  {:else if cross}
    <p>
      {translate("Same barcode")}{amount(item)
        ? " · " + amount(item)
        : ""}{translate(
        ". Recorded dates only. Median uses each date’s lowest price. Coverage varies by store.",
      )}
    </p>
  {/if}
  {#if meter}
    <div class="meter">
      <div class="row">
        <strong>{translate(meter.label)}</strong><small>
          Median {money(meter.mid)} kr.
        </small>
      </div>
      <div
        class="track"
        style:background={meter.flat
          ? "#c3dace"
          : `linear-gradient(to right,#24ae78 ${meter.low}%,#cbd8d2 ${meter.low}% ${meter.high}%,#ed976d ${meter.high}%)`}
      >
        <b style:left={meter.pointer + "%"}></b>
      </div>
      <div class="tick">
        <span>{money(meter.min)} kr.</span>{#if !meter.flat}<span>
            {money(meter.max)} kr.
          </span>{/if}
      </div>
      <small>
        {delta
          ? Math.abs(delta) +
            " % " +
            (delta < 0 ? translate("below") : translate("above")) +
            translate(" the median")
          : translate("Matches the median")}
        · {points.length}
        {cross ? translate("dates") : translate("records")}
      </small>
    </div>
  {/if}
  {#if frequency}
    <p class="caption">
      {translate("At or below today’s price on")}
      <strong>{frequency.count} {translate("out of")} {frequency.total}</strong>
      {translate(
        "observed days in the last 90 days. Missing dates are excluded.",
      )}
    </p>
  {/if}
  <div class="timeframe">
    {#each [30, 90, 365, 0] as d}
      <button
        aria-pressed={days === d}
        onclick={() => {
          days = d;
          pos = 1000;
        }}
      >
        {d === 0
          ? translate("All")
          : d === 365
            ? translate("1 year")
            : d + translate(" days")}
      </button>
    {/each}
  </div>
  {#if layout && layout.dates.length > 1}
    <div class="graph">
      <svg
        viewBox="0 0 352 132"
        aria-label={translate("Recorded prices in kroner")}
        role="img"
      >
        {#each layout.lo === layout.hi ? [layout.lo] : [layout.hi, (layout.hi + layout.lo) / 2, layout.lo] as p}
          <text x="44" y={layout.y(p) + 4} text-anchor="end">{money(p)}</text>
          <line
            x1="52"
            x2="345"
            y1={layout.y(p)}
            y2={layout.y(p)}
            stroke="var(--outline, #d8e5de)"
          />
        {/each}
        {#each layout.lines as s}
          {#each s.points as pt, j}
            {#if j}
              <path
                d={`M${pt.x},${pt.y} H${s.points[j - 1].x} V${s.points[j - 1].y}`}
                fill="none"
                stroke={s.colour}
                stroke-width="1.5"
                stroke-dasharray={Date.parse(s.points[j - 1].day) -
                  Date.parse(pt.day) >
                86400000 * 7
                  ? "4 3"
                  : "none"}
                opacity=".7"
              />
            {/if}
            <circle
              cx={pt.x}
              cy={pt.y}
              r={pt.day === focus ? 4 : 1.6}
              fill={s.colour}
              stroke="var(--surface)"
              stroke-width=".6"
            />
          {/each}
        {/each}
        <line
          x1={layout.x(focus)}
          x2={layout.x(focus)}
          y1="4"
          y2="124"
          stroke="var(--chart-cursor, #26483c)"
          stroke-dasharray="2 3"
        />
      </svg>
      <input
        type="range"
        min="0"
        max="1000"
        bind:value={pos}
        aria-label={translate("Choose a date on the price chart")}
        aria-valuetext={fmt(focus)}
      />
    </div>
    <div class="axis">
      <span>{fmt(layout.dates[0])}</span><span>{fmt(layout.dates.at(-1))}</span>
    </div>
    <div class="readout">
      <strong>{fmt(focus)}</strong>
      <div>
        {#each layout.lines as s}
          {#each s.points.filter((p) => p.day === focus) as point}
            <div class="entry">
              <span>
                <i style:background={s.colour}></i>{stores[s.item.store]}
              </span><b>{money(point.p)} kr.</b>
            </div>
          {/each}
        {/each}
      </div>
    </div>
    <p>
      {translate(
        "Drag on the chart to see dates and prices. Some dates may be missing.",
      )}
      {translate(
        "Dashed lines mark gaps of more than seven days between observations.",
      )}
    </p>
    <div class="range">
      <span>{translate("Lowest")} <b>{money(layout.lo)} kr.</b></span><span>
        {translate("Highest")} <b>{money(layout.hi)} kr.</b>
      </span>
    </div>
  {:else}
    <p>
      {translate("Insufficient history. Try a longer period")}{!cross &&
      candidates.length > 1
        ? translate(" or compare across stores")
        : ""}.
    </p>
  {/if}
  {#if cross}
    {#each series as s}
      <button class="line" onclick={() => onselect(s.item)}>
        <span><i style:background={s.colour}></i>{stores[s.item.store]}</span>
        <small>{s.points.length} {translate("obs.")}</small>
        <b>
          {s.points.length
            ? translate("From ") +
              money(Math.min(...s.points.map((p) => p.p))) +
              " kr."
            : translate("No price")}
        </b>
      </button>
    {/each}
  {/if}
  {#if points.length}
    <details>
      <summary>
        {translate("See")}
        {points.length}
        {translate("records")}
      </summary>
      <p>
        {translate(currentLabel)}
        {translate(
          "· Each observation counts once. Grey shows the middle 50% of prices. Assessment requires five observations.",
        )}
      </p>
      {#each points as p}
        <div class="line">
          <span>{fmt(p.day)}</span>{#if p.store}<small>
              {stores[p.store]}
            </small>{/if}<strong>{money(p.p)} kr.</strong>
        </div>
      {/each}
    </details>
  {/if}
  <PriceDrops {item} {day} {stores} {series} {cross} {fmt} />
  {#if !cross}<Seasonality {item} {day} {fmt} />{/if}
  {#if !cross && item.historySources}
    {#each item.historySources as source}
      <p>
        {translate("Archive from")}
        {source.name === "dagligepriser" ? "Daglige Priser" : "Madpris"}
        · {fmt(isoDay(source.first))} – {fmt(isoDay(source.last))}.
        {#if days}<button
            class="all"
            onclick={() => {
              days = 0;
              pos = 1000;
            }}
          >
            {translate("Show all years")}
          </button>{/if}
      </p>
    {/each}
  {/if}
  {#if uncertain.length}
    <details class="uncertain">
      <summary>
        {translate(
          "Older prices with uncertain pack size (",
        )}{uncertain.length})
      </summary>
      <p>
        {translate("Madpris applied the current size to these dates at")}
        {stores[item.store]}{translate(
          ". Pack size may have changed. Excluded from chart, assessment and basket lows.",
        )}
      </p>
      <p>
        {translate("Archive low ·")}
        <strong>
          {money(Math.min(...uncertain.map(([, p]) => p)))} kr.
        </strong>
      </p>
      {#each uncertain as [stamp, p]}
        <div class="line">
          <span>{fmt(isoDay(stamp))}</span><strong>{money(p)} kr.</strong>
        </div>
      {/each}
    </details>
  {/if}
</section>

<style>
  .trend {
    margin-top: 22px;
    border-top: 1px solid var(--line);
    padding: 16px 0;
  }
  .top,
  .tick,
  .axis,
  .range,
  .readout,
  .entry {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
  }
  .tick,
  .axis {
    font-size: 11px;
    color: var(--subtext, #51655e);
    font-variant-numeric: tabular-nums;
  }
  .tick {
    margin: -9px 0 10px;
  }
  .axis {
    margin: 6px 6px 10px 15%;
  }
  h3 {
    margin: 0;
    font-size: 17px;
  }
  select {
    font-size: 13px;
    font-weight: 600;
    max-width: 57%;
    padding: 10px;
  }
  .timeframe {
    display: flex;
    gap: 6px;
    margin: 14px 0 8px;
  }
  .timeframe button {
    background: var(--surface);
    border: 1px solid var(--line);
    padding: 10px 4px;
    flex: 1;
    border-radius: 20px;
    white-space: nowrap;
    font-size: 13px;
  }
  .timeframe button[aria-pressed="true"] {
    background: var(--light);
    color: var(--green);
    border-color: #b3dfcf;
  }
  .graph {
    position: relative;
  }
  svg {
    display: block;
    width: 100%;
    margin-top: 14px;
    overflow: visible;
  }
  text {
    fill: var(--subtext, #63706b);
    font-size: 11px;
    font-variant-numeric: tabular-nums;
  }
  input[type="range"] {
    position: absolute;
    inset: 0 auto 0 13.2%;
    width: 86%;
    height: 100%;
    opacity: 0;
    cursor: crosshair;
    margin: 0;
  }
  .graph:has(input:focus-visible) {
    outline: 2px solid #599581;
    outline-offset: 3px;
    border-radius: 4px;
  }
  .range {
    padding: 10px 0;
    border-top: 1px solid var(--line);
    font-size: 13px;
    color: var(--grey);
  }
  .range b {
    display: block;
    font-size: 16px;
    color: var(--ink);
    margin-top: 4px;
  }
  .range span:last-child {
    text-align: right;
  }
  .readout {
    padding: 12px;
    background: var(--tint, #eff5f1);
    border-radius: 12px;
    font-size: 13px;
    flex-wrap: wrap;
  }
  .readout > div {
    flex: 1;
    min-width: 145px;
  }
  .entry {
    justify-content: flex-end;
    margin: 2px 0;
  }
  .entry b {
    white-space: nowrap;
    min-width: 60px;
    text-align: right;
  }
  i {
    display: inline-block;
    width: 9px;
    height: 9px;
    margin-right: 6px;
    border-radius: 50%;
  }
  .line {
    font-size: 13px;
    gap: 5px;
    text-align: left;
  }
  .line b {
    font-size: 12px;
    text-align: right;
  }
  .line small {
    margin: 0;
    text-align: center;
    font-size: 12px;
  }
  p {
    font-size: 13px;
    margin: 10px 0;
  }
  details {
    margin: 12px 0;
  }
  summary {
    color: var(--green);
    font-size: 14px;
  }
  .all {
    font-weight: 600;
    color: var(--green);
    text-decoration: underline;
    padding: 5px 0;
  }
  .uncertain {
    background: var(--caution, #faf6ea);
    padding: 12px;
    border-radius: 12px;
  }
  .uncertain summary {
    color: var(--caution-text, #745712);
    line-height: 1.55;
  }
</style>
