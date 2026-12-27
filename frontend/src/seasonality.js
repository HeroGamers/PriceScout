import { changes, isoDay } from "./history.js";

const DAY = 86400000;
const RECOVERY = 35;
const key = (n) => new Date(n * DAY).toISOString().slice(0, 7);

// Mirror backend/patterns.py against the sparse series already on the
// phone, including offline. Never infer a daily observation between changes.
export function monthlyDrops(item, day) {
  if (item.sizeConflict || item.flyer || item.groupOffer || item.upcoming)
    return null;
  const points = changes(item);
  if (points.length < 12) return null;
  const today = Date.parse(day) / DAY;
  const cutoff = new Date((today - RECOVERY + 1) * DAY);
  const boundary = (offset) =>
    Date.UTC(cutoff.getUTCFullYear(), cutoff.getUTCMonth() + offset, 1) / DAY;
  const since = boundary(-24) - RECOVERY - 60;
  const months = Array.from({ length: 24 }, (_, index) => ({
    month: key(boundary(index - 24)),
    records: 0,
    starts: [],
  }));
  const byMonth = new Map(months.map((m) => [m.month, m]));
  let previous = 0,
    before = 0,
    active = null;
  for (let i = points.length - 1; i >= 0; i--) {
    const [stamp, price] = points[i];
    const date = isoDay(stamp);
    const t = Date.parse(date) / DAY;
    if (t < since || t > today || !(price > 0)) continue;
    const month = byMonth.get(date.slice(0, 7));
    if (month) month.records++;
    if (active && t - active.start > RECOVERY) active = null;
    if (active) {
      if (price * 100 >= active.base * 95) {
        byMonth
          .get(active.date.slice(0, 7))
          ?.starts.push({ day: active.date, low: active.low });
        active = null;
      } else active.low = Math.min(active.low, price);
    } else if (
      previous &&
      t > before &&
      t - before <= 60 &&
      price * 100 <= previous * 85
    ) {
      active = { start: t, date, base: previous, low: price };
    }
    previous = price;
    before = t;
  }
  const years = [months.slice(0, 12), months.slice(12)];
  if (years.some((a) => a.filter((m) => m.records).length < 6)) return null;
  const totals = years.map((a) => a.reduce((n, m) => n + m.starts.length, 0));
  const count = totals[0] + totals[1];
  if (Math.min(...totals) < 2 || count < 6) return null;
  const repeated = years[0]
    .filter((m, i) => m.starts.length && years[1][i].starts.length)
    .map((m) => Number(m.month.slice(-2)))
    .sort((a, b) => a - b);
  return {
    from: months[0].month,
    through: months.at(-1).month,
    recovery_days: RECOVERY,
    count,
    repeated_months: repeated,
    months,
  };
}
