// The phone snapshot stores sparse observations as strings. Materialise only
// the small set opened by the shopper, independent of the catalogue size.
const decoded = new WeakMap();
export const isoDay = (t) =>
  t.slice(0, 4) + "-" + t.slice(4, 6) + "-" + t.slice(6);
export function changes(i) {
  if (i.h) return i.h;
  if (!i.series) return [];
  let points = decoded.get(i);
  if (!points) {
    points = i.series
      .split("|")
      .map((v) => [v.slice(0, 8), Number(v.slice(9))]);
    decoded.set(i, points);
  }
  return points;
}

export function recentChanges(item, end, days = 365) {
  const cutoff = days
    ? new Date(Date.parse(end) - (days - 1) * 86400000)
        .toISOString()
        .slice(0, 10)
        .replaceAll("-", "")
    : "";
  const last = end.replaceAll("-", "");
  return changes(item)
    .filter(([stamp]) => stamp >= cutoff && stamp <= last)
    .map(([t, p]) => ({
      day: isoDay(t),
      p,
    }));
}

// One minimum per *observed* date. We never fill a gap with yesterday's price.
export function observedLows(series) {
  const best = new Map();
  for (const s of series) {
    for (const entry of s.points) {
      const old = best.get(entry.day);
      if (!old || old.p > entry.p)
        best.set(entry.day, { ...entry, store: s.item.store });
    }
  }
  return [...best.values()].sort((a, b) => b.day.localeCompare(a.day));
}
export function chartLayout(series) {
  const points = series.flatMap((s) => s.points);
  if (!points.length) return null;
  const dates = [...new Set(points.map((e) => e.day))].sort();
  const first = Date.parse(dates[0]);
  const last = Date.parse(dates.at(-1));
  const lo = Math.min(...points.map((e) => e.p)),
    hi = Math.max(...points.map((e) => e.p));
  const x = (day) =>
    last === first
      ? 194
      : 54 + (286 * (Date.parse(day) - first)) / (last - first);
  const y = (p) => (hi === lo ? 64 : 112 - (96 * (p - lo)) / (hi - lo));
  const lines = series.map((s) => ({
    ...s,
    points: s.points.map((point) => ({
      ...point,
      x: x(point.day),
      y: y(point.p),
    })),
  }));
  return { lines, first, last, dates, lo, hi, x, y };
}
export function nearestDate(chart, fraction) {
  if (!chart) return "";
  const t = chart.first + (chart.last - chart.first) * fraction;
  return chart.dates.reduce((best, d) =>
    Math.abs(Date.parse(d) - t) < Math.abs(Date.parse(best) - t) ? d : best,
  );
}

// Compare today with completed days only. Never carry an observation forward.
export function priorLows(rows, day) {
  const points = rows
    .filter((r) => !r.flyer && !r.upcoming)
    .flatMap((row) =>
      recentChanges(row, day, 366)
        .filter((p) => p.day < day && p.p > 0)
        .map((p) => ({ ...p, store: row.store, id: row.id })),
    );
  points.sort(
    (a, b) =>
      a.p - b.p ||
      b.day.localeCompare(a.day) ||
      a.store.localeCompare(b.store) ||
      a.id.localeCompare(b.id),
  );
  return [30, 60, 120, 365].flatMap((days) => {
    const cutoff = new Date(Date.parse(day) - days * 86400000)
      .toISOString()
      .slice(0, 10);
    const window = points.filter((p) => p.day >= cutoff);
    return window.length
      ? [{ ...window[0], days, dates: new Set(window.map((p) => p.day)).size }]
      : [];
  });
}

// A run is inclusive and never spans a missed observation. Exclude today.
export function priceFrequency(rows, day, price) {
  const end = Date.parse(day) / 86400000;
  if (!Number.isInteger(end) || !(price > 0) || rows.length === 0) return null;
  const lows = new Map();
  for (const row of rows) {
    if (
      row.stale ||
      row.flyer ||
      row.upcoming ||
      row.variants ||
      row.variableWeight ||
      row.fromPrice
    )
      continue;
    for (const [a, b, p] of row.dailyRuns || [])
      for (let d = Math.max(end - 90, a); d <= Math.min(b, end - 1); d++)
        lows.set(d, Math.min(p, lows.get(d) ?? Infinity));
  }
  if (lows.size < 5) return null;
  return {
    count: [...lows.values()].filter((p) => p <= price).length,
    total: lows.size,
  };
}
