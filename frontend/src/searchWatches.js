import { filterFacets, lookup, querySpec, hasCode } from "./search.js";
import { eligible } from "./filters.js";
import { searchPool } from "./catalogue.js";
import { specific, scheduled } from "./timing.js";

export function ruleKey({
  q,
  flavour = "",
  size = "",
  fat = 0,
  offers = false,
  member = false,
}) {
  return JSON.stringify([
    q.trim().toLowerCase(),
    flavour,
    size,
    fat,
    offers,
    member,
  ]);
}

export function validRules(value) {
  const rules = Array.isArray(value)
    ? value.filter(
        (r) =>
          r &&
          typeof r.q === "string" &&
          r.q.trim().length >= 2 &&
          ["pack", "kg", "l", "piece"].includes(r.unit) &&
          (r.target === null ||
            (Number.isSafeInteger(r.target) && r.target > 0)),
      )
    : [];
  return [...new Map(rules.map((r) => [ruleKey(r), r])).values()];
}

export function watchPrice(row, unit) {
  if (
    !specific(row) ||
    row.stale ||
    !Number.isSafeInteger(row.price) ||
    row.price <= 0
  )
    return null;
  if (unit === "pack") return row.price;
  const count =
    unit === "piece"
      ? row.pieces || row.packCount
      : row.unit === { kg: "g", l: "ml" }[unit]
        ? row.qty / 1000
        : 0;
  if (
    !(count > 0) ||
    !Number.isFinite(count) ||
    (unit === "piece" && !Number.isInteger(count))
  )
    return null;
  // Do not turn a rounded shelf rate into a false target hit.
  return unit === "piece" ? row.price / count : (row.price * 1000) / row.qty;
}

export function evaluateWatches(
  rules,
  table,
  items,
  later,
  stores,
  settings,
  day,
) {
  if (!rules.length) return [];
  return rules.map((rule) => {
    const filters = {
      ...settings,
      member: settings.member && rule.member,
      onlyOffers: false,
    };
    const check = { ...filters, onlyOffers: rule.offers };
    const pool = searchPool(table, items, rule.q, filters);
    const code = querySpec(rule.q).barcode;
    const matches = (rows) =>
      filterFacets(
        lookup(rows, rule.q, "price", stores, rule.fat),
        rule.flavour,
        rule.size,
      );
    let best = null,
      next = null;
    function inspect(item, row, starts) {
      if (!eligible(row, check) || (code && !hasCode(row.codes, rule.q.trim())))
        return;
      const price = watchPrice(row, rule.unit);
      if (price === null) return;
      const result = { item, row, price, starts };
      const current = starts ? next : best;
      if (starts && rule.target && price > rule.target) return;
      if (
        current &&
        (current.price < price ||
          (current.price === price &&
            (current.starts < starts ||
              (current.starts === starts && current.row.price <= row.price))))
      )
        return;
      if (starts) next = result;
      else best = result;
    }
    for (const row of matches(pool)) {
      inspect(row, row, null);
      if (row.future?.length)
        for (const offer of scheduled(row, 1, day))
          inspect(row, offer.row, offer.row.starts);
    }
    for (const row of matches(later))
      if (row.starts > day) inspect(row, row, row.starts);
    if (best && next && next.price >= best.price) next = null;
    return {
      rule,
      best,
      next,
      hit: !!best && (!rule.target || best.price <= rule.target),
    };
  });
}
