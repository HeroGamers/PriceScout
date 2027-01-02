import { codeMatch } from "./comparison.js";
import { specific } from "./timing.js";
import { displayOffers, eligible } from "./filters.js";
import { codeKey, rate, gauge } from "./search.js";
import { recentChanges } from "./history.js";

// Start with a mix of common purchases. No product IDs or preferred sellers.
// Pick a clear unit price within each category and alternate between shops.
// All offers remain available, including ones without a comparable size.
const categories = [
  "beef",
  "cola",
  "butter",
  "tomato",
  "milk",
  "coffee",
  "potato",
  "egg",
  "rye-bread",
  "chicken",
  "apple",
  "pasta",
  "oats",
  "monster",
  "rice",
  "banana",
  "asparagus",
  "canned-tomato",
  "flour",
  "sugar",
];
const groups = new Set(categories);
const category = (kind) =>
  kind === "pepsi" || kind === "pepsi-max"
    ? "cola"
    : kind === "asparagus-tips"
      ? "asparagus"
      : kind;
const preferred = (a, b) =>
  Number(!!a.groupOffer) - Number(!!b.groupOffer) ||
  Number(!!a.member) - Number(!!b.member) ||
  rate(a) - rate(b) ||
  a.price - b.price;

// A secondary price can survive on an empty BilkaToGo shelf. Keep it
// searchable, but require a recent retailer stock check to feature it.
export function recentStock(row, day) {
  const stock = row.stock;
  if (
    !Number.isInteger(stock?.inStock) ||
    !Number.isInteger(stock.checked) ||
    stock.inStock < 1 ||
    stock.inStock > stock.checked
  )
    return false;
  const age = Date.parse(day) - Date.parse(stock.day);
  return age >= 0 && age <= 86400000 && !(stock.day < row.sourceDay);
}

function canFeature(row, day) {
  return row.stock || (row.store === "bilkatogo" && row.source === "madpris")
    ? recentStock(row, day)
    : true;
}

export function currentDeals(items, stores, day) {
  const valid = displayOffers(
    items.filter(
      (row) =>
        row.sale &&
        !row.stale &&
        !row.upcoming &&
        stores.has(row.store) &&
        canFeature(row, day),
    ),
  );
  const byCategory = new Map();
  const byShop = new Map();
  for (const i of valid) {
    if (!byShop.has(i.store)) byShop.set(i.store, [[], [], []]);
    const bucket =
      i.fromPrice || i.sizeConflict || i.variableWeight ? 2 : i.image ? 0 : 1;
    byShop.get(i.store)[bucket].push(i);
    const kind = category(i.kind);
    if (bucket || !groups.has(kind) || !Number.isFinite(rate(i))) continue;
    if (!byCategory.has(kind)) byCategory.set(kind, new Map());
    const perShop = byCategory.get(kind);
    const current = perShop.get(i.store);
    if (!current || preferred(i, current) < 0) perShop.set(i.store, i);
  }
  const picked = new Set(),
    counts = new Map();
  for (const k of categories) {
    const options = byCategory.get(k);
    if (!options) continue;
    const candidate = [...options.values()].sort(
      (a, b) =>
        (counts.get(a.store) || 0) - (counts.get(b.store) || 0) ||
        preferred(a, b),
    )[0];
    picked.add(candidate);
    counts.set(candidate.store, (counts.get(candidate.store) || 0) + 1);
  }
  // Round robin also keeps large catalogues from filling every subsequent page.
  for (let bucket = 0; bucket < 3; bucket++) {
    let shops = [...byShop.values()]
      .map((q) => q[bucket])
      .filter((q) => q.length);
    for (let n = 0; shops.length; n++) {
      for (const rows of shops) picked.add(rows[n]);
      shops = shops.filter((rows) => n + 1 < rows.length);
    }
  }
  return [...picked];
}

export function dealBadge(i, day) {
  if (!i.sale || i.stale || i.upcoming || i.fromPrice) return "";
  if (i.ends === day) return "Ends today";
  if (i.flyer || i.groupOffer || i.sizeConflict || i.variableWeight || i.bundle)
    return "";
  const points = recentChanges(i, day, 365);
  if (!points.some((p) => Date.parse(day) - Date.parse(p.day) < 90 * 86400000))
    return "";
  const indication = gauge(points, i.price);
  return indication?.level === "low" ? indication.label : "";
}

