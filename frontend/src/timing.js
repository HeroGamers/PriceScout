import { codeKey, cost } from "./search.js";
import { channel, eligible } from "./filters.js";
import { codeMatch } from "./comparison.js";
import { onDay } from "./calendar.js";

export function specific(item) {
  return (
    !!item &&
    !item.sizeConflict &&
    !item.strengthConflict &&
    !item.variantConflict &&
    !item.fromPrice &&
    !item.variableWeight &&
    !item.variants &&
    !item.groupOffer &&
    !item.machineRead
  );
}
function quote(row, packs, fees = {}) {
  if (
    !Number.isInteger(packs) ||
    packs < 1 ||
    packs > 999 ||
    !specific(row) ||
    row.stale ||
    (row.limit && packs > row.limit && !row.over)
  )
    return null;
  const fee = fees[row.store] || 0;
  const subtotal = cost(row, packs);
  const total = subtotal + fee;
  if (!Number.isSafeInteger(total) || total <= 0) return null;
  return {
    row,
    subtotal,
    fee,
    total,
    packs,
    deposit: row.deposit == null ? null : row.deposit * packs,
    above: Math.max(0, packs - (row.limit || packs)),
  };
}

export function scheduled(row, packs, day, fees = {}) {
  if (!specific(row) || row.stale || row.upcoming) return [];
  const starts = new Set(
    (row.future || [])
      .filter((f) => f.day > day && f.terms && Object.keys(f.terms).length)
      .map((f) => f.day),
  );
  const result = [];
  for (const start of starts) {
    const next = onDay(row, start);
    if (!next?.scheduled || next.starts !== start) continue;
    const offer = quote(next, packs, fees);
    if (offer) result.push(offer);
  }
  return result.sort((a, b) => a.row.starts.localeCompare(b.row.starts));
}

// Only a cap or a bundle can beat the cheapest constant unit price.
// Check every split that might help. The anchor and both sellers must
// share one unrestricted barcode, including on multi-code listings.
function twoStores(anchor, rows, packs, fees, single) {
  const variable = (r) => r.bundle || (r.limit && r.limit < packs);
  if (
    !Number.isInteger(packs) ||
    packs < 2 ||
    packs > 999 ||
    rows.length < 2 ||
    !rows.some(variable)
  )
    return null;
  const keys = (r) =>
    new Set(r.codes.filter((c) => !r.localCodes?.includes(c)).map(codeKey));
  const codes = [...keys(anchor)];
  if (!codes.length) return null;
  const sorted = rows
    .slice()
    .sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  const options = new Map();
  function costs(row) {
    if (!options.has(row))
      options.set(
        row,
        Array.from({ length: packs - 1 }, (_, i) =>
          row.limit && i + 1 > row.limit && !row.over ? null : cost(row, i + 1),
        ),
      );
    return options.get(row);
  }
  let best = null;
  for (let i = 0; i < sorted.length - 1; i++) {
    const a = sorted[i],
      left = keys(a);
    for (let j = i + 1; j < sorted.length; j++) {
      const b = sorted[j];
      if (
        a.store === b.store ||
        (!variable(a) && !variable(b)) ||
        !codeMatch(a, b)
      )
        continue;
      const right = keys(b);
      if (!codes.some((c) => left.has(c) && right.has(c))) continue;
      const x = costs(a),
        y = costs(b);
      const fee = (fees[a.store] || 0) + (fees[b.store] || 0);
      // Lower tie scores prefer fewer member prices, then fewer online sellers.
      // Iterating IDs in order, and counts descending, settles remaining ties.
      const tie =
        3 * (Number(!!a.member) + Number(!!b.member)) +
        Number(channel(a) === "online") +
        Number(channel(b) === "online");
      for (let n = packs - 1; n > 0; n--) {
        const ax = x[n - 1],
          by = y[packs - n - 1];
        if (!(ax > 0 && by > 0)) continue;
        const total = ax + by + fee;
        if (single != null && total >= single) continue;
        if (
          !best ||
          total < best.total ||
          (total === best.total && tie < best.tie)
        )
          best = { a, b, n, total, fee, tie };
      }
    }
  }
  if (!best) return null;
  const { a, b, n, total, fee } = best;
  const lines = [quote(a, n, fees), quote(b, packs - n, fees)].sort(
    (x, y) => y.packs - x.packs,
  );
  return {
    lines,
    total,
    fee,
    subtotal: total - fee,
    savings: single == null ? null : single - total,
    deposit: lines.some((q) => q.deposit == null)
      ? null
      : lines[0].deposit + lines[1].deposit,
  };
}

