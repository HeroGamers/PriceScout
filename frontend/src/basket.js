import { codeKey, cost } from "./search.js";
import { codeMatch } from "./comparison.js";
import { eligible } from "./filters.js";
import { recentChanges } from "./history.js";
import { specific } from "./timing.js";

function equivalents(item, byCode) {
  const options = new Set([item]);
  for (const code of item.codes) {
    const rows = byCode.get(codeKey(code)) || byCode.get(code) || [];
    for (const row of rows) if (codeMatch(item, row)) options.add(row);
  }
  return [...options];
}
function accept(row, stores, settings) {
  return (
    stores.includes(row.store) &&
    !row.upcoming &&
    !row.stale &&
    !row.fromPrice &&
    eligible(row, {
      channel: "all",
      member: false,
      ...settings,
      onlyOffers: false,
    })
  );
}
export function unavailable(i, n, area = "") {
  if (i?.area && i.area !== area) return "Uden for valgt område";
  if (!i || i.upcoming) return "Ingen aktuel pris";
  if (i.stale) return "Ældre pris";
  if (i.variantConflict) return "Tjek variant";
  if (i.strengthConflict) return "Tjek alkoholindhold";
  if (i.fromPrice || i.variableWeight) return "Usikker pris";
  if (i.limit && n > i.limit && !i.over) return "Maks. " + i.limit + " stk.";
  return "";
}
export function listingKeys(i) {
  return [i.id, ...i.codes.map((code) => i.store + ":" + codeKey(code))];
}
// Two evidence feeds can name the very same item at one seller. Their
// quantity limits and discounts cannot safely be combined.
export function listingReservations(cart, index) {
  const owners = new Map();
  for (const id of Object.keys(cart)) {
    if (!Object.hasOwn(index, id)) continue;
    for (const key of listingKeys(index[id])) {
      owners.set(key, owners.has(key) && owners.get(key) !== id ? null : id);
    }
  }
  return owners;
}

export function repeatsListing(row, owners) {
  return listingKeys(row).some(
    (key) => owners.has(key) && owners.get(key) !== row.id,
  );
}
export function validFees(values, retailers) {
  return Object.fromEntries(
    Object.entries(values || {}).filter(
      ([seller, n]) =>
        Object.hasOwn(retailers, seller) &&
        Number.isSafeInteger(n) &&
        n > 0 &&
        n <= 9999999,
    ),
  );
}
export function feeTotal(fees, sellers) {
  let total = 0;
  for (const id of new Set(sellers)) total += fees[id] || 0;
  return total;
}
export function additionalFees(fees, lines) {
  const remaining = { ...fees };
  for (const row of lines) delete remaining[row.store];
  return remaining;
}
function sumPlan(prices, selection, kind, fees, blocked = null) {
  const rows = [];
  const used = new Set();
  for (const offers of prices) {
    let best;
    for (const [key, candidate] of offers) {
      if (blocked?.has(key) || (selection && !selection.includes(key)))
        continue;
      if (!best || candidate.price < best.price) best = candidate;
    }
    if (!best) return null;
    // Never spend one seller's promotion twice under two search labels.
    const keys = listingKeys(best.row);
    if (keys.some((key) => used.has(key))) return null;
    for (const key of keys) used.add(key);
    rows.push(best);
  }
  const sellers = [...new Set(rows.map((r) => r.row.store))];
  const subtotal = rows.reduce((s, r) => s + r.price, 0);
  const fee = feeTotal(fees, sellers);
  return {
    kind,
    store: kind === "single" ? sellers[0] : null,
    sellers,
    rows,
    subtotal,
    fee,
    total: subtotal + fee,
    deposit: rows.reduce((s, r) => s + (r.row.deposit || 0) * r.n, 0),
  };
}
// A cheaper plan has to drop at least one of the currently charged shops.
// As on the API, stop at 256 possible allocations on very large comparisons.
function splitPlan(prices, fees) {
  const queue = [new Set()];
  const seen = new Set();
  let best;
  let limited = false;
  for (let cursor = 0; cursor < queue.length; cursor++) {
    if (cursor >= 256) {
      limited = true;
      break;
    }
    const excluded = queue[cursor];
    const plan = sumPlan(prices, null, "split", fees, excluded);
    if (!plan) {
      if (
        prices.every((offers) =>
          [...offers.keys()].some((s) => !excluded.has(s)),
        )
      )
        limited = true;
      continue;
    }
    if (
      !best ||
      plan.total < best.total ||
      (plan.total === best.total && plan.sellers.length < best.sellers.length)
    )
      best = plan;
    if (plan.subtotal >= best.total) continue;
    for (const seller of plan.sellers.filter((s) => fees[s]).sort()) {
      const skip = new Set([...excluded, seller]);
      const key = [...skip].sort().join("|");
      if (seen.has(key)) continue;
      seen.add(key);
      queue.push(skip);
    }
  }
  return { split: best, limited };
}
// Compare only positively linked sizes. Merge duplicate lines before applying
// limits. Checked purchases are fixed to their chosen listing.
export function baskets(
  lines,
  cart,
  stores,
  byCode,
  settings = {},
  done = [],
  fees = {},
) {
  if (!lines.length) return [];
  const groups = [];
  for (const line of lines) {
    const group = groups.find((g) => g.rows.every((i) => codeMatch(line, i)));
    if (group) {
      if (group.rows.some((i) => done.includes(i.id)) || done.includes(line.id))
        return [];
      group.rows.push(line);
      group.n += cart[line.id];
    } else groups.push({ rows: [line], n: cart[line.id] });
  }
  const prices = [];
  for (const group of groups) {
    const base = group.rows[0];
    const options = done.includes(base.id) ? [base] : equivalents(base, byCode);
    const offers = new Map();
    for (const row of options) {
      if (
        !accept(row, stores, settings) ||
        (row.limit && !row.over && group.n > row.limit)
      )
        continue;
      if (!group.rows.every((i) => row === i || codeMatch(i, row))) continue;
      const price = cost(row, group.n);
      if (!offers.has(row.store) || price < offers.get(row.store).price)
        offers.set(row.store, { row, price, n: group.n });
    }
    if (!offers.size) return [];
    prices.push(offers);
  }
  return pricePlans(prices, stores, fees);
}

