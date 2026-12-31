// Convert a pasted shopping list to whole packages on this device.
// A size in front is a minimum amount. A size after the name selects a pack.
import { lookup, querySpec, cost, hasCode } from "./search.js";
import {
  distinctPlans,
  listingKeys,
  pricePlans,
  unavailable,
} from "./basket.js";
import { displayOffers, eligible } from "./filters.js";
import { searchPool } from "./catalogue.js";

const measures = {
  kg: ["g", 1000],
  g: ["g", 1],
  gr: ["g", 1],
  l: ["ml", 1000],
  ltr: ["ml", 1000],
  liter: ["ml", 1000],
  liters: ["ml", 1000],
  litre: ["ml", 1000],
  litres: ["ml", 1000],
  dl: ["ml", 100],
  cl: ["ml", 10],
  ml: ["ml", 1],
  dåser: ["can", 1],
  dåse: ["can", 1],
  can: ["can", 1],
  cans: ["can", 1],
  flasker: ["bottle", 1],
  flaske: ["bottle", 1],
  bottle: ["bottle", 1],
  bottles: ["bottle", 1],
  stk: ["piece", 1],
  styk: ["piece", 1],
  piece: ["piece", 1],
  pieces: ["piece", 1],
  pcs: ["piece", 1],
  pakker: ["pack", 1],
  pakke: ["pack", 1],
  pack: ["pack", 1],
  packs: ["pack", 1],
  x: ["pack", 1],
  "×": ["pack", 1],
};
const prefix = new RegExp(
  "^(\\d+(?:[.,]\\d+)?)\\s*(" +
    Object.keys(measures).join("|") +
    ")\\.?\\s+(.+)$",
  "i",
);
const plainCount = /^(\d{1,3})\s+(.+)$/;
const pieceKinds = new Set([
  "egg",
  "cucumber",
  "banana",
  "apple",
  "pear",
  "avocado",
]);
const canCodes = ["5060337502290", "5060751218142", "5060947547568"];
// Browsing the onion category includes more varieties than a generic list
// request. Keep spring onions, shallots and red onions explicit in a quote.
const onionVariety = /forårsløg|skalotte|salatløg|røde? ?løg|løg røde?\b/;

function parseLine(text) {
  const match = text.match(prefix);
  const plain = !match && text.match(plainCount);
  let query = text,
    amount = 1,
    unit = "pack";
  if (match) {
    const [dim, factor] = measures[match[2].toLowerCase()];
    unit = dim;
    amount = Number(match[1].replace(",", ".")) * factor;
    query = match[3].trim();
  } else if (plain && !/^\d+\s+%/.test(text)) {
    amount = Number(plain[1]);
    query = plain[2].trim();
    if (pieceKinds.has(querySpec(query).kind)) unit = "piece";
  }
  const spec = querySpec(query);
  if (
    amount <= 0 ||
    !Number.isSafeInteger(amount) ||
    amount > 1e6 ||
    query.length > 100 ||
    (!spec.kind && spec.q.length < 2) ||
    (/^[-+.,\d ]+$/.test(query) && !spec.barcode)
  )
    return null;
  return { query, amount, unit, spec };
}

export function readList(str) {
  const text = str
    .split(/\r?\n/)
    .map((s) =>
      s
        .trim()
        .replace(/^(?:[-*•]\s+)?(?:\[[ xX]?\]\s+)?/, "")
        .trim(),
    )
    .filter(Boolean);
  if (!text.length) return { error: "Enter at least one item." };
  if (text.length > 30) return { error: "Use at most 30 lines at a time." };
  const merged = new Map();
  for (const value of text) {
    const line = parseLine(value);
    if (!line)
      return {
        error: "Check the amount and product on this line.",
        invalidLine: value,
      };
    const key = line.unit + "|" + line.query.toLowerCase();
    if (merged.has(key)) merged.get(key).amount += line.amount;
    else merged.set(key, line);
  }
  return { lines: [...merged.values()] };
}

