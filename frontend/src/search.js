import { unaccent, searchable, vocabulary } from "./spelling.js";
import staples from "../../shared/dk-staples.json" with { type: "json" };
import beverages from "../../shared/dk-beverages.json" with { type: "json" };
import soft from "../../shared/dk-softdrinks.json" with { type: "json" };

// These are broad comparisons the shopper explicitly opens. They never
// supply evidence for a barcode match or a basket substitution.
const terms = vocabulary([...Object.keys(staples), ...Object.keys(beverages)]);
// Each shortcut and its Danish translation select the same catalogue category.
const groups = {
  beef: "Minced beef",
  "asparagus-tips": "Asparagus cuts",
  asparagus: "Canned asparagus",
  monster: "Monster",
  "pepsi-max": "Pepsi Max",
  cola: "Cola",
  pepsi: "Cola",
  energy: "Energy drinks",
  coffee: "Coffee",
  butter: "Butter",
  beer: "Beer",
  "beer-free": "Alcohol-free beer",
  spirits: "Spirits",
  rice: "Rice",
  noodles: "Noodles",
  "coconut-milk": "Coconut milk",
  "soy-sauce": "Soy sauce",
  egg: "Eggs",
  milk: "Milk",
  chicken: "Chicken",
  oats: "Oats",
  sugar: "Sugar",
  flour: "Wheat flour",
  pear: "Pear",
  avocado: "Avocado",
  banana: "Banana",
  apple: "Apple",
  potato: "Potatoes",
  carrot: "Carrot",
  cucumber: "Cucumber",
  onion: "Onions",
  tomato: "Tomato",
  "canned-tomato": "Canned tomatoes",
  pasta: "Pasta",
  "rye-bread": "Rye bread",
};
for (const [kind, brand] of Object.entries(soft.brands))
  groups[kind] = brand.name;
export function comparisonCategory(item) {
  if (!item || !Object.hasOwn(groups, item.kind)) return null;
  const volume = [
    "monster",
    "pepsi-max",
    "cola",
    "pepsi",
    "energy",
    ...Object.keys(soft.brands),
    "milk",
    "coconut-milk",
    "soy-sauce",
    "beer",
    "beer-free",
    "spirits",
  ].includes(item.kind);
  return {
    name: item.kind === "spirits" && item.form ? item.form : groups[item.kind],
    unit: item.kind === "egg" ? "per egg" : volume ? "per litre" : "per kg",
  };
}

function staple(q) {
  const plain = q
    .replace(/(^| )øko(?:logisk[et]?)?(?= |$)/g, " ")
    .trim()
    .replace(/ +/g, " ");
  if (Object.hasOwn(beverages, plain)) {
    const [kind, form, zeroOnly = false] = beverages[plain];
    return { kind, form, zeroOnly, q: plain === q ? "" : "øko" };
  }
  if (!Object.hasOwn(staples, plain)) return null;
  const [kind, term] = staples[plain];
  return { kind, q: plain === q ? term : ("øko " + term).trim() };
}

