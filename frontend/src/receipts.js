// Receipt amounts are signed line totals in øre. The raw import, filenames,
// payment identifiers and photos aren't part of the persisted schema.
const types = ["goods", "discount", "deposit"];
const maxRows = 200;
const maxMoney = 99_999_999;
const stores = [
  "REMA 1000",
  "Netto",
  "BilkaToGo",
  "Bilka",
  "føtex",
  "Lidl",
  "365discount",
  "SuperBrugsen",
  "Kvickly",
  "Dagli'Brugsen",
  "Brugsen",
  "MENY",
  "SPAR",
  "Min Købmand",
  "Nemlig",
  "Løvbjerg",
  "ABC Lavpris",
  "Coop",
];
const storeKey = (value) =>
  value.toLocaleLowerCase("da").replace(/[ '’.-]/g, "");
export function receiptAmount(value) {
  if (typeof value !== "string") return null;
  let text = value
    .trim()
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/^(\d{1,3}) (\d{3})(?=[,.]|$)/, "$1$2")
    .replace(/^([+-]) +/, "$1")
    .replace(/[−–]/g, "-")
    .replace(/ *(?:kr\.?|dkk)$/i, "")
    .replace(/[.,]-$/, ",00");
  if (text.endsWith("-")) text = "-" + text.slice(0, -1);
  if (/^-?\d{1,3}(?:\.\d{3})+,\d{1,2}$/.test(text))
    text = text.replaceAll(".", "");
  const match = /^([+-]?)(\d{1,6})(?:[,.](\d{1,2}))?$/.exec(text);
  if (!match) return null;
  const amount =
    Number(match[2]) * 100 + Number((match[3] || "").padEnd(2, "0"));
  return match[1] === "-" ? -amount : amount;
}
export function kr(ore) {
  return ore == null ? "" : (ore / 100).toFixed(2).replace(".", ",");
}
export function validDay(date) {
  if (typeof date !== "string" || !/^20\d\d-\d\d-\d\d$/.test(date))
    return false;
  const day = new Date(date + "T12:00:00Z");
  return (
    Number.isFinite(day.valueOf()) && day.toISOString().slice(0, 10) === date
  );
}
function findDate(text) {
  const first = text.match(/\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b/);
  const local = text.match(/\b(\d{1,2})[-/.](\d{1,2})[-/.]((?:20)?\d{2})\b/);
  const parts = first ? first.slice(1) : local?.slice(1).reverse();
  if (!parts) return "";
  const day = parts
    .map((n, i) => (i ? n.padStart(2, "0") : n.length === 2 ? "20" + n : n))
    .join("-");
  return validDay(day) ? day : "";
}
const privateText =
  /(?:@|https?:|www\.|\d{9,}|(?:\d[ -]?){12}|[*xX]{3,}\s*\d|(?:^|\s)(?:visa|mastercard|dankort|mobilepay|kort(?:nr|nummer|betaling)?|kontonr|medlems?nr|kundenr|cvr|bonnr|terminal|telefon|tlf|transaktion|kasse(?:nr)?|ekspedient|kundeklub|adresse|kortholder|authori[sz]ation)(?:\s|[.:#-]|$))/i;
const safeText = (text, limit) =>
  typeof text === "string" &&
  text.trim() &&
  text.length <= limit &&
  !privateText.test(text) &&
  !/\p{Cc}/u.test(text);
const totalLabel =
  /^(?:i\s*alt(?:\s+(?:dkk|kr\.?|inkl\.?\s*moms|at betale))?|total(?:\s+(?:dkk|kr\.?|amount|inkl\.?\s*moms|at betale))?|til betaling|tilsammen|beløb(?:\s+dkk)?|at betale|to pay|grand total|sum)\s*:?\s*$/i;
const skip =
  /^(?:(?:heraf|inkl\.?|ekskl\.?|uden)\s+)?(?:moms|vat|subtotal|sub total|del(?:sum|total)|kontant|cash|byttepenge|tilbage|modtaget|afrunding|betalt|betaling|kort|change|du har sparet|samlet besparelse|sparet i alt|total savings|rabat i alt|total rabat|saldo|point|bonus saldo|antal varer|varer i alt|dato|tidspunkt|kvittering|betaling med)\b/i;
const deposit =
  /(?:^|\s)(?:retur\s*)?pant(?:[ABC]|\d+)?(?:\b|$)|flaskepant|deposit\b/i;
const discount = /(?:rabat|besparelse|discount|nedslag|kupon|coupon|^spar$)/i;
function importLine(raw) {
  // Support delimited exports where the final column is the line total.
  // Leave the Danish decimal comma intact.
  return raw
    .trim()
    .replace(/[−–]/g, "-")
    .replace(/[\t;]+/g, " ")
    .replace(/,(?=\s*"?[+-]?\d+[.,]\d{2}"?\s*$)/, " ")
    .replace(/"/g, "")
    .replace(/\s+/g, " ");
}
export const emptyLine = () => ({ name: "", kind: "goods", value: "" });
export const emptyDraft = (day) => ({
  day,
  store: "",
  paid: "",
  lines: [emptyLine()],
});

export function parseReceipt(raw, defaultDay) {
  const text = raw
    .slice(0, 60000)
    .replace(/\r\n?/g, "\n")
    .replace(/[\u00a0\u202f]/g, " ");
  const out = emptyDraft(findDate(text) || defaultDay);
  out.lines = [];
  let ended = false;
  let previous = "";
  for (const rawLine of text.split("\n")) {
    if (rawLine.length > 1024) continue;
    const last = previous;
    previous = "";
    const line = importLine(rawLine);
    if (!line) continue;
    if (!out.store) {
      const name = storeKey(line);
      out.store =
        stores.find(
          (s) =>
            name.startsWith(storeKey(s)) &&
            (!/^spar/i.test(s) || !/^spar\s+\d/i.test(line)),
        ) || "";
    }
    if (
      privateText.test(line) ||
      skip.test(line) ||
      /^\d{1,2}[./-]\d{1,2}[./-]\d{2,4}/.test(line)
    )
      continue;
    const match = line.match(
      /^(.+?)\s+([+-]?\s*\d{1,6}(?:\.\d{3})*[,.](?:\d{2}-?|-))\s*(?:kr\.?|dkk|[A-D*])?$/i,
    );
    if (!match) {
      if (
        !ended &&
        safeText(line, 75) &&
        /\p{L}/u.test(line) &&
        !/\d[.,]\d{2}/.test(line)
      )
        previous = line;
      continue;
    }
    let [, name, token] = match;
    name = name
      .trim()
      .replace(/^[*•]+\s*/, "")
      .replace(/\s+/g, " ");
    if (
      last &&
      /^\d+(?:[.,]\d+)?\s*(?:stk\.?|kg|g|l)?\s*[xáàa×]\s*\d+[.,]\d{2}$/i.test(
        name,
      )
    )
      name = last + " · " + name;
    let amount = receiptAmount(token);
    if (amount === null) continue;
    if (totalLabel.test(name)) {
      out.paid = kr(amount);
      ended = true;
      continue;
    }
    if (
      ended ||
      amount === 0 ||
      !/\p{L}/u.test(name) ||
      !safeText(name, 90) ||
      /^\d+(?:[,.]\d+)?\s*(?:stk\.?|kg|g|l)?\s*[xáàa@×]\s*$/i.test(name)
    )
      continue;
    const kind = deposit.test(name)
      ? "deposit"
      : discount.test(name)
        ? "discount"
        : "goods";
    if (kind === "discount") amount = -Math.abs(amount);
    out.lines.push({ name, kind, value: kr(amount) });
    if (out.lines.length > maxRows) break;
  }
  if (!out.lines.length) out.lines = [emptyLine()];
  return out;
}

export function totals(lines) {
  let spent = 0,
    pant = 0;
  for (const { kind, amount } of lines) {
    if (kind === "deposit") pant += amount;
    else spent += amount;
  }
  return { spent, pant, paid: spent + pant };
}

function validLine(line) {
  return (
    line &&
    safeText(line.name, 90) &&
    types.includes(line.kind) &&
    Number.isSafeInteger(line.amount) &&
    Math.abs(line.amount) <= maxMoney &&
    line.amount !== 0 &&
    (line.kind !== "discount" || line.amount < 0)
  );
}
function validEntry(entry) {
  return (
    entry &&
    safeText(entry.store, 50) &&
    validDay(entry.day) &&
    Array.isArray(entry.lines) &&
    entry.lines.length > 0 &&
    entry.lines.length <= maxRows &&
    entry.lines.every(validLine) &&
    Math.abs(totals(entry.lines).paid) <= maxMoney
  );
}
export function reviewed(draft) {
  const lines = draft.lines.map(({ name, kind, value }) => ({
    name: name.trim(),
    kind,
    amount: receiptAmount(value),
  }));
  const entry = { store: draft.store.trim(), day: draft.day, lines };
  if (!validEntry(entry) || receiptAmount(draft.paid) !== totals(lines).paid)
    return null;
  return entry;
}
export function editReceipt(entry) {
  return {
    store: entry.store,
    day: entry.day,
    paid: kr(totals(entry.lines).paid),
    lines: entry.lines.map(({ name, kind, amount }) => ({
      name,
      kind,
      value: kr(amount),
    })),
  };
}
export function duplicate(receipts, entry, except = -1) {
  return receipts.some(
    (other, i) =>
      i !== except &&
      other.day === entry.day &&
      storeKey(other.store) === storeKey(entry.store) &&
      totals(other.lines).paid === totals(entry.lines).paid,
  );
}
export function validHistory(value) {
  return (
    value &&
    Array.isArray(value.receipts) &&
    value.receipts.every(validEntry) &&
    Number.isInteger(value.budget) &&
    value.budget >= 0 &&
    value.budget <= maxMoney
  );
}
export function monthReport(receipts, month) {
  const rows = receipts
    .map((entry, i) => ({ ...entry, ...totals(entry.lines), i }))
    .filter((row) => row.day.startsWith(month + "-"))
    .sort((a, b) => b.day.localeCompare(a.day) || b.i - a.i);
  const shops = new Map();
  let spent = 0,
    pant = 0;
  for (const row of rows) {
    spent += row.spent;
    pant += row.pant;
    const key = storeKey(row.store);
    const shop = shops.get(key) || { name: row.store, spent: 0 };
    shop.spent += row.spent;
    shops.set(key, shop);
  }
  return {
    rows,
    spent,
    pant,
    paid: spent + pant,
    stores: [...shops.values()].sort((a, b) => b.spent - a.spent),
  };
}
