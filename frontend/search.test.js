import {
  additionalFees,
  baskets,
  cartFor,
  distinctPlans,
  feeTotal,
  historicLow,
  pricePlans,
  storeChoices,
  validFees,
} from "./src/basket.js";
import { compareBasket } from "./src/basketComparison.js";
import test from "node:test";
import { missingStores, scanPrices, readCheck } from "./src/barcode.js";
import {
  departments,
  labels,
  labelEvidence,
  shelfRows,
} from "./src/shelves.js";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import danish from "./src/da.json" with { type: "json" };
import {
  comparisonCategory,
  cost,
  gauge,
  lineDetail,
  lookup,
  norm,
  packLabel,
} from "./src/search.js";

import { packOptions, packAddition } from "./src/packs.js";
import { piecePath, pieceRequest, readPieces } from "./src/packs.js";

const can = {
  pieces: 1,
  pieceSize: 500,
  family: "monster ultra white",
  id: "a",
  store: "A",
  price: 1000,
  qty: 500,
  unit: "ml",
  key: "monster ultra white",
  codes: ["5060337502290"],
  h: [
    ["20261220", 1000],
    ["20261103", 800],
  ],
};
const box = {
  ...can,
  id: "b",
  store: "B",
  price: 7900,
  qty: 4000,
  codes: [],
  name: "8 dåser",
  pieces: 8,
};
test("literal English interface labels have Danish translations", () => {
  const root = new URL("./src/", import.meta.url);
  const missing = [];
  for (const file of readdirSync(root, { recursive: true })) {
    if (!/\.(svelte|js)$/.test(file)) continue;
    const source = readFileSync(new URL(file, root), "utf8");
    const calls = /\b(?:translate|t)\(\s*("(?:[^"\\]|\\.)*")\s*[,)]/g;
    for (const [, literal] of source.matchAll(calls)) {
      const label = JSON.parse(literal).trim();
      if (label && !Object.hasOwn(danish, label)) missing.push([file, label]);
    }
  }
  assert.deepEqual(missing, []);
});

test("shelf filters distinguish name evidence, retailer labels and mixed offers", () => {
  for (const { title } of [
    ...Object.values(departments),
    ...Object.values(labels),
  ])
    assert.ok(danish[title], title);
  const rows = [
    { name: "Økologisk skyr", category: "Mejeri" },
    { name: "Skyr", category: "Mejeri-og-aeg", badges: ["organic", "keyhole"] },
    { name: "DANSKE ØKO. GULERØDDER" },
    { name: "Økonomipakke", category: "Mejeri" },
    { name: "Øko mælk eller yoghurt", kind: "milk" },
    { name: "Økologiske æg", kind: "egg", groupOffer: true },
    { name: "Non-organic juice", category: "Juice" },
    { name: "Kokosmælk", kind: "coconut-milk" },
  ];
  assert.equal(shelfRows(rows, "", ""), rows);
  assert.deepEqual(shelfRows(rows, "dairy", "organic"), rows.slice(0, 2));
  assert.deepEqual(shelfRows(rows, "produce", "organic"), [rows[2]]);
  assert.deepEqual(shelfRows(rows, "", "organic"), rows.slice(0, 3));
  assert.deepEqual(shelfRows(rows, "pantry", ""), [rows[7]]);
  assert.equal(labelEvidence(rows[0], "organic"), "name");
  assert.equal(labelEvidence(rows[1], "organic"), "retailer");
  assert.equal(labelEvidence({ name: "Fuldkornsbrød" }, "wholegrain"), "");
  assert.equal(labelEvidence({ name: "MSC fiskefilet" }, "msc"), "name");
  assert.equal(labelEvidence({ name: "Laks uden MSC" }, "msc"), "");
});

test("English and Danish category shortcuts run equivalent searches", () => {
  const { name, unit } = comparisonCategory({ kind: "onion" });
  assert.deepEqual([name, unit], ["Onions", "per kg"]);
  assert.equal(danish[name], "Løg");
  assert.equal(danish[unit], "pr. kg");
  assert.equal(querySpec(name).kind, "onion");
  const categories = new Set(
    [...Object.values(dkStaples), ...Object.values(beverages)].map(
      ([kind]) => kind,
    ),
  );
  for (const kind of [
    ...categories,
    "asparagus",
    "energy",
    "pepsi-max",
    "monster",
  ]) {
    const { name } = comparisonCategory({ kind });
    assert.equal(querySpec(name).kind, kind, name);
    assert.deepEqual(querySpec(name), querySpec(danish[name] || name), name);
  }
  const t = (text) => text.replace(text.trim(), danish[text.trim()]);
  const eggs = { kind: "egg", packCount: 6, price: 1800 };
  assert.equal(amount(eggs, t), "6 stk.");
  assert.equal(unavailable({ limit: 3 }, 4, "", t), "Maks. 3 stk.");
});
test("basket labels preserve brands and different sizes without repeating the same pack", () => {
  const butter = {
    name: "Egelykke · Saltet smør 200g · Saltet smør",
    store: "fotex",
    unit: "g",
    qty: 200,
  };
  assert.equal(packLabel(butter), "Saltet smør · 200 g");
  assert.equal(packLabel(butter, true), "Egelykke · Saltet smør · 200 g");
  assert.equal(
    packLabel({ ...butter, name: "Smør · 0,2 kg" }, true),
    "Smør · 200 g",
  );
  assert.equal(
    packLabel({ ...butter, name: "Smør 250 g" }),
    "Smør 250 g · 200 g",
  );
  assert.equal(
    packLabel({ ...butter, name: "Smør 200g", sizeConflict: true }),
    "Smør 200g",
  );
});
test("individual drink links keep the count distinct from whole packs", () => {
  const selected = { ...can, kind: "monster", flavour: "Ultra White" };
  const parse = (raw) => readPieces(new URLSearchParams(raw));
  assert.equal(pieceRequest(selected, [can, box], null).count, 8);
  assert.equal(pieceRequest(selected, [can], null), null);
  assert.equal(
    pieceRequest(
      { ...selected, variants: true },
      [can, box],
      parse("pieces=9"),
    ),
    null,
  );
  const pick = parse("pieces=9&container=can");
  assert.equal(pieceRequest(selected, [can], pick).initialContainer, "can");
  assert.equal(piecePath(selected, pick), "/?item=a&pieces=9&container=can");
  assert.equal(parse("pieces=48").count, 48);
  for (const input of [
    "pieces=0",
    "pieces=49",
    "pieces=3&pieces=4",
    "pieces=-2",
    "pieces=5.1",
    "pieces=9&packs=5",
    "pieces=9&container=mug",
    "pieces=2&container=can&container=bottle",
  ])
    assert.equal(parse(input), null, input);
});
test("cordial yield is labelled independently of the bottle volume", () => {
  const bottle = { preparedMl: 5000, qty: 500, unit: "ml" };
  assert.equal(lineDetail(bottle), "500 ml · Makes 5 l diluted");
  assert.equal(lineDetail({ ...bottle, qty: 0 }), "Makes 5 l diluted");
});
test("eight singles versus a pack, including offer ceilings", () => {
  assert.deepEqual(
    packOptions([can, box], 8).map((x) => x.price),
    [7900, 8000],
  );
  assert.equal(cost({ ...can, limit: 6, over: 1400 }, 8), 8800);
  assert.equal(packOptions([box], 7).length, 0);
});
test("complete baskets only, and the same barcode never overrides a size mismatch", () => {
  const cheaper = { ...can, price: 800, store: "B" };
  const map = new Map([[can.codes[0], [cheaper, { ...box, price: 1 }]]]);
  assert.deepEqual(
    baskets([can, box], { a: 2, b: 1 }, ["A", "B"], map).map((p) => [
      p.store,
      p.total,
    ]),
    [
      [null, 9500],
      ["B", 9500],
    ],
  );
  assert.equal(baskets([can, box], { a: 2, b: 1 }, ["A"], map).length, 0);
});
test("charge once per seller and drop an expensive stop in a four-shop plan", () => {
  const shops = ["a", "b", "c", "d"];
  const prices = [
    [100, 0, 0, 0],
    [0, 200, 0, 0],
    [0, 0, 300, 0],
    [500, 0, 0, 100],
  ].map(
    (row, i) =>
      new Map(
        row.flatMap((price, j) =>
          price
            ? [
                [
                  shops[j],
                  {
                    row: { id: shops[j] + i, store: shops[j], codes: [] },
                    n: 1,
                    price,
                  },
                ],
              ]
            : [],
        ),
      ),
  );
  const fees = validFees(
    { a: 100, b: -1, c: 1.5, d: 499, e: 10 },
    { a: "x", b: "x", c: "x", d: "x" },
  );
  assert.deepEqual(fees, { a: 100, d: 499 });
  const normal = pricePlans(prices, shops)[0];
  assert.equal(normal.total, 700);
  assert.equal(normal.sellers.length, 4);
  const adjusted = pricePlans(prices, shops, fees)[0];
  assert.equal(adjusted.total, 1200);
  assert.equal(adjusted.fee, 100);
  assert.deepEqual(adjusted.sellers, ["a", "b", "c"]);
  assert.equal(adjusted.subtotal, 1100);
  assert.equal(feeTotal(fees, ["a", "b", "a"]), 100);
  assert.deepEqual(additionalFees(fees, [{ store: "a" }]), { d: 499 });
  const one = distinctPlans(pricePlans(prices.slice(0, 1), shops, fees));
  assert.equal(one.length, 1);
  assert.equal(one[0].kind, "single");
});
function storePrices(matrix, shops) {
  return matrix.map(
    (prices, i) =>
      new Map(
        prices.flatMap((price, j) =>
          price == null
            ? []
            : [
                [
                  shops[j],
                  {
                    row: { store: shops[j], id: shops[j] + i, codes: [] },
                    price,
                    n: 1,
                  },
                ],
              ],
        ),
      ),
  );
}

test("weekly basket shows the cost of fewer stops relative to the chosen store", () => {
  const stores = ["a", "b", "c", "d"];
  const prices = storePrices(
    [
      [1000, 3000, 4000, 4000],
      [2000, 1000, 4000, 4000],
      [1500, 2500, 1000, 4000],
      [1100, 2500, 2500, 1000],
    ],
    stores,
  );
  const plans = distinctPlans(pricePlans(prices, stores));
  const options = storeChoices(plans);
  assert.deepEqual(
    options.map((p) => [p.count, p.plan.total, p.saving, p.extra, p.best]),
    [
      [1, 5600, null, false, false],
      [2, 4600, 1000, false, false],
      [3, 4100, 1500, true, false],
      [4, 4000, 1600, false, true],
    ],
  );
  assert.equal(storeChoices(plans, "b")[1].saving, 4400);
  assert.equal(storeChoices(plans, "b").at(-1).saving, 5000);
  const restricted = distinctPlans(pricePlans(prices, ["a", "b"]));
  assert.equal(restricted[0].total, 4600);
  assert.deepEqual(restricted[0].sellers, ["a", "b"]);
  assert.deepEqual(pricePlans(prices, []), []);
  assert.deepEqual(
    storeChoices(plans, "unknown").map((p) => p.saving),
    [null, null, null, null],
  );
  const tied = storeChoices(
    distinctPlans(pricePlans(prices, stores, { b: 1000, c: 500, d: 100 })),
  );
  assert.equal(tied.length, 1);
  assert.equal(tied[0].plan.store, "a");
  assert.equal(tied[0].best, true);
});

test("a stale basket item can identify a current equivalent without pricing the stale listing", () => {
  const old = { ...can, stale: true, price: 1 };
  const replacement = { ...can, id: "fresh", store: "B", price: 1400 };
  const second = { ...box, id: "second", store: "B", price: 8000, codes: [] };
  const table = {
    byCode: new Map([[can.codes[0], [old, replacement]]]),
    kinds: new Map(),
  };
  const report = compareBasket(
    [old, second],
    { a: 2, second: 1 },
    [],
    ["A", "B"],
    table,
    { channel: "all" },
    {},
  );
  assert.equal(report.plans[0].total, 10800);
  assert.deepEqual(cartFor(report.plans[0]), { fresh: 2, second: 1 });
  assert.equal(report.coverage.find((s) => s.store === "A").matches, 0);
});

test("a cheaper single store keeps its real stop count and tied shops keep the selected store", () => {
  const shops = ["a", "b", "c"];
  const prices = storePrices(
    [
      [1000, 1000, 1500],
      [1200, 1200, 1500],
    ],
    shops,
  );
  const plans = distinctPlans(pricePlans(prices, shops));
  const tied = storeChoices(plans, "b");
  assert.equal(tied.length, 1);
  assert.equal(tied[0].plan.store, "b");
  assert.equal(tied[0].best, true);
  const selected = storeChoices(plans, "c");
  assert.deepEqual(
    selected.map((c) => [c.count, c.plan.store, c.saving]),
    [
      [1, "c", null],
      [1, "a", 800],
    ],
  );
  assert.notEqual(selected[0].id, selected[1].id);
});

test("the shortest complete trip stays visible when two stores cannot supply the basket", () => {
  const shops = ["a", "b", "c", "d"];
  const prices = storePrices(
    [
      [1000, null, null, null],
      [null, 1000, null, null],
      [null, null, 1000, null],
      [1200, null, null, 800],
    ],
    shops,
  );
  const choices = storeChoices(distinctPlans(pricePlans(prices, shops)));
  assert.deepEqual(
    choices.map((c) => [c.count, c.plan?.total, c.extra, c.best]),
    [
      [1, undefined, false, false],
      [2, undefined, false, false],
      [3, 4200, false, false],
      [4, 3800, false, true],
    ],
  );
});

test("large lists flag a partial search while keeping the exact single and pair prices", () => {
  const shops = Array.from({ length: 16 }, (_, i) => "shop" + i);
  const prices = storePrices(
    shops.map((_, i) => shops.map((_, j) => (i === j ? 100 : 200))),
    shops,
  );
  const plans = distinctPlans(pricePlans(prices, shops));
  const choices = storeChoices(plans);
  assert.ok(plans.every((p) => p.limited));
  assert.equal(choices[0].plan.total, 3100);
  assert.equal(choices[1].plan.total, 3000);
  assert.equal(choices.at(-1).plan.total, 1600);
  assert.equal(choices.at(-1).saving, 1500);
});

test("store allowances agree with exhaustive assignments including fees, ties and gaps", () => {
  let seed = 193;
  const random = (n) => (seed = (seed * 16807) % 2147483647) % n;
  const shops = ["a", "b", "c", "d", "e"];
  for (let t = 0; t < 100; t++) {
    const prices = storePrices(
      shops.map(() =>
        shops.map(() => (random(3) ? (1 + random(9)) * 100 : null)),
      ),
      shops,
    );
    const fees = Object.fromEntries(shops.map((s) => [s, random(4) * 100]));
    const expected = new Map();
    function visit(i, sellers, total) {
      if (i === prices.length) {
        const count = sellers.size;
        expected.set(
          count,
          Math.min(
            expected.get(count) ?? Infinity,
            total + feeTotal(fees, sellers),
          ),
        );
        return;
      }
      for (const [s, c] of prices[i])
        visit(i + 1, new Set([...sellers, s]), total + c.price);
    }
    visit(0, new Set(), 0);
    const plans = storeChoices(distinctPlans(pricePlans(prices, shops, fees)));
    for (let k = 1; k <= shops.length; k++) {
      const best = Math.min(
        ...[...expected]
          .filter(([count]) => count <= k)
          .map(([, total]) => total),
      );
      assert.equal(
        plans.filter((p) => p.plan && p.count <= k).at(-1)?.plan.total ??
          Infinity,
        best,
      );
    }
  }
});

