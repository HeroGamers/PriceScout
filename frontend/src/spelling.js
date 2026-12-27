import rules from "../../shared/dk-spellings.json" with { type: "json" };

// Search only. Keep product names and comparison keys intact.
export const unaccent = (text) =>
  text
    .toLowerCase()
    .normalize("NFD")
    .replaceAll("a\u030a", "å")
    .replace(/[\u0300-\u036f]/g, "");

const letters = Object.entries(rules.letters);
export function alternatives(text) {
  let forms = [text];
  for (const [letter, replacements] of letters) {
    if (text.includes(letter))
      forms = forms.concat(
        forms.flatMap((s) => replacements.map((r) => s.replaceAll(letter, r))),
      );
  }
  return forms.slice(1);
}
export function vocabulary(terms) {
  const names = [...terms, ...rules.terms];
  const result = new Map();
  for (const name of names)
    for (const alt of alternatives(name)) result.set(alt, name);
  for (const name of names) result.set(name, name);
  return result;
}

export function searchable(text) {
  if (!/[æøå]/.test(text)) return text;
  return [
    text,
    ...text
      .split(" ")
      .filter((t) => /[æøå]/.test(t))
      .flatMap(alternatives),
  ].join(" ");
}

export function placeKey(name) {
  return unaccent(name)
    .replace(/ø|oe/g, "o")
    .replace(/æ|ae|å|aa/g, "a")
    .replace(/[^a-z0-9]/g, "");
}
