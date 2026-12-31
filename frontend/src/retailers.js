import { basketLines } from "./basket.js";
import { specific } from "./timing.js";

const sellers = ["nemlig", "bilkatogo"];

// Both shops accept their own catalogue IDs. Don't forward search text,
// guessed substitutes, local barcodes, or individual listing URLs.
export function storeLink(entries) {
  if (!entries.length || entries.length > 50) return "";
  const store = entries[0].row.store;
  if (!sellers.includes(store)) return "";
  const used = new Set();
  const values = [];
  for (const { row, n } of entries) {
    const sku = row.id.match(/^(nemlig|bilkatogo)-([0-9]{1,13})$/);
    if (
      !sku ||
      row.store !== store ||
      sku[1] !== store ||
      !Number.isInteger(n) ||
      n < 1 ||
      n > 999 ||
      !specific(row) ||
      row.stale ||
      row.upcoming ||
      (row.limit && !row.over && n > row.limit) ||
      used.has(row.id)
    )
      return "";
    used.add(row.id);
    values.push(store === "nemlig" ? sku[2] + "-" + n : sku[2]);
  }
  return (
    (store === "nemlig"
      ? "https://www.nemlig.com/kurv?topup=1&skus="
      : "https://www.bilkatogo.dk/s?pl=id%20") + values.join(",")
  );
}

export function storeOptions({ lines, cart, done, stores, byCode, settings }) {
  const targets = sellers.filter((k) => stores.includes(k));
  if (!targets.length || settings.channel === "store") return [];
  const wanted = lines.filter((i) => !done.includes(i.id) && specific(i));
  const groups = basketLines(wanted, cart, targets, byCode, settings);
  const needed = Object.keys(cart).filter((k) => !done.includes(k));
  return targets
    .map((store) => {
      const entries = [];
      const included = new Set();
      for (const group of groups) {
        const match = group.offers.get(store);
        if (!match || !storeLink([match])) continue;
        entries.push(match);
        for (const row of group.rows) included.add(row.id);
      }
      const excluded = needed.filter((id) => !included.has(id));
      return {
        store,
        entries,
        excluded,
        link: storeLink(entries),
        subtotal: entries.reduce((sum, e) => sum + e.price, 0),
        matched: included.size,
        requested: needed.length,
      };
    })
    .filter((result) => result.entries.length)
    .sort((a, b) => b.matched - a.matched);
}
