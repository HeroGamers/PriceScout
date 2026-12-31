import { itemPath } from "./links.js";
import { cost, lookup, querySpec } from "./search.js";
import { displayOffers } from "./filters.js";
import { previewBasket } from "./shareBasket.js";
import soft from "../../shared/dk-softdrinks.json" with { type: "json" };

// "packs" counts whole retail packs. "pieces" counts individual
// drinks, so it can also mean a case plus loose cans at a single seller.
export function piecePath(row, { count, container }) {
  return (
    itemPath(row) +
    "&pieces=" +
    count +
    (container ? "&container=" + container : "")
  );
}

export function readPieces(params) {
  if (
    params.has("packs") ||
    params.getAll("pieces").length !== 1 ||
    params.getAll("container").length > 1
  )
    return null;
  const raw = params.get("pieces"),
    container = params.get("container") || "";
  if (
    !/^[1-9]\d?$/.test(raw) ||
    Number(raw) > 48 ||
    !["", "can", "bottle"].includes(container)
  )
    return null;
  return { count: Number(raw), container };
}

export function namedDrink(row) {
  if (
    !row?.flavour ||
    ["Ikke angivet", "Flere varianter"].includes(row.flavour) ||
    !row.family ||
    !row.pieceSize ||
    !eligiblePack(row, row.family, row.pieceSize)
  )
    return "";
  if (row.kind === "monster" && row.family.startsWith("monster "))
    return "Monster " + row.flavour;
  if (row.kind === "pepsi-max" && row.family.startsWith("pepsi max"))
    return row.flavour === "Original"
      ? "Pepsi Max"
      : "Pepsi Max " + row.flavour;
  if (Object.hasOwn(soft.brands, row.kind) && row.drinkName)
    return row.drinkName;
  return "";
}

export function pieceRequest(row, items, selection) {
  const label = namedDrink(row);
  if (!label) return null;
  const ml = row.pieceSize;
  const other = items.filter(
    (i) =>
      i.pieces !== row.pieces &&
      i.pieces <= 48 &&
      eligiblePack(i, row.family, ml),
  );
  if (!selection && !other.length) return null;
  const preferred =
    soft.brands[row.kind]?.target ||
    (row.kind === "monster" ? 8 : ml === 330 ? 24 : 6);
  const count =
    selection?.count ||
    (row.pieces > 1 && row.pieces <= 48
      ? row.pieces
      : other.some((i) => i.pieces === preferred)
        ? preferred
        : Math.min(...other.map((i) => i.pieces)));
  return {
    label,
    family: row.family,
    ml,
    volumes: [ml],
    count,
    explicitCount: true,
    open: !!selection,
    initialContainer: selection?.container || "",
    container: "",
  };
}

// Show the advertised quantity only. No inferred extra packs, no mixing a
// flyer with individual cans and no direct substitutions into a shopping list.
export function packFlyers(items, stores, family, ml, target) {
  const rows = displayOffers(
    items.filter(
      (i) =>
        stores.includes(i.store) &&
        i.family === family &&
        i.groupOffer &&
        i.flyer &&
        i.unit === "ml" &&
        i.pieces === target &&
        i.pieceSize === ml &&
        i.qty === ml * target &&
        !i.sizeConflict &&
        !i.fromPrice &&
        !i.variableWeight &&
        !i.upcoming &&
        !i.stale,
    ),
  ).sort((a, b) => a.price - b.price);
  const groups = new Map();
  for (const i of rows) {
    const key = [
      i.price,
      i.deposit,
      !!i.member,
      i.ends,
      i.picturedVariant,
    ].join("|");
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(i);
  }
  return [...groups.values()];
}