test("store gaps require a reviewed substitute before comparing totals", () => {
  const milk = {
    id: "milk",
    store: "a",
    codes: [],
    kind: "milk",
    name: "Minimælk",
    price: 1100,
    qty: 1000,
    unit: "ml",
  };
  const butter = {
    id: "butter",
    store: "b",
    codes: [],
    kind: "butter",
    name: "Saltet smør",
    price: 800,
    qty: 200,
    unit: "g",
  };
  const swap = {
    ...butter,
    id: "other",
    store: "a",
    name: "Andet mærke smør saltet",
    price: 1000,
    limit: 2,
    bundle: { count: 2, price: 1800 },
  };
  const table = {
    byCode: new Map(),
    kinds: new Map([
      [
        "butter",
        [
          swap,
          ...[
            { name: "Usaltet smør" },
            { qty: 150 },
            { stale: true },
            { upcoming: true },
            { limit: 1 },
            { variants: true },
            { member: true },
            { online: true },
            { area: "herning" },
            { variableWeight: true },
            { sizeConflict: true },
            { packCount: 2 },
            { fromPrice: true },
            { variantConflict: true },
          ].map((extra, i) => ({ ...swap, id: "bad" + i, price: 1, ...extra })),
        ],
      ],
    ]),
  };
  const cart = { milk: 1, butter: 2 };
  const quote = (swaps = {}, stores = ["a", "b"], settings = {}) =>
    compareBasket(
      [milk, butter],
      cart,
      [],
      stores,
      table,
      { channel: "store", ...settings },
      { a: 100, b: 50 },
      swaps,
    );
  const original = quote();
  assert.equal(original.coverage[0].matches, 1);
  assert.equal(original.coverage[0].possible, 1);
  assert.deepEqual(
    original.groups[1].suggestions.get("a").map((c) => c.row.id),
    ["other"],
  );
  assert.equal(original.plans[0].total, 2850);
  assert.equal(original.plans[0].sellers.length, 2);
  assert.ok(storeChoices(original.plans).every((p) => p.saving === null));
  const approved = { butter: { a: "other" } };
  const next = quote(approved);
  const steps = storeChoices(next.plans);
  assert.deepEqual(cartFor(steps[0].plan), { milk: 1, other: 2 });
  assert.equal(steps[0].plan.total, 3000);
  assert.equal(steps[1].saving, 150);
  assert.deepEqual(quote({}, ["a"]).plans, []);
  assert.equal(quote(approved, ["a"]).plans[0].total, 3000);
  assert.deepEqual(quote(approved, ["a", "b"], { onlyOffers: true }).plans, []);
  assert.deepEqual(cart, { milk: 1, butter: 2 });
});

test("checked items stay bought, do not add a stop and never consume a fee twice", () => {
  const checked = { ...can, id: "paid", store: "c", codes: [] };
  const also = { ...can, id: "other", store: "c", price: 800, deposit: 100 };
  const table = {
    byCode: new Map([[can.codes[0], [can, also]]]),
    kinds: new Map(),
  };
  const report = compareBasket(
    [checked, can],
    { paid: 3, a: 2 },
    ["paid"],
    ["c", "A"],
    table,
    { channel: "all" },
    { c: 1000 },
  );
  assert.deepEqual(report.fixed, { paid: 3 });
  assert.equal(report.plans[0].total, 1600);
  assert.equal(report.plans[0].fee, 0);
  assert.equal(report.plans[0].deposit, 200);
  assert.equal(report.currentStore, "A");
  assert.deepEqual(
    { ...report.fixed, ...cartFor(report.plans[0]) },
    { paid: 3, other: 2 },
  );
});

test("history windows and sparse observations", () => {
  assert.equal(historicLow([can], { a: 2 }, "2026-12-27", 30), 2000);
  assert.equal(historicLow([can], { a: 2 }, "2026-12-27", 60), 1600);
  assert.equal(historicLow([can], { a: 2 }, "2027-12-27", 120), null);
  assert.equal(gauge([{ p: 100 }], 100), null);
});
test("beef filters and asparagus synonyms", () => {
  const items = [
    "Hk. oksekød 8-12%",
    "Hakket oksekød 14-18%",
    "Aspargessnitter",
    "Aspargessuppe",
  ].map((name) => ({ ...can, key: norm(name), name }));
  assert.deepEqual(lookup(items, "hakket oksekød", "unit", ["A"], 12), [
    items[0],
  ]);
  assert.deepEqual(lookup(items, "snittet asparges", "unit", ["A"]), [
    items[2],
  ]);
});

import {
  searchKey,
  searchFacets,
  filterFacets,
  querySpec,
} from "./src/search.js";
import {
  alternatives,
  codeMatch,
  groupPacks,
  lowerPriceLeads,
} from "./src/comparison.js";
test("Metric sizes, variants and concentrate exclusions", () => {
  const rows = [
    {
      name: "SodaStream Pepsi Max soda mix 9 L",
      kind: "concentrate",
      qty: 9000,
      price: 4500,
    },
    {
      name: "Pepsi Max",
      family: "pepsi max",
      flavour: "Original",
      kind: "pepsi-max",
      qty: 1500,
      price: 800,
    },
    {
      name: "Pepsi Max Lime",
      family: "pepsi max lime",
      flavour: "Lime",
      kind: "pepsi-max",
      qty: 1500,
      price: 700,
    },
    {
      name: "Pepsi Max",
      family: "pepsi max",
      flavour: "Original",
      kind: "pepsi-max",
      qty: 330,
      price: 400,
    },
  ].map((i, n) => ({
    ...can,
    ...i,
    codes: [],
    id: "r" + n,
    key: searchKey(i),
  }));
  const items = lookup(rows, "Pepsi Max", "unit", ["A"]);
  assert.deepEqual(items, [rows[2], rows[1], rows[3]]);
  assert.deepEqual(lookup(rows, "pepsimax 1,5 liter", "price", ["A"]), [
    rows[2],
    rows[1],
  ]);
  assert.deepEqual(lookup(rows, "pepsi max sodastream", "unit", ["A"]), [
    rows[0],
  ]);
  assert.deepEqual(searchFacets(items, "Pepsi Max").flavours, [
    "Lime",
    "Original",
  ]);
  assert.deepEqual(filterFacets(items, "Original", "1500ml"), [rows[1]]);
  const similar = alternatives(rows[1], rows, ["A"]);
  assert.deepEqual(similar.packs, [rows[3]]);
  assert.equal(similar.related.length, 0);
  assert.equal(querySpec("Monster 8-pack").count, 8);
  assert.equal(querySpec("Monster 8×0,5l").qty, 4000);
  assert.equal(querySpec("Monster 8 x 50 cl").qty, 4000);
});
test("collapse only unambiguous listings for the same pack and rank the cheapest first", () => {
  const first = { ...can, id: "e", store: "B", price: 1200 };
  const online = {
    ...can,
    id: "o",
    store: "C",
    online: true,
    codes: ["05060337502290"],
  };
  const rows = [first, box, online, can];
  const result = groupPacks(rows);
  assert.deepEqual(result.rows, [can, box]);
  assert.deepEqual([...result.counts.values()], [3, 3, 3]);
  assert.equal(first.price, 1200);
  assert.deepEqual(rows, [first, box, online, can]);
  for (const props of [
    { qty: 4000 },
    { unit: "g" },
    { member: true },
    { variants: true },
    { sizeConflict: true },
    { stale: true },
    { upcoming: true },
    { variableWeight: true },
    { machineRead: true },
    { codes: [...can.codes, "5741000123676"] },
    { localCodes: can.codes },
    { pieces: 6 },
    { store: "A" },
  ]) {
    const rows = [can, { ...first, ...props }];
    assert.deepEqual(groupPacks(rows).rows, rows);
    assert.equal(groupPacks(rows).counts.size, 0);
  }
});
test("equivalent padded codes, restricted and conflicting sizes", () => {
  const padded = { ...can, codes: ["05060337502290"] };
  assert.ok(codeMatch(can, padded));
  assert.ok(!codeMatch({ ...can, localCodes: can.codes }, padded));
  assert.ok(!codeMatch(can, { ...padded, qty: 4000 }));
  const ambiguous = {
    ...padded,
    store: "B",
    id: "unclear",
    qty: 0,
    unit: "",
    price: 1,
    sizeConflict: true,
  };
  assert.ok(!codeMatch(can, ambiguous));
  const view = alternatives(can, [ambiguous], ["B"]);
  assert.deepEqual(view.conflicts, [ambiguous]);
  assert.equal(view.same.length + view.packs.length + view.related.length, 0);
  const candidates = new Map([[can.codes[0], [ambiguous]]]);
  assert.equal(baskets([can], { a: 1 }, ["A", "B"], candidates)[0].total, 1000);
  assert.deepEqual(baskets([can], { a: 1 }, ["B"], candidates), []);
  assert.deepEqual(lookup([padded], "5060337502290", "unit", ["A"]), [padded]);
});

import { asOf, onDay } from "./src/calendar.js";
test("price leads keep observations separate and the shelf cap expires with the ad", () => {
  const observed = { ...can, sourceDay: "2026-12-26" };
  const offer = {
    ...observed,
    id: "shelf",
    price: 600,
    codes: [],
    possibleCodes: can.codes,
    sourceDay: "2026-12-27",
    limitEvidence: { id: "ad", through: "2026-12-31" },
  };
  const detect = (candidate) =>
    lowerPriceLeads(observed, { same: [], related: [candidate] });
  assert.deepEqual(detect(offer), [{ observed, offer }]);
  assert.equal(codeMatch(observed, offer), false);
  for (const change of [
    { sourceDay: "2026-12-25" },
    { stale: true },
    { groupOffer: true },
    { qty: 300 },
    { price: 1000 },
    { pieces: 6 },
    { member: true },
    { possibleCodes: [] },
    { store: "other" },
  ]) {
    assert.deepEqual(detect({ ...offer, ...change }), []);
  }
  assert.equal(onDay(offer, "2026-12-31"), offer);
  assert.equal(onDay(offer, "2027-01-01"), null);
});
import {
  changes,
  observedLows,
  recentChanges,
  chartLayout,
  nearestDate,
} from "./src/history.js";
import { personalized } from "./src/offline.js";
test("Expired prices are removed, explicitly scheduled prices replace all old conditions", () => {
  const today = {
    ...can,
    price: 800,
    limit: 6,
    over: 2053,
    sale: true,
    ends: "2026-12-27",
  };
  const next = {
    ...today,
    upcoming: true,
    starts: "2026-12-28",
    ends: "2026-12-31",
  };
  assert.equal(asOf([today], [next], "2026-12-27").later.length, 1);
  const { available, later } = asOf([today], [next], "2026-12-28");
  assert.equal(available.length, 1);
  assert.equal(available[0].upcoming, false);
  assert.equal(later.length, 0);
  assert.equal(onDay(today, "2026-12-28"), null);
  const row = onDay(
    {
      ...today,
      future: [
        {
          day: "2026-12-28",
          price: 2053,
          terms: { sale: false, limit: null, over: 0, ends: "2027-01-03" },
        },
      ],
    },
    "2026-12-28",
  );
  assert.equal(row.price, 2053);
  assert.equal(row.sale, false);
  assert.equal(row.limit, null);
});
test("Sparse dates and cross-store minima are based on recorded dates only", () => {
  const a = { store: "A", series: "20261227:800|20261225:900|20261127:1000" };
  const b = { store: "B", series: "20261227:1200|20261224:750" };
  assert.equal(changes(a).length, 3);
  const series = [a, b].map((item) => ({
    item,
    points: recentChanges(item, "2026-12-27", 30),
  }));
  assert.equal(series[0].points.length, 2);
  const min = observedLows(series);
  assert.deepEqual(
    min.map((x) => x.p),
    [800, 900, 750],
  );
  const chart = chartLayout(series);
  assert.equal(nearestDate(chart, 1), "2026-12-27");
  assert.equal(nearestDate(chart, 0), "2026-12-24");
  assert.equal(gauge(Array(5).fill({ p: 700 }), 700).pointer, 50);
});
test("No state can break out of a standalone script block", () => {
  const html = personalized("<!--pricescout-preferences-->", {
    cart: { "<\/script><img src=x>": 1 },
    saved: ["æøå$&"],
  });
  assert.ok(!html.includes("<img"));
  assert.equal(html.split("</script>").length, 2);
  assert.ok(!html.includes("<!--pricescout-preferences-->"));
});
test("one store, two stores, split plans, membership and purchased lines", () => {
  const rows = ["A", "B", "C"].flatMap((store, a) =>
    [0, 1, 2].map((b) => ({
      ...can,
      id: store + b,
      store,
      codes: [String(1200000000000 + b)],
      price: a === b ? 100 : 300,
    })),
  );
  const byCode = new Map(
    [0, 1, 2].map((b) => [
      String(1200000000000 + b),
      rows.filter((i) => i.id[1] === String(b)),
    ]),
  );
  const original = rows.slice(0, 3);
  const cart = { A0: 1, A1: 1, A2: 1 };
  const plans = baskets(original, cart, ["A", "B", "C"], byCode);
  assert.deepEqual(
    plans.map((p) => [p.kind, p.total]),
    [
      ["split", 300],
      ["pair", 500],
      ["single", 700],
      ["single", 700],
      ["single", 700],
    ],
  );
  assert.deepEqual(cartFor(plans[0]), { A0: 1, B1: 1, C2: 1 });
  assert.deepEqual(
    cartFor(baskets(original, cart, ["A", "B", "C"], byCode, {}, ["A2"])[0]),
    { A0: 1, B1: 1, A2: 1 },
  );
  rows[4].member = true;
  assert.equal(baskets(original, cart, ["A", "B", "C"], byCode)[0].total, 500);
  assert.equal(
    baskets(original, cart, ["A", "B", "C"], byCode, { member: true })[0].total,
    300,
  );
  rows[4].online = true;
  assert.equal(
    baskets(original, cart, ["A", "B", "C"], byCode, {
      member: true,
      channel: "store",
    })[0].total,
    500,
  );
});
test("same barcode on repeated basket lines uses the combined purchase limit", () => {
  const a = { ...can, price: 800, limit: 6, over: 2053 },
    b = { ...can, id: "b", store: "B", price: 1000 };
  const offers = new Map([[can.codes[0], [a, b]]]);
  const plans = baskets([a, b], { a: 4, b: 4 }, ["A", "B"], offers);
  assert.equal(plans[0].total, 8000);
  assert.equal(plans.find((p) => p.store === "A").total, 8906);
  assert.deepEqual(cartFor(plans[0]), { b: 8 });
});

test("mix pack sizes without mixing stores, flavours or allowance limits", () => {
  const multi = { ...box, store: "A", deposit: 800 };
  const one = { ...can, deposit: 100 };
  const options = packOptions([one, multi], 9);
  assert.equal(options[0].price, 8900);
  assert.equal(options[0].pant, 900);
  assert.equal(options[1].price, 9000);
  const index = { a: one, b: multi };
  assert.deepEqual(packAddition(options[0], { x: 1 }, [], index, {}).next, {
    x: 1,
    a: 1,
    b: 1,
  });
  assert.equal(packAddition(options[0], {}, ["a"], index, {}).next, null);
  assert.equal(packOptions([can, box], 9)[0].price, 9000);
  assert.equal(
    packOptions([one, { ...multi, price: 1, variants: true }], 9)[0].price,
    9000,
  );
  assert.equal(
    packOptions(
      [one, { ...multi, price: 1, family: "monster mango loco" }],
      9,
    )[0].price,
    9000,
  );
  assert.equal(
    packOptions(
      [
        { ...can, limit: 4 },
        { ...can, limit: 4, id: "dup" },
      ],
      8,
    ).length,
    0,
  );
  assert.equal(
    packOptions([{ ...can, bundle: { count: 3, price: 2000 } }, multi], 8)[0]
      .price,
    6000,
  );
  const limited = { ...can, limit: 5 };
  const max = packOptions([limited], 5)[0];
  assert.equal(packAddition(max, { a: 1 }, [], { a: limited }, {}).next, null);
  assert.equal(packOptions([{ ...can, stale: true }], 5).length, 0);
  assert.equal(
    packOptions([{ ...can, limit: 3, over: 1250 }], 5)[0].price,
    5500,
  );
  assert.equal(packOptions([can], 0).length, 0);
});

