import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const p = await browser.newPage({
  viewport: { width: 390, height: 844 },
  hasTouch: true,
});
const errors = [];
p.on("pageerror", (e) => {
  errors.push(e.message);
  console.log(e.message);
});
p.setDefaultTimeout(15000);
await skipImages(p);
try {
  await p.goto(base + "/?q=Pepsi+Max");
  const dialog = p.locator("dialog");
  const input = p.getByLabel("Søg efter varer");
  await p.waitForSelector("article");
  await input.fill("5741000123676");
  await p
    .locator("article")
    .filter({ hasText: "REMA 1000" })
    .first()
    .locator("a.product")
    .click();
  await p.waitForURL(/item=rema1000-213942/);
  await dialog.waitFor();
  await p.waitForSelector("dialog section");
  await p.screenshot({ path: "/tmp/ps2/product.png" });
  const visibleComparison = await dialog
    .getByLabel("Sammenlign priser")
    .innerText();
  for (const name of [
    "SPAR",
    "Min Købmand",
    "Netto",
    "Føtex",
    "BilkaToGo",
    "Nemlig",
  ]) {
    assert.ok(
      visibleComparison.includes(name),
      "Missing seller before expanding duplicate offers: " + name,
    );
  }
  assert.ok(!visibleComparison.toLowerCase().includes("lime"));
  console.log(visibleComparison.slice(0, 800));
  const same = dialog.getByRole("button", { name: /^Samme stregkode [0-9]/ });
  await same.click();
  const prices = dialog.getByLabel("Sammenlign priser");
  assert.match(await prices.innerText(), /Nemlig/);
  assert.ok((await prices.getByRole("link", { name: /^Netto/ }).count()) > 0);
  assert.equal(
    await dialog
      .getByRole("link", { name: /Se hos butikken/ })
      .first()
      .getAttribute("href"),
    "https://shop.rema1000.dk/varer/213942",
  );
  assert.doesNotMatch(
    await prices.innerText(),
    /Navn og størrelse|Avis · tjek variant/,
  );
  const target = prices.getByRole("link", { name: /^Netto/ }).first();
  assert.match(await target.getAttribute("href"), /item=netto-/);
  await p.setViewportSize({ width: 1280, height: 900 });
  const summary = await dialog.locator(".product-summary").boundingBox();
  const side = await prices.boundingBox();
  assert.ok(
    side.x >= summary.x + summary.width && Math.abs(side.y - summary.y) < 10,
  );
  await p.screenshot({ path: "/tmp/ps2/desktop-product.png" });
  await p.setViewportSize({ width: 390, height: 844 });
  const link = await p.getByLabel("Varelink").inputValue();
  assert.equal(new URL(link).search, "?item=rema1000-213942");
  await p.getByLabel("Del vare").click();
  await p.getByText(/Link kopieret|Kopiér linket/).waitFor();
  console.log("share", link);
  await p.goBack();
  await dialog.waitFor({ state: "hidden" });
  assert.equal(await input.inputValue(), "5741000123676");
  await p.goForward();
  await dialog.waitFor();
  await dialog.getByRole("link", { name: /^SPAR/ }).first().click();
  await p.waitForURL(/item=spar-/);
  await p.reload();
  await dialog.waitFor();
  assert.match(await dialog.innerText(), /SPAR/);
  await p.keyboard.press("Escape");
  await dialog.waitFor({ state: "hidden" });
  await p.evaluate(() => {
    localStorage.setItem("ps-stores", '["netto"]');
    localStorage.setItem("ps-all-stores", "false");
  });
  await p.goto(base + "/?item=rema1000-213942");
  await dialog.waitFor();
  assert.match(await dialog.innerText(), /REMA 1000/);
  assert.doesNotMatch(await dialog.innerText(), /SPAR/);
  await dialog.getByText(/1 af \d+ butikker/).waitFor();
  await dialog.getByRole("button", { name: "Se alle butikker" }).click();
  await dialog.getByRole("button", { name: /^Samme stregkode/ }).click();
  await dialog.getByRole("link", { name: /^SPAR/ }).first().waitFor();
  await p.getByRole("button", { name: "Luk", exact: true }).click();
  await dialog.waitFor({ state: "hidden" });
  await p.goto(base + "/?item=not-available");
  await p.getByText(/Varen findes ikke/).waitFor();
  await p.route("**/api/v1/items/retired-example/last-seen", (r) =>
    r.fulfill({
      json: {
        status: "retired",
        listing: {
          id: "retired-example",
          name: "Pepsi Max",
          codes: ["5741000123676"],
          qty: 1500,
          unit: "ml",
          seller: "REMA 1000",
          ends: "2026-10-01",
        },
      },
    }),
  );
  await p.goto(base + "/?item=retired-example");
  const expired = p
    .getByRole("status")
    .filter({ hasText: "Tilbuddet sluttede" });
  await expired.waitFor();
  assert.equal(await expired.getByLabel("Tilføj til kurv").count(), 0);
  await expired.getByRole("button", { name: "Find samme stregkode" }).click();
  assert.equal(await input.inputValue(), "5741000123676");
  await p.waitForURL(/q=5741000123676/);
  assert.deepEqual(errors, []);
  console.log("share, history, missing and filtered products passed");
} finally {
  await browser.close();
}