// A "9-pack" query can have no exact result even where 8 + 1 is possible.
// Broaden the pack calculation only. Search results still require the printed
// pack, and a requested flavour and individual volume are never relaxed.
export function packRequest(results, q, fallback = null) {
  const spec = querySpec(q);
  const monster = spec.kind === "monster" || /\bmonster\b/.test(spec.q);
  const brand = soft.brands[spec.kind];
  if (!monster && spec.kind !== "pepsi-max" && !brand) return null;
  if (spec.count > 48 || (spec.unit && spec.unit !== "ml")) return null;
  const kind = monster ? "monster" : spec.kind;
  let rows = results,
    alternative = false;
  if (!rows.length && spec.count && fallback) {
    const pool = fallback(kind);
    rows = lookup(pool, spec.q, "best", new Set(pool.map((i) => i.store)));
    alternative = true;
  }
  const bottles = spec.container === "bottle";
  const sizes = brand
    ? bottles
      ? [...brand.volumes].sort((a, b) => b - a)
      : brand.volumes
    : monster
      ? [500, 568]
      : bottles
        ? [1500, 500, 330, 300]
        : [330, 500, 1500, 300];
  const choices = new Map();
  for (const i of rows) {
    if (
      i.kind !== kind ||
      (spec.container && i.container !== spec.container) ||
      !i.family ||
      !i.pieces ||
      !sizes.includes(i.pieceSize) ||
      i.sizeConflict ||
      i.variantConflict ||
      i.stale ||
      i.fromPrice ||
      i.variableWeight ||
      i.barcodeListing ||
      i.upcoming
    )
      continue;
    if (spec.count && spec.perPiece && spec.perPiece !== i.pieceSize) continue;
    if (
      i.groupOffer &&
      (!i.flyer || i.pieces !== (spec.count || (monster ? 8 : 24)))
    )
      continue;
    if (
      brand
        ? !i.drinkName
        : !i.family.startsWith(monster ? "monster " : "pepsi max")
    )
      continue;
    if (!i.flavour || i.flavour === "Ikke angivet") continue;
    if (!choices.has(i.family)) choices.set(i.family, new Map());
    choices.get(i.family).set(i.pieceSize, i);
  }
  const wanted = brand
    ? choices.has(spec.q)
      ? spec.q
      : brand.default
    : monster
      ? "monster ultra white"
      : "pepsi max";
  const standard = choices.has(wanted);
  if (!standard && choices.size !== 1) return null;
  // Don't silently pick a different flavour for the shopper's fallback.
  if (
    !standard &&
    alternative &&
    (/^(?:pepsi max|monster|monster ultra)$/.test(spec.q) ||
      (brand && spec.q === brand.name.toLowerCase().replace("-", " ")))
  )
    return null;
  const family = standard ? wanted : [...choices.keys()][0];
  const volumes = sizes.filter((ml) => choices.get(family).has(ml));
  const ml = volumes[0];
  const count =
    spec.count ||
    (brand && ml === brand.volumes[0]
      ? brand.target
      : monster
        ? 8
        : ml === 330
          ? 24
          : 2);
  const row = choices.get(family).get(ml);
  const label = brand
    ? row.drinkName
    : standard
      ? monster
        ? "Monster Ultra White"
        : "Pepsi Max"
      : (monster ? "Monster " : "Pepsi Max ") + row.flavour;
  return {
    family,
    container: spec.container,
    ml,
    volumes,
    count,
    label,
    alternative,
    explicitCount: !!spec.count,
    open: (monster && standard) || !!spec.count,
  };
}

export function eligiblePack(i, family, ml) {
  return (
    i.family === family &&
    (i.kind !== "monster" ||
      (i.flavour &&
        !["Ikke angivet", "Flere varianter"].includes(i.flavour))) &&
    (!Object.hasOwn(soft.brands, i.kind) || !!i.drinkName) &&
    i.pieceSize === ml &&
    i.pieces > 0 &&
    i.unit === "ml" &&
    i.qty === ml * i.pieces &&
    !i.sizeConflict &&
    !i.strengthConflict &&
    !i.variantConflict &&
    !i.machineRead &&
    !i.groupOffer &&
    !i.variants &&
    !i.fromPrice &&
    !i.variableWeight &&
    !i.upcoming &&
    !i.stale &&
    !i.barcodeListing
  );
}
const compare = (a, b) =>
  a.price - b.price ||
  (a.pant ?? Infinity) - (b.pant ?? Infinity) ||
  a.parts.length - b.parts.length ||
  a.packs - b.packs;