function rank(a, b) {
  return (
    a.total - b.total ||
    Number(!!a.row.member) - Number(!!b.row.member) ||
    Number(channel(a.row) === "online") - Number(channel(b.row) === "online") ||
    (a.row.id < b.row.id ? -1 : a.row.id > b.row.id ? 1 : 0)
  );
}

// A dated saving must beat the best eligible price today. Never project a
// sale interval or infer a shared package from a name and a similar size.
export function quantityPrices(
  anchor,
  same,
  future,
  packs,
  day,
  sellers,
  settings,
  fees = {},
) {
  const active = [],
    now = [],
    announced = [];
  if (specific(anchor)) {
    for (const row of new Set([anchor, ...same, ...future])) {
      if (
        (row.id !== anchor.id && !codeMatch(row, anchor)) ||
        !sellers.has(row.store) ||
        !eligible(row, settings) ||
        row.stale ||
        !specific(row)
      )
        continue;
      const offer = quote(row, packs, fees);
      if (row.upcoming) {
        if (offer && row.starts > day) announced.push(offer);
      } else {
        active.push(row);
        if (offer) now.push(offer);
        for (const next of scheduled(row, packs, day, fees)) {
          if (eligible(next.row, settings)) announced.push(next);
        }
      }
    }
  }
  now.sort(rank);
  announced.sort(
    (a, b) => a.row.starts.localeCompare(b.row.starts) || rank(a, b),
  );
  const split = twoStores(anchor, active, packs, fees, now[0]?.total);
  const best = split?.total ?? now[0]?.total;
  const firstLower =
    best != null ? announced.find((p) => p.total < best) : null;
  return { now, announced, split, firstLower };
}

// Compare pinned quantities at the same shops, including their fees once.
// A regular shelf price with no end date cannot guarantee tomorrow's total.
export function datedBaskets(lines, cart, done, day, fees, missing, settings) {
  const remaining = lines.filter((row) => !done.includes(row.id));
  const pending = missing.filter((id) => !done.includes(id)).length;
  const dates = new Set();
  for (const row of remaining) {
    for (const next of scheduled(row, cart[row.id], day))
      dates.add(next.row.starts);
    if (
      row.ends &&
      row.ends >= day &&
      Date.parse(row.ends) - Date.parse(day) < 14 * 86400000
    )
      dates.add(
        new Date(Date.parse(row.ends) + 86400000).toISOString().slice(0, 10),
      );
  }
  const groups = [];
  const filters = { ...settings, onlyOffers: false };
  for (const date of [...dates].sort()) {
    const changes = [],
      expired = [],
      shops = new Set();
    let delta = 0,
      subtotal = 0,
      unknown = pending,
      deposit = 0;
    for (const row of remaining) {
      const packs = cart[row.id];
      const current = quote(row, packs);
      const then = onDay(row, date);
      const valid =
        then &&
        !then.upcoming &&
        ((then.scheduled && then.starts === date) ||
          (then.ends && then.ends < "2099" && then.ends >= date));
      const next = valid && eligible(then, filters) && quote(then, packs);
      if (!current || !next) {
        unknown++;
        if (row.ends && row.ends < date) expired.push(row);
        continue;
      }
      shops.add(row.store);
      subtotal += next.total;
      deposit += next.deposit || 0;
      if (next.total !== current.total) {
        changes.push({ current, next });
        delta += next.total - current.total;
      }
    }
    const fee = [...shops].reduce((n, s) => n + (fees[s] || 0), 0);
    if (
      changes.length ||
      expired.some((r) => Date.parse(r.ends) + 86400000 === Date.parse(date))
    )
      groups.push({
        day: date,
        changes,
        expired,
        unknown,
        delta,
        fee,
        deposit,
        total: unknown ? null : subtotal + fee,
      });
  }
  return groups;
}