test("pack additions account for an existing basket and never double a seller's discount", () => {
  const row = {
    ...can,
    limit: 6,
    over: 1800,
    bundle: { count: 3, price: 2000 },
  };
  const other = { ...row, id: "previous", codes: ["0" + row.codes[0]] };
  const index = { a: row, previous: other };
  const plan = packOptions([row], 1)[0];
  const extra = (cart) => packAddition(plan, cart, [], index, {});
  assert.equal(extra({ a: 2 }).change, 0);
  assert.equal(extra({ a: 6 }).change, 1800);
  assert.equal(extra({ previous: 2 }).next, null);
  const mixed = packOptions([row, { ...box, store: "A" }], 9)[0];
  const conflict = packAddition(
    mixed,
    { previous: 1 },
    [],
    { ...index, b: box },
    {},
  );
  assert.match(conflict.reason, /This item from the same store/);
  assert.equal(conflict.next, null);
  const different = { ...index, previous: { ...other, store: "B" } };
  assert.deepEqual(
    packAddition(plan, { previous: 2 }, [], different, {}).next,
    { previous: 2, a: 1 },
  );
  for (const bundle of [
    { count: 1, price: 1 },
    { count: 2, price: 0 },
    { count: 2, price: 3000 },
  ])
    assert.equal(cost({ ...can, bundle }, 2), 2000);
});

import { unavailable } from "./src/basket.js";
test("older undated prices and reduced caps don't understate baskets", () => {
  const sourceDay = "2026-12-22";
  const current = { ...can, sourceDay };
  const sale = { ...can, sourceDay, starts: "2026-12-19", ends: "2026-12-28" };
  const { available } = asOf([current, sale], [], "2026-12-26");
  assert.ok(available[0].stale);
  assert.ok(!available[1].stale);
  assert.ok(unavailable(available[0], 1));
  assert.equal(unavailable(available[1], 1), "");
  assert.ok(unavailable({ ...can, limit: 2 }, 3));
  assert.equal(unavailable({ ...can, limit: 2, over: 1250 }, 3), "");
  assert.equal(baskets([available[0]], { a: 1 }, ["A"], new Map()).length, 0);
});

import { areaStores, eligible, displayOffers } from "./src/filters.js";
test("older shelf prices cannot outrank current packs or displace a dated offer", () => {
  const old = { ...can, store: "B", id: "old", stale: true, price: 500 };
  const fresh = { ...can, store: "C", id: "fresh" };
  const ad = { ...old, id: "ad", codes: [], groupOffer: true, stale: false };
  const large = { ...fresh, id: "large", codes: [], qty: 1000 };
  const cheap = { ...old, id: "cheap", codes: [], qty: 1000 };
  assert.deepEqual(displayOffers([ad, old]), [ad, old]);
  const matches = alternatives(can, [old, fresh, ad, cheap, large], ["B", "C"]);
  assert.deepEqual(matches.same, [fresh, old]);
  assert.deepEqual(matches.related, [ad]);
  assert.deepEqual(matches.packs, [large, cheap]);
});

test("city shopping must not combine outlets from different cities", () => {
  const areas = {
    aarhus: { branches: { a: "A" } },
    odense: { branches: { b: "B" } },
  };
  assert.deepEqual(areaStores(areas, "", ["a", "b", "national"]), ["national"]);
  assert.deepEqual(areaStores(areas, "aarhus", ["a", "b", "national"]), [
    "a",
    "national",
  ]);
  const wolt = { ...can, area: "odense", online: true };
  assert.ok(!eligible(wolt, { channel: "all" }));
  assert.ok(!eligible(wolt, { channel: "store", area: "odense" }));
  assert.ok(eligible(wolt, { channel: "all", area: "odense" }));
  assert.ok(unavailable(wolt, 2, "aarhus"));
  assert.equal(unavailable(wolt, 2, "odense"), "");
});

import dkStaples from "../shared/dk-staples.json" with { type: "json" };
import beverages from "../shared/dk-beverages.json" with { type: "json" };
import { amount, unit, rate } from "./src/search.js";

test("English and Danish shopping terms select the shared ingredient categories", () => {
  for (const [phrase, [kind, q]] of Object.entries(dkStaples)) {
    const parsed = querySpec(phrase);
    assert.deepEqual([parsed.kind, parsed.q], [kind, q]);
  }
  assert.equal(querySpec("økologiske æg").q, "øko");
  const rows = [
    { key: "grødris", kind: "rice", store: "A" },
    { key: "brød fast lav pris", store: "A" },
  ];
  assert.deepEqual(lookup(rows, "ris", "best", ["A"]), [rows[0]]);
});
test("a plain onion on a list cannot turn into spring onions or shallots", () => {
  const items = [
    "Danske løg",
    "Forårsløg i bundt",
    "Rødløg",
    "Skalotteløg",
    "Løg Røde",
    "Salatløg",
  ].map((name, i) => ({
    id: String(i),
    name,
    kind: "onion",
    key: norm(name),
    store: "A",
    codes: [],
    price: i ? 800 : 1200,
  }));
  const options = {
    items,
    cart: {},
    done: [],
    settings: { channel: "all" },
    stores: ["A"],
  };
  assert.equal(lookup(items, "onions", "best", ["A"]).length, items.length);
  for (const [query, expected] of [
    ["onions", 0],
    ["løg", 0],
    ["spring onions", 1],
    ["rødløg", 2],
    ["shallots", 3],
  ]) {
    const [plan] = listPlans(listOptions(readList(query), options));
    assert.equal(plan.rows[0].row, items[expected], query);
  }
});

test("English grocery searches preserve the requested variant, packaging and amount", () => {
  const rows = [
    ["butter", "Smør saltet"],
    ["butter", "Smør usaltet"],
    ["butter", "Smør saltet eller usaltet"],
    ["chicken", "Hel gårdkylling"],
    ["chicken", "Hele kyllingelår"],
    ["chicken", "Hel kyllingefilet"],
  ].map(([kind, name]) => ({ name, kind, key: norm(name), store: "A" }));
  for (const [english, danishQuery, expected] of [
    ["salted butter", "saltet smør", rows[0]],
    ["unsalted butter", "usaltet smør", rows[1]],
    ["whole chicken", "hel kylling", rows[3]],
  ]) {
    assert.deepEqual(querySpec(english), querySpec(danishQuery));
    assert.deepEqual(lookup(rows, english, "best", ["A"]), [expected]);
  }
  assert.deepEqual(
    querySpec("minced beef max 12%"),
    querySpec("hakket oksekød maks 12 %"),
  );
  const meats = [
    { key: "hakket oksekød", kind: "beef", store: "A" },
    { key: "hakket grisekød", store: "A" },
    { key: "hakket persille", store: "A" },
  ];
  assert.deepEqual(querySpec("ground meat"), querySpec("hakket kød"));
  assert.deepEqual(
    lookup(meats, "minced meat", "best", ["A"]),
    meats.slice(0, 2),
  );
  assert.deepEqual(lookup(meats, "minced beef", "best", ["A"]), [meats[0]]);
  assert.deepEqual(
    querySpec("2 bottles Pepsi Max 1.5 l"),
    querySpec("2 flasker Pepsi Max 1,5 l"),
  );
  assert.deepEqual(
    querySpec("24 cans Pepsi Max 33 cl"),
    querySpec("24 dåser Pepsi Max 33 cl"),
  );
  const list = readList(
    "2 bottles Pepsi Max 1.5 l\n400 g minced beef\n1 kg onions\n200 g salted butter",
  );
  assert.deepEqual(
    list.lines.map(({ amount, unit, spec }) => [
      amount,
      unit,
      spec.kind,
      spec.q,
    ]),
    [
      [2, "bottle", "pepsi-max", "pepsi max"],
      [400, "g", "beef", ""],
      [1000, "g", "onion", ""],
      [200, "g", "butter", "saltet"],
    ],
  );
});
test("beer and spirits use full categories, with a stricter 0.0% label check", () => {
  for (const [phrase, [kind, form, strict = false]] of Object.entries(
    beverages,
  )) {
    const parsed = querySpec(phrase);
    assert.deepEqual(
      [parsed.kind, parsed.form, parsed.zeroOnly],
      [kind, form, strict],
    );
  }
  const beer = {
    ...can,
    kind: "beer",
    qty: 1980,
    pieces: 6,
    pieceSize: 330,
    form: "IPA",
    abv: 4.6,
    key: "ipa",
  };
  const low = { ...beer, kind: "beer-free", abv: 0.5 };
  const zero = { ...low, abv: 0 };
  const near = { ...low, abv: undefined };
  const rows = [
    beer,
    low,
    zero,
    near,
    { ...beer, form: "Pilsner", key: "pilsner i multipak" },
  ];
  assert.deepEqual(lookup(rows, "IPA 6 x 33 cl", "unit", ["A"]), [beer]);
  assert.deepEqual(lookup(rows, "alkoholfri ipa", "price", ["A"]), [
    low,
    zero,
    near,
  ]);
  assert.deepEqual(lookup(rows, "0,0 % øl", "price", ["A"]), [zero]);
  assert.equal(lineDetail(zero), "6 × 330 ml · 0,0 %");
});
test("Egg carton sizes are comparable per egg, unknown counts stay last", () => {
  const base = {
    store: "A",
    qty: 0,
    unit: "",
    kind: "egg",
    codes: [],
    key: "frilandsæg",
  };
  const six = { ...base, price: 1800, packCount: 6 };
  const ten = { ...base, price: 2000, packCount: 10 };
  const unknown = { ...base, price: 800 };
  const rows = [six, unknown, ten];
  assert.deepEqual(lookup(rows, "æg", "unit", ["A"]), [ten, six, unknown]);
  assert.equal(rate(unknown), Infinity);
  assert.equal(unit(ten), "2,00 kr./pcs.");
  assert.equal(amount(six), "6 pcs.");
  assert.deepEqual(
    searchFacets(rows, "æg").sizes.map(([key]) => key),
    ["6eggs", "10eggs"],
  );
  assert.deepEqual(filterFacets(rows, "", "6eggs"), [six]);
  assert.deepEqual(lookup(rows, "æg 10 stk", "best", ["A"]), [ten]);
});

import {
  readList,
  packsNeeded,
  listOptions,
  listPlans,
  addList,
} from "./src/list.js";

test("Quantities before a name are a need. Suffixes select a pack.", () => {
  const parsed = readList(
    "- 0,5 kg hakket oksekød maks 12 %\n300 g hakket oksekød maks 12 %\n2 l letmælk\n10 æg\n2 x Pepsi Max 1,5 l\n8 dåser Monster Ultra White",
  );
  const [meat, milk, eggs, bottles, drink] = parsed.lines;
  assert.deepEqual([meat.amount, meat.unit, meat.spec.fat], [800, "g", 12]);
  assert.deepEqual([milk.amount, milk.unit], [2000, "ml"]);
  assert.deepEqual([eggs.amount, eggs.unit], [10, "piece"]);
  assert.deepEqual(
    [bottles.amount, bottles.unit, bottles.spec.qty],
    [2, "pack", 1500],
  );
  assert.equal(packsNeeded({ qty: 400, unit: "g" }, meat), 2);
  assert.equal(packsNeeded({ qty: 999, unit: "ml" }, milk), 3);
  assert.equal(packsNeeded({ packCount: 6 }, eggs), 2);
  assert.equal(packsNeeded(can, drink), 8);
  assert.equal(packsNeeded(box, drink), 1);
  assert.equal(packsNeeded({ ...can, name: "Flaske", codes: [] }, drink), 0);
  for (const invalid of [
    "",
    "0 g ris",
    "1,5 stk æg",
    "500 g",
    "x",
    "mælk\n".repeat(31),
  ])
    assert.ok(readList(invalid).error, invalid);
});
test("List prices use selected stores, pack counts, existing quantities, limits and checked items", () => {
  const food = (id, kind, qty, price, extra = {}) => ({
    ...can,
    id,
    store: id[0],
    name: kind,
    key: kind,
    kind,
    codes: [],
    pieces: null,
    price,
    qty,
    unit: "g",
    ...extra,
  });
  const rice = food("B1", "rice", 500, 1100, {
    bundle: { count: 2, price: 1500 },
    limit: 2,
  });
  const alt = food("A1", "rice", 500, 900);
  const cheap = food("C1", "rice", 500, 100, { member: true });
  const eggs = food("A2", "egg", 0, 2000, { packCount: 10, unit: "" });
  const rows = [
    rice,
    alt,
    cheap,
    eggs,
    food("D1", "rice", 600, 1, { variants: true }),
    food("D2", "rice", 600, 1, { stale: true }),
    food("D3", "rice", 600, 1, { area: "herning" }),
    food("D4", "rice", 600, 1, { variableWeight: true }),
  ];
  const base = {
    items: rows,
    cart: { B1: 1 },
    done: [],
    settings: { channel: "all" },
    stores: ["A", "B", "C", "D"],
  };
  const list = readList("400 g ris\n10 æg");
  const options = listOptions(list, base);
  const [best, one] = listPlans(options);
  assert.equal(listPlans(options, {}, { B: 600 })[0].total, 2900);
  assert.equal(listPlans(options, {}, { A: 70, B: 100 })[0].total, 2570);
  assert.equal(best.total, 2400);
  assert.equal(best.sellers.length, 2);
  assert.equal(one.total, 2900);
  assert.deepEqual(addList(base.cart, best), { B1: 2, A2: 1 });
  assert.deepEqual(base.cart, { B1: 1 });
  assert.equal(listPlans(options, { 0: "A1" })[0].total, 2900);
  assert.equal(
    listPlans(listOptions(list, { ...base, done: ["B1"] }))[0].total,
    2900,
  );
  assert.equal(
    listPlans(listOptions(list, { ...base, cart: { B1: 2 } }))[0].total,
    2900,
  );
  assert.equal(
    listPlans(
      listOptions(list, {
        ...base,
        settings: { member: true, channel: "all" },
      }),
    )[0].total,
    2100,
  );
  assert.equal(
    listPlans(listOptions(list, { ...base, stores: ["B"] })).length,
    0,
  );
  assert.equal(
    listPlans(listOptions(readList("1 kg ris\n1 kg sukker"), base)).length,
    0,
  );
});

import { communityIndex, sightings } from "./src/community.js";
test("separate dated community sightings use a single barcode, DK and øre", () => {
  const a = { id: 1, code: "5701205001582", date: "2026-11-20", price: 1250 };
  const b = { ...a, id: 2, date: "2026-12-10" };
  const data = {
    market: "DK",
    currency: "DKK",
    minor_unit: "øre",
    observations: [a, b],
  };
  const index = communityIndex(data);
  assert.deepEqual(sightings(index, [a.code, "0" + a.code]), [b, a]);
  assert.deepEqual(sightings(index, ["5741000123676"]), []);
  for (const wrong of [
    { market: "SE" },
    { currency: "EUR" },
    { minor_unit: "kr." },
  ]) {
    assert.equal(communityIndex({ ...data, ...wrong }).size, 0);
  }
});

