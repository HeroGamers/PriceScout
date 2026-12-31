import { savedPrices } from "./watch.js";
import { evaluateWatches, ruleKey } from "./searchWatches.js";

// The collector and Saved page use the same pack, code, member and date checks.
export function alertMatches({ preferences, references }, active) {
  const { stores, targets, rules, member, area, channel } = preferences;
  const settings = { member, area, channel, onlyOffers: false };
  const { table, available, later, day } = active;
  const matches = Object.create(null);
  for (const { id, best, hit, target } of savedPrices(
    Object.keys(targets),
    references,
    targets,
    table.byId,
    table.byCode,
    later,
    stores,
    settings,
    day,
  )) {
    if (hit) matches[JSON.stringify(["item", id, target])] = best.price;
  }
  for (const { rule, best, hit } of evaluateWatches(
    rules,
    table,
    available,
    later,
    stores,
    settings,
    day,
  )) {
    if (hit)
      matches[
        JSON.stringify(["search", ruleKey(rule), rule.unit, rule.target])
      ] = best.price;
  }
  return matches;
}

export async function alertDevice(device, active, vapid, send) {
  const matches = alertMatches(device, active);
  const changed = Object.entries(matches).some(
    ([id, price]) =>
      !Object.hasOwn(device.previous, id) || price < device.previous[id],
  );
  if (!changed) return { matches };
  try {
    await send(
      device.subscription,
      JSON.stringify({ language: device.preferences.language }),
      {
        TTL: 8 * 3600,
        urgency: "normal",
        topic: "pricescout",
        timeout: 5000,
        vapidDetails: vapid,
      },
    );
    return { matches, sent: true };
  } catch (error) {
    // Don't persist a new baseline on a transient push-service failure.
    return [404, 410].includes(error.statusCode)
      ? { expired: true }
      : { retry: true };
  }
}
