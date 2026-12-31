import { localCode, validCode } from "./barcode.js";
import { amount, codeKey, lineTitle, unit } from "./search.js";
import { channel } from "./filters.js";
import { quantityPrices, specific } from "./timing.js";
import { desiredPrice } from "./watch.js";

// A shelf check belongs to a shopper. It never amends an offer or its history.
const globalCode = (code) =>
  typeof code === "string" && validCode(code) && !localCode(code);

export function shelfCodes(item, scan = "") {
  if (!item) return globalCode(scan) ? [scan] : [];
  if (!specific(item) || item.upcoming || item.flyer) return [];
  const codes = new Map();
  for (const code of item.codes)
    if (globalCode(code) && !item.localCodes?.includes(code))
      codes.set(codeKey(code), code);
  const match = globalCode(scan) && codes.get(codeKey(scan));
  return match ? [match] : [...codes.values()];
}

export function knownPant(item) {
  return item?.deposit > 0 &&
    !item.expectedDeposit &&
    item.depositSource !== "pant-rate"
    ? item.deposit
    : 0;
}

export function shelfQuote({
  item,
  code,
  same,
  price,
  packs,
  includesPant,
  day,
  stores,
  settings,
  translate,
}) {
  if (!globalCode(code) || (item && !shelfCodes(item, code).includes(code)))
    return null;
  const entered = desiredPrice(price);
  const pant = knownPant(item);
  if (
    !entered ||
    !Number.isInteger(packs) ||
    packs < 1 ||
    packs > 999 ||
    (includesPant && !pant)
  )
    return null;
  const total = entered - (includesPant ? pant * packs : 0);
  if (total <= 0) return null;
  const perPack = total / packs;
  const result = { total, packs, perPack };
  if (!item) return result;
  // A single retailer record can have several barcodes. Compare only the
  // chosen one, with the same package and normal offer eligibility rules.
  const rows = same.filter((row) =>
    row.codes.some(
      (c) => !row.localCodes?.includes(c) && codeKey(c) === codeKey(code),
    ),
  );
  const { now } = quantityPrices(item, rows, [], packs, day, stores, settings);
  const best = now[0];
  const physical = now.find((q) => channel(q.row) === "store");
  return {
    ...result,
    rate: unit({ ...item, price: perPack, rate: null }, translate),
    best,
    physical: physical !== best ? physical : null,
    typical:
      !item.stale && item.drops?.window_365_ends === day
        ? item.drops.typical_low
        : null,
  };
}

export const shelfLimit = 100;
export function cleanChecks(values) {
  if (!Array.isArray(values)) return [];
  return values
    .filter(
      (x) =>
        x &&
        globalCode(x.code) &&
        typeof x.title === "string" &&
        x.title.length <= 120 &&
        typeof x.store === "string" &&
        /^[a-z0-9-]{1,72}$/.test(x.store) &&
        typeof x.day === "string" &&
        /^\d{4}-\d\d-\d\d$/.test(x.day) &&
        Number.isInteger(x.packs) &&
        x.packs > 0 &&
        x.packs <= 999 &&
        Number.isInteger(x.total) &&
        x.total > 0 &&
        x.total <= 9999999,
    )
    .slice(0, shelfLimit);
}

export function saveCheck(
  checks,
  { item, code, label, store, day, quote, translate },
) {
  if (!store || !quote || !shelfCodes(item, code).includes(code)) return checks;
  const title = item
    ? [lineTitle(item), amount(item, translate)].filter(Boolean).join(" · ")
    : label.trim();
  const entry = {
    code,
    title: title.slice(0, 120),
    store,
    day,
    total: quote.total,
    packs: quote.packs,
  };
  if (!cleanChecks([entry]).length) return checks;
  const duplicate = (prev) =>
    codeKey(prev.code) === codeKey(code) &&
    prev.store === store &&
    prev.day === day &&
    prev.total === entry.total &&
    prev.packs === entry.packs;
  return [entry, ...checks.filter((x) => !duplicate(x))].slice(0, shelfLimit);
}
