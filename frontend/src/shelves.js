import rules from "../../shared/dk-shelves.json" with { type: "json" };

export const departments = rules.departments;
export const labels = rules.labels;

function words(text) {
  return (text || "")
    .toLowerCase()
    .replaceAll("&", " og ")
    .replace(/[^a-z0-9æøåéü]+/g, " ")
    .trim();
}

export function labelEvidence(row, label) {
  if (!label || row.groupOffer || row.variants || row.variantConflict)
    return "";
  const name = " " + words(row.name) + " ";
  if (/ (?:eller|or|ikke|non|konventionel|konventionelle) /.test(name))
    return "";
  if (row.badges?.includes(label)) return "retailer";
  return labels[label].terms.some(
    (term) =>
      name.includes(" " + term + " ") && !name.includes(" uden " + term + " "),
  )
    ? "name"
    : "";
}

export function inDepartment(row, department) {
  const rule = departments[department];
  if (department === "frozen" && row.frozen) return true;
  if (
    rule.kinds.includes(row.kind) ||
    rule.categories.includes(words(row.category))
  )
    return true;
  if (row.kind && department !== "frozen") return false;
  const name = words(row.name).replace(
    /^(?:(?:øko|økologisk|økologiske|dansk|danske|frisk|friske) )+/,
    "",
  );
  return rule.names.some(
    (term) => name === term || name.startsWith(term + " "),
  );
}

export function shelfRows(rows, department, label) {
  if (!department && !label) return rows;
  return rows.filter(
    (row) =>
      (!department || inDepartment(row, department)) &&
      (!label || labelEvidence(row, label)),
  );
}
