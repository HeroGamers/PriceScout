import { channel, eligible } from "./filters.js";
import { lineTitle, norm } from "./search.js";

export const overviewPath = (key) => "/?produkt=" + encodeURIComponent(key);
export const productName = (item) => item.productName || lineTitle(item);
export const offerOrder = (a, b) =>
  a.price - b.price ||
  Number(!!a.member) - Number(!!b.member) ||
  Number(!!a.flyer) - Number(!!b.flyer) ||
  Number(channel(a) === "online") - Number(channel(b) === "online") ||
  (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

export function indexProducts(items, later) {
  const products = new Map();
  for (const list of [items, later])
    for (const row of list) {
      if (!row.productKey || row.stale) continue;
      const group = products.get(row.productKey);
      if (group) group.push(row);
      else products.set(row.productKey, [row]);
    }
  return products;
}

export function announcedSaving(rows, upcoming, settings, day) {
  if (!rows.length) return null;
  const best = Math.min(...rows.map((r) => r.price));
  const offers = [];
  function add(row, start, price) {
    if (start > day && price > 0 && price < best)
      offers.push({
        row,
        day: start,
        price,
        saving: best - price,
        days: Math.round((Date.parse(start) - Date.parse(day)) / 86400000),
      });
  }
  for (const row of rows)
    for (const f of row.future || []) {
      if (!f.terms || (f.terms.ends && f.terms.ends < f.day)) continue;
      const offer = { ...row, ...f.terms };
      if (eligible(offer, settings)) add(offer, f.day, f.price);
    }
  for (const row of upcoming)
    if (eligible(row, settings)) add(row, row.starts, row.price);
  return (
    offers.sort(
      (a, b) =>
        a.price - b.price ||
        a.day.localeCompare(b.day) ||
        a.row.id.localeCompare(b.row.id),
    )[0] || null
  );
}

// Listing ids remain the unit of cart, saved prices and barcode actions. A
// search card is represented by an actual eligible listing, never a new SKU.
export function groupProducts(rows, query, products, stores, settings, day) {
  const groups = new Map(),
    visible = new Set(),
    counts = new Map(),
    savings = new Map();
  for (const row of rows) {
    if (!row.productKey || row.stale) continue;
    visible.add(row.id);
    const group = groups.get(row.productKey);
    if (group) group.push(row);
    else groups.set(row.productKey, [row]);
  }
  const tokens = new Set(norm(query).split(" "));
  const output = [];
  for (const row of rows) {
    if (
      row.productMentions &&
      Object.entries(row.productMentions).some(
        ([token, id]) => tokens.has(token) && visible.has(id),
      )
    )
      continue;
    if (!row.productKey || row.stale) {
      output.push(row);
      continue;
    }
    const group = groups.get(row.productKey);
    if (!group) continue;
    groups.delete(row.productKey);
    const best = group.sort(offerOrder)[0];
    const all = products.get(row.productKey) || group;
    if (all.length > 1)
      counts.set(best.id, new Set(group.map((r) => r.store)).size);
    const saving = announcedSaving(
      group,
      all.filter((r) => r.upcoming && stores.has(r.store)),
      settings,
      day,
    );
    if (saving) savings.set(best.id, saving);
    output.push(best);
  }
  return { rows: output, counts, savings };
}
