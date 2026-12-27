export const itemPath = (row, packs = 0) =>
  "/?item=" + encodeURIComponent(row.id) + (packs ? "&packs=" + packs : "");

// Only accept Danish names on input. Keep duplicates visible to quantity validation.
const legacy = new Map([
  ["vare", "item"],
  ["produkt", "product"],
  ["antal", "packs"],
  ["stk", "pieces"],
  ["emballage", "container"],
]);

export function linkParams(search) {
  const params = new URLSearchParams(search);
  for (const [oldName, name] of legacy) {
    for (const value of params.getAll(oldName)) params.append(name, value);
    params.delete(oldName);
  }
  return params;
}
