import {
  additionalFees,
  basketLines,
  distinctPlans,
  listingKeys,
  pricePlans,
  unavailable,
} from "./basket.js";
import { eligible } from "./filters.js";
import { cost, lineTitle, matchesVariant, norm } from "./search.js";

// Suggestions are leads for a shopper to approve, never identity evidence.
// Keep the measured pack, variant and whole words (e.g. saltet ≠ usaltet).
function similarPack(item, other) {
  if (
    !item.kind ||
    item.kind !== other.kind ||
    item.sizeConflict ||
    other.sizeConflict ||
    item.variantConflict ||
    item.strengthConflict ||
    item.variants ||
    other.variants ||
    other.barcodeListing ||
    (other.machineRead && !other.checkedRate && !other.bundle) ||
    (!item.qty && !(item.kind === "egg" && item.packCount)) ||
    item.qty !== other.qty ||
    item.unit !== other.unit
  )
    return false;
  for (const key of ["flavour", "form", "fatMax", "abv"]) {
    if ((item[key] ?? null) !== (other[key] ?? null)) return false;
  }
  if (
    (item.pieces || item.packCount || 1) !==
    (other.pieces || other.packCount || 1)
  )
    return false;
  if (item.container && other.container && item.container !== other.container)
    return false;
  const name = norm(other.name);
  const title = new Set(name.split(" "));
  const original = norm(item.name).split(" ");
  if (!matchesVariant(item.kind, original, name)) return false;
  for (const word of ["laktosefri", "glutenfri"]) {
    if (original.includes(word) !== title.has(word)) return false;
  }
  const organic = (name) =>
    /(?:^| )øko(?:logisk[et]?)?(?: |$)/.test(norm(name));
  if (organic(item.name) && !organic(other.name)) return false;
  if (item.family && item.family === other.family) return true;
  if (item.flavour) return false;
  if (item.kind === "beef" && item.fatMax) return true;
  const words = norm(
    lineTitle(item).replace(/\d+([.,]\d+)?\s*(kg|g|l|ml|cl)\b/gi, ""),
  )
    .split(" ")
    .filter(Boolean);
  return words.length > 0 && words.every((word) => title.has(word));
}

function suggestions(group, table, stores, settings, reserved) {
  const item = group.rows[0];
  const options = new Map();
  for (const row of table.kinds.get(item.kind) || []) {
    if (
      group.offers.has(row.store) ||
      !stores.has(row.store) ||
      !eligible(row, settings) ||
      unavailable(row, group.n, settings.area) ||
      !similarPack(item, row) ||
      listingKeys(row).some((key) => reserved.has(key))
    )
      continue;
    const choice = {
      row,
      n: group.n,
      price: cost(row, group.n),
      replaces: item,
    };
    if (!options.has(row.store)) options.set(row.store, []);
    options.get(row.store).push(choice);
  }
  for (const rows of options.values()) rows.sort((a, b) => a.price - b.price);
  return options;
}

// Only the unpurchased lines need a new stop. The original cart keeps the
// checked lines and their charges when a different plan is applied.
export function compareBasket(
  lines,
  cart,
  done,
  stores,
  table,
  settings,
  fees,
  swaps = {},
) {
  const bought = lines.filter((r) => done.includes(r.id));
  const pending = lines.filter((r) => !done.includes(r.id));
  const fixed = Object.fromEntries(bought.map((r) => [r.id, cart[r.id]]));
  const remainingFees = additionalFees(fees, bought);
  const groups = basketLines(pending, cart, stores, table.byCode, settings);
  const reserved = new Set(bought.flatMap(listingKeys));
  for (const group of groups) {
    for (const [store, { row }] of group.offers) {
      if (listingKeys(row).some((key) => reserved.has(key)))
        group.offers.delete(store);
    }
  }
  for (const group of groups) {
    for (const { row } of group.offers.values()) {
      for (const key of listingKeys(row)) reserved.add(key);
    }
  }
  const allowed = new Set(stores);
  for (const group of groups) {
    group.suggestions = suggestions(group, table, allowed, settings, reserved);
    // Revalidate the chosen listing against current filters, limits and size.
    for (const [store, options] of group.suggestions) {
      const id = swaps[group.rows[0].id]?.[store];
      const picked = options.find((c) => c.row.id === id);
      if (picked) group.offers.set(store, picked);
    }
  }
  const plans = distinctPlans(
    pricePlans(
      groups.map((g) => g.offers),
      stores,
      remainingFees,
    ),
  );
  const singles = new Map(
    plans.filter((p) => p.store).map((p) => [p.store, p]),
  );
  const coverage = stores
    .map((store) => {
      const matches = groups.filter((g) => g.offers.has(store)).length;
      const possible = groups.filter(
        (g) => !g.offers.has(store) && g.suggestions.has(store),
      ).length;
      return { store, matches, possible, plan: singles.get(store) };
    })
    .sort(
      (a, b) =>
        Number(!!b.plan) - Number(!!a.plan) ||
        (a.plan && b.plan ? a.plan.total - b.plan.total : 0) ||
        b.matches + b.possible - (a.matches + a.possible) ||
        b.matches - a.matches ||
        a.store.localeCompare(b.store),
    );
  const currentStore = pending.every((r) => r.store === pending[0].store)
    ? pending[0]?.store
    : null;
  return { groups, coverage, plans, fixed, currentStore, fees: remainingFees };
}
