import {
  listingKeys,
  listingReservations,
  repeatsListing,
  unavailable,
} from "./basket.js";
import { cost } from "./search.js";

// Keep the fragment short enough for a QR code. A link contains product IDs
// and open quantities only. The browser does not send fragments in HTTP.
const prefix = "#basket=1~";
const legacyPrefix = "#kurv=1~";
export const isBasketLink = (hash) =>
  hash.startsWith("#basket=") || hash.startsWith("#kurv=");
const maxLength = 1750;
const maxLines = 50;
const format = /^([a-zA-Z0-9][a-zA-Z0-9._:-]{0,87}),([1-9]\d{0,2})$/;

export function readBasket(hash) {
  const version = hash.startsWith(legacyPrefix) ? legacyPrefix : prefix;
  if (!hash.startsWith(version) || hash.length > maxLength) return null;
  const lines = hash.slice(version.length).split("~");
  if (lines.length > maxLines) return null;
  const ids = new Set();
  const parsed = [];
  for (const raw of lines) {
    const match = format.exec(raw);
    if (!match || match[0] !== raw) return null;
    const [, id, count] = match;
    if (ids.has(id) || Object.hasOwn(Object.prototype, id)) return null;
    ids.add(id);
    parsed.push({ id, count: Number(count) });
  }
  return parsed;
}

export function basketPath(cart, done) {
  const open = Object.entries(cart)
    .filter(([id]) => !done.includes(id))
    .map(([id, n]) => id + "," + n);
  const hash = prefix + open.join("~");
  return readBasket(hash) ? "/" + hash : "";
}

// A second scan must never double the order, re-open checked purchases,
// apply a second discount to the same barcode or discard another item.
export function previewBasket(
  incoming,
  index,
  cart,
  done,
  settings,
  translate = (s) => s,
) {
  const next = { ...cart };
  const owners = listingReservations(cart, index);
  const reserve = (row) => {
    for (const key of listingKeys(row)) owners.set(key, row.id);
  };
  const lines = [];
  let additions = 0;
  let total = 0,
    deposit = 0;
  for (const { id, count } of incoming) {
    const row = Object.hasOwn(index, id) ? index[id] : undefined;
    const present = cart[id] || 0;
    let reason = unavailable(row, count, settings.area, translate);
    if (done.includes(id)) reason = translate("Already bought");
    else if (present >= count) reason = translate("Already in the basket");
    else if (row?.member && !settings.member)
      reason = translate("Requires membership");
    else if (row && repeatsListing(row, owners))
      reason = translate("This item from the same store is already included");
    const add = reason ? 0 : count - present;
    // A previous quantity may qualify for a different bundle or limit.
    // Show the actual change to this basket, including any new discount.
    const price = add ? cost(row, count) - cost(row, present) : 0;
    const pant = add ? (row.deposit || 0) * add : 0;
    if (add) {
      next[id] = count;
      additions += add;
      total += price;
      deposit += pant;
      reserve(row);
    }
    lines.push({ row, id, count, add, reason, price, pant });
  }
  return { next, additions, lines, total, deposit };
}