export function pricePlans(prices, stores, fees = {}) {
  if (!prices.length || prices.some((offers) => !offers.size)) return [];
  const { split, limited } = splitPlan(prices, fees);
  const plans = split ? [split] : [];
  for (const store of stores) {
    const plan = sumPlan(prices, [store], "single", fees);
    if (plan) plans.push(plan);
  }
  if (!split || split.sellers.length > 2) {
    let best;
    for (let a = 0; a < stores.length; a++) {
      for (let b = a + 1; b < stores.length; b++) {
        const pair = sumPlan(prices, [stores[a], stores[b]], "pair", fees);
        if (pair?.sellers.length === 2 && (!best || pair.total < best.total))
          best = pair;
      }
    }
    if (best) plans.push(best);
  }
  if (limited) for (const plan of plans) plan.limited = true;
  return plans.sort((a, b) => a.total - b.total);
}
// If the same allocation is both the split and a single-store quote, prefer
// the shop's name. Keep the underlying comparison options available to callers.
export function distinctPlans(plans) {
  const seen = new Set();
  return plans
    .sort(
      (a, b) =>
        a.total - b.total ||
        a.sellers.length - b.sellers.length ||
        Number(a.kind === "split") - Number(b.kind === "split"),
    )
    .filter((plan) => {
      const key = plan.rows.map((r) => r.row.id).join("|");
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
}
export function cartFor(plan) {
  return Object.fromEntries(plan.rows.map((r) => [r.row.id, r.n]));
}
// Observations only. Multiple stores with the same verified pack may have
// changed on different days. Never carry a price forward across a gap.
function pointsFor(item, packs, day, days, across) {
  const points = new Map();
  if (!specific(item) || item.flyer) return points;
  const rows = across
    ? equivalents(item, across.byCode).filter((row) =>
        accept(row, across.stores, across.settings),
      )
    : [item];
  for (const row of rows) {
    if (!specific(row) || row.stale || row.flyer || row.upcoming) continue;
    for (const { day: stamp, p } of recentChanges(row, day, days)) {
      if (!(p > 0)) continue;
      const prev = points.get(stamp);
      if (
        prev &&
        (prev.price < p ||
          (prev.price === p &&
            (prev.row.id === item.id ||
              (row.id !== item.id && prev.row.id <= row.id))))
      )
        continue;
      points.set(stamp, {
        row,
        current: item,
        day: stamp,
        price: p,
        packs,
        total: p * packs,
      });
    }
  }
  return points;
}
export function basketHistory(lines, cart, day, days, across = null) {
  const observations = lines.map((row) =>
    pointsFor(row, cart[row.id], day, days, across),
  );
  const missing = lines.filter((_, i) => !observations[i].size);
  if (!lines.length || missing.length)
    return { missing, independent: null, common: null, sharedDays: 0 };
  const lows = observations.map(
    (points) =>
      [...points.values()].sort(
        (a, b) => a.total - b.total || b.day.localeCompare(a.day),
      )[0],
  );
  const sum = (entries) => entries.reduce((n, x) => n + x.total, 0);
  const independent = { lines: lows, total: sum(lows) };
  let common = null,
    sharedDays = 0;
  for (const stamp of observations[0].keys()) {
    if (!observations.every((points) => points.has(stamp))) continue;
    sharedDays++;
    const entries = observations.map((points) => points.get(stamp));
    const total = sum(entries);
    if (
      !common ||
      total < common.total ||
      (total === common.total && stamp > common.day)
    )
      common = { day: stamp, lines: entries, total };
  }
  return { missing, independent, common, sharedDays };
}
export function historicLow(lines, cart, day, days, across = null) {
  return (
    basketHistory(lines, cart, day, days, across).independent?.total ?? null
  );
}