import { desiredPrice, savedPrices, bookmark } from "./src/watch.js";
test("saved target prices are decimal kroner stored as integer øre", () => {
  for (const [text, expected] of [
    ["14", 1400],
    ["8.0", 800],
    [" 0,01 ", 1],
    ["10,50", 1050],
    ["-2", null],
    ["0", null],
    ["13.456", null],
    ["1e3", null],
    ["", null],
  ])
    assert.equal(desiredPrice(text), expected);
});
test("target price hits require a confirmed current match within the chosen stores", () => {
  const a = { ...can, name: "Monster Ultra White", price: 1500 };
  const b = { ...a, id: "b", store: "B", price: 1200 };
  const start = "2026-12-27";
  const saved = { a: bookmark(a, { A: "First" }, start) };
  const watch = (current, alternates, filters = {}, upcoming = []) =>
    savedPrices(
      ["a"],
      saved,
      { a: 1200 },
      { a: current },
      new Map([[a.codes[0].padStart(14, "0"), alternates]]),
      upcoming,
      ["A", "B"],
      {
        area: "",
        member: false,
        channel: "all",
        onlyOffers: false,
        ...filters,
      },
      start,
    )[0];
  assert.equal(watch(a, [b]).hit, true);
  assert.equal(watch(a, [b]).best.id, "b");
  assert.equal(watch({ ...a, price: 1600 }, [b]).delta, 100);
  assert.equal(watch(null, [b]).hit, true);
  assert.equal(watch({ ...a, qty: 1000, price: 100 }, []).changed, true);
  for (const wrong of [
    { qty: 1000 },
    { member: true },
    { codes: [] },
    { stale: true },
    { area: "aarhus" },
    { variants: true },
    { sizeConflict: true },
    { fromPrice: true },
    { store: "C" },
    { groupOffer: true },
    { pieces: 6 },
    { variableWeight: true },
  ])
    assert.equal(
      watch(a, [{ ...b, ...wrong }]).hit,
      false,
      JSON.stringify(wrong),
    );
  assert.equal(watch(a, [{ ...b, member: true }], { member: true }).hit, true);
  assert.equal(
    watch(a, [{ ...b, online: true }], { channel: "store" }).hit,
    false,
  );
  const scheduled = {
    ...a,
    future: [
      {
        day: "2026-12-28",
        price: 1100,
        terms: { sale: true, ends: "2026-12-31" },
      },
    ],
  };
  assert.equal(watch(scheduled, []).hit, false);
  assert.equal(watch(scheduled, []).next.price, 1100);
  assert.equal(
    watch(a, [], {}, [{ ...b, starts: "2026-12-29", upcoming: true }]).next
      .price,
    1200,
  );
});
test("abbreviated asparagus matches and two-weight products use the comparison weight", () => {
  const a = {
    kind: "asparagus-tips",
    store: "A",
    price: 2395,
    qty: 240,
    unit: "g",
    key: "paradiso aspargessnit fine",
    codes: [],
    weightBasis: "retailer",
    totalWeightG: 430,
  };
  for (const text of [
    "asparges snit",
    "aspargessnit",
    "hvide aspargessnitter",
    "snittede hvide asparges på dåse",
  ])
    assert.deepEqual(lookup([a], text, "unit", ["A"]), [a]);
  assert.equal(packsNeeded(a, { unit: "g", amount: 300 }), 2);
});

import { basketPath, readBasket, previewBasket } from "./src/shareBasket.js";
import {
  registers,
  addRow,
  searchPool,
  comparisonPool,
} from "./src/catalogue.js";
test("basket handoff is bounded and contains only outstanding product IDs and counts", () => {
  const cart = { "rema1000-213942": 3, "abc:abc-1234": 2, checked: 1 };
  const path = basketPath(cart, ["checked"]);
  assert.equal(path, "/#basket=1~rema1000-213942,3~abc:abc-1234,2");
  const url = new URL(path, "http://localhost:8765");
  assert.equal(url.pathname + url.search, "/");
  assert.deepEqual(readBasket(url.hash), [
    { id: "rema1000-213942", count: 3 },
    { id: "abc:abc-1234", count: 2 },
  ]);
  assert.equal(basketPath(cart, Object.keys(cart)), "");
  for (const bad of [
    "",
    "A,1~A,2",
    "A,0",
    "A,-1",
    "A,1000",
    "A,1.1",
    "A,1~",
    "a%3Cb,2",
    "a/b,1",
    "__proto__,2",
    "constructor,2",
    "toString,1",
    "A,1\n",
  ]) {
    assert.equal(readBasket("#basket=1~" + bad), null, bad);
  }
  assert.equal(readBasket("#basket=2~a,1"), null);
  assert.equal(
    basketPath(
      Object.fromEntries(Array.from({ length: 51 }, (_, j) => ["sku" + j, 1])),
      [],
    ),
    "",
  );
  assert.equal(
    basketPath(
      Object.fromEntries(
        Array.from({ length: 40 }, (_, j) => ["a".repeat(50) + j, 1]),
      ),
      [],
    ),
    "",
  );
});

test("shared basket previews are idempotent and preserve purchases, offer limits and area", () => {
  const existing = { a: 1, b: 2, other: 3 };
  const items = Object.fromEntries(
    [
      can,
      box,
      { ...can, id: "copy" },
      { ...can, id: "local", store: "C", area: "aarhus" },
      { ...can, id: "deal", store: "D", limit: 1 },
      { ...can, id: "member", store: "E", member: true },
      { ...can, id: "ended", store: "F", stale: true },
      { ...can, id: "new", store: "G", over: 2000, limit: 1 },
    ].map((i) => [i.id, i]),
  );
  const lines = readBasket(
    "#basket=1~a,5~b,3~copy,2~local,1~deal,2~member,1~ended,1~missing,2~new,2",
  );
  const plan = previewBasket(lines, items, existing, ["b"], {});
  assert.equal(plan.additions, 6);
  assert.deepEqual(plan.next, { ...existing, a: 5, new: 2 });
  assert.deepEqual(existing, { a: 1, b: 2, other: 3 });
  assert.equal(previewBasket(lines, items, plan.next, ["b"], {}).additions, 0);
  assert.equal(
    previewBasket(lines, items, plan.next, ["b"], {
      area: "aarhus",
      member: true,
    }).additions,
    2,
  );
});
test("indexed and full searches agree for category, barcode, size, seller and area", () => {
  const t = registers();
  const base = {
    ...can,
    key: undefined,
    name: "Pepsi Max",
    codes: ["5741000123676"],
    qty: 1500,
    kind: "pepsi-max",
    family: "pepsi max",
  };
  const items = [
    base,
    {
      ...base,
      id: "b",
      store: "B",
      name: "Pepsi Max Lime",
      family: "pepsi max lime",
      codes: [],
      possibleCodes: base.codes,
    },
    { ...base, id: "c", store: "C", area: "aarhus" },
    { ...base, id: "d", store: "B", member: true, price: 800 },
    {
      ...base,
      id: "e",
      store: "B",
      kind: "cola",
      family: "cola",
      name: "Cola",
      codes: [],
    },
    { ...base, id: "f", store: "B", qty: 330, codes: [] },
    {
      ...base,
      id: "g",
      store: "B",
      unit: "g",
      kind: "asparagus-tips",
      family: "asparges",
      name: "Aspargessnitter",
      codes: [],
    },
    {
      ...base,
      id: "h",
      store: "B",
      kind: "pepsi",
      family: "pepsi",
      name: "Pepsi",
      codes: [],
    },
  ];
  items.forEach((row) => addRow(t, row));
  assert.equal(t.coverage.B, 6);
  for (const area of ["", "aarhus"]) {
    const settings = { area, member: Boolean(area), channel: "all" };
    const stores = ["A", "B", "C"];
    const all = items.filter((i) => eligible(i, settings));
    for (const q of [
      "cola",
      "pepsi",
      "pepsi max 1,5 l",
      "05741000123676",
      "asparges på dåse",
      "apargessnitter",
      "lime",
    ]) {
      assert.deepEqual(
        lookup(searchPool(t, all, q, settings), q, "best", stores),
        lookup(all, q, "best", stores),
        q,
      );
    }
    assert.deepEqual(
      alternatives(base, comparisonPool(t, all, base, settings), stores),
      alternatives(base, all, stores),
    );
  }
});

import { currentDeals, dealBadge } from "./src/deals.js";
import { packFlyers } from "./src/packs.js";
test("home page spreads offers across shops, respects filters and avoids stale claims", () => {
  const beef = {
    ...can,
    kind: "beef",
    unit: "g",
    qty: 500,
    sale: true,
    image: "photo",
    price: 3000,
  };
  const beef2 = { ...beef, id: "b", price: 3500 };
  const tomato = { ...beef, id: "c", kind: "tomato", price: 1000 };
  const local = { ...tomato, id: "d", store: "B", price: 1100 };
  const hidden = { ...local, store: "hidden", id: "e", price: 100 };
  const offers = [
    beef2,
    beef,
    tomato,
    local,
    hidden,
    { ...local, id: "stale", stale: true },
    { ...local, id: "future", upcoming: true },
    { ...local, id: "no", sale: false },
  ];
  const a = currentDeals(offers, new Set(["A", "B"]));
  assert.deepEqual(
    a.slice(0, 2).map((i) => i.id),
    ["a", "d"],
  );
  assert.deepEqual(a.map((i) => i.id).sort(), ["a", "b", "c", "d"]);
  assert.deepEqual(currentDeals(offers, new Set(["B"])), [local]);
  const low = {
    ...can,
    sale: true,
    price: 600,
    h: [
      ["20261220", 600],
      ["20261213", 1100],
      ["20261130", 2200],
      ["20261112", 1200],
      ["20261101", 1300],
    ],
  };
  assert.equal(dealBadge(low, "2026-12-20"), "Low price");
  assert.equal(dealBadge(low, "2027-10-25"), "");
  assert.equal(
    dealBadge({ ...low, ends: "2026-12-20" }, "2026-12-20"),
    "Ends today",
  );
  assert.equal(dealBadge({ ...low, flyer: true }, "2026-12-20"), "");
});

test("advertised packs are separate leads and cannot undercut a confirmed plan", () => {
  const confirmed = { ...box, price: 8995 };
  const advert = {
    ...box,
    id: "ad",
    store: "C",
    flyer: true,
    groupOffer: true,
    variants: true,
    picturedVariant: "Monster Ultra White",
    deposit: 800,
  };
  const ads = [
    advert,
    { ...advert, id: "ad2", store: "B" },
    { ...advert, id: "hidden", store: "D" },
    { ...advert, id: "old", stale: true },
    { ...advert, id: "size", sizeConflict: true },
    { ...advert, id: "future", upcoming: true },
    { ...advert, id: "different", family: "monster ultra vice guava" },
    { ...advert, id: "from", fromPrice: true },
  ];
  const all = [confirmed, ...ads];
  const sellers = ["B", "C"];
  assert.equal(packFlyers(all, sellers, can.family, 500, 8).length, 1);
  assert.deepEqual(
    packFlyers(all, sellers, can.family, 500, 8)[0].map((r) => r.store),
    ["C", "B"],
  );
  assert.deepEqual(packFlyers(all, sellers, can.family, 500, 9), []);
  assert.equal(packOptions(all, 8)[0].price, 8995);
});
import { packRequest } from "./src/packs.js";
import { shopName, shopGroups } from "./src/filters.js";
test("chain shortcuts include nearby branches and Danish shop spellings", () => {
  assert.equal(shopName("Foetex"), shopName("føtex"));
  assert.equal(shopName("Min Købmand"), shopName("minkobmand"));
  const keys = [
    "fotex",
    "netto",
    "brugsen",
    "wolt-brugsen-hom",
    "spar-risskov-web",
    "wolt-min-kobmand-daugard",
    "wolt-letkob-horsens",
    "abc",
    "wolt-kobenhavn",
  ];
  assert.deepEqual(shopGroups(keys), [
    { name: "Coop", keys: ["brugsen", "wolt-brugsen-hom"] },
    { name: "Salling", keys: ["fotex", "netto"] },
    {
      name: "Dagrofa",
      keys: [
        "spar-risskov-web",
        "wolt-min-kobmand-daugard",
        "wolt-letkob-horsens",
      ],
    },
  ]);
});
test("pack alternatives respect counts, drink flavour and individual size", () => {
  const white = {
    ...can,
    container: "can",
    kind: "monster",
    name: "Monster Ultra White",
    flavour: "Ultra White",
  };
  const guava = {
    ...white,
    id: "b",
    family: "monster ultra vice guava",
    flavour: "Ultra Vice Guava",
    name: "Monster Ultra Vice Guava",
    key: "monster ultra vice guava",
  };
  const bottle = {
    ...can,
    container: "bottle",
    kind: "pepsi-max",
    name: "Pepsi Max",
    id: "c",
    family: "pepsi max",
    flavour: "Original",
    key: "pepsi max",
    qty: 1500,
    pieceSize: 1500,
  };
  const small = { ...bottle, id: "d", qty: 500, pieceSize: 500 };
  const pepsi = {
    ...bottle,
    container: "can",
    id: "e",
    qty: 330,
    pieceSize: 330,
  };
  const candidates = (kind) =>
    [white, guava, bottle, small, pepsi].filter((i) => i.kind === kind);
  for (const q of [
    "9 Monster White",
    "9x White Monster",
    "Monster White 9 dåser",
    "Monster Ultra White 9 x 50 cl",
  ]) {
    const req = packRequest([], q, candidates);
    assert.deepEqual(
      [req.family, req.count, req.ml, req.alternative],
      [white.family, 9, 500, true],
      q,
    );
  }
  assert.equal(
    packRequest([], "9 x Monster Ultra Vice Guava", candidates).family,
    guava.family,
  );
  assert.equal(
    packRequest([], "9 x Monster Ultra Vice Guava", () => [white]),
    null,
  );
  assert.equal(packRequest([], "9 x 250 ml Monster White", candidates), null);
  assert.equal(packRequest([], "49 Pepsi Max", candidates), null);
  assert.deepEqual(
    packRequest([], "8 dåser Pepsi Max", candidates).volumes,
    [330],
  );
  assert.deepEqual(
    packRequest([], "8 flasker Pepsi Max", candidates).volumes,
    [1500, 500],
  );
  assert.deepEqual(
    packRequest([], "Pepsi Max 2 x 1,5 liter", candidates).volumes,
    [1500],
  );
  assert.deepEqual(
    packRequest([bottle, small, pepsi], "Pepsi Max").volumes,
    [330, 500, 1500],
  );
});

import { mergeDiscoveries, readSnapshot, prepare } from "./src/snapshot.js";
test("drink titles and requested counts keep individual sizes distinct from totals", () => {
  for (const [q, kind, count, ml] of [
    ["8 Red Bull 250 ml", "red-bull", 8, 250],
    ["8x25cl Redbull", "red-bull", 8, 250],
    ["Coke Zero 24-pak 7,92 l", "coca-cola", 24, 330],
    ["24 dåser Coca-Cola Zero 33 cl", "coca-cola", 24, 330],
    ["6 Faxekondi 0 kalorier 330 ml", "faxe-kondi", 6, 330],
    ["4 x 50 cl Faxe Kondi Booster", "booster", 4, 500],
    ["9 White Monster 0,5 l", "monster", 9, 500],
  ]) {
    const spec = querySpec(q);
    assert.deepEqual(
      [spec.kind, spec.count, spec.perPiece, spec.qty],
      [kind, count, ml, count * ml],
      q,
    );
  }
});

