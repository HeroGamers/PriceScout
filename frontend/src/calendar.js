import priceAgeLimits from "../../shared/dk-price-age.json" with { type: "json" };

export { priceAgeLimits };

const marketTime = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Copenhagen",
});
export const marketDay = () => marketTime.format(new Date());

// Advance only explicitly dated complete prices. Never prolong a sale
// because a phone kept the page open across a day boundary.
export function onDay(item, day) {
  let row = item;
  const replacement = item.future
    ?.filter(
      (f) => f.terms && f.day <= day && (!f.terms.ends || f.terms.ends >= day),
    )
    .at(-1);
  if (replacement)
    row = {
      ...item,
      ...replacement.terms,
      starts: replacement.day,
      price: replacement.price,
      future: item.future.filter((f) => f.day > day),
      scheduled: true,
    };
  if ((row.ends && row.ends < day) || row.limitEvidence?.through < day)
    return null;
  const upcoming = !!row.starts && row.starts > day;
  return !!row.upcoming === upcoming ? row : { ...row, upcoming };
}

// ISO dates are Copenhagen calendar days. Subtract whole dates, including
// across the clock changes in March and October.
let cutoffs;
export function priceAge(row, day) {
  if (row.starts && row.ends && row.ends < "2099") return "fresh";
  if (cutoffs?.day !== day) {
    const since = (days) =>
      new Date(Date.parse(day) - days * 86400000).toISOString().slice(0, 10);
    cutoffs = {
      day,
      fresh: since(priceAgeLimits.freshDays),
      visible: since(priceAgeLimits.visibleDays),
    };
  }
  if (row.sourceDay < cutoffs.visible) return "hidden";
  return row.sourceDay < cutoffs.fresh ? "stale" : "fresh";
}

export function asOf(items, upcoming, day) {
  const available = [],
    later = [],
    agedOut = [];
  for (const rows of [items, upcoming]) {
    for (const i of rows) {
      const current = onDay(i, day);
      if (!current) continue;
      const age = priceAge(current, day);
      if (age === "hidden") {
        agedOut.push(current);
        continue;
      }
      (current.upcoming ? later : available).push(
        age === "stale" ? { ...current, stale: true } : current,
      );
    }
  }
  return { available, later, agedOut };
}
