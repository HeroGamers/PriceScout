import { lines } from "./snapshot.js";
import { priceAge } from "./calendar.js";
import { hasCode } from "./search.js";
import { channel } from "./filters.js";

export const numericCode = (code) => /^(?:\d{8}|\d{12,14})$/.test(code);
export function validCode(code) {
  if (!numericCode(code) || /^0+$/.test(code)) return false;
  return (
    [...code]
      .reverse()
      .reduce((s, d, j) => s + Number(d) * (j % 2 ? 3 : 1), 0) %
      10 ===
    0
  );
}
export function localCode(code) {
  return /^.(?:02|04|2)/.test(code.padStart(14, "0"));
}
// A row can suppress a lookup only if it can actually appear as a current
// price in the scan. A grouped flyer or an ambiguous pack is not a match.
function currentPack(row, day) {
  return (
    !row.stale &&
    priceAge(row, day) === "fresh" &&
    !row.upcoming &&
    !(row.starts > day || row.ends < day || row.limitEvidence?.through < day) &&
    (!row.branchId || row.sourceDay === day) &&
    !row.groupOffer &&
    !row.variants &&
    !row.variantConflict &&
    !row.sizeConflict &&
    !row.strengthConflict &&
    !row.fromPrice &&
    !row.variableWeight &&
    !row.machineRead &&
    Number.isSafeInteger(row.price) &&
    row.price > 0
  );
}
export function missingStores(shops, indexed, selected, online, channel, day) {
  const fresh = new Set(
    indexed
      .filter((r) => !r.member && !r.area && currentPack(r, day))
      .map((r) => r.store),
  );
  return selected.filter(
    (id) =>
      Object.hasOwn(shops, id) &&
      !fresh.has(id) &&
      (channel === "all" ||
        (online.includes(id) ? "online" : "store") === channel),
  );
}

// Cache the supported shop list, never the shopper's barcode. Restoring a page
// or typing a normal search cannot start a scan.
let sources;
export function checkSources() {
  return (sources ??= fetch("/api/v1/checks/sources")
    .then(async (response) => {
      if (!response.ok) throw Error();
      const { stores } = await response.json();
      if (!stores || typeof stores !== "object") throw Error();
      return stores;
    })
    .catch((error) => {
      sources = undefined;
      throw error;
    }));
}

export function scanPrices(code, indexed, batch, day, local = false) {
  const rows = new Map();
  for (const row of [
    ...indexed,
    ...(batch?.items || []),
    ...(batch?.branches || []),
  ]) {
    if (
      !hasCode(row.codes || [], code) ||
      Boolean(row.area) !== local ||
      !currentPack(row, day)
    )
      continue;
    // A provider and the store itself may report the same pack in one
    // scan. Only compare prices with the same purchase conditions.
    const key = JSON.stringify([
      row.store,
      row.area,
      channel(row),
      row.qty,
      row.unit,
      row.member ? row.memberProgram || "member" : null,
      row.minimumUnits || 1,
      row.limit,
      row.bundle?.count,
      row.bundle?.price,
      Boolean(row.limited),
    ]);
    const old = rows.get(key);
    // The direct shelf observation comes last. Keep any different price
    // used by the catalogue and basket visible beside it.
    if (row.branchId && old && !old.branchId && row.price !== old.price)
      rows.set(key, { ...row, cataloguePrice: old.price });
    else if (!old || row.branchId || row.price < old.price) rows.set(key, row);
  }
  return Array.from(rows.values()).sort(
    (a, b) => a.price - b.price || a.store.localeCompare(b.store),
  );
}

export async function readCheck(response, onprogress) {
  if (!response.headers.get("content-type")?.includes("application/x-ndjson"))
    return response.json();
  const chunks = response.body?.getReader
    ? lines(response.body)
    : (await response.text()).split("\n");
  let latest;
  for await (const line of chunks) {
    if (!line) continue;
    latest = JSON.parse(line);
    if (latest.partial || latest.status === "pending") onprogress?.(latest);
  }
  if (!latest || latest.partial) throw Error("Incomplete price check");
  return latest;
}

export async function checkCode(
  code,
  signal,
  refresh = false,
  stores,
  onprogress,
) {
  if (!validCode(code) || localCode(code)) throw Error("Invalid barcode.");
  let latest;
  for (let n = 0; n < 6; n++) {
    const r = await fetch("/api/v1/checks", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(onprogress ? { Accept: "application/x-ndjson" } : {}),
      },
      body: JSON.stringify({ code, refresh: refresh || undefined, stores }),
      signal,
    });
    if (!r.ok) throw Error("Opslaget mislykkedes.");
    const result = await readCheck(r, onprogress);
    if (result.status !== "pending") return result;
    latest = result;
    if (n < 5) await new Promise((resolve) => setTimeout(resolve, 2000));
    signal?.throwIfAborted();
  }
  return latest;
}