test("cola and energy drink searches allow broad comparison but a shared plan uses one variant", () => {
  const drink = (
    id,
    kind,
    drinkName,
    flavour,
    pieces,
    price,
    ml,
    free = false,
  ) => {
    const row = {
      ...can,
      id,
      kind,
      name: drinkName,
      drinkName,
      flavour,
      family: norm(drinkName),
      codes: [],
      pieces,
      pieceSize: ml,
      qty: ml * pieces,
      price,
      deposit: 100 * pieces,
      container: "can",
      aliases: free ? "sukkerfri" : "",
    };
    return { ...row, key: searchKey(row) };
  };
  const data = [
    drink("a", "coca-cola", "Coca-Cola Zero", "Zero", 1, 250, 330, true),
    drink("b", "coca-cola", "Coca-Cola Zero", "Zero", 6, 1500, 330, true),
    drink("c", "coca-cola", "Coca-Cola Original", "Original", 6, 1000, 330),
    drink("d", "pepsi-max", "Pepsi Max", "Original", 1, 400, 330, true),
    drink("e", "red-bull", "Red Bull Original", "Original", 1, 1500, 250),
    drink("f", "red-bull", "Red Bull Original", "Original", 8, 7900, 250),
    drink("g", "red-bull", "Red Bull Zero", "Zero", 1, 600, 250, true),
    drink(
      "h",
      "booster",
      "Faxe Kondi Booster Original",
      "Original",
      1,
      800,
      500,
    ),
    drink("i", "faxe-kondi", "Faxe Kondi Original", "Original", 1, 800, 500),
    drink(
      "j",
      "coca-cola",
      "Coca-Cola Zero Lime",
      "Zero Lime",
      1,
      200,
      330,
      true,
    ),
  ];
  const ids = (q) =>
    lookup(data, q, "best", ["A"])
      .map((i) => i.id)
      .sort()
      .join("");
  assert.equal(ids("sukkerfri cola"), "abdj");
  assert.equal(ids("energidrikke"), "efgh");
  assert.equal(ids("sukkerfri energidrikke"), "g");
  assert.equal(ids("Faxe Kondi Original"), "i");
  assert.equal(ids("Faxe Kondi Booster"), "h");
  const cases = [
    ["24 dåser Coke Zero", "b", "coca cola zero", 6000, 2400],
    ["9 Red Bull", "f", "red bull original", 9400, 900],
  ];
  for (const [text, id, family, price, pant] of cases) {
    const request = packRequest([], text, () => data);
    assert.equal(request.family, family);
    const first = packOptions(
      data,
      request.count,
      request.family,
      request.ml,
    )[0];
    assert.deepEqual(
      [first.parts[0].i.id, first.price, first.pant],
      [id, price, pant],
    );
    assert.equal(pieceRequest(first.parts[0].i, data, request).family, family);
  }
  assert.equal(
    packRequest([], "9 Red Bull", () => [data[6]]),
    null,
  );
  assert.equal(
    pieceRequest({ ...data[0], variantConflict: "caffeine" }, data, null),
    null,
  );
});

test("age the observation, preserve dated offers and activate published successors", () => {
  const old = { ...can, sourceDay: "2026-12-24", h: [["20261201", can.price]] };
  const fixed = {
    ...old,
    id: "ad",
    starts: "2026-12-25",
    ends: "2027-01-01",
    limit: 2,
    member: true,
  };
  const data = {
    day: "2027-01-01",
    dates: { A: "2027-01-01" },
    items: [
      old,
      fixed,
      { ...fixed, id: "open", ends: "2099-12-31" },
      { ...fixed, id: "over", limitEvidence: { through: "2026-12-31" } },
      {
        ...old,
        id: "next",
        future: [
          {
            day: "2027-01-02",
            price: 500,
            terms: { ends: "2027-01-04", limit: 1 },
          },
        ],
      },
    ],
  };
  assert.ok(!prepare(data, "2026-12-27").table.byId[old.id].stale);
  for (const day of ["2026-12-28", "2026-12-31"]) {
    const { table } = prepare(data, day);
    assert.ok(table.byId[old.id].stale && !table.byId.ad.stale);
    assert.ok(table.byId.open.stale);
    assert.equal(unavailable(table.byId[old.id], 1), "Older price");
  }
  const first = prepare(data, "2027-01-01");
  assert.deepEqual(first.available, [fixed]);
  assert.equal(first.table.agedOut.length, 3);
  assert.equal(first.table.byId[old.id], undefined);
  assert.ok(!first.table.byId.ad.stale && first.table.byId.ad.member);
  const { available } = prepare(data, "2027-01-02");
  assert.deepEqual(
    available.map((r) => [r.id, r.price, r.limit]),
    [["next", 500, 1]],
  );
  assert.deepEqual(prepare(data, "2027-01-05").available, []);
});

test("both snapshot formats recover the checked ID without renewing a silent store", async () => {
  const day = "2027-01-01",
    code = "5741000123676";
  const first = {
    id: "original",
    name: "Flæskesteg",
    store: "netto",
    codes: [code],
    qty: 1000,
    unit: "g",
    price: 1590,
    series: "20261201:1590",
  };
  const other = {
    ...first,
    id: "other",
    name: "Ribbenssteg",
    codes: ["5060337502290"],
  };
  const meta = {
    stores: { netto: "Netto" },
    day,
    dates: { netto: "2026-12-24" },
    itemCount: 2,
  };
  const streamed =
    JSON.stringify(meta).slice(0, -1) +
    ',"items":[\n' +
    JSON.stringify(first) +
    ",\n" +
    JSON.stringify(other) +
    "\n]}";
  for (const raw of [
    streamed,
    JSON.stringify({ ...meta, items: [first, other] }),
  ]) {
    const { data, ready } = await readSnapshot(new Response(raw), day);
    assert.equal(ready.available.length, 0);
    assert.equal(ready.table.byCode.size, 0);
    assert.equal(ready.table.agedOut.length, 2);
    const observed = {
      ...first,
      id: "checked",
      codes: ["0" + code],
      sourceDay: day,
      h: [["20270101", 1590]],
    };
    const expired = { ...observed, sourceDay: "2026-12-28" };
    assert.equal(mergeDiscoveries(data, { items: [expired] }, ready), ready);
    const fresh = mergeDiscoveries(data, { items: [observed] }, ready);
    assert.equal(data.items.length, 2);
    assert.equal(data.dates.netto, day);
    assert.equal(data.items[1].sourceDay, "2026-12-24");
    assert.deepEqual(
      fresh.available.map((i) => i.id),
      ["original"],
    );
    assert.deepEqual(fresh.available[0].h, [
      ["20270101", 1590],
      ["20261201", 1590],
    ]);
    assert.equal(fresh.table.agedOut.length, 1);
    assert.equal(mergeDiscoveries(data, { items: [observed] }, fresh), fresh);
  }
});

test("offline barcode lookups respect online sellouts by listing and day", () => {
  const day = "2027-01-02";
  const row = {
    id: "bilkatogo-ean-05741000123676",
    store: "bilkatogo",
    sourceDay: day,
    link: "https://www.bilkatogo.dk/produkt/bleskiver/123/",
    name: "Æbleskiver",
    codes: ["5741000123676"],
    price: 500,
    qty: 500,
    unit: "g",
  };
  function merge(soldOut, item = row) {
    const data = { stores: {}, dates: {}, soldOut, items: [] };
    const extra = { stores: { bilkatogo: "BilkaToGo" }, items: [item] };
    return mergeDiscoveries(data, extra, prepare(data, day)).available.length;
  }
  assert.equal(merge({ "bilkatogo-123": day }), 0);
  assert.equal(merge({ [row.id]: day }, { ...row, link: null }), 0);
  assert.equal(merge({ "bilkatogo-123": "2027-01-01" }), 1);
  assert.equal(merge({ "bilkatogo-456": day, [row.id]: day }), 1);
  assert.equal(merge({ "bilka-123": day }), 1);
});

test("streamed JSON handles split UTF-8, future rows, expired rows and legacy exports", async () => {
  const day = "2026-12-27";
  const first = {
    id: "a",
    name: 'Æble\n"øko", æg',
    codes: ["5741000123676"],
    store: "a",
    price: 800,
  };
  const old = { ...first, id: "old", ends: "2026-12-26" };
  const next = { ...first, id: "b", starts: "2026-12-28", upcoming: true };
  const current = { ...first, id: "c", starts: day, upcoming: true };
  const meta = {
    format: "series-v1",
    stores: { a: "A" },
    itemCount: 2,
    day,
    upcoming: [next, current],
  };
  const raw =
    JSON.stringify(meta).slice(0, -1) +
    ',"items":[\n' +
    JSON.stringify(first) +
    ",\n" +
    JSON.stringify(old) +
    "\n]}";
  const lines = new TextEncoder().encode(raw);
  const bytes = new ReadableStream({
    start(controller) {
      for (const value of lines) controller.enqueue(new Uint8Array([value]));
      controller.close();
    },
  });
  const result = await readSnapshot(new Response(bytes), day);
  assert.deepEqual(
    result.ready.available.map((i) => i.id),
    ["a", "c"],
  );
  assert.deepEqual(
    result.ready.later.map((i) => i.id),
    ["b"],
  );
  assert.deepEqual(result.ready.table.byId.a.name, first.name);
  assert.equal(result.ready.table.byCode.size, 1);
  assert.equal(Object.keys(result.ready.table.byId).length, 3);
  assert.deepEqual(
    result.ready.available,
    prepare(JSON.parse(raw), day).available,
  );
  assert.deepEqual(
    (await readSnapshot(new Response(JSON.stringify(JSON.parse(raw))), day))
      .ready.available,
    result.ready.available,
  );
  for (const broken of [
    raw.slice(0, -2),
    raw.replace('"itemCount":2', '"itemCount":3'),
    raw.replace(",\n", "\n"),
    raw + "\n{}",
  ]) {
    await assert.rejects(readSnapshot(new Response(broken), day));
  }
});

import { quantityPrices, datedBaskets } from "./src/timing.js";
test("compare exact pack counts now and on published dates without extending a sale", () => {
  const day = "2026-12-27";
  const settings = {
    channel: "all",
    member: false,
    onlyOffers: false,
    area: "",
  };
  const a = {
    id: "a",
    store: "r",
    name: "Pepsi Max",
    codes: ["5741000123676"],
    price: 800,
    deposit: 300,
    qty: 1500,
    unit: "ml",
    limit: 6,
    over: 2053,
    future: [
      {
        day: "2027-01-02",
        price: 2053,
        terms: { limit: null, over: 0, ends: "2027-01-16", deposit: 300 },
      },
      { day: "2027-02-01", price: 150, terms: {} },
      {
        day: "2027-02-02",
        price: 550,
        terms: { limit: 4, over: null, ends: "2027-02-06" },
      },
    ],
  };
  const b = {
    ...a,
    id: "b",
    store: "f",
    price: 1000,
    limit: null,
    over: 0,
    future: [],
  };
  const stores = new Set(["r", "f"]);
  const same = [
    b,
    { ...b, id: "flyer", price: 300, groupOffer: true },
    { ...b, id: "stale", price: 100, stale: true },
    { ...b, id: "pack", qty: 330, price: 200 },
    { ...b, id: "loose", area: "aarhus", price: 200 },
  ];
  const future = [
    {
      ...b,
      id: "ad",
      starts: "2026-12-29",
      price: 400,
      upcoming: true,
      member: true,
    },
    {
      ...b,
      id: "o",
      starts: "2026-12-31",
      price: 200,
      codes: [],
      upcoming: true,
    },
  ];
  const now = quantityPrices(a, same, future, 8, day, stores, settings);
  assert.deepEqual(
    now.now.map((q) => [q.row.id, q.total, q.above, q.deposit]),
    [
      ["b", 8000, 0, 2400],
      ["a", 8906, 2, 2400],
    ],
  );
  assert.equal(now.announced.length, 1);
  assert.equal(now.split.total, 6800);
  assert.equal(now.split.deposit, 2400);
  assert.equal(now.split.savings, 1200);
  assert.deepEqual(
    now.split.lines.map((x) => [x.row.id, x.packs]),
    [
      ["a", 6],
      ["b", 2],
    ],
  );
  const charged = quantityPrices(a, same, future, 8, day, stores, settings, {
    r: 300,
    f: 400,
  });
  assert.equal(charged.split.fee, 700);
  assert.equal(charged.split.total, 7500);
  assert.equal(charged.split.savings, 900);
  assert.equal(charged.announced[0].total, 16724);
  assert.equal(
    quantityPrices(a, same, future, 8, day, stores, settings, { r: 1200 })
      .split,
    null,
  );
  assert.equal(
    quantityPrices(a, [{ ...b, store: a.store }], [], 8, day, stores, settings)
      .split,
    null,
  );
  const hard = { ...a, over: null };
  const capped = [{ ...b, limit: 2, deposit: null }];
  const onlySplit = quantityPrices(hard, capped, [], 8, day, stores, settings);
  assert.equal(onlySplit.now.length, 0);
  assert.equal(onlySplit.split.total, 6800);
  assert.equal(onlySplit.split.savings, null);
  assert.equal(onlySplit.split.deposit, null);
  assert.equal(
    quantityPrices(hard, capped, [], 9, day, stores, settings).split,
    null,
  );
  const group = {
    ...a,
    limit: null,
    over: null,
    price: 1000,
    bundle: { count: 3, price: 1800 },
  };
  assert.equal(
    quantityPrices(group, [{ ...b, price: 800 }], [], 4, day, stores, settings)
      .split.total,
    2600,
  );
  const other = "5741000119037",
    code = "5060337508445";
  assert.equal(
    quantityPrices(
      { ...a, codes: [other, code], store: "excluded" },
      [
        { ...a, codes: [...a.codes, other] },
        { ...b, codes: [...a.codes, code] },
      ],
      [],
      8,
      day,
      stores,
      settings,
    ).split,
    null,
  );
  assert.equal(now.announced[0].total, 16424);
  assert.ok(!now.firstLower);
  assert.equal(
    quantityPrices(a, same, future, 4, day, stores, settings).firstLower.row
      .starts,
    "2027-02-02",
  );
  assert.equal(
    quantityPrices(a, same, future, 8, day, stores, {
      ...settings,
      member: true,
    }).firstLower.total,
    3200,
  );
  assert.equal(
    quantityPrices(a, same, future, 8, day, new Set(["r"]), settings).now
      .length,
    1,
  );
  assert.equal(
    quantityPrices(a, same, future, 0, day, stores, settings).now.length,
    0,
  );
  const c = {
    ...a,
    id: "c",
    store: "g",
    codes: [],
    price: 520,
    bundle: { count: 2, price: 900 },
    future: [
      {
        day: "2027-01-02",
        price: 600,
        terms: { bundle: null, ends: "2027-01-08" },
      },
    ],
  };
  assert.equal(
    datedBaskets([a, b, c], { a: 8, b: 2, c: 3 }, [], day, {}, [], settings)[0]
      .delta,
    7518 + 380,
  );
  assert.deepEqual(
    datedBaskets([a, b], { a: 8, b: 1 }, ["a"], day, {}, [], settings),
    [],
  );
});
test("basket links show only the cost added, including a new multibuy and cap", () => {
  const index = {
    a: { ...can, deposit: 100, bundle: { count: 3, price: 2600 } },
    c: { ...can, id: "c", store: "C", deposit: 100, limit: 2, over: 1800 },
  };
  const result = previewBasket(
    readBasket("#basket=1~a,3~c,4"),
    index,
    { a: 2, c: 1 },
    [],
    {},
  );
  assert.equal(result.additions, 4);
  assert.equal(result.total, 600 + 1000 + 3600);
  assert.equal(result.deposit, 400);
  assert.deepEqual(
    result.lines.map((i) => i.price),
    [600, 4600],
  );
});

import { monthlyDrops } from "./src/seasonality.js";

