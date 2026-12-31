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
    viewport: { width: 360, height: 805 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (err) => errors.push(err.message));
  await skipImages(p);
  p.setDefaultTimeout(15000);
  const api = async (path) => {
    const r = await p.request.get(base + "/api/v1/" + path);
    assert.ok(r.ok(), path);
    return await r.json();
  };
  const barcode = await api("barcodes/5741000123676");
  assert.ok(
    barcode.items.some(
      (i) =>
        i.id == "nemlig-5003525" &&
        i.codeSource == "nemlig-product" &&
        i.qty === 1500 &&
        i.deposit === 300,
    ),
  );
  const details = await api("items/nemlig-5024577");
  const item = details.item || details;
  assert.equal(item.weightBasis, "drained");
  assert.equal(item.qty, 240);
  assert.equal(item.totalWeightG, 430);
  assert.equal(Math.round(item.unit_price), 9979);
  await p.goto(base + "/?item=nemlig-5024577");
  const dialog = p.locator("dialog");
  await dialog.getByText("430 g i alt · 240 g drænet").waitFor();
  assert.equal(
    await dialog
      .getByRole("link", { name: /Se hos butikken/ })
      .getAttribute("href"),
    "https://www.nemlig.com/produkt/5024577",
  );
  await dialog
    .getByRole("button", { name: /Alle varer · Aspargessnitter/ })
    .click();
  await dialog.waitFor({ state: "hidden" });
  const search = p.getByLabel("Søg efter varer");
  assert.equal((await search.inputValue()).toLowerCase(), "aspargessnitter");
  assert.equal(await p.locator(".sorts .chosen").innerText(), "Kg / liter");
  const listing = p.locator('a[href*="item=meny-7311041075838"]').first();
  await listing.waitFor();
  assert.match(await listing.innerText(), /Drænet vægt ukendt/);
  assert.doesNotMatch(await listing.innerText(), /kr.\/kg/);
  await listing.click();
  await dialog.getByText(/kun prisen pr. pakke/).waitFor();
  await dialog
    .getByRole("button", { name: /Alle varer · Aspargessnitter/ })
    .click();
  await p.waitForURL(/q=Aspargessnitter/);
  await search.fill("hakket oksekød");
  await p.getByLabel("Fedt", { exact: true }).selectOption("12");
  // A grouped barcode overview has no link back to the product category.
  const all = p
    .getByRole("group", { name: "Søgeresultater" })
    .getByRole("button", { name: /^Alle/ });
  if (await all.isVisible()) await all.click();
  await p.locator('article .product[href*="item="]').first().click();
  await dialog
    .getByRole("button", { name: /Alle varer · Hakket oksekød/ })
    .click();
  assert.equal(await p.getByLabel("Fedt", { exact: true }).inputValue(), "12");
  assert.equal(await p.locator(".sorts .chosen").innerText(), "Kg / liter");
  const tuna = (await api("barcodes/5705550826401")).items.find(
    (r) => r.store === "spar",
  );
  assert.equal(tuna.qty, 105);
  assert.equal(tuna.weightBasis, "drained");
  assert.equal(tuna.unit_price, Math.round((tuna.price * 100000) / 105) / 100);
  await p.goto(base + tuna.product_path);
  await dialog.getByText("150 g i alt · 105 g drænet").waitFor();
  const local = (await api("barcodes/5741000235782?area=kobenhavn")).items.find(
    (r) => r.store === "wolt-kobenhavn",
  );
  if (local?.reportedMeasure && local.sizeSource === "volume-gtin") {
    assert.equal(local.qty, 1980);
    assert.equal(local.pieces, 6);
    await p.goto(base + local.product_path);
    const note = dialog.getByText("Wolt oplyser 330 ml");
    await note.waitFor();
    assert.match(
      (await note.innerText()).replace(/\s+/g, " "),
      /Vi bruger 1,98 l i alt/,
    );
  }
  const full = (
    await api("search?q=cola&area=slagelse&stores=wolt-min-kobmand-slagelse")
  ).items;
  const shelf = full.find((r) => r.shelfLink);
  if (shelf) {
    await p.goto(base + shelf.product_path);
    const source = dialog.getByRole("link", { name: /Se hylden hos butikken/ });
    await source.waitFor();
    assert.equal(await source.getAttribute("href"), shelf.link);
    assert.match(
      shelf.link,
      /^https:\/\/wolt\.com\/da\/dnk\/slagelse\/venue\/min-kobmand-slagelse\/items\//,
    );
  }
  assert.deepEqual(errors, []);
  console.log(
    "Category links, fat ceiling, direct product links, drained weights and unknown package weights passed",
  );
} finally {
  await browser.close();
}
