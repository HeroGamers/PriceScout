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
export function missingStores(shops, indexed, selected, online, channel) {
  const fresh = new Set(
    indexed
      .filter((r) => !r.stale && !r.member && !r.area && !r.upcoming)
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

export async function checkCode(code, signal, refresh = false, stores) {
  if (!validCode(code) || localCode(code)) throw Error("Invalid barcode.");
  let latest;
  for (let n = 0; n < 6; n++) {
    const r = await fetch("/api/v1/checks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code, refresh: refresh || undefined, stores }),
      signal,
    });
    if (!r.ok) throw Error("Opslaget mislykkedes.");
    const result = await r.json();
    if (result.status !== "pending") return result;
    latest = result;
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  return latest;
}
