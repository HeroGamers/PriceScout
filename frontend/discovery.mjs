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
  p.setDefaultTimeout(14000);
  await skipImages(p);
  let calls = 0;
  const code = "5701234567899";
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
        h: [["20261227", 1299]],
        sourceDay: "2026-12-27",
        source: "madpris",
      },
    ],
  };
  await p.route("**/api/v1/checks", async (route) => {
    calls++;
    assert.equal(route.request().method(), "POST");
    assert.deepEqual(route.request().postDataJSON(), { code });
    await route.fulfill({ json: data });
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
  assert.equal(calls, 0);
  await button.click();
  const product = p.locator("article .product").first();
  await product.waitFor();
  assert.equal(calls, 1);
  assert.match(await product.innerText(), /Testvare/);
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
} finally {
  await browser.close();
}
