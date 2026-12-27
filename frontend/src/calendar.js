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

export function asOf(items, upcoming, day) {
  const cutoff = new Date(Date.parse(day) - 3 * 86400000)
    .toISOString()
    .slice(0, 10);
  const available = [],
    later = [];
  for (const rows of [items, upcoming]) {
    for (const i of rows) {
      const current = onDay(i, day);
      if (!current) continue;
      const stale =
        current.sourceDay &&
        current.sourceDay < cutoff &&
        !(current.starts && current.ends && current.ends < "2099");
      (current.upcoming ? later : available).push(
        stale ? { ...current, stale: true } : current,
      );
    }
  }
  return { available, later };
}
