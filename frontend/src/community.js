import { codeKey } from "./search.js";

export function communityIndex(snapshot) {
  const result = new Map();
  if (
    snapshot?.market !== "DK" ||
    snapshot.currency !== "DKK" ||
    snapshot.minor_unit !== "øre"
  )
    return result;
  for (const row of snapshot.observations) {
    const key = codeKey(row.code);
    if (!result.has(key)) result.set(key, []);
    result.get(key).push(row);
  }
  return result;
}

export async function loadCommunity(portable) {
  if (portable) {
    if (!window.portableCommunity) return new Map();
    const bytes = Uint8Array.from(atob(window.portableCommunity), (c) =>
      c.charCodeAt(0),
    );
    return communityIndex(JSON.parse(new TextDecoder().decode(bytes)));
  }
  const r = await fetch("/api/v1/community/prices");
  return r.ok ? communityIndex(await r.json()) : new Map();
}

export function sightings(index, codes) {
  const rows = new Map();
  for (const code of codes) {
    for (const row of index.get(codeKey(code)) || []) rows.set(row.id, row);
  }
  return [...rows.values()].sort(
    (a, b) => b.date.localeCompare(a.date) || b.id - a.id,
  );
}
