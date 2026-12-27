import { codeKey, querySpec, searchKey } from "./search.js";
import { channel, eligible } from "./filters.js";
import soft from "../../shared/dk-softdrinks.json" with { type: "json" };

const parents = new Map();
for (const [group, kinds] of Object.entries(soft.groups))
  for (const kind of kinds) if (kind !== group) append(parents, kind, group);

// Secondary indexes narrow the candidate set. The normal matching functions
// still validate package, variant, store, region and membership on every hit.
function append(map, key, item) {
  const values = map.get(key);
  if (values) values.push(item);
  else map.set(key, [item]);
}
export function registers() {
  return {
    byId: Object.create(null),
    byCode: new Map(),
    possible: new Map(),
    kinds: new Map(),
    families: new Map(),
    coverage: {},
    channels: { store: {}, online: {} },
  };
}
export function addRow(t, item) {
  item.key ??= searchKey(item);
  t.byId[item.id] = item;
  t.coverage[item.store] = (t.coverage[item.store] || 0) + 1;
  const counts = t.channels[channel(item)];
  counts[item.store] = (counts[item.store] || 0) + 1;
  for (const c of item.codes) append(t.byCode, codeKey(c), item);
  for (const c of item.possibleCodes || [])
    append(t.possible, codeKey(c), item);
  if (item.kind) append(t.kinds, item.kind, item);
  for (const group of parents.get(item.kind) || [])
    append(t.kinds, group, item);
  if (item.kind === "asparagus-tips") append(t.kinds, "asparagus", item);
  if (item.family) append(t.families, item.family, item);
}
export function searchPool(t, full, query, settings) {
  const { q, barcode, kind } = querySpec(query);
  if (barcode) {
    const key = codeKey(q);
    const potential = [
      ...(t.byCode.get(key) || []),
      ...(t.possible.get(key) || []),
    ];
    return [...new Set(potential)].filter((row) => eligible(row, settings));
  }
  if (!kind || !t.kinds.size) return full;
  return (t.kinds.get(kind) || []).filter((row) => eligible(row, settings));
}
// A scan establishes an identity in the catalogue. A named option on a flyer
// is a separate lead, even when the advertised pack and variant both match.
export function barcodeFlyers(t, raw, settings, stores) {
  if (!raw) return [];
  const code = codeKey(raw);
  const known = (t.byCode.get(code) || []).filter((r) => {
    if (
      r.upcoming ||
      !r.family ||
      !r.pieces ||
      !r.qty ||
      r.sizeConflict ||
      r.strengthConflict ||
      r.variantConflict ||
      r.groupOffer ||
      r.variants
    )
      return false;
    const codes = new Set(
      r.codes.filter((c) => !r.localCodes?.includes(c)).map(codeKey),
    );
    return codes.size === 1 && codes.has(code);
  });
  const agrees = (a, b) =>
    a.family === b.family &&
    a.unit === b.unit &&
    a.qty === b.qty &&
    a.pieces === b.pieces;
  const first = known[0];
  if (!first || !known.every((r) => agrees(r, first))) return [];
  return (t.families.get(first.family) || [])
    .filter(
      (r) =>
        r.flyer &&
        (r.listedVariant || r.picturedVariant) &&
        !r.upcoming &&
        !r.stale &&
        eligible(r, settings) &&
        stores.has(r.store) &&
        agrees(r, first) &&
        known.every((i) => !i.container || i.container === r.container),
    )
    .sort((a, b) => a.price - b.price);
}
export function comparisonPool(t, full, item, settings) {
  // An untagged label may have an exact duplicate under a different store ID.
  // Keep the full label fallback for both legacy snapshots and such products.
  if (!item.family) return full;
  const potential = new Set(t.families.get(item.family) || []);
  for (const c of item.codes) {
    for (const other of t.byCode.get(codeKey(c)) || []) potential.add(other);
    for (const other of t.possible.get(codeKey(c)) || []) potential.add(other);
  }
  for (const c of item.possibleCodes || []) {
    for (const other of t.byCode.get(codeKey(c)) || []) potential.add(other);
  }
  return [...potential].filter((row) => eligible(row, settings));
}
