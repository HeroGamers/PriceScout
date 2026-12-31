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
    })
  );
}
export function unavailable(i, n, area = "", translate = (s) => s) {
  if (i?.area && i.area !== area) return translate("Outside selected area");
  if (!i || i.upcoming) return translate("No current price");
  if (i.stale) return translate("Older price");
  if (i.variantConflict) return translate("Check variant");
  if (i.strengthConflict) return translate("Check alcohol content");
  if (i.fromPrice || i.variableWeight) return translate("Uncertain price");
  if (i.limit && n > i.limit && !i.over)
    return translate("Max. ") + i.limit + translate(" pcs.");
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
      if (blocked?.has(key) || (selection && !selection.has(key))) continue;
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
export function basketLines(
  lines,
  cart,
  stores,
  byCode,
  settings = {},
  done = [],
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
  for (const group of groups) {
    const base = group.rows[0];
    const options = done.includes(base.id) ? [base] : equivalents(base, byCode);
    const offers = new Map();
    for (const row of options) {
      if (
        !accept(row, stores, settings) ||
        unavailable(row, group.n, settings.area)
      )
        continue;
      if (!group.rows.every((i) => row === i || codeMatch(i, row))) continue;
      const price = cost(row, group.n);
      if (!offers.has(row.store) || price < offers.get(row.store).price)
        offers.set(row.store, { row, price, n: group.n });
    }
    // Keep unpriced lines so the shopper can see each store's gaps. Never
    // pass a partial selection to the price optimiser as a whole basket.
    group.offers = offers;
  }
  return groups;
}

export function baskets(
  lines,
  cart,
  stores,
  byCode,
  settings = {},
  done = [],
  fees = {},
) {
  const groups = basketLines(lines, cart, stores, byCode, settings, done);
  return pricePlans(
    groups.map((g) => g.offers),
    stores,
    fees,
  );
}

// Only enumerate sellers with a price for at least one line. A seller with
// the sole quote for any line has to be in every complete combination.
function* combinations(optional, selected, needed, start = 0) {
  if (!needed) {
    yield selected;
    return;
  }
  for (let i = start; i <= optional.length - needed; i++) {
    selected.add(optional[i]);
    yield* combinations(optional, selected, needed - 1, i + 1);
    selected.delete(optional[i]);
  }
}

// Score combinations using just the price matrix. Only build an allocation
// (including listing collision checks) for contenders. Fees for all selected
// shops are correct here because a plan using fewer stops was already tried.
function combinationTotal(selection, quotes, fees, size, ceiling) {
  const rows = [];
  let total = 0;
  for (const shop of selection) {
    rows.push(quotes.get(shop));
    total += fees[shop] || 0;
  }
  for (let i = 0; i < size; i++) {
    let price = Infinity;
    for (const row of rows) price = Math.min(row[i], price);
    total += price;
    if (total >= ceiling) break;
  }
  return total;
}

export function pricePlans(allPrices, stores, fees = {}) {
  const allowed = new Set(stores);
  const prices = allPrices.map(
    (offers) => new Map([...offers].filter(([s]) => allowed.has(s))),
  );
  if (!prices.length || prices.some((offers) => !offers.size)) return [];
  const { split, limited } = splitPlan(prices, fees);
  const plans = split ? [split] : [];
  const coverage = new Map();
  const required = new Set();
  for (const offers of prices) {
    for (const s of offers.keys()) {
      coverage.set(s, (coverage.get(s) || 0) + 1);
      if (offers.size === 1) required.add(s);
    }
  }
  let ceiling = Infinity;
  for (const store of allowed) {
    if (coverage.get(store) !== prices.length) continue;
    const plan = sumPlan(prices, new Set([store]), "single", fees);
    if (plan) {
      plans.push(plan);
      ceiling = Math.min(ceiling, plan.total);
    }
  }
  // A larger store allowance only matters if it makes the basket cheaper.
  // Always finish pairs. Bound extra work for long lists on a phone.
  const quotes = new Map(
    [...coverage.keys()].map((s) => [
      s,
      prices.map((offers) => offers.get(s)?.price ?? Infinity),
    ]),
  );
  const optional = [...coverage.keys()]
    .filter((s) => !required.has(s))
    .sort((a, b) => coverage.get(b) - coverage.get(a) || a.localeCompare(b));
  const max = Math.min(
    prices.length,
    coverage.size,
    split && !limited ? split.sellers.length - 1 : Infinity,
  );
  let budget = 20000;
  for (let count = Math.max(2, required.size); count <= max; count++) {
    if (split && !limited && ceiling <= split.total) break;
    let best;
    for (const selection of combinations(
      optional,
      required,
      count - required.size,
    )) {
      if (count > 2 && --budget < 0) break;
      if (
        combinationTotal(selection, quotes, fees, prices.length, ceiling) >=
        ceiling
      )
        continue;
      const plan = sumPlan(
        prices,
        selection,
        count === 2 ? "pair" : "multi",
        fees,
      );
      if (plan?.sellers.length === count) {
        best = plan;
        ceiling = plan.total;
      }
    }
    if (best) plans.push(best);
    if (budget < 0) break;
  }
  if (limited || budget < 0) for (const plan of plans) plan.limited = true;
  return plans.sort(
    (a, b) => a.total - b.total || a.sellers.length - b.sellers.length,
  );
}

// For each stop budget keep the cheapest complete plan. On a tie there is
// no reason to make the extra stop. Keep other single stores selectable.
export function storeChoices(plans, store = "") {
  const winners = [];
  let lowest = Infinity;
  for (const plan of plans.toSorted(
    (a, b) => a.sellers.length - b.sellers.length || a.total - b.total,
  )) {
    if (plan.total >= lowest) continue;
    winners.push(plan);
    lowest = plan.total;
  }
  const one = store
    ? plans.find((p) => p.store === store)
    : winners.find((p) => p.sellers.length === 1);
  const best = one && one.total === lowest ? one : winners.at(-1);
  const choices = [{ count: 1, plan: one }];
  if (best && best.sellers.length > 1) {
    const pair = winners.find((p) => p.sellers.length === 2);
    if (pair || winners[0].sellers.length > 2)
      choices.push({ count: 2, plan: pair });
    for (const plan of winners) {
      if (plan.sellers.length > 2)
        choices.push({ count: plan.sellers.length, plan });
    }
  } else if (best && best !== one) {
    // The chosen shop can cost more than another complete one-stop option.
    choices.push({ count: 1, plan: best });
  }
  // Keep the shortest complete trip visible even when two shops fall short.
  const shortest = choices.find((c) => c.plan)?.plan;
  return choices.map(({ count, plan }) => ({
    id: count === 1 && plan !== one ? "cheapest" : count,
    count,
    plan,
    best: !!plan && plan === best,
    extra: count > 2 && plan !== best && plan !== shortest,
    saving: one && plan && plan !== one ? one.total - plan.total : null,
  }));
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