const priceFormat = new Intl.NumberFormat("da-DK", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
export const money = (n) => priceFormat.format(n / 100);
export const title = (i) => i.name.split(" · ")[0];
export const containerName = (i) =>
  i.container === "can" ? "Can" : i.container === "bottle" ? "Bottle" : "";
export const norm = (s) =>
  s
    .toLowerCase()
    .replace(/(\d),(\d)/g, "$1.$2")
    .replace(/\bhk\.?\s/g, "hakket ")
    .replace(/asparges snitter/g, "aspargessnitter")
    .replace(/[^a-z0-9æøå]+/g, " ")
    .trim();
const num = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 3 });
export function amount(i, translate = (s) => s) {
  if (i.kind === "egg")
    return i.packCount && !i.sizeConflict
      ? i.packCount + translate(" pcs.")
      : "";
  if (!i.qty || i.sizeConflict) return "";
  if (
    i.packCount > 1 &&
    i.reportedUnitG &&
    i.unit === "g" &&
    i.reportedUnitG * i.packCount === i.qty
  )
    return i.packCount + " × " + num.format(i.reportedUnitG) + " g";
  if (i.pieces > 1) return i.pieces + " × " + num.format(i.pieceSize) + " ml";
  return i.qty >= 1000
    ? num.format(i.qty / 1000) + (i.unit === "ml" ? " l" : " kg")
    : num.format(i.qty) + " " + i.unit;
}
export function lineTitle(i) {
  if (i.listedVariant) return i.listedVariant;
  if (i.drinkName && !i.variantConflict) return i.drinkName;
  if (i.kind === "pepsi-max" && !i.groupOffer)
    return (
      "Pepsi Max" +
      (i.flavour && i.flavour !== "Original" ? " " + i.flavour : "")
    );
  if (i.aliases?.includes("Vice Guava")) return "Monster Ultra Vice Guava";
  if (i.family === "monster ultra white") return "Monster Ultra White";
  const parts = i.name.split(" · ");
  if (
    !i.flyer &&
    !i.source &&
    parts.length > 1 &&
    ["fotex", "netto", "bilkatogo"].includes(i.store)
  )
    return parts[1];
  if (
    (i.kind === "beer" || i.kind === "beer-free") &&
    i.form &&
    i.form !== "Andre øl" &&
    !norm(parts[0]).includes(norm(i.form)) &&
    parts[1] &&
    norm(parts[1]).includes(norm(i.form))
  )
    return parts[0] + " · " + i.form;
  return title(i);
}
function secondaryDrinkName(i) {
  if (!i.name || i.flyer) return "";
  if (!i.source && ["fotex", "bilkatogo", "netto"].includes(i.store)) {
    return norm(lineTitle(i)).includes(norm(title(i))) ? "" : title(i);
  }
  if (i.store !== "rema1000") return "";
  const second = i.name.split(" · ")[1]?.split("/").at(-1)?.trim();
  if (
    !second ||
    !/^[a-zæøå .&'-]{3,30}$/i.test(second) ||
    /^(dåse|flaske|alkoholfri|dåser|flasker)$/i.test(second) ||
    norm(lineTitle(i)).includes(norm(second))
  )
    return "";
  return second;
}
export function lineDetail(i, translate = (s) => s) {
  if (i.ratePack && i.sizeConflict) return translate("Check pack size");
  const size = amount(i, translate);
  if (i.kind === "beer" || i.kind === "beer-free" || i.kind === "spirits") {
    return [
      size,
      i.abv != null ? (i.abv === 0 ? "0,0" : num.format(i.abv)) + " %" : "",
      i.kind === "beer-free" && i.abv !== 0 ? translate("Alcohol-free") : "",
      secondaryDrinkName(i),
    ]
      .filter(Boolean)
      .join(" · ");
  }
  if (i.preparedMl)
    return [
      size,
      translate("Makes ") +
        num.format(i.preparedMl / 1000) +
        translate(" l diluted"),
    ]
      .filter(Boolean)
      .join(" · ");
  if (i.weightBasis === "drained")
    return (
      size +
      translate(" drained · ") +
      num.format(i.totalWeightG) +
      translate(" g total")
    );
  if (i.weightBasis === "retailer")
    return (
      size +
      translate(" for kg price · ") +
      num.format(i.totalWeightG) +
      translate(" g total")
    );
  if (i.weightBasis === "unknown")
    return (
      num.format(i.totalWeightG) + translate(" g · Drained weight unknown")
    );
  if ((i.kind === "pepsi-max" || i.drinkName) && !i.groupOffer && size)
    return [size, translate(containerName(i))].filter(Boolean).join(" · ");
  if (i.packSource && size)
    return [size, translate(containerName(i))].filter(Boolean).join(" · ");
  const parts = i.name.split(" · ");
  return !i.flyer &&
    !i.source &&
    ["fotex", "netto", "bilkatogo"].includes(i.store)
    ? [size, title(i) !== lineTitle(i) ? title(i) : ""]
        .filter(Boolean)
        .join(" · ")
    : parts.slice(1).join(" · ") || size;
}

export const basis = (i) =>
  i.kind === "egg"
    ? "pcs."
    : i.rate
      ? i.basis === "ltr"
        ? "l"
        : "kg"
      : i.unit === "g"
        ? "kg"
        : i.unit === "ml"
          ? "l"
          : "";
export const rate = (i) =>
  i.sizeConflict
    ? Infinity
    : i.kind === "egg"
      ? i.packCount
        ? i.price / i.packCount
        : Infinity
      : i.rate && (i.basis === "kg" || i.basis === "ltr")
        ? Math.round(i.rate * 100)
        : i.qty
          ? (i.price * 1000) / i.qty
          : Infinity;
export const unit = (i, translate = (s) => s) =>
  basis(i) && Number.isFinite(rate(i))
    ? money(rate(i)) + " kr./" + translate(basis(i))
    : "";
export function cost(i, n) {
  const atPrice = Math.min(n, i.limit || n);
  const extra = (n - atPrice) * (i.over || i.price);
  if (
    i.bundle?.count > 1 &&
    i.bundle.price > 0 &&
    i.bundle.price < i.price * i.bundle.count
  ) {
    return (
      extra +
      Math.floor(atPrice / i.bundle.count) * i.bundle.price +
      (atPrice % i.bundle.count) * i.price
    );
  }
  return extra + atPrice * i.price;
}
const sizePattern =
  /(?:^|\s)(?:(\d{1,2})\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*(kg|gr?|ml|cl|dl|l(?:tr?|iter)?)\b/i;
const packPattern =
  /(?:^|\s)(\d{1,2})\s*[- ]?\s*(?:pack|pakke|pak|pk|dåser|flasker|cans?|bottles?|stk)\b/i;
const drinkContainer = /\b(?:på )?(dåser?|flasker?|cans?|bottles?)\b/i;
const mincedBeef =
  /hakket (øko\S* )?okse(?:kød)?|oksefars|\b(?:minced|ground) beef\b/;
const drinkCount =
  /^(\d{1,2})\s*(?:[x×]\s*)?(?=(?:(?:hvid|white) )?monster\b|pepsi ?max\b|coca[- ]?cola\b|coke\b|red ?bull\b|faxe ?kondi\b)/i;
const factors = { kg: 1000, g: 1, gr: 1, ml: 1, cl: 10, dl: 100 };
const sizeAmount = (size) =>
  Number(size[2].replace(",", ".")) * (factors[size[3].toLowerCase()] || 1000);
const sizeUnit = (size) => (/^(kg|gr?)$/i.test(size[3]) ? "g" : "ml");

// Keep brands visible when reviewing a swap. Some listings repeat both the
// name and the exact size. Only drop a trailing size confirmed by the pack.
export function packLabel(item, withBrand = false, translate) {
  const size = amount(item, translate);
  const parts = (withBrand ? item.name : lineTitle(item)).split(" · ");
  const names = new Map();
  for (let part of parts) {
    const suffix = part.match(sizePattern);
    if (
      size &&
      suffix &&
      !suffix[1] &&
      part.slice(suffix.index + suffix[0].length).match(/^\.?$/) &&
      item.unit === sizeUnit(suffix) &&
      item.qty === sizeAmount(suffix)
    )
      part = part.slice(0, suffix.index).trim();
    const key = norm(part);
    if (key && !names.has(key)) names.set(key, part);
  }
  return [...names.values(), size].filter(Boolean).join(" · ");
}
const pieceMl = new Set([
  300,
  568,
  ...Object.values(soft.brands).flatMap((b) => b.volumes),
]);
const genericMonster =
  /^(?:monster|hvid monster|white monster|monster (?:energy|ultra|white|hvid|energi|energidrik)|monster (?:ultra )?(?:white|hvid|vice guava))$/;
export function querySpec(query) {
  let text = unaccent(query.trim());
  const size = text.match(sizePattern);
  const pack = text.match(packPattern) || text.match(drinkCount);
  const count = Number(pack?.[1] || size?.[1] || 0);
  text = text
    .replace(drinkCount, " ")
    .replace(sizePattern, " ")
    .replace(packPattern, " ");
  let q = norm(text)
    .replace(/\bpepsimax\b/g, "pepsi max")
    .replace(/\b(?:coke|cocacola)\b/g, "coca cola")
    .replace(/\bredbull\b/g, "red bull")
    .replace(/\bfaxekondi\b/g, "faxe kondi");
  q = terms.get(q) ?? q;
  // Keep the generic request broad. Danish listings also include pork,
  // poultry and mixed mince, which are outside the minced beef category.
  if (q === "minced meat" || q === "ground meat") q = "hakket kød";
  let container = "";
  const wanted = query.match(drinkContainer);
  const isDrink =
    /(?:^| )(?:pepsi|cola|monster|red bull|faxe kondi|energidrik(?:ke)?|øl|pilsner|ipa|carlsberg|tuborg)(?: |$)/.test(
      q,
    );
  if (wanted && isDrink) {
    container = /^(dåse|can)/i.test(wanted[1]) ? "can" : "bottle";
    q = norm(q.replace(drinkContainer, " "));
  }
  const unit = size?.[3];
  const measured = size ? sizeAmount(size) : 0;
  const multiplier =
    Number(size?.[1]) ||
    (isDrink &&
    count &&
    /^(?:ml|dl|cl|l)/.test(unit) &&
    (container || pieceMl.has(measured))
      ? count
      : 1);
  const qty = measured * multiplier;
  const hint = staple(q);
  let kind = "";
  let fat = 0;
  if (mincedBeef.test(q)) {
    kind = "beef";
    fat = +(q.match(/(?:max|maks)\s*(\d+)/)?.[1] || 0);
    q = norm(q.replace(mincedBeef, " $1 ").replace(/(?:max|maks)\s*\d+/g, " "));
  } else if (
    /^(?:hvide )?(?:asparges(?: ?snit(?:ter)?| i snitter|stykker)|apargessnitter|snitte\S* (?:hvide )?asparges)(?: på (?:dåse|glas))?$/.test(
      q,
    )
  ) {
    kind = "asparagus-tips";
    q = "";
  } else if (
    ["asparges på dåse", "asparges på glas", "canned asparagus"].includes(q)
  ) {
    kind = "asparagus";
    q = "";
  } else if (q === "kaffe" || q === "smør") {
    kind = q === "kaffe" ? "coffee" : "butter";
    q = "";
  } else if (Object.hasOwn(soft.queries, q)) {
    [kind, q] = soft.queries[q];
  } else if (hint) {
    ({ kind, q } = hint);
  } else if (genericMonster.test(q)) {
    kind = "monster";
    q = q
      .replace(/hvid|white/g, "white")
      .replace(/\benergy\b|\benergi(?:drik)?\b/g, "")
      .trim();
  } else if (
    /\bpepsi max\b/.test(q) &&
    !/sodastream|soda mix|sirup|koncentrat|soda stream/.test(q)
  ) {
    kind = "pepsi-max";
    q = q.replace(/\b(?:cola|sodavand)\b/g, "").trim();
  }
  return {
    q,
    qty,
    count,
    container,
    perPiece: size ? qty / (count || 1) : 0,
    unit: size ? sizeUnit(size) : "",
    kind,
    form: hint?.form || "",
    zeroOnly: !!hint?.zeroOnly,
    fat,
    words: q.split(/\s+/).filter(Boolean),
    barcode: /^(?:\d{8}|\d{12,14})$/.test(q),
  };
}
export const codeKey = (code) => code.padStart(14, "0");
export const hasCode = (codes, code) =>
  codes?.some((c) => codeKey(c) === codeKey(code));
// Exact keys also serve comparison logic, so keep spelling variants separate.
const alternateKeys = new WeakMap();
function searchText(i) {
  return [i.name, i.aliases, i.flavour, i.form, i.productName]
    .filter(Boolean)
    .join(" ");
}
export function searchKey(i) {
  const raw = searchText(i);
  const exact = norm(raw);
  if (!alternateKeys.has(i)) {
    const expanded = searchable(norm(unaccent(raw)));
    alternateKeys.set(i, expanded === exact ? "" : expanded);
  }
  return exact;
}
function alternateKey(i) {
  let value = alternateKeys.get(i);
  if (value === undefined) {
    searchKey(i);
    value = alternateKeys.get(i);
  }
  return value;
}
// Substring matching alone confuses "usaltet" with "saltet", and
// "hele kyllingelår" (whole legs) with a whole chicken.
export function matchesVariant(kind, words, text) {
  if (
    kind === "butter" &&
    (words.includes("saltet") || words.includes("usaltet"))
  ) {
    const tokens = text.split(" ");
    return ["saltet", "usaltet"].every(
      (word) => words.includes(word) === tokens.includes(word),
    );
  }
  if (kind === "chicken" && words.includes("hel")) {
    const tokens = text.split(" ");
    return tokens.includes("hel") && tokens.some((w) => w.endsWith("kylling"));
  }
  return true;
}
function categoryMatch(i, kind, t) {
  if (!kind || i.kind === kind) return true;
  if (Object.hasOwn(soft.groups, kind))
    return soft.groups[kind].includes(i.kind);
  if (kind === "asparagus") return i.kind === "asparagus-tips";
  if (i.kind) return false;
  // Older downloaded snapshots don't have category labels.
  if (kind === "beef")
    return (
      /hakket (økologisk )?(okse|kødkvæg)/.test(t) &&
      !/gris|grønt|svin|kalv|burger|bøffer|kylling|stegeflæsk|koteletter/.test(
        t,
      )
    );
  if (kind === "asparagus-tips")
    return (
      t.includes("aspargessnitter") && !/suppe|høns|tartelet|rejer|hele/.test(t)
    );
  if (kind === "monster")
    return (
      /^monster\b/.test(t) &&
      !/\b(high|jam|truck)\b/.test(t) &&
      (i.unit === "ml" || t.includes("energidrik"))
    );
  if (kind === "pepsi-max")
    return (
      t.includes("pepsi max") &&
      !/soda ?stream|soda mix|sirup|koncentrat/.test(t)
    );
  return false;
}
export function lookup(items, query, sort, stores, maxFat = 0) {
  const {
    q,
    qty,
    unit,
    count,
    kind,
    form,
    zeroOnly,
    fat,
    words,
    barcode,
    container,
  } = querySpec(query);
  if (!q && !kind) return [];
  const result = [];
  const allowed = new Set(stores);
  const threshold = fat || maxFat;
  const excludeMix =
    /\b(?:pepsi|cola)\b/.test(q) &&
    !/soda ?stream|soda mix|sirup|koncentrat/.test(q);
  for (const i of items) {
    if (!allowed.has(i.store)) continue;
    if (barcode) {
      if (!hasCode(i.codes, q) && !hasCode(i.possibleCodes, q)) continue;
    } else {
      if (
        qty &&
        (i.sizeConflict || i.unit !== unit || Math.abs(i.qty - qty) > 0.001)
      )
        continue;
      if (count && (i.pieces || i.packCount || 1) !== count) continue;
      if (container && i.container !== container) continue;
      if (excludeMix && i.kind === "concentrate") continue;
      const t = i.key;
      if (!categoryMatch(i, kind, t)) continue;
      if (form && i.form !== form) continue;
      if (zeroOnly && i.abv !== 0) continue;
      if (kind === "beef" && threshold) {
        const f = i.fatMax || Number(i.name.match(/(\d{1,2})\s*%/)?.[1]);
        if (!f || f > threshold) continue;
      }
      if (!matchesVariant(kind, words, t)) continue;
      if (!words.every((w) => t.includes(w) || alternateKey(i).includes(w)))
        continue;
    }
    result.push(i);
  }
  const score = (i) => {
    if (barcode) return hasCode(i.codes, q) ? 0 : 4;
    if (!q) return 0;
    if (i.family === q) return 0;
    if (q === "monster" && i.family === "monster ultra white") return 0;
    return i.key.startsWith(q) ? 1 : i.key.includes(" " + q + " ") ? 2 : 3;
  };
  result.sort(
    (a, b) =>
      (barcode ? score(a) - score(b) : 0) ||
      Number(!!a.stale) - Number(!!b.stale) ||
      Number(!!a.fromPrice) - Number(!!b.fromPrice) ||
      (sort === "best" ? score(a) - score(b) : 0) ||
      (sort === "best" || sort === "unit" ? rate(a) - rate(b) : 0) ||
      a.price - b.price ||
      Number(!!a.member) - Number(!!b.member) ||
      Number(!!a.groupOffer) - Number(!!b.groupOffer),
  );
  return result;
}

const sizeKey = (row) =>
  row.kind === "egg"
    ? row.packCount && !row.sizeConflict
      ? row.packCount + "eggs"
      : ""
    : row.qty && !row.sizeConflict
      ? row.qty + row.unit
      : "";
export function searchFacets(rows, query) {
  const { kind, barcode } = querySpec(query);
  const flavours = [
    ...new Set(rows.map((i) => i.flavour || i.form).filter(Boolean)),
  ].sort((a, b) => a.localeCompare(b, "da"));
  const sizes = new Map();
  if (kind && kind !== "beef" && !barcode) {
    for (const row of rows) {
      const key = sizeKey(row);
      if (!key) continue;
      if (!sizes.has(key) || row.pieces) sizes.set(key, row);
    }
  }
  return {
    flavours,
    sizes: [...sizes].sort((a, b) => parseFloat(a[0]) - parseFloat(b[0])),
  };
}
export const filterFacets = (rows, flavour, size) =>
  rows.filter(
    (i) =>
      (!flavour || (i.flavour || i.form) === flavour) &&
      (!size || sizeKey(i) === size),
  );

// Price changes are sparse. Use only a descriptive range of recorded prices.
export function gauge(hist, current) {
  if (hist.length < 5) return null;
  const v = hist.map((x) => x.p).sort((a, b) => a - b);
  const pct = (x) => {
    let k = (v.length - 1) * x;
    return v[Math.floor(k)] + (k % 1) * (v[Math.ceil(k)] - v[Math.floor(k)]);
  };
  const mid = pct(0.5);
  const level =
    current < pct(0.25) ? "low" : current > pct(0.75) ? "high" : "normal";
  const min = Math.min(current, v[0]),
    max = Math.max(current, v.at(-1));
  const pos = (n) => (min === max ? 50 : (100 * (n - min)) / (max - min));
  return {
    min,
    max,
    flat: min === max,
    low: pos(pct(0.25)),
    high: pos(pct(0.75)),
    pointer: pos(current),
    mid,
    level,
    label: { low: "Low price", high: "High price", normal: "Typical price" }[
      level
    ],
  };
}