export function packsNeeded(item, { amount, unit }) {
  if (unit === "pack") return amount;
  if (item.sizeConflict) return 0;
  if (unit === "g" || unit === "ml") {
    if (!item.qty || item.unit !== unit) return 0;
    return Math.ceil(Number((amount / item.qty).toFixed(10)));
  }
  let pieces = item.pieces || item.packCount;
  if (unit === "can" || unit === "bottle") {
    if (item.container) {
      if (item.container !== unit) return 0;
    } else if (
      unit === "bottle" ||
      (!canCodes.some((c) => hasCode(item.codes, c)) &&
        !/\b(?:dåser?|ds)\b/i.test(item.name))
    )
      return 0;
    if (!pieces && /\d+\s*(?:[x×]|[- ]?pak|[- ]?pk)/i.test(item.name)) return 0;
    pieces ||= 1;
  }
  return pieces ? Math.ceil(amount / pieces) : 0;
}

const compare = (a, b) =>
  a.price - b.price ||
  Number(!!a.row.groupOffer) - Number(!!b.row.groupOffer) ||
  a.n - b.n;

function choices(line, inventory, stores, settings, cart, blocked) {
  const results = lookup(inventory, line.query, "best", stores);
  const candidates = [];
  for (const row of displayOffers(results)) {
    if (
      line.spec.kind === "onion" &&
      (!line.spec.q || line.spec.q === "øko") &&
      onionVariety.test(row.key)
    )
      continue;
    if (
      row.variants ||
      row.sizeConflict ||
      row.strengthConflict ||
      row.variantConflict ||
      row.barcodeListing ||
      (row.machineRead && !row.checkedRate && !row.bundle) ||
      (line.spec.barcode && !hasCode(row.codes, line.spec.q)) ||
      listingKeys(row).some((k) => blocked.has(k) && blocked.get(k) !== row.id)
    )
      continue;
    const n = packsNeeded(row, line);
    const old = cart[row.id] || 0;
    if (!n || n > 1000 || unavailable(row, n + old, settings.area)) continue;
    const price = cost(row, n + old) - cost(row, old);
    if (!Number.isSafeInteger(price) || price < 0) continue;
    candidates.push({ row, price, n, line });
  }
  return candidates.sort(compare);
}

// A shortlist of alternatives stays available to pin a brand or seller.
// Already ticked lines stay fixed. A repeat purchase of the same item
// uses the incremental price including existing multibuy and cap usage.
export function listOptions(
  parsed,
  { items, table, stores, settings, cart, done },
) {
  if (parsed.error) return parsed;
  const blocked = new Map();
  const active = table ? null : [];
  const inventory = table
    ? Object.keys(cart)
        .map((k) => table.byId[k])
        .filter(Boolean)
    : items;
  for (const row of inventory) {
    if (cart[row.id]) {
      for (const key of listingKeys(row)) {
        const owner = done.includes(row.id) ? null : row.id;
        blocked.set(
          key,
          blocked.has(key) && blocked.get(key) !== owner ? null : owner,
        );
      }
    }
    if (active && eligible(row, settings) && !row.upcoming) active.push(row);
  }
  let all = active;
  function pool(line) {
    if (table && (line.spec.barcode || line.spec.kind) && table.kinds.size)
      return searchPool(table, items, line.query, settings);
    return (all ??= items.filter(
      (row) => eligible(row, settings) && !row.upcoming,
    ));
  }
  return {
    lines: parsed.lines.map((line) => ({
      ...line,
      choices: choices(line, pool(line), stores, settings, cart, blocked),
    })),
  };
}

export function listPlans(options, pins = {}, fees = {}) {
  if (!options.lines) return [];
  const sellers = new Set();
  const prices = options.lines.map(({ choices }, idx) => {
    const offers = new Map();
    for (const choice of choices) {
      const { id, store } = choice.row;
      if (pins[idx] && id !== pins[idx]) continue;
      if (!offers.has(store)) offers.set(store, choice);
      sellers.add(store);
    }
    return offers;
  });
  return distinctPlans(pricePlans(prices, [...sellers], fees));
}
export function addList(cart, plan) {
  const next = { ...cart };
  for (const { row, n } of plan.rows) next[row.id] = (next[row.id] || 0) + n;
  return next;
}
