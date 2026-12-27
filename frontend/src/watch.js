import { codeMatch, sharedBarcode } from "./comparison.js";
import { eligible } from "./filters.js";
import { codeKey, lineTitle, amount } from "./search.js";

export function desiredPrice(value) {
  const match = /^(\d{1,5})(?:[,.](\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const n = Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0"));
  return n || null;
}

// A saved reference is a local reminder. Never add its historic price to a
// quote. Only the live index can supply an actionable offer.
export function bookmark(item, stores, day) {
  return {
    id: item.id,
    title: lineTitle(item),
    seller: stores[item.store],
    size: amount(item),
    name: item.name,
    kind: item.kind,
    codes: item.codes.filter((c) => !item.localCodes?.includes(c)),
    qty: item.qty,
    unit: item.unit,
    pieces: item.pieces,
    packCount: item.packCount,
    sizeConflict: item.sizeConflict,
    strengthConflict: item.strengthConflict,
    variantConflict: item.variantConflict,
    price:
      item.stale ||
      item.fromPrice ||
      item.variableWeight ||
      item.variants ||
      item.upcoming
        ? null
        : item.price,
    day,
  };
}

function stillSame(before, current) {
  if (!current) return false;
  if (!before) return true;
  if (
    before.qty &&
    current.qty &&
    (before.qty !== current.qty || before.unit !== current.unit)
  )
    return false;
  if (before.pieces && current.pieces && before.pieces !== current.pieces)
    return false;
  if (
    before.packCount &&
    current.packCount &&
    before.packCount !== current.packCount
  )
    return false;
  if (before.codes.length && current.codes.length)
    return sharedBarcode(before, current);
  return before.name === current.name;
}

function trackable(item, stores, settings) {
  return (
    item &&
    stores.has(item.store) &&
    eligible(item, settings) &&
    !item.stale &&
    !item.sizeConflict &&
    !item.strengthConflict &&
    !item.variantConflict &&
    !item.fromPrice &&
    !item.variableWeight &&
    !item.variants &&
    !item.groupOffer &&
    Number.isInteger(item.price) &&
    item.price > 0
  );
}

export function savedPrices(
  ids,
  bookmarks,
  targets,
  index,
  byCode,
  later,
  stores,
  settings,
  day,
) {
  const selected = new Set(stores);
  return ids.map((id) => {
    const before = bookmarks[id];
    const item = stillSame(before, index[id]) ? index[id] : null;
    const ref = item || before;
    const target = targets[id] || null;
    const current = new Set(),
      future = [];
    if (
      ref &&
      !ref.sizeConflict &&
      !ref.strengthConflict &&
      !ref.variantConflict
    ) {
      if (item && !item.upcoming) current.add(item);
      for (const c of ref.codes) {
        for (const other of byCode.get(codeKey(c)) || [])
          if (codeMatch(ref, other)) current.add(other);
      }
      for (const row of later) {
        if (
          row.starts > day &&
          (row === item || codeMatch(ref, row)) &&
          trackable(row, selected, settings)
        )
          future.push({ row, starts: row.starts, price: row.price });
      }
    }
    const available = [];
    for (const row of current) {
      if (
        row.upcoming ||
        !trackable(row, selected, { ...settings, onlyOffers: false })
      )
        continue;
      if (eligible(row, settings)) available.push(row);
      for (const next of row.future || []) {
        if (
          !next.terms ||
          next.day <= day ||
          (next.terms.ends && next.day > next.terms.ends)
        )
          continue;
        if (
          trackable(
            { ...row, ...next.terms, price: next.price },
            selected,
            settings,
          )
        )
          future.push({ row, starts: next.day, price: next.price });
      }
    }
    const best = available.sort(
      (a, b) =>
        a.price - b.price ||
        Number(a.member || false) - Number(b.member || false) ||
        Number(a.online || false) - Number(b.online || false),
    )[0];
    const next = future
      .filter((f) => !best || f.price < best.price)
      .sort((a, b) => a.starts.localeCompare(b.starts) || a.price - b.price)[0];
    const hit = Boolean(best && target && best.price <= target);
    const delta =
      item && before?.price && available.includes(item)
        ? item.price - before.price
        : null;
    return {
      id,
      before,
      item,
      best,
      next,
      target,
      hit,
      delta,
      changed: !!index[id] && !item,
    };
  });
}