function part(i, n) {
  return {
    i,
    n,
    price: cost(i, n),
    pant: i.deposit == null ? null : i.deposit * n,
  };
}
function extend(plan, offer) {
  return {
    store: offer.i.store,
    parts: [...plan.parts, offer],
    price: plan.price + offer.price,
    packs: plan.packs + offer.n,
    pant:
      offer.pant == null || plan.pant == null ? null : plan.pant + offer.pant,
  };
}
// One choice per pack size at each seller. Never stack two copies of a capped
// offer, or let a newspaper mention establish which flavour is in a box.
export function packOptions(
  items,
  n,
  family = "monster ultra white",
  ml = 500,
) {
  if (!Number.isInteger(n) || n < 1 || n > 48) return [];
  const shops = new Map();
  for (const i of items) {
    if (!eligiblePack(i, family, ml)) continue;
    if (!shops.has(i.store)) shops.set(i.store, new Map());
    const sizes = shops.get(i.store);
    if (!sizes.has(i.pieces)) sizes.set(i.pieces, []);
    sizes.get(i.pieces).push(i);
  }
  const options = [];
  for (const sizes of shops.values()) {
    const singleSize = [];
    let dp = [{ price: 0, parts: [], packs: 0, pant: 0 }];
    for (const [pieces, rows] of [...sizes].sort((a, b) => b[0] - a[0])) {
      const next = dp.slice();
      for (let count = 1; count * pieces <= n; count++) {
        let best;
        for (const row of rows) {
          if (row.limit && count > row.limit && !row.over) continue;
          const offer = part(row, count);
          if (
            !best ||
            offer.price < best.price ||
            (offer.price === best.price &&
              (offer.pant ?? Infinity) < (best.pant ?? Infinity))
          )
            best = offer;
        }
        if (!best) continue;
        if (count * pieces === n) singleSize.push(extend(dp[0], best));
        for (let done = 0; done + count * pieces <= n; done++) {
          if (!dp[done]) continue;
          const plan = extend(dp[done], best);
          const target = done + count * pieces;
          if (!next[target] || compare(plan, next[target]) < 0)
            next[target] = plan;
        }
      }
      dp = next;
    }
    if (dp[n]?.parts.length > 1) options.push(dp[n]);
    options.push(...singleSize);
  }
  return options.sort(compare);
}

// Each plan belongs to one seller. Charge a shopper's travel/delivery
// estimate once, even when the plan needs a case and a separate can.
export function packTotals(options, fees = {}) {
  return options
    .map((option) => {
      const fee = fees[option.store] || 0;
      const total = option.price + fee;
      return {
        ...option,
        fee,
        total,
        checkout: option.pant === null ? null : total + option.pant,
      };
    })
    .sort(
      (a, b) =>
        a.total - b.total ||
        (a.pant ?? Infinity) - (b.pant ?? Infinity) ||
        compare(a, b),
    );
}

export function packAddition(plan, cart, done, index, settings, translate) {
  const amounts = plan.parts.map(({ i, n }) => ({
    id: i.id,
    count: (cart[i.id] || 0) + n,
  }));
  const preview = previewBasket(
    amounts,
    index,
    cart,
    done,
    settings,
    translate,
  );
  const reason = preview.lines.find((line) => line.reason)?.reason;
  // A mixed-pack plan must be applied in full. Show the real price change
  // separately when a previous order uses up a discount or unlocks a deal.
  return {
    plan,
    next: reason ? null : preview.next,
    reason,
    change: preview.total + (plan.fee || 0),
  };
}