test("historical calendar compares complete months, keeps no-data cells and counts each drop once", () => {
  const changes = [];
  for (let ix = 0; ix < 24; ix++) {
    const d = new Date(Date.UTC(2024, 10 + ix, 1));
    if (d.getUTCMonth() === 0) continue;
    const prefix = d.toISOString().slice(0, 7).replace("-", "");
    changes.push([prefix + "01", 2000]);
    if ((d.getUTCMonth() + 1) % 3 === 0)
      changes.push(
        [prefix + "03", 1400],
        [prefix + "04", 1100],
        [prefix + "06", 1900],
      );
  }
  const item = { h: changes.reverse() };
  const data = monthlyDrops(item, "2026-12-27");
  assert.deepEqual(data.repeated_months, [3, 6, 9, 12]);
  assert.equal(data.count, 8);
  assert.deepEqual(data.months[1].starts, [{ day: "2024-12-03", low: 1100 }]);
  assert.equal(data.months[2].records, 0);
  assert.equal(data.months[3].records, 1);
  assert.equal(monthlyDrops(item, "2027-01-03").through, "2026-10");
  assert.equal(monthlyDrops(item, "2027-01-04").through, "2026-11");
  assert.equal(
    monthlyDrops({ ...item, sizeConflict: true }, "2026-12-27"),
    null,
  );
  assert.equal(monthlyDrops({ h: changes.slice(0, 14) }, "2026-12-27"), null);
  assert.equal(monthlyDrops({ legacyHistory: item.h }, "2026-12-27"), null);
});

test("drink containers are distinct even at the same volume", () => {
  const d = {
    ...can,
    kind: "pepsi-max",
    name: "Pepsi Max",
    family: "pepsi max",
    key: "pepsi max",
    flavour: "Original",
    pieces: 24,
    qty: 7920,
    pieceSize: 330,
    codes: ["5741000139769"],
    container: "can",
  };
  const b = {
    ...d,
    id: "b",
    store: "B",
    container: "bottle",
    codes: ["5741000159149"],
  };
  const u = { ...d, id: "c", store: "C", container: undefined, codes: [] };
  const rows = [u, d, b];
  assert.deepEqual(
    lookup(rows, "24 dåser Pepsi Max 33 cl", "best", ["A", "B", "C"]),
    [d],
  );
  assert.deepEqual(
    lookup(rows, "Pepsi Max på flaske", "best", ["A", "B", "C"]),
    [b],
  );
  assert.deepEqual(
    lookup(rows, "Pepsi Max 24 flasker", "best", ["A", "B", "C"]),
    [b],
  );
  assert.equal(
    lookup(rows, "24 x 33 cl Pepsi Max", "best", ["A", "B", "C"]).length,
    3,
  );
  assert.equal(
    packRequest([], "7 dåser Pepsi Max", () => [b, u]),
    null,
  );
  assert.equal(
    packRequest([], "7 flasker Pepsi Max", () => rows).container,
    "bottle",
  );
  const [bottles, cans] = readList(
    "25 flasker Pepsi Max\n1 dåse Pepsi Max",
  ).lines;
  assert.equal(packsNeeded(b, bottles), 2);
  assert.equal(packsNeeded(d, bottles), 0);
  assert.equal(packsNeeded(b, cans), 0);
  assert.equal(packsNeeded(u, bottles), 0);
  assert.equal(packsNeeded(d, cans), 1);
  assert.equal(
    packOptions([{ ...d, deposit: 0 }], 24, d.family, 330)[0].pant,
    0,
  );
});

import { comparisonPreview, upcomingComparisons } from "./src/comparison.js";
import { packTotals } from "./src/packs.js";
test("same barcode hides upcoming flyer matches until all prices are selected", () => {
  const offer = { starts: "2027-01-02", price: 600, codes: ["5741000123676"] };
  const later = { ...offer, starts: "2027-01-07", price: 400 };
  const flyer = { ...offer, price: 500, flyer: true, codes: [] };
  const future = { same: [later, offer], related: [flyer] };
  assert.deepEqual(upcomingComparisons(future, true), [offer, later]);
  assert.deepEqual(upcomingComparisons(future, false), [flyer, offer, later]);
  assert.deepEqual(future.same, [later, offer]);
});

test("no retailer or exact offer is hidden behind repeated cheaper listings", () => {
  const cheap = [1, 2, 3, 4, 5].map((price) => ({ store: "Netto", price }));
  const costly = Array.from("ABCDEFG").map((store, k) => ({
    store,
    price: 8 + k,
  }));
  const exact = { store: "Netto", price: 18 };
  assert.deepEqual(comparisonPreview([...cheap, ...costly, exact], [exact]), [
    cheap[0],
    ...costly,
    exact,
  ]);
});
test("pack totals apply one store charge, keep unknown pant and use known pant to break ties", () => {
  const plans = packOptions(
    [
      { ...can, price: 1000, deposit: 100 },
      { ...box, store: "A", deposit: 800 },
      { ...can, id: "b", store: "B", price: 1000, deposit: 100 },
    ],
    9,
  );
  const adjusted = packTotals(plans, { A: 500 });
  assert.equal(adjusted[0].store, "B");
  const mix = adjusted.find((p) => p.parts.length === 2);
  assert.deepEqual(
    [mix.price, mix.fee, mix.total, mix.checkout],
    [8900, 500, 9400, 10300],
  );
  assert.equal(packTotals(packOptions([can], 1))[0].checkout, null);
  const tied = packOptions(
    [
      { ...can, deposit: 150 },
      { ...can, store: "B", deposit: 100 },
    ],
    1,
  );
  assert.equal(tied[0].store, "B");
});

import {
  cleanChecks,
  knownPant,
  saveCheck,
  shelfCodes,
  shelfQuote,
} from "./src/shelf.js";

test("private shelf comparison respects the chosen barcode, terms, limits and pant", () => {
  const code = "5741000123676",
    other = "5707381011230",
    day = "2026-12-27";
  const item = {
    ...can,
    store: "rema1000",
    name: "Pepsi",
    codes: [code, other],
    price: 800,
    deposit: 300,
    limit: 6,
    over: 2053,
    qty: 1500,
    pieceSize: 1500,
    drops: { typical_low: 1200, window_365_ends: day },
  };
  assert.deepEqual(shelfCodes(item, code), [code]);
  assert.deepEqual(shelfCodes(item), [code, other]);
  for (const patch of [
    { sizeConflict: true },
    { strengthConflict: true },
    { variants: true },
    { flyer: true },
    { groupOffer: true },
    { upcoming: true },
    { localCodes: item.codes },
  ])
    assert.deepEqual(shelfCodes({ ...item, ...patch }, code), []);
  assert.deepEqual(shelfCodes(null, "5741000123670"), []);
  assert.deepEqual(shelfCodes(null, code), [code]);
  assert.equal(knownPant({ ...item, expectedDeposit: 100 }), 0);
  assert.equal(knownPant({ ...item, depositSource: "pant-rate" }), 0);
  const online = {
    ...item,
    id: "b",
    store: "bilkatogo",
    codes: [code],
    limit: null,
  };
  const options = {
    item,
    code,
    day,
    packs: 8,
    price: "96,00",
    includesPant: true,
    settings: { channel: "all" },
    stores: new Set(["rema1000", "bilkatogo"]),
    same: [
      online,
      { ...online, id: "c", price: 99, codes: [other] },
      { ...online, id: "d", price: 99, member: true },
      { ...online, id: "e", price: 99, qty: 330 },
    ],
  };
  const got = shelfQuote(options);
  assert.equal(got.total, 7200);
  assert.equal(got.perPack, 900);
  assert.equal(got.best.total, 6400);
  assert.equal(got.physical.total, 8906);
  assert.equal(got.rate, "6,00 kr./l");
  assert.equal(got.typical, 1200);
  for (const patch of [
    { price: "24" },
    { price: "9,009" },
    { packs: 1.5 },
    { packs: 1000 },
    { packs: 0 },
    { item: null },
    { code: "5060337502290" },
    { item: { ...item, expectedDeposit: 200 } },
  ])
    assert.equal(shelfQuote({ ...options, ...patch }), null);
  const storeOnly = shelfQuote({ ...options, stores: new Set(["rema1000"]) });
  assert.equal(storeOnly.best.total, 8906);
  assert.equal(storeOnly.physical, null);
  assert.equal(shelfQuote({ ...options, day: "2027-01-01" }).typical, null);
});

test("unknown barcode shelf prices stay distinct from public data and cap at 100 notes", () => {
  const code = "5741000123676";
  const quote = shelfQuote({
    item: null,
    code,
    packs: 3,
    price: "20.00",
    includesPant: false,
  });
  assert.equal(quote.total, 2000);
  assert.equal(quote.best, undefined);
  const input = {
    item: null,
    quote,
    code,
    label: "  Lokal vare  ",
    day: "2026-12-27",
    store: "365discount",
  };
  const entries = saveCheck([], input);
  assert.deepEqual(entries, [
    {
      code,
      title: "Lokal vare",
      store: "365discount",
      day: input.day,
      packs: 3,
      total: 2000,
    },
  ]);
  assert.deepEqual(saveCheck(entries, input), entries);
  assert.deepEqual(saveCheck(entries, { ...input, code: "1234" }), entries);
  assert.deepEqual(
    cleanChecks([
      null,
      "x",
      { ...entries[0], code: "____" },
      { ...entries[0], store: "__proto__" },
      ...entries,
    ]),
    entries,
  );
  assert.deepEqual(cleanChecks({}), []);
  const long = Array.from({ length: 100 }, (_, j) => ({
    ...entries[0],
    total: j + 1,
  }));
  const updated = saveCheck(long, input);
  assert.equal(updated.length, 100);
  assert.equal(updated[0].total, 2000);
  assert.equal(updated.at(-1).total, 99);
});

import { basketHistory } from "./src/basket.js";

test("basket history separates independent minima from shared observation dates", () => {
  const a = {
    ...can,
    id: "a",
    h: [
      ["20261225", 800],
      ["20261221", 1100],
      ["20261127", 100],
    ],
  };
  const b = {
    ...a,
    id: "b",
    store: "B",
    h: [
      ["20261226", 1000],
      ["20261222", 600],
      ["20261221", 600],
    ],
  };
  const meat = {
    ...a,
    id: "m",
    codes: [],
    h: [
      ["20261226", 3600],
      ["20261221", 4100],
    ],
    legacyHistory: [["20261225", 50]],
  };
  const stale = { ...a, id: "s", stale: true, h: [["20261221", 1]] };
  const typo = { ...a, id: "t", qty: 330, h: [["20261221", 1]] };
  const flyer = { ...a, id: "f", variants: true, h: [["20261221", 1]] };
  const across = {
    byCode: new Map([[a.codes[0], [a, b, stale, typo, flyer]]]),
    stores: ["A", "B"],
  };
  const history = (m = meat, cross = null) =>
    basketHistory([a, m], { a: 2, m: 1 }, "2026-12-27", 30, cross);
  const chosen = history();
  assert.equal(chosen.independent.total, 5200);
  assert.equal(chosen.common.total, 6300);
  assert.equal(chosen.common.day, "2026-12-21");
  assert.equal(chosen.sharedDays, 1);
  const result = history(meat, across);
  assert.equal(result.independent.total, 4800);
  assert.equal(result.independent.lines[0].day, "2026-12-22");
  assert.equal(result.common.total, 5300);
  assert.deepEqual(
    result.common.lines.map((x) => x.row.id),
    ["b", "m"],
  );
  assert.equal(result.sharedDays, 2);
  assert.deepEqual(history(meat, { ...across, stores: ["A"] }), chosen);
  const separate = history({ ...meat, h: [["20261226", 3600]] });
  assert.equal(separate.independent.total, 5200);
  assert.equal(separate.common, null);
  const missing = history({ ...meat, h: [] }, across);
  assert.equal(missing.missing[0].id, "m");
  assert.equal(missing.independent, null);
  assert.equal(missing.common, null);
});

test("Salling unit rates never display one 330 ml bottle as the full multipack", () => {
  const full = {
    name: "Faxe Kondi · 0.33 liter",
    packSource: "photo-rate",
    pieces: 12,
    pieceSize: 330,
    qty: 3960,
    unit: "ml",
    container: "bottle",
  };
  assert.equal(lineDetail(full), "12 × 330 ml · Bottle");
  assert.equal(
    lineDetail({
      ...full,
      qty: 0,
      sizeConflict: true,
      ratePack: { count: 12 },
    }),
    "Check pack size",
  );
  assert.equal(
    lineDetail({
      name: "Kinder",
      packSource: "sku-label",
      reportedUnitG: 35,
      qty: 105,
      unit: "g",
      packCount: 3,
    }),
    "3 × 35 g",
  );
});

test("conflicting caffeine claims stay outside packs, watched prices and barcode swaps", () => {
  const claim = {
    ...can,
    id: "ambiguous",
    store: "B",
    variantConflict: "caffeine",
    price: 10,
  };
  assert.equal(codeMatch(can, claim), false);
  assert.equal(groupPacks([can, claim]).rows.length, 2);
  assert.deepEqual(alternatives(can, [can, claim], ["A", "B"]).conflicts, [
    claim,
  ]);
  assert.equal(packOptions([claim], 1).length, 0);
});

import { groupProducts, indexProducts } from "./src/products.js";
test("compare published reductions against the cheapest eligible store", () => {
  const a = { id: "a", store: "a", price: 16900, productKey: "spirit" };
  const b = { ...a, id: "b", store: "b", price: 12900 };
  const c = {
    ...b,
    id: "c",
    upcoming: true,
    starts: "2026-12-29",
    price: 10600,
  };
  const member = { ...c, id: "d", member: true, price: 8000 };
  const mixed = { id: "ad", productMentions: { fireball: "a" } };
  const products = indexProducts([a, b], [c, member]);
  const search = (q, rows, stores) =>
    groupProducts(
      rows,
      q,
      products,
      new Set(stores),
      { channel: "all" },
      "2026-12-27",
    );
  const result = search("Fireball", [mixed, a, b], ["a", "b"]);
  assert.deepEqual(result.rows, [b]);
  assert.equal(result.counts.get("b"), 2);
  assert.equal(result.savings.get("b").saving, 2300);
  assert.equal(result.savings.get("b").days, 2);
  assert.equal(search("Fireball", [a], ["a"]).savings.size, 0);
  assert.deepEqual(search("gin", [mixed, a], ["a"]).rows, [mixed, a]);
  assert.deepEqual(search("Fireball", [mixed, b], ["b"]).rows, [mixed, b]);
});

import { priorLows } from "./src/history.js";
test("price benchmarks use prior dates, latest tied low and no flyer history", () => {
  const rows = [
    {
      store: "a",
      h: [
        ["20261227", 100],
        ["20261127", 500],
        ["20261126", 300],
      ],
    },
    {
      store: "b",
      h: [
        ["20261226", 500],
        ["20261127", 600],
      ],
    },
    { flyer: true, h: [["20261226", 200]] },
  ];
  const [one, two] = priorLows(rows, "2026-12-27");
  assert.deepEqual(
    [one.days, one.p, one.store, one.dates, two.p],
    [30, 500, "b", 2, 300],
  );
  assert.deepEqual(priorLows([], "2026-12-27"), []);
});

test("one year history includes 365 calendar days, excluding future records", () => {
  const year = recentChanges(
    {
      h: [
        ["20261228", 200],
        ["20261227", 100],
        ["20251228", 130],
        ["20251227", 50],
      ],
    },
    "2026-12-27",
  );
  assert.deepEqual(
    year.map((p) => p.p),
    [100, 130],
  );
});

test("Danish keyboard alternatives and accents affect discovery only", () => {
  const rows = [500, 700].map((qty) => ({
    name: "Rødgrød · Æble Café",
    unit: "g",
    qty,
    store: "A",
    price: 1200,
  }));
  for (const row of rows) row.key = searchKey(row);
  for (const q of [
    "rødgrød æble café",
    "rodgrod aeble cafe",
    "roedgroed able cafe",
    "RÖDGRÖD ÆBLE CAFE\u0301",
    "rōdgrõd àble café",
    "ròdgród aeble cafe",
  ]) {
    assert.deepEqual(lookup(rows, q + " 500 g", "best", ["A"]), [rows[0]]);
  }
  assert.equal(rows[0].key, norm(rows[0].name));
  for (const name of [
    "sodmalk",
    "soedmaelk",
    "sodmaelk",
    "soedmalk",
    "södmælk",
  ]) {
    assert.deepEqual(querySpec(name), querySpec("sødmælk"));
  }
  assert.deepEqual(querySpec("hakket oksekoed"), querySpec("hakket oksekød"));
  assert.equal(shopName("Lövbjerg"), shopName("Løvbjerg"));
  assert.equal(shopName("Naestved"), shopName("Næstved"));
  assert.equal(shopName("Nastved"), shopName("Næstved"));
});

