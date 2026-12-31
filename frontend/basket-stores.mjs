import { chromium } from "playwright";
import assert from "node:assert/strict";
import { marketDay } from "./src/calendar.js";
import { skipImages } from "./test-local.mjs";

// A fixed weekly shop. The nearest chain lacks the original butter.
// The last two sellers must never leak into the physical, public comparison.
const stores = {
  a: "SuperBrugsen",
  b: "REMA 1000",
  c: "Netto",
  d: "føtex",
  e: "SPAR",
  web: "Webshop",
  member: "Club",
};
const day = marketDay();
const products = [
  ["Pepsi Max", "pepsi-max", 1500, "ml"],
  ["Hel kylling", "chicken", 1200, "g"],
  ["Løg", "onion", 1000, "g"],
  ["Saltet smør", "butter", 200, "g"],
];
const prices = {
  a: [8, 79, 12, 17],
  b: [17, 59, 24, 24],
  c: [18, 79, 8, 23],
  d: [22, 85, 22, 11],
  e: [17, 78, 11, 14],
  web: [1, 1, 1, 1],
  member: [2, 2, 2, 2],
};
const items = Object.keys(stores).flatMap((store) =>
  products.map(([name, kind, qty, unit], i) => {
    const alt = store === "e" && i === 3;
    return {
      id: store + i,
      store,
      kind,
      qty,
      unit,
      name: alt ? "Gårdsmælk saltet smør" : name,
      price: prices[store][i] * 100,
      sourceDay: day,
      deposit: i === 0 ? 300 : 0,
      online: store === "web",
      member: store === "member",
      codes: alt ? [] : [String(1200000000000 + i)],
      h: [],
    };
  }),
);
// A cheaper bunch of spring onions must not change the generic list price.
items.push({
  ...items.find((item) => item.id === "a2"),
  id: "spring",
  name: "Forårsløg i bundt",
  codes: [],
  qty: 0,
  unit: "",
  price: 799,
});
items.push({
  ...items.find((item) => item.id === "d0"),
  id: "small",
  codes: [],
  qty: 330,
  container: "can",
  price: 700,
  deposit: 100,
});
for (const [kind, name, unit] of [
  ["rice", "Ris", "g"],
  ["milk", "Mælk", "ml"],
  ["oats", "Havregryn", "g"],
]) {
  items.push({
    id: kind,
    store: "a",
    kind,
    name,
    qty: 1000,
    unit,
    price: 1200,
    sourceDay: day,
    codes: [],
    h: [],
  });
}
const data = {
  day,
  stores,
  items,
  dates: Object.fromEntries(Object.keys(stores).map((s) => [s, day])),
};
const cart = { a0: 1, b1: 1, c2: 1, d3: 1 };
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const page = await browser.newPage({
    locale: "da-DK",
    viewport: { width: 1280, height: 950 },
  });
  const errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  page.on("request", (r) => {
    if (r.method() === "POST") errors.push(r.url());
  });
  page.setDefaultTimeout(10000);
  await skipImages(page, null);
  await page.addInitScript((cart) => {
    localStorage.setItem("ps-cart", JSON.stringify(cart));
    localStorage.setItem(
      "ps-filterSettings",
      JSON.stringify({ channel: "store" }),
    );
  }, cart);
  await page.route("**/api/v1/catalog?compact=true", (r) =>
    r.fulfill({ json: data }),
  );
  await page.route("**/api/v1/discoveries", (r) =>
    r.fulfill({ json: { items: [] } }),
  );
  await page.goto(base);
  await page.locator("nav button").last().click();
  const panel = page.getByRole("region", { name: "Compare stores" });
  const one = panel.getByLabel("Buy everything at one store");
  const saved = () =>
    page.evaluate(() => JSON.parse(localStorage.getItem("ps-cart")));
  const choices = panel.getByRole("group", { name: "Number of stores" });
  const option = (n) =>
    choices.getByRole("button", { name: new RegExp("^" + n + " stores?\\b") });
  await one.waitFor();
  assert.equal(await page.locator("html").getAttribute("lang"), "en");
  assert.equal(await page.locator(".locale select").inputValue(), "en");
  await page.context().setOffline(true);
  assert.equal(await one.inputValue(), "a");
  assert.doesNotMatch(await one.innerText(), /Webshop/);
  assert.match(await option(1).innerText(), /116,00 kr/);
  assert.match(await option(2).innerText(), /96,00 kr.[\s\S]*Save 20,00 kr/);
  assert.match(
    await option(4).innerText(),
    /Cheapest[\s\S]*86,00 kr.[\s\S]*Save 30,00 kr/,
  );
  assert.equal(await option(3).count(), 0);
  assert.match(await panel.locator(".preview").innerText(), /119,00 kr/);
  const screenshot = async (label, width) => {
    await page.setViewportSize({ width, height: 950 });
    await page.evaluate(() => document.fonts.ready);
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "Overflow at " + width,
    );
    assert.ok(
      await page
        .locator("button.region")
        .evaluate((el) => el.offsetWidth >= 70),
      "Market selector at " + width,
    );
    if (process.env.SHOTS)
      await page.locator(".store-comparison").screenshot({
        path: process.env.SHOTS + "/stores-" + label + "-" + width + ".png",
        animations: "disabled",
      });
  };
  for (const width of [320, 375, 430, 721, 810, 1280])
    await screenshot("en", width);
  await choices.getByRole("button", { name: "More options" }).press("Enter");
  assert.match(await option(3).innerText(), /90,00 kr.[\s\S]*Save 26,00 kr/);
  await option(3).press("Space");
  assert.equal(await panel.locator(".preview .shop").count(), 3);
  assert.deepEqual(await saved(), cart);
  await one.selectOption("b");
  assert.match(await option(2).innerText(), /Save 28,00 kr/);
  assert.match(await option(4).innerText(), /Save 38,00 kr/);
  await option(2).press("Enter");
  await panel
    .getByRole("button", { name: "Use this basket", exact: true })
    .click();
  assert.deepEqual(await saved(), { a0: 1, b1: 1, a2: 1, a3: 1 });
  assert.equal(
    await page.evaluate(() => document.activeElement.innerText),
    "Undo",
  );
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  assert.deepEqual(await saved(), cart);
  await one.selectOption("e");
  assert.match(await panel.innerText(), /3 \/ 4 items/);
  assert.doesNotMatch(await choices.innerText(), /Save/);
  assert.equal(await panel.getByRole("button", { name: /^Use/ }).count(), 0);
  const substitute = panel.getByLabel(/Choose a substitute for Saltet smør/);
  await screenshot("gap", 375);
  await substitute.selectOption("e3");
  assert.deepEqual(await saved(), cart);
  assert.match(await option(1).innerText(), /1 substitute/);
  assert.match(
    await panel.locator(".preview .item").last().innerText(),
    /Gårdsmælk saltet smør[\s\S]*Replaces Saltet smør/,
  );
  assert.match(await option(1).innerText(), /120,00 kr/);
  assert.match(await option(2).innerText(), /Save 24,00 kr/);
  await panel
    .getByRole("button", { name: "Use basket with substitutes" })
    .click();
  assert.deepEqual(await saved(), { e0: 1, e1: 1, e2: 1, e3: 1 });
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await one.selectOption("a");
  const bought = page
    .getByRole("button", { name: "Bought", exact: true })
    .first();
  await bought.click();
  assert.match(await option(1).innerText(), /108,00 kr/);
  assert.equal(await panel.locator(".preview .item").count(), 3);
  await panel.getByRole("button", { name: "Use this basket" }).click();
  assert.equal(await bought.getAttribute("aria-pressed"), "true");
  assert.deepEqual(await saved(), { a0: 1, a1: 1, a2: 1, a3: 1 });
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await bought.click();
  const list = page.getByRole("region", { name: "Price a list" });
  await list.getByRole("button", { name: /^Price a list/ }).click();
  const ingredients = "Pepsi Max\nWhole chicken\nOnions\nSalted butter";
  await list.locator("textarea").fill(ingredients);
  await list.getByRole("button", { name: "Calculate prices" }).click();
  const plans = list.getByRole("group", { name: "Number of stores" });
  assert.match(
    await list.locator(".sizes").innerText(),
    /Pepsi Max · 1,5 l \/ 330 ml/,
  );
  await plans.getByRole("button", { name: /^1 store/ }).click();
  assert.match(await list.locator(".headline").innerText(), /116,00 kr/);
  await plans.getByRole("button", { name: /^2 stores/ }).click();
  assert.match(await list.locator(".headline").innerText(), /96,00 kr/);
  await page.locator(".locale select").selectOption("da");
  const translated = page.getByRole("region", { name: "Beregn fra liste" });
  assert.equal(await translated.locator("textarea").inputValue(), ingredients);
  assert.match(
    await translated.locator(".sizes").innerText(),
    /Pakningsstørrelserne varierer/,
  );
  assert.match(
    await translated.getByRole("button", { pressed: true }).innerText(),
    /2 butikker[\s\S]*Spar 20,00 kr/,
  );
  await page.locator(".locale select").selectOption("en");
  assert.deepEqual(await saved(), cart);
  await list
    .locator("textarea")
    .fill(ingredients.replace("Pepsi Max", "Pepsi Max 1.5 l"));
  await list.getByRole("button", { name: "Calculate prices" }).click();
  await plans.waitFor();
  assert.equal(await list.locator(".sizes").count(), 0);
  await list.locator("textarea").fill("Rice\n1 litre milk\nOats");
  await list.getByRole("button", { name: "Calculate prices" }).click();
  await list.getByRole("button", { name: "Add list to basket" }).click();
  const expandItems = panel.getByRole("button", { name: /Show products · 7/ });
  assert.equal(await panel.locator(".preview .item").count(), 0);
  await expandItems.press("Space");
  assert.equal(await panel.locator(".preview .item").count(), 7);
  await panel.getByRole("button", { name: /Hide products · 7/ }).click();
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  assert.deepEqual(await saved(), cart);
  await panel.getByRole("button", { name: "Stores", exact: true }).click();
  await page
    .getByRole("button", { name: "Only select SuperBrugsen", exact: true })
    .click();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  assert.equal(await one.locator("option").count(), 1);
  assert.match(await panel.innerText(), /Extra stops won’t lower the price/);
  await page.locator(".locale select").selectOption("da");
  await page.emulateMedia({ colorScheme: "dark" });
  await page.getByRole("region", { name: "Sammenlign butikker" }).waitFor();
  for (const width of [320, 375, 721, 1280]) await screenshot("da", width);
  assert.deepEqual(errors, []);
  console.log(
    "Store counts, savings, filters, keyboard previews, substitutions and undo passed offline",
  );
} finally {
  await browser.close();
}