// A normal price at another shop is useful evidence even in offers-only mode.
function comparable(row, stores, filters, day) {
  return (
    stores.has(row.store) &&
    eligible(row, filters) &&
    canFeature(row, day) &&
    specific(row) &&
    !row.upcoming &&
    !row.stale &&
    !row.preorder &&
    row.qty > 0 &&
    row.price > 0 &&
    (!row.starts || row.starts <= day) &&
    (!row.ends || row.ends >= day)
  );
}

function singleCode(row) {
  const codes = new Set(
    row.codes.filter((c) => !row.localCodes?.includes(c)).map(codeKey),
  );
  return codes.size === 1 ? [...codes][0] : null;
}

// One low per observed day across selected shops. A 90-day badge requires
// evidence beyond the last month. Never extrapolate missing days.
function priorPrices(rows, day, end) {
  const lows = new Map();
  function record(d, p) {
    if (d >= end - 90 && d < end && p > 0)
      lows.set(d, Math.min(p, lows.get(d) ?? Infinity));
  }
  for (const row of rows) {
    if (row.flyer) continue;
    for (const [a, b, p] of row.dailyRuns || [])
      for (let d = Math.max(a, end - 90); d <= Math.min(b, end - 1); d++)
        record(d, p);
    for (const point of recentChanges(row, day, 91))
      record(Date.parse(point.day) / 86400000, point.p);
  }
  return lows;
}

export function bestOffers(items, byCode, stores, settings, day) {
  if (stores.size < 2) return new Map();
  const filters = { ...settings, onlyOffers: false };
  const end = Date.parse(day) / 86400000;
  const ranked = [],
    seen = new Set();
  for (const item of items) {
    if (!item.sale || !comparable(item, stores, filters, day)) continue;
    const code = singleCode(item);
    if (!code || seen.has(code)) continue;
    seen.add(code);
    const matches = (byCode.get(code) || []).filter((row) =>
      comparable(row, stores, filters, day),
    );
    if (!matches.every((r) => singleCode(r) === code && codeMatch(item, r)))
      continue;
    const shops = new Map();
    for (const row of matches) {
      const old = shops.get(row.store);
      if (
        !old ||
        row.price < old.price ||
        (row.price === old.price && row.sale && !old.sale)
      )
        shops.set(row.store, row);
    }
    const [winner, other] = [...shops.values()].sort(
      (a, b) => a.price - b.price,
    );
    if (!winner?.sale || !other || winner.price >= other.price) continue;
    const lows = priorPrices(matches, day, end);
    const recent = [...lows].filter(([d]) => d >= end - 30).map(([, p]) => p);
    const prices = [...lows.values()].sort((a, b) => a - b);
    if (prices.length < 3 || !recent.length) continue;
    const comparisonDays = prices.length > recent.length ? 90 : 30;
    const days =
      comparisonDays === 90 && winner.price <= prices[0]
        ? 90
        : recent.length >= 3 && winner.price <= Math.min(...recent)
          ? 30
          : 0;
    const mid = Math.floor(prices.length / 2);
    const median =
      prices.length % 2 ? prices[mid] : (prices[mid] + prices[mid - 1]) / 2;
    if (!days || winner.price >= median) continue;
    // Include prices where today's saving would have been at most 10%.
    // Show an actual observed price, falling back to the closest prior low.
    const threshold =
      prices.findLast((p) => 9 * p <= 10 * winner.price) ?? prices[0];
    const gap = 1 - winner.price / other.price;
    const discount = 1 - winner.price / median;
    const score = 0.6 * discount + 0.4 * gap + (days === 90 ? 0.1 : 0);
    ranked.push([
      winner,
      {
        score,
        days,
        median,
        other: other.price,
        count: shops.size,
        comparisonDays,
        timeline: Array.from({ length: comparisonDays }, (_, index) => {
          const price = lows.get(end - comparisonDays + index);
          return price == null ? null : price <= threshold;
        }),
        threshold,
        lowDates: prices.filter((p) => p <= threshold).length,
        observedDates: prices.length,
        priorLow: prices[0],
        changeFromLow: winner.price - prices[0],
      },
    ]);
  }
  ranked.sort(
    ([a, x], [b, y]) => y.score - x.score || a.id.localeCompare(b.id),
  );
  return new Map(ranked);
}