test("relevance breaks ties by unit value, then pack price within the selected shops", () => {
  const pair = { ...box, id: "pair", pieces: 2, qty: 1000, price: 2000 };
  const unknown = { ...can, id: "unknown", price: 10, sizeConflict: true };
  const partial = {
    ...can,
    id: "partial",
    kind: "monster",
    key: "other monster ultra white flavour",
    family: "other",
    price: 5,
  };
  const rows = [partial, unknown, pair, can, box];
  const find = (sort, stores = ["A", "B"]) =>
    lookup(rows, "monster ultra white", sort, stores);
  assert.deepEqual(find("best"), [box, can, pair, unknown, partial]);
  assert.deepEqual(find("best", ["A"]), [can, unknown, partial]);
  assert.deepEqual(find("price"), [partial, unknown, can, pair, box]);
  assert.deepEqual(find("unit"), [partial, box, can, pair, unknown]);
});

test("equivalent flyer evidence collapses within the selected offers", () => {
  const ad = {
    id: "x",
    store: "A",
    offerKey: "ad:x",
    qty: 1000,
    price: 1600,
    groupOffer: true,
  };
  const duplicate = { ...ad, id: "y" };
  assert.deepEqual(displayOffers([ad, duplicate]), [ad]);
  assert.deepEqual(displayOffers([duplicate]), [duplicate]);
});

test("reported DKK per litre and calculated øre tie at the same shelf price", () => {
  const milk = {
    ...can,
    qty: 1000,
    price: 995,
    key: "skummetmælk",
    kind: "milk",
  };
  const reported = { ...milk, id: "reported", rate: 9.95, basis: "ltr" };
  assert.equal(rate(reported), rate(milk));
  assert.deepEqual(lookup([milk, reported], "mælk", "best", ["A"]), [
    milk,
    reported,
  ]);
});

import { itemPath, linkParams } from "./src/links.js";
import { overviewPath } from "./src/products.js";

test("Danish bookmarks open with English sharing parameters", () => {
  const params = linkParams("?vare=abc%3A1&antal=8&q=sm%C3%B8r");
  assert.equal(
    itemPath({ id: params.get("item") }, params.get("packs")),
    "/?item=abc%3A1&packs=8",
  );
  assert.equal(params.get("q"), "smør");
  assert.equal(
    overviewPath(linkParams("?produkt=fireball-70-cl").get("product")),
    "/?product=fireball-70-cl",
  );
  assert.equal(linkParams("?vare=old&item=new").get("item"), "new");
  const piece = readPieces(linkParams("?stk=9&emballage=can"));
  assert.equal(
    piecePath({ id: "a" }, piece),
    "/?item=a&pieces=9&container=can",
  );
  for (const raw of [
    "pieces=2&stk=3",
    "pieces=3&antal=4",
    "stk=2&packs=5",
    "stk=2&container=can&emballage=bottle",
  ]) {
    assert.equal(readPieces(linkParams(raw)), null);
  }
  assert.deepEqual(readBasket("#kurv=1~a,2"), readBasket("#basket=1~a,2"));
  assert.equal(readBasket("#kurv=2~a,2"), null);
});

test("price levels are independent of their translated labels", () => {
  const history = [100, 200, 300, 400, 500].map((p) => ({ p }));
  assert.deepEqual(
    [100, 300, 500].map((p) => gauge(history, p).level),
    ["low", "normal", "high"],
  );
});

import {
  evaluateWatches,
  watchPrice,
  validRules,
} from "./src/searchWatches.js";
import { priceFrequency } from "./src/history.js";

test("saved searches compare eligible unit prices and future deals", () => {
  const day = "2026-12-28";
  const a = {
    id: "a",
    store: "x",
    name: "Pepsi Max",
    codes: [],
    price: 1500,
    qty: 1500,
    unit: "ml",
    future: [
      {
        day: "2026-12-30",
        price: 1200,
        terms: { sale: true, ends: "2026-12-31" },
      },
    ],
  };
  const data = prepare(
    {
      items: [
        a,
        ...[
          { member: true },
          { store: "y" },
          { groupOffer: true },
          { area: "other" },
          { qty: null },
        ].map((r, i) => ({
          ...a,
          id: String(i),
          price: 100,
          future: [],
          ...r,
        })),
      ],
    },
    day,
  );
  const rule = { q: "Pepsi Max", unit: "l", target: 800 };
  const run = (r) =>
    evaluateWatches(
      [r],
      data.table,
      data.available,
      [],
      ["x"],
      { channel: "all", member: false },
      day,
    )[0];
  assert.deepEqual(validRules([rule, rule, null, { ...rule, target: -2 }]), [
    rule,
  ]);
  assert.equal(run(rule).best.price, 1000);
  assert.equal(run(rule).hit, false);
  assert.equal(run(rule).next.price, 800);
  assert.equal(run({ ...rule, offers: true }).best, null);
  assert.equal(run({ ...rule, target: null }).hit, true);
  assert.equal(watchPrice({ ...a, packCount: 6 }, "piece"), 250);
  assert.equal(watchPrice({ ...a, stale: true }, "pack"), null);
});
test("daily lows count each observed date once and never infer skipped days", () => {
  const day = "2026-12-28",
    d = Date.parse(day) / 86400000;
  const a = {
    dailyRuns: [
      [d - 100, d - 90, 100],
      [d - 4, d - 2, 200],
    ],
  };
  assert.equal(priceFrequency([a], day, 150), null);
  assert.deepEqual(
    priceFrequency([a, { dailyRuns: [[d - 2, d, 120]] }], day, 150),
    { count: 3, total: 5 },
  );
});
test("dated basket prices require coverage and count one fee per shop", () => {
  const day = "2026-12-28";
  const a = {
    id: "a",
    store: "x",
    price: 1500,
    deposit: 100,
    future: [
      {
        day: "2026-12-30",
        price: 1200,
        terms: { sale: true, ends: "2026-12-31" },
      },
    ],
  };
  const b = { id: "b", store: "x", price: 500, ends: "2026-12-31" };
  const run = (row, missing = [], done = []) =>
    datedBaskets([a, row], { a: 2, b: 1 }, done, day, { x: 200 }, missing, {
      channel: "all",
    }).find((g) => g.day === "2026-12-30");
  const group = run(b);
  assert.equal(group.total, 3100);
  assert.equal(group.delta, -600);
  assert.equal(group.deposit, 200);
  assert.equal(run({ ...b, ends: null }).total, null);
  assert.equal(run(b, ["c"]).unknown, 1);
  assert.equal(run({ ...b, ends: "2026-12-29" }).expired.length, 1);
  assert.equal(run(b, [], ["b"]).total, 2600);
});
test("unit targets preserve fat filters and avoid false matches from rounding", () => {
  const day = "2026-12-28";
  const rows = [
    { fatMax: 10, price: 4200 },
    { fatMax: 15, price: 3000 },
    { price: 2800 },
  ].map((r, i) => ({
    ...r,
    id: String(i),
    name: "Hakket oksekød",
    store: "x",
    codes: [],
    kind: "beef",
    unit: "g",
    qty: 500,
  }));
  const data = prepare({ items: rows }, day);
  const [watch] = evaluateWatches(
    [{ q: "hakket oksekød", fat: 12, unit: "kg", target: 8000 }],
    data.table,
    data.available,
    [],
    ["x"],
    { channel: "all" },
    day,
  );
  assert.equal(watch.best.price, 8400);
  assert.equal(watch.hit, false);
  assert.ok(
    watchPrice({ ...rows[0], price: 800, qty: 1500, unit: "ml" }, "l") > 533,
  );
});

import { bestOffers } from "./src/deals.js";

test("both offer feeds require recent stock for secondary BilkaToGo prices", () => {
  const day = "2027-01-02";
  const row = {
    name: "Æbleskiver",
    id: "bilkatogo-123",
    store: "bilkatogo",
    source: "madpris",
    sourceDay: "2026-12-31",
    online: true,
    price: 500,
    qty: 500,
    unit: "g",
    codes: ["5741000123676"],
    sale: true,
    h: [
      ["20261222", 2000],
      ["20261221", 1900],
      ["20261215", 2200],
    ],
  };
  const rival = { ...row, store: "b", id: "b", price: 1700, sale: false };
  const shops = new Set(["bilkatogo", "bilka", "b"]);
  const check = (candidate, expected) => {
    const { available, table } = prepare({ items: [candidate, rival] }, day);
    const best = bestOffers(
      available,
      table.byCode,
      shops,
      { channel: "all" },
      day,
    );
    assert.equal(best.size, expected);
    assert.equal(currentDeals(available, shops, day).length, expected);
    assert.equal(available.length, 2);
  };
  check(row, 0);
  const stock = { day, inStock: 1, checked: 18 };
  check({ ...row, stock }, 1);
  check({ ...row, stock: { ...stock, day: "2027-01-01" } }, 1);
  check({ ...row, stock: { ...stock, day: "2026-12-31" } }, 0);
  check({ ...row, stock: { ...stock, day: "2027-01-03" } }, 0);
  check({ ...row, stock: { ...stock, inStock: 0 } }, 0);
  check({ ...row, stock: { ...stock, inStock: -1 } }, 0);
  check({ ...row, stock: { ...stock, checked: undefined } }, 0);
  check({ ...row, stock: { ...stock, inStock: 19 } }, 0);
  check({ ...row, sourceDay: day, stock: { ...stock, day: "2027-01-01" } }, 0);
  check({ ...row, id: "bilka-123", store: "bilka", online: false }, 1);
});

test("best offers require a clear lead over another selected store for the same pack", () => {
  const day = "2026-12-28";
  const base = {
    name: "Cola",
    id: "a",
    store: "a",
    unit: "ml",
    qty: 330,
    codes: ["5741000123676"],
    price: 800,
    sale: true,
    h: [
      ["20261220", 1100],
      ["20261212", 1200],
      ["20261208", 1250],
    ],
  };
  const rival = {
    ...base,
    id: "b",
    store: "b",
    codes: ["05741000123676"],
    sale: false,
    price: 1050,
    h: [],
  };
  function rank(rows, shops = ["a", "b"], opts = {}) {
    const { table, available } = prepare({ items: rows }, day);
    return bestOffers(
      available,
      table.byCode,
      new Set(shops),
      { channel: "all", onlyOffers: true, ...opts },
      day,
    );
  }
  assert.equal(rank([base]).size, 0);
  assert.equal(rank([base, rival], ["a"]).size, 0);
  for (const change of [
    { store: "a" },
    { price: 800 },
    { price: 600 },
    { qty: 500 },
    { member: true },
    { area: "aarhus" },
    { preorder: true },
    { groupOffer: true },
    { stale: true },
    { localCodes: rival.codes },
    { starts: "2026-12-29" },
    { ends: "2026-12-27" },
    { codes: [], possibleCodes: base.codes },
  ]) {
    assert.equal(
      rank([base, { ...rival, ...change }]).size,
      0,
      JSON.stringify(change),
    );
  }
  const result = rank([base, rival, { ...rival, id: "b2", price: 1100 }]);
  assert.equal(result.size, 1);
  const [offer] = result.values();
  assert.equal(offer.days, 30);
  assert.equal(offer.comparisonDays, 30);
  assert.equal(offer.priorLow, 1100);
  assert.equal(offer.changeFromLow, -300);
  assert.equal(offer.other, 1050);
  assert.equal(offer.count, 2);
  assert.equal(rank([base, { ...rival, h: [["20261223", 750]] }]).size, 0);
  assert.equal(
    rank([base, { ...rival, member: true }], ["a", "b"], { member: true }).size,
    1,
  );
  assert.equal(rank([{ ...base, h: base.h.slice(0, 2) }, rival]).size, 0);
});
test("90-day lows outrank otherwise equal 30-day lows and observations are deduplicated", () => {
  const day = "2026-12-28";
  const rows = ["5741000123676", "5060337502290"].flatMap((code, n) => {
    const item = {
      id: "a" + n,
      name: "Drink",
      store: "a",
      qty: 500,
      unit: "ml",
      price: 700,
      codes: [code],
      sale: true,
      series:
        "20261228:700|20261225:1000|20261215:1000|20261208:1000|20261015:" +
        (n ? 700 : 650),
    };
    return [
      item,
      { ...item, store: "b", id: "b" + n, price: 900, series: "20261225:1500" },
    ];
  });
  const { table, available } = prepare({ items: rows }, day);
  const ranked = bestOffers(
    available,
    table.byCode,
    new Set(["a", "b"]),
    { channel: "all" },
    day,
  );
  assert.deepEqual(
    [...ranked].map(([row, deal]) => [
      row.id,
      deal.days,
      deal.median,
      deal.comparisonDays,
      deal.changeFromLow,
    ]),
    [
      ["a1", 90, 1000, 90, 0],
      ["a0", 30, 1000, 90, 50],
    ],
  );
});

test("best offers account for observed daily prices and reject ambiguous competitor IDs", () => {
  const day = "2026-12-28";
  const end = Date.parse(day) / 86400000;
  const a = {
    id: "a",
    store: "a",
    name: "Drink",
    unit: "ml",
    qty: 330,
    codes: ["5741000123676"],
    price: 700,
    sale: true,
  };
  const b = {
    ...a,
    id: "b",
    store: "b",
    price: 950,
    sale: false,
    dailyRuns: [[end - 6, end - 3, 950]],
  };
  const rank = (...rows) => {
    const { available, table } = prepare({ items: rows }, day);
    return bestOffers(
      available,
      table.byCode,
      new Set(["a", "b", "c"]),
      { channel: "all" },
      day,
    );
  };
  assert.equal(rank(a, b).size, 1);
  const [record] = rank(a, {
    ...b,
    dailyRuns: [
      [end - 91, end - 91, 300],
      [end - 90, end - 90, 850],
      ...b.dailyRuns,
      [end, end, 700],
    ],
  }).values();
  assert.equal(record.comparisonDays, 90);
  assert.equal(record.priorLow, 850);
  assert.equal(record.timeline.length, 90);
  assert.equal(record.timeline[0], true);
  assert.deepEqual(record.timeline.slice(-4), [false, false, null, null]);
  assert.equal(record.changeFromLow, -150);
  assert.deepEqual(
    [record.threshold, record.lowDates, record.observedDates],
    [850, 1, 5],
  );
  const [recurring] = rank(
    { ...a, price: 900, dailyRuns: [[end - 15, end - 10, 1000]] },
    {
      ...b,
      price: 1500,
      dailyRuns: [
        [end - 90, end - 1, 1500],
        [end - 15, end - 15, 999],
        [end - 2, end - 2, 1001],
      ],
    },
  ).values();
  assert.deepEqual(
    [recurring.threshold, recurring.lowDates, recurring.observedDates],
    [1000, 6, 90],
  );
  assert.equal(
    rank(a, b, {
      ...b,
      id: "c",
      store: "c",
      price: 750,
      codes: [...b.codes, "5060337502290"],
    }).size,
    0,
  );
  assert.equal(
    rank(a, { ...b, dailyRuns: [...b.dailyRuns, [end - 2, end - 1, 600]] })
      .size,
    0,
  );
});

