import { channel, displayOffers } from "./filters.js";
import { codeKey } from "./search.js";

// Only combine hits already in this result set, at the same metric size,
// with exactly one unrestricted code and one current price per shop.
export function groupPacks(rows) {
  const buckets = new Map();
  for (const row of rows) {
    if (
      !row.qty ||
      row.stale ||
      row.sizeConflict ||
      row.strengthConflict ||
      row.variantConflict ||
      row.upcoming ||
      row.fromPrice ||
      row.variableWeight ||
      row.groupOffer ||
      row.variants ||
      row.machineRead ||
      row.member
    )
      continue;
    const codes = new Set(
      row.codes.filter((c) => !row.localCodes?.includes(c)).map(codeKey),
    );
    if (codes.size !== 1) continue;
    const key = [...codes][0] + "|" + row.qty + "|" + row.unit;
    if (!buckets.has(key)) buckets.set(key, []);
    buckets.get(key).push(row);
  }
  const representatives = new Map();
  const counts = new Map();
  for (const group of buckets.values()) {
    if (
      group.length < 2 ||
      new Set(group.map((row) => row.store)).size !== group.length
    )
      continue;
    if (
      new Set(group.map((row) => row.pieces || row.packCount || null)).size >
        1 ||
      new Set(group.map((row) => row.container).filter(Boolean)).size > 1
    )
      continue;
    const first = group[0];
    const lowest = group.reduce((a, b) =>
      b.price < a.price ||
      (a.price === b.price && channel(a) === "online" && channel(b) === "store")
        ? b
        : a,
    );
    representatives.set(first.id, lowest);
    for (const row of group) counts.set(row.id, group.length);
  }
  return {
    counts,
    rows: counts.size
      ? rows
          .filter((r) => !counts.has(r.id) || representatives.has(r.id))
          .map((row) => representatives.get(row.id) || row)
      : rows,
  };
}

export function upcomingComparisons({ same, related }, exact) {
  const rows = exact ? [...same] : [...same, ...related];
  return rows.sort(
    (a, b) => a.starts.localeCompare(b.starts) || a.price - b.price,
  );
}

// The list is already ordered by freshness and price. Keep the best lead
// at every shop, plus every confirmed match, even in the collapsed view.
export function comparisonPreview(rows, confirmed) {
  const seen = new Set(),
    exact = new Set(confirmed);
  return rows.filter((row) => {
    const first = !seen.has(row.store);
    seen.add(row.store);
    return first || exact.has(row);
  });
}

// A related listing is a browsing suggestion, never a silent substitution.
export function labelFamily(item) {
  if (item.family) return item.family;
  const text = item.key;
  if (!text) return "";
  if (
    /\bpepsi\s*max\b/.test(text) &&
    !/sodastream|soda mix|sirup|koncentrat/.test(text)
  ) {
    const flavour = text.match(
      /lime|lemon|mango|cherry|kirsebær|strawberries|cream soda/,
    );
    return "pepsi max" + (flavour ? " " + flavour[0] : "");
  }
  if (
    /monster/.test(text) &&
    /ultra white|white ultra/.test(text) &&
    !/mega/.test(text)
  )
    return "monster ultra white";
  return "";
}

export function sharedBarcode(a, b) {
  return a.codes.some(
    (c) =>
      !a.localCodes?.includes(c) &&
      b.codes.some(
        (d) =>
          !b.localCodes?.includes(d) &&
          c.padStart(14, "0") === d.padStart(14, "0"),
      ),
  );
}
export function codeMatch(a, b) {
  return (
    !a.sizeConflict &&
    !b.sizeConflict &&
    !a.strengthConflict &&
    !a.variantConflict &&
    !b.strengthConflict &&
    !b.variantConflict &&
    (!a.container || !b.container || a.container === b.container) &&
    sharedBarcode(a, b) &&
    (!a.qty || !b.qty || (a.qty === b.qty && a.unit === b.unit)) &&
    (!a.pieces || !b.pieces || a.pieces === b.pieces) &&
    (a.kind !== "egg" ||
      b.kind !== "egg" ||
      !a.packCount ||
      !b.packCount ||
      a.packCount === b.packCount)
  );
}

// Keep promising shelf prices visible even in the barcode-only tab, as
// separate leads. Never use a suggested code to price the exact basket.
export function lowerPriceLeads(item, matches) {
  const leads = [];
  for (const observed of [item, ...matches.same]) {
    const codes = new Set(
      observed.codes
        .filter((code) => !observed.localCodes?.includes(code))
        .map(codeKey),
    );
    if (
      codes.size !== 1 ||
      observed.upcoming ||
      observed.stale ||
      observed.sizeConflict ||
      observed.strengthConflict ||
      observed.variantConflict ||
      !observed.qty
    )
      continue;
    const offer = matches.related.find(
      (row) =>
        row.store === observed.store &&
        channel(row) === channel(observed) &&
        !!row.member === !!observed.member &&
        !row.codes.length &&
        !row.groupOffer &&
        !row.variants &&
        !row.variableWeight &&
        !row.machineRead &&
        row.possibleCodes?.length === 1 &&
        codes.has(codeKey(row.possibleCodes[0])) &&
        !row.stale &&
        row.sourceDay >= observed.sourceDay &&
        row.price < observed.price &&
        row.qty === observed.qty &&
        row.unit === observed.unit &&
        (row.pieces || row.packCount || 1) ===
          (observed.pieces || observed.packCount || 1),
    );
    if (offer) leads.push({ observed, offer });
  }
  return leads.sort((a, b) => a.offer.price - b.offer.price);
}

const freshness = (a, b) => Number(!!a.stale) - Number(!!b.stale);
export const priceOrder = (a, b) => freshness(a, b) || a.price - b.price;

export function alternatives(item, items, stores) {
  const same = [],
    conflicts = [],
    packs = [],
    related = [];
  const group = labelFamily(item);
  const key = item.key;
  const selectedStores = new Set(stores);
  for (const other of items) {
    if (
      other.fromPrice ||
      other.id === item.id ||
      !selectedStores.has(other.store)
    )
      continue;
    if (codeMatch(item, other)) {
      same.push(other);
      continue;
    }
    if (sharedBarcode(item, other)) {
      conflicts.push(other);
      continue;
    }
    if (
      item.sizeConflict ||
      other.sizeConflict ||
      item.strengthConflict ||
      item.variantConflict ||
      other.strengthConflict ||
      other.variantConflict
    )
      continue;
    const inferred =
      item.possibleCodes?.some((c) => other.codes.includes(c)) ||
      other.possibleCodes?.some((c) => item.codes.includes(c));
    if (
      !inferred &&
      (group ? group !== labelFamily(other) : !key || key !== other.key)
    )
      continue;
    if (!other.qty || !item.qty || item.unit !== other.unit) continue;
    if (other.qty === item.qty) related.push(other);
    else packs.push(other);
  }
  same.sort(priceOrder);
  related.sort(priceOrder);
  packs.sort((a, b) => freshness(a, b) || a.price / a.qty - b.price / b.qty);
  return {
    same,
    conflicts: conflicts.sort(
      (a, b) => a.store.localeCompare(b.store) || a.id.localeCompare(b.id),
    ),
    related: displayOffers([item, ...same, ...related]).filter((row) =>
      related.includes(row),
    ),
    packs: displayOffers(packs),
  };
}
