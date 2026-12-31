import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const p = await browser.newPage({
    viewport: { width: 375, height: 812 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(40000);
  await skipImages(p);
  let calls = 0;
  const code = "5701234567899";
  const sourcesResponse = await p.request.get(base + "/api/v1/checks/sources");
  const { stores, branches } = await sourcesResponse.json();
  const supported = Object.keys(stores);
  assert.equal(branches["salling-2230"].store, "fotex");
  const today =
    process.env.TEST_DAY ||
    new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Copenhagen" }).format(
      new Date(),
    );
  const data = {
    status: "found",
    stores: { netto: "Netto" },
    items: [
      {
        id: "netto-ean-0" + code,
        codes: [code],
        name: "Testvare",
        store: "netto",
        price: 1299,
        unit: "g",
        qty: 400,
        h: [[today.replaceAll("-", ""), 1299]],
        sourceDay: today,
        source: "madpris",
      },
    ],
  };
  await p.route("**/api/v1/checks", async (route) => {
    calls++;
    assert.equal(route.request().method(), "POST");
    const body = route.request().postDataJSON();
    assert.equal(body.code, code);
    assert.ok(body.stores.includes("netto") && body.stores.includes("bilka"));
    assert.deepEqual(Object.keys(body).sort(), ["code", "stores"]);
    await route.fulfill({
      json: {
        ...data,
        branches: [
          {
            ...branches["salling-7339"],
            name: "Testvare",
            codes: [code],
            price: 1199,
            qty: 400,
            unit: "g",
            sourceDay: today,
          },
        ],
      },
    });
  });
  await p.route("**/api/v1/discoveries", (route) =>
    route.fulfill({ json: calls ? data : { items: [], stores: {} } }),
  );
  await p.goto(base);
  await p.waitForSelector("article");
  const field = p.getByLabel("Søg efter varer");
  const button = p.getByRole("button", { name: "Tjek stregkode", exact: true });
  await field.fill("5701234567898");
  await p.getByText(/Kontrolcifret/).waitFor();
  assert.equal(await button.count(), 0);
  await field.fill("2000000000008");
  await p.getByText(/lokal varekode/).waitFor();
  await field.fill("5741000123676");
  await p.locator("article").first().waitFor();
  assert.equal(await button.count(), 0);
  await field.fill(code);
  await button.waitFor();
  await p.getByText(/Eksterne tjenester modtager stregkoden/).waitFor();
  assert.equal(calls, 0);
  await button.click();
  const product = p.locator("article .product").first();
  await product.waitFor();
  assert.equal(calls, 1);
  assert.match(await product.innerText(), /Testvare/);
  const manual = p.getByRole("region", { name: "Pristjek" });
  const manualPrices = await manual.innerText();
  assert.match(
    manualPrices,
    /Netto[\s\S]*11,99 kr\.[\s\S]*Katalogpris 12,99 kr\./,
  );
  assert.doesNotMatch(manualPrices, /7339|Butikspris/);
  assert.equal(await manual.locator(":scope > .branch").count(), 1);
  await product.click();
  await p.waitForURL(/item=netto-ean-/);
  await p.reload();
  await p.locator("dialog").waitFor();
  assert.match(await p.locator("dialog").innerText(), /Testvare/);
  assert.equal(calls, 1);
  assert.deepEqual(errors, []);
  console.log(
    "Explicit barcode discovery, invalid and local codes, shared discovered item passed",
  );
  const other = await browser.newPage({
    viewport: { width: 1280, height: 840 },
    colorScheme: "dark",
  });
  await skipImages(other, "en");
  other.on("pageerror", (e) => errors.push(e.message));
  await other.addInitScript(() => {
    localStorage.setItem("ps-stores", JSON.stringify(["bilka", "netto"]));
    localStorage.setItem("ps-all-stores", "false");
  });
  const scans = [];
  await other.route("**/api/v1/discoveries", (r) =>
    r.fulfill({
      json: {
        stores: { rema1000: "REMA 1000", "local-demo": "Pickup test" },
        items: [
          {
            ...data.items[0],
            sourceDay: today,
            store: "rema1000",
            id: "rema1000-demo",
            qty: 330,
            unit: "ml",
          },
          {
            ...data.items[0],
            sourceDay: today,
            store: "local-demo",
            id: "local-demo-abc",
            area: "kobenhavn",
            branch: "Pickup test",
            online: true,
            price: 600,
            qty: 330,
            unit: "ml",
          },
        ],
      },
    }),
  );
  await other.route("**/api/v1/checks", async (route) => {
    const body = route.request().postDataJSON();
    assert.equal(route.request().headers().accept, "application/x-ndjson");
    scans.push(body);
    const reply = {
      status: "found",
      coverage: { netto: "found", fotex: "found", bilka: "no_match" },
      branches: [
        {
          codes: [code],
          store: "netto",
          branchId: "7339",
          branch: "Netto · 7339",
          name: "Testvare",
          price: 689,
          qty: 330,
          unit: "ml",
          sourceDay: today,
          depositRequired: true,
        },
        {
          ...branches["salling-2230"],
          codes: [code],
          name: "Testvare",
          price: 725,
          qty: 330,
          unit: "ml",
          sourceDay: today,
          depositRequired: true,
          deposit: null,
        },
      ],
      stores,
      items: [
        {
          ...data.items[0],
          id: "fotex-ean-0" + code,
          store: "fotex",
          sourceDay: today,
          price: 795,
          h: [[today.replaceAll("-", ""), 795]],
          qty: 330,
          unit: "ml",
        },
      ],
      scheduled: true,
    };
    await route.fulfill({
      contentType: "application/x-ndjson",
      body: [
        {
          ...reply,
          partial: true,
          status: "pending",
          branches: reply.branches.slice(0, 1),
          coverage: { netto: "found", fotex: "pending", bilka: "pending" },
        },
        reply,
      ]
        .map((row) => JSON.stringify(row) + "\n")
        .join(""),
    });
  });
  await other.goto(base + "/?q=" + code);
  await other.getByText("Item found outside your filters.").waitFor();
  await other.getByRole("button", { name: "Check missing stores" }).waitFor();
  assert.equal(scans.length, 0);
  await other
    .getByRole("button", { name: "Scan", exact: true })
    .first()
    .click();
  assert.equal(
    await other.getByLabel("Check all stores when I scan").isChecked(),
    true,
  );
  const instructions = await other.locator("dialog").innerText();
  assert.match(instructions, /only the barcode to external services/);
  assert.doesNotMatch(instructions, /Madpris|Salling|REMA|Føtex|Netto|Bilka/i);
  await other.locator("dialog input[inputmode]").fill(code);
  await other.locator("dialog input[inputmode]").press("Enter");
  const summary = other.getByRole("region", { name: "Price check" });
  const branchNames = summary.locator(":scope > .branch strong");
  await branchNames.filter({ hasText: /^Netto$/ }).waitFor();
  assert.deepEqual(scans, [
    { code, refresh: true, stores: supported.filter((k) => k !== "rema1000") },
  ]);
  await branchNames.filter({ hasText: /^Føtex$/ }).waitFor();
  const fotex = summary
    .locator(":scope > .branch")
    .filter({ hasText: "Føtex" });
  assert.equal(await fotex.count(), 1);
  assert.match(
    await fotex.innerText(),
    /7,25 kr\.[\s\S]*Catalogue price 7,95 kr\./,
  );
  const prices = await summary.innerText();
  assert.match(prices, /Netto[\s\S]*Føtex[\s\S]*REMA 1000/);
  assert.doesNotMatch(prices, /7339|2230|Branch price/);
  assert.equal((prices.match(/In store/g) || []).length, 3);
  const localNote = summary.getByText("Prices may differ at your local store.");
  assert.equal(await localNote.count(), 1);
  assert.equal(
    await summary.getByText("Plus deposit", { exact: true }).count(),
    2,
  );
  assert.equal(await other.locator("article").count(), 0);
  assert.equal(
    await other.evaluate(() => document.body.scrollWidth <= innerWidth),
    true,
  );
  if (process.env.SHOTS)
    await other.screenshot({
      path: process.env.SHOTS + "/barcode-desktop.png",
    });
  await other.setViewportSize({ width: 375, height: 812 });
  assert.equal(
    await fotex
      .getByText("7,95 kr.", { exact: true })
      .evaluate((el) => el.getClientRects().length),
    1,
  );
  assert.equal(
    await other.evaluate(() => document.body.scrollWidth <= innerWidth),
    true,
  );
  if (process.env.SHOTS)
    await other.screenshot({ path: process.env.SHOTS + "/barcode-mobile.png" });
  const local = summary.locator(".local-prices");
  const toggle = local.locator("summary");
  assert.match(await toggle.innerText(), /Local delivery & pickup · 1/);
  const localShop = local.getByRole("button", { name: "Pickup test" });
  await toggle.press("Enter");
  await localShop.waitFor();
  assert.match(await local.innerText(), /København · Online/);
  await localShop.press("Enter");
  await other
    .locator("dialog")
    .getByText(/Local price ·/)
    .first()
    .waitFor();
  await other.keyboard.press("Escape");
  await other.getByRole("button", { name: "Scan again" }).click();
  await other.getByLabel("Check all stores when I scan").uncheck();
  await other.locator("dialog input[inputmode]").fill(code);
  await other.locator("dialog input[inputmode]").press("Enter");
  await other.getByRole("button", { name: "Check missing stores" }).waitFor();
  assert.match(await summary.innerText(), /REMA 1000/);
  assert.equal(await localNote.count(), 1);
  assert.equal(await branchNames.filter({ hasText: /Netto|Føtex/ }).count(), 0);
  assert.doesNotMatch(await summary.innerText(), /7,25 kr\.|Catalogue price/);
  assert.equal(scans.length, 1);
  await other.reload();
  await other.getByRole("button", { name: "Check missing stores" }).waitFor();
  assert.equal(scans.length, 1);
  await other.getByRole("button", { name: "Scan barcode" }).first().click();
  assert.equal(
    await other.getByLabel("Check all stores when I scan").isChecked(),
    false,
  );
  assert.deepEqual(errors, []);
  console.log(
    "Hidden matches, manual scans, chain prices and no lookups on deep links passed",
  );
} finally {
  await browser.close();
}