test("Only complete anonymous catalogues can replace the last offline copy", async () => {
  const { prices } = await import("./src/localApp.js");
  const day = "2026-12-30";
  let stored;
  const previous = globalThis.caches;
  globalThis.caches = {
    open: async () => ({
      put: async (_, response) => (stored = response),
      match: async () => stored?.clone(),
    }),
  };
  const make =
    (name, headers = {}, invalid = false) =>
    async () =>
      new Response(
        invalid
          ? '{"items":['
          : JSON.stringify({
              items: [
                { id: "milk", name, store: "shop", codes: [], price: 1800 },
              ],
              stores: { shop: "Shop" },
              day,
            }),
        { headers },
      );
  const tag = { "X-PriceScout-Catalogue": "public" };
  const read = (get, first = false) => prices(get, day, () => {}, true, first);
  try {
    assert.ok((await read(make("Original", tag))).stored);
    assert.ok(!(await read(make("Restricted"))).stored);
    assert.ok(
      !(
        await read(
          make("Private", { ...tag, "Cache-Control": "private, no-store" }),
        )
      ).stored,
    );
    await assert.rejects(() => read(make("", tag, true)));
    const copy = await read(async () => {
      throw Error("offline");
    }, true);
    assert.ok(copy.offline);
    assert.equal(copy.data.items[0].name, "Original");
    assert.ok((await read(make("Fresh", tag))).stored);
    assert.equal((await stored.json()).items[0].name, "Fresh");
  } finally {
    if (previous) globalThis.caches = previous;
    else delete globalThis.caches;
  }
});
test("scans check missing active sellers and keep online and branch offers separate", () => {
  const sources = {
    bilka: "Bilka",
    bilkatogo: "BilkaToGo",
    netto: "Netto",
    rema1000: "REMA",
    lidl: "Lidl",
    fotex: "Føtex",
  };
  const selected = [...Object.keys(sources), "unsupported"];
  const indexed = [
    { store: "bilkatogo", price: 1095 },
    { store: "netto", price: 895, stale: true },
    { store: "netto", price: 895, sourceDay: "2026-12-27" },
    { store: "netto", price: 895, sizeConflict: true },
    { store: "netto", price: 895, groupOffer: true },
    { store: "netto", price: 895, starts: "2027-01-02" },
    { store: "netto", price: 895, ends: "2026-12-30" },
    { store: "rema1000", member: true },
    { store: "lidl", area: "aarhus" },
    { store: "fotex", upcoming: true },
  ];
  const check = (channel) =>
    missingStores(
      sources,
      indexed,
      selected,
      ["bilkatogo"],
      channel,
      "2026-12-31",
    );
  assert.deepEqual(check("online"), []);
  assert.deepEqual(check("store"), [
    "bilka",
    "netto",
    "rema1000",
    "lidl",
    "fotex",
  ]);
  assert.deepEqual(check("all"), check("store"));
});

test("scan compares exact fresh packs across stores and skips yesterday's shelf prices", () => {
  const code = "5741000119020",
    day = "2026-12-31";
  const row = { store: "bilkatogo", codes: [code], price: 990, sourceDay: day };
  const indexed = [
    row,
    { ...row, member: true, price: 890 },
    { ...row, stale: true, price: 100 },
    { ...row, sourceDay: "2026-12-27", price: 110 },
    { ...row, codes: ["5741000123676"], price: 120 },
    { ...row, groupOffer: true, price: 150 },
    { ...row, variantConflict: true, price: 200 },
    { ...row, area: "aalborg", price: 250 },
    { ...row, upcoming: true, price: 250 },
  ];
  assert.deepEqual(
    scanPrices(code, indexed, null, day, true).map((r) => [r.area, r.price]),
    [["aalborg", 250]],
  );
  const branch = { ...row, store: "bilka", branchId: "5253", price: 689 };
  const result = scanPrices(
    "0" + code,
    indexed,
    {
      items: [row, { ...row, store: "rema1000", price: 850 }],
      branches: [
        branch,
        { ...branch, store: "fotex", branchId: "2230", price: 725 },
        {
          ...branch,
          store: "netto",
          branchId: "7339",
          sourceDay: "2026-12-30",
        },
      ],
    },
    day,
  );
  assert.deepEqual(
    result.map((r) => [r.store, r.price]),
    [
      ["bilka", 689],
      ["fotex", 725],
      ["rema1000", 850],
      ["bilkatogo", 890],
      ["bilkatogo", 990],
    ],
  );
});

test("a scan shows the direct shelf price once per chain without merging packs or terms", () => {
  const code = "5701234567899";
  const day = "2026-12-31";
  const base = {
    store: "fotex",
    codes: [code],
    sourceDay: day,
    qty: 330,
    unit: "ml",
  };
  const shelf = {
    ...base,
    branchId: "2230",
    price: 725,
    depositRequired: true,
    deposit: null,
  };
  const other = [
    { ...base, member: true, price: 600 },
    { ...base, minimumUnits: 2, price: 650 },
    { ...base, limit: 3, price: 675 },
    { ...base, bundle: { count: 2, price: 1300 }, price: 695 },
    { ...base, online: true, price: 810 },
    { ...base, qty: 1980, price: 3600 },
  ];
  for (const price of [685, 725, 795]) {
    const item = { ...base, source: "madpris", price };
    const result = scanPrices(
      code,
      [item, ...other],
      { items: [item], branches: [shelf] },
      day,
    );
    const expected =
      price === shelf.price ? shelf : { ...shelf, cataloguePrice: price };
    assert.deepEqual(
      result,
      [...other, expected].sort((a, b) => a.price - b.price),
    );
    assert.equal("cataloguePrice" in shelf, false);
    assert.deepEqual(scanPrices(code, [], { items: [item] }, day), [item]);
  }
});

test("streamed store checks handle split Danish characters and reject unfinished results", async () => {
  const headers = { "Content-Type": "application/x-ndjson" };
  const partial = {
    status: "pending",
    partial: true,
    stores: { fotex: "føtex" },
  };
  const complete = { status: "found", coverage: { fotex: "found" } };
  const bytes = new TextEncoder().encode(
    JSON.stringify(partial) + "\n" + JSON.stringify(complete),
  );
  const body = new ReadableStream({
    start(controller) {
      for (const byte of bytes) controller.enqueue(new Uint8Array([byte]));
      controller.close();
    },
  });
  const updates = [];
  assert.deepEqual(
    await readCheck(new Response(body, { headers }), (row) =>
      updates.push(row),
    ),
    complete,
  );
  assert.deepEqual(updates, [partial]);
  await assert.rejects(
    readCheck(new Response(JSON.stringify(partial), { headers })),
    /Incomplete/,
  );
  assert.deepEqual(await readCheck(Response.json(complete)), complete);
});

import { alertMatches, alertDevice } from "./src/alertEngine.js";

test("push uses saved matches, deduplicates hits and re-arms after a gap", async () => {
  const day = "2026-12-31";
  const listing = {
    id: "netto-a",
    name: "Blå mælk",
    kind: "milk",
    store: "netto",
    codes: ["5701234567899"],
    qty: 500,
    unit: "ml",
    sourceDay: day,
    price: 750,
  };
  const device = {
    references: { "netto-a": bookmark(listing, { netto: "Netto" }, day) },
    preferences: {
      language: "da",
      stores: ["netto"],
      area: "",
      member: false,
      channel: "all",
      targets: { "netto-a": 750 },
      rules: [
        { q: "mælk", fat: 0, flavour: "", size: "", unit: "l", target: 1500 },
      ],
    },
    previous: {},
  };
  const data = (change = {}) =>
    prepare({ items: [{ ...listing, ...change }] }, day);
  const deliveries = [];
  async function run(change = {}) {
    const result = await alertDevice(
      device,
      data(change),
      {},
      async (_, text, options) => deliveries.push([JSON.parse(text), options]),
    );
    device.previous = result.matches;
  }
  await run();
  assert.equal(Object.keys(device.previous).length, 2);
  assert.deepEqual(deliveries[0][0], { language: "da" });
  await run();
  assert.equal(deliveries.length, 1);
  await run({ price: 700 });
  assert.equal(deliveries.length, 2);
  await run({ price: 800 });
  assert.equal(Object.keys(device.previous).length, 0);
  await run();
  assert.equal(deliveries.length, 3);
  for (const invalid of [
    { stale: true },
    { member: true },
    { area: "aarhus" },
    { sourceDay: "2026-12-27" },
    { sourceDay: "2026-12-01" },
  ])
    assert.equal(Object.keys(alertMatches(device, data(invalid))).length, 0);
  device.previous = {};
  for (const statusCode of [404, 410, 429, 503]) {
    const sent = await alertDevice(device, data(), {}, async () => {
      throw { statusCode };
    });
    assert.deepEqual(
      sent,
      statusCode < 420 ? { expired: true } : { retry: true },
    );
  }
});

import {
  listItems,
  cartState,
  inviteToken,
  mergeLists,
  validSession,
  unchanged,
} from "./src/liveBasket.js";

test("live invitations and locally resumed lists validate without interpreting other link formats", () => {
  const token = "ef".repeat(32);
  assert.equal(inviteToken("#live=" + token), token);
  assert.equal(inviteToken("?live=" + token), "");
  assert.equal(inviteToken("#live=" + token + "&extra=1"), "");
  const pending = listItems({ "rema-1": 1, "netto-3": 2 }, ["netto-3"]);
  const record = {
    token,
    revision: 2,
    base: pending,
    pending,
    conflicts: ["rema-1"],
  };
  assert.equal(validSession(record), true);
  assert.equal(validSession({ ...record, conflicts: ["invalid"] }), false);
  assert.equal(
    validSession({
      ...record,
      pending: { constructor: { count: 2, done: false } },
    }),
    false,
  );
  assert.equal(validSession({ ...record, owner: "missing" }), false);
  assert.deepEqual(cartState(pending), {
    cart: { "rema-1": 1, "netto-3": 2 },
    done: ["netto-3"],
  });
});

test("independent live edits merge and competing removal or quantity changes require a decision", () => {
  const base = listItems({ a: 1, b: 2, c: 3, d: 4, e: 5, f: 6 }, []);
  const mine = listItems({ a: 2, b: 2, c: 3, d: 3, f: 7, g: 1 }, ["a"]);
  const theirs = listItems({ a: 1, b: 2, d: 5, e: 2, f: 7, h: 1 }, ["b"]);
  const result = mergeLists(base, mine, theirs);
  assert.deepEqual(result.conflicts, ["d", "e"]);
  assert.ok(
    unchanged(
      result.items,
      listItems({ b: 2, a: 2, d: 3, f: 7, g: 1, h: 1 }, ["a", "b"]),
    ),
  );
  assert.ok(!unchanged(result.items, mine));
});

import { storeLink, storeOptions } from "./src/retailers.js";
test("online review links carry only store numbers and approved counts", () => {
  const a = { store: "nemlig", id: "nemlig-100", price: 1200, codes: [] };
  const b = { ...a, id: "nemlig-200" };
  const c = { store: "bilkatogo", id: "bilkatogo-55", price: 1000, codes: [] };
  assert.equal(
    storeLink([
      { row: a, n: 2 },
      { row: b, n: 6 },
    ]),
    "https://www.nemlig.com/kurv?topup=1&skus=100-2,200-6",
  );
  assert.equal(
    storeLink([{ row: c, n: 12 }]),
    "https://www.bilkatogo.dk/s?pl=id%2055",
  );
  for (const bad of [
    { stale: true },
    { upcoming: true },
    { member: true, limit: 1 },
    { id: "nemlig-5&skus=99" },
    { variants: true },
    { store: "netto" },
    { machineRead: true },
  ])
    assert.equal(storeLink([{ row: { ...a, ...bad }, n: 2 }]), "");
  assert.equal(
    storeLink([
      { row: a, n: 2 },
      { row: c, n: 1 },
    ]),
    "",
  );
  assert.equal(
    storeLink([
      { row: a, n: 2 },
      { row: a, n: 2 },
    ]),
    "",
  );
});
test("store preview merges identical packs before applying limits, skipping bought and unverified substitutions", () => {
  const code = "5741000119020";
  const first = {
    id: "a",
    store: "netto",
    codes: [code],
    qty: 330,
    unit: "ml",
    price: 700,
  };
  const second = { ...first, id: "b", store: "fotex" };
  const option = {
    ...first,
    id: "bilkatogo-44560",
    store: "bilkatogo",
    limit: 3,
  };
  const opts = {
    lines: [first, second, { ...first, id: "c", codes: [] }],
    cart: { a: 2, b: 1, c: 1, d: 1 },
    done: ["c"],
    stores: ["bilkatogo"],
    byCode: new Map([[code, [option]]]),
    settings: { channel: "all" },
  };
  const [result] = storeOptions(opts);
  assert.equal(result.matched, 2);
  assert.equal(result.entries[0].n, 3);
  assert.deepEqual(result.excluded, ["d"]);
  assert.equal(result.subtotal, 2100);
  assert.deepEqual(storeOptions({ ...opts, cart: { a: 2, b: 2 } }), []);
  for (const change of [
    { qty: 500 },
    { container: "can", localCodes: [code] },
    { member: true },
    { sizeConflict: true },
    { variants: true },
  ]) {
    assert.deepEqual(
      storeOptions({
        ...opts,
        byCode: new Map([[code, [{ ...option, ...change }]]]),
      }),
      [],
    );
  }
});

import {
  receiptAmount,
  parseReceipt,
  reviewed,
  editReceipt,
  duplicate,
  monthReport,
  validHistory,
} from "./src/receipts.js";

test("receipt parser counts Danish line totals once and discards payment and tax details", () => {
  const draft = parseReceipt(
    "REMA 1000\nDato 31-12-26\nBananer\n2 x 4,00     8,00\nPant A   1,00\nRABAT  2,00-\nI alt: 7,00\nHeraf moms 1,40\nBetalt med kort 7,00\nKundenr 88888888 7,00",
    "2000-01-01",
  );
  assert.equal(draft.day, "2026-12-31");
  assert.equal(draft.store, "REMA 1000");
  const entry = reviewed(draft);
  assert.deepEqual(
    entry.lines.map((l) => [l.kind, l.amount]),
    [
      ["goods", 800],
      ["deposit", 100],
      ["discount", -200],
    ],
  );
  assert.ok(entry.lines[0].name.startsWith("Bananer"));
  assert.deepEqual(reviewed(editReceipt(entry)), entry);
  const report = monthReport(
    [entry, { ...entry, day: "2027-01-01" }],
    "2026-12",
  );
  assert.deepEqual([report.spent, report.pant, report.paid], [600, 100, 700]);
  assert.equal(report.rows.length, 1);
  assert.ok(duplicate([entry], entry));
  assert.ok(!duplicate([entry], entry, 0));
  assert.ok(validHistory({ receipts: [entry], budget: 10000 }));
  assert.ok(
    !validHistory({ receipts: [{ ...entry, lines: null }], budget: 10000 }),
  );
  assert.equal(reviewed({ ...draft, paid: "7,01" }), null);
  assert.equal(reviewed({ ...draft, day: "2026-02-29" }), null);
  assert.equal(reviewed({ ...draft, store: "Card 1234 1234 1234 1234" }), null);
});

test("receipt money and delimited rows reject partial amounts and keep refunds signed", () => {
  for (const bad of [
    "",
    "1.234",
    "0,100",
    "--2",
    "-1|2",
    "1 2",
    "2e1",
    "NaN",
    "-12-",
  ])
    assert.equal(receiptAmount(bad), null, bad);
  assert.equal(receiptAmount("1.234,56 kr."), 123456);
  assert.equal(receiptAmount("20,-"), 2000);
  assert.equal(receiptAmount("3.45-"), -345);
  const draft = parseReceipt(
    'Netto\n2026-12-30\nMælk;"12,50"\nBrød,8.00\nReturpant -3,00\nTOTAL DKK;17,50',
  );
  const result = reviewed(draft);
  const report = monthReport([result], "2026-12");
  assert.deepEqual(
    [report.spent, report.pant, report.paid],
    [2050, -300, 1750],
  );
  assert.equal(receiptAmount("1 200,01"), 120001);
  assert.equal(reviewed({ ...draft, paid: "" }), null);
});
