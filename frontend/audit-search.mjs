// Exercise the phone's search functions on the same local snapshot as FastAPI.
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import assert from "node:assert/strict";
import { asOf } from "./src/calendar.js";
import { addRow, registers, searchPool } from "./src/catalogue.js";
import { displayOffers, eligible } from "./src/filters.js";
import { groupProducts, indexProducts } from "./src/products.js";
import { lookup } from "./src/search.js";

const report = JSON.parse(
  readFileSync(
    process.argv[2] ??
      new URL("../data/benchmark/results.json", import.meta.url),
    "utf8",
  ),
);
const { day, items, upcoming, stores } = JSON.parse(
  gunzipSync(readFileSync(new URL("../data/dk.mobile.gz", import.meta.url))),
);
assert.equal(day, report.day, "Refresh the benchmark report for this snapshot");
const { available, later } = asOf(items, upcoming, day);
const scope = { channel: "store" },
  shops = new Set(Object.keys(stores));
const products = indexProducts(available, later),
  table = registers();
for (const row of available) addRow(table, row);
const pool = available.filter((r) => eligible(r, scope));
const differences = [];
for (const [q, expected] of Object.entries(report.queries)) {
  const raw = displayOffers(
    lookup(searchPool(table, pool, q, scope), q, "best", shops),
  );
  const { rows } = groupProducts(raw, q, products, shops, scope, day);
  const top = rows.slice(0, 5).map((r) => r.id);
  if (
    raw.length !== expected.offers ||
    rows.length !== expected.results ||
    top.join() !== expected.top.join()
  ) {
    differences.push({
      q,
      offers: raw.length,
      results: rows.length,
      top,
      expected,
    });
  }
}
console.log(
  Object.keys(report.queries).length,
  "queries checked,",
  differences.length,
  "differences",
);
if (differences.length) {
  console.error(JSON.stringify(differences, null, 2));
  process.exitCode = 1;
}
