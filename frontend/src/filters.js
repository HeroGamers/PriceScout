import webshops from "../../shared/dk-webshops.json" with { type: "json" };

export const specialistStores = [
  "simplychocolate",
  "summerbird",
  "bodylab",
  "easis",
  "nupo",
  "purepower",
  "philipsonwine",
  "rawbite",
  ...Object.keys(webshops),
];
export const onlineStores = ["nemlig", "bilkatogo", ...specialistStores];
const online = new Set(onlineStores);
export const channel = (i) =>
  i.online || online.has(i.store) ? "online" : "store";

export const weeklyFlyers = {
  "365discount": "https://365discount.coop.dk/365avis/",
  superbrugsen: "https://superbrugsen.coop.dk/avis/",
  kvickly: "https://kvickly.coop.dk/avis/",
  brugsen: "https://brugsen.coop.dk/avis/",
};

const chains = {
  Coop: ["365discount", "kvickly", "brugsen", "superbrugsen"],
  Salling: ["netto", "fotex", "bilka", "bilkatogo"],
  Dagrofa: ["meny", "spar", "minkobmand", "min-kobmand", "letkob"],
};
export function shopGroups(keys) {
  return Object.entries(chains)
    .map(([name, members]) => ({
      name,
      keys: keys.filter((id) =>
        members.some(
          (k) =>
            id === k ||
            id.startsWith(k + "-") ||
            id.startsWith("wolt-" + k + "-"),
        ),
      ),
    }))
    .filter((group) => group.keys.length);
}
export { placeKey as shopName } from "./spelling.js";
export const sourceName = (i, stores) => {
  if (i.source === "bilkatogo-live") return "BilkaToGo";
  if (i.source === "salling-flyer" || i.source === "print-flyer")
    return stores[i.store];
  if (i.source === "coop-member") return "Coop Medlem";
  if (i.source === "netto-plus") return "Netto+";
  if (i.source === "wolt") return "Wolt · " + i.branch;
  if (i.source === "etilbudsavis") return "eTilbudsavis · København";
  if (i.source === "minetilbud") return "MineTilbud";
  if (i.source === "tilbudsugen") return "Tilbudsugen";
  if (i.source === "madpris") return "Madpris";
  if (i.source === "hverdag" || i.flyer) return "Hverdag";
  if (
    ["netto", "fotex", "bilkatogo", "meny", "spar", "minkobmand"].includes(
      i.store,
    )
  )
    return "Daglige Priser";
  return stores[i.store];
};
export function eligible(row, settings) {
  if (row.area && row.area !== settings.area) return false;
  if (row.member && !settings.member) return false;
  if (settings.channel !== "all" && channel(row) !== settings.channel)
    return false;
  if (settings.onlyOffers && !row.sale) return false;
  return true;
}
export function areaStores(areas, area, stores) {
  const excluded = new Set();
  for (const [key, details] of Object.entries(areas || {})) {
    if (area !== key)
      for (const store of Object.keys(details.branches)) excluded.add(store);
  }
  return stores.filter((store) => !excluded.has(store));
}
export function displayOffers(rows) {
  // Only collapse repeated *offer evidence*. Preserve different prices and terms.
  const ids = new Map();
  const seen = new Set();
  const out = [];
  for (const row of rows) {
    const family = row.family || row.offerKey;
    if (!family || !row.qty) {
      out.push(row);
      continue;
    }
    const key = [
      row.store,
      family,
      row.qty,
      row.unit,
      row.price,
      !!row.stale,
      !!row.member,
      channel(row),
      row.upcoming ? row.starts : "",
      row.fromPrice || false,
    ].join("|");
    if (!row.groupOffer) {
      if (ids.has(key)) out[ids.get(key)] = null;
      seen.add(key);
      out.push(row);
      continue;
    }
    if (seen.has(key)) continue;
    if (!ids.has(key)) {
      ids.set(key, out.length);
      out.push(row);
      continue;
    }
    const old = out[ids.get(key)];
    if (!old.limit && row.limit) out[ids.get(key)] = row;
  }
  const verified = new Set(
    out.filter((row) => row?.suggestedListing).map((row) => row.id),
  );
  return out.filter((row) => row && !verified.has(row.barcodeListing));
}
