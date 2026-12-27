import { displayOffers } from "./filters.js";
import { rate, gauge } from "./search.js";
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

export function currentDeals(items, stores) {
  const valid = displayOffers(
    items.filter(
      (row) => row.sale && !row.stale && !row.upcoming && stores.has(row.store),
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
  if (i.ends === day) return "Slutter i dag";
  if (i.flyer || i.groupOffer || i.sizeConflict || i.variableWeight || i.bundle)
    return "";
  const points = recentChanges(i, day, 365);
  if (!points.some((p) => Date.parse(day) - Date.parse(p.day) < 90 * 86400000))
    return "";
  const indication = gauge(points, i.price);
  return indication?.level === "low" ? indication.label : "";
}
