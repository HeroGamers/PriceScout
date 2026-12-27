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
    viewport: { width: 360, height: 800 },
    hasTouch: true,
  });
  p.setDefaultTimeout(16000);
  const errors = [];
  p.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  await skipImages(p);
  await p.goto(base + "/?q=Pepsi+Max");
  await p.waitForSelector("article");
  const button = (name) =>
    p.getByRole("button", { name, exact: typeof name === "string" });
  const open = () => button(/Butikker ·/).click();
  const close = () => button("Vis varer").click();
  const text = () => p.getByLabel("Søg efter varer");
  const chosen = () =>
    p.evaluate(() => JSON.parse(localStorage.getItem("ps-stores")).sort());
  const shops = p.locator("dialog .shop");
  const criteria = p.getByLabel("Find butik");
  const dialog = p.locator("dialog");
  await open();
  const national = await shops.count();
  assert.ok(national >= 25);
  const found = p.getByLabel("Vis kun butikker med fund");
  const summary = dialog.locator(".summary");
  assert.match(await summary.innerText(), /butikker med fund for “Pepsi Max”/);
  const checkCount = async (name, key) => {
    const records = await p.request.get(
      base + "/api/v1/search?q=Pepsi+Max&stores=" + key,
    );
    assert.ok(records.ok());
    const { total } = await records.json();
    assert.ok(total > 0);
    const seller = shops.filter({ has: button("Vælg kun " + name) });
    assert.equal(await seller.locator(".hit").innerText(), total + " fund");
  };
  await checkCount("REMA 1000", "rema1000");
  await checkCount("Føtex", "fotex");
  await found.check();
  const matching = await shops.count();
  assert.ok(matching > 2 && matching < national);
  assert.equal(await shops.locator(".hit").count(), matching);
  await button("Vælg kun Føtex").click();
  assert.deepEqual(await chosen(), ["fotex"]);
  assert.match(
    await summary.innerText(),
    new RegExp(matching - 1 + " fravalgt"),
  );
  await checkCount("REMA 1000", "rema1000");
  await button("Vælg alle").click();
  assert.equal(await shops.count(), national);
  assert.equal(await found.isChecked(), false);
  for (const width of [320, 375, 810, 1440]) {
    await p.setViewportSize({ width, height: 820 });
    assert.ok(
      await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
      "store overflow " + width,
    );
    if (width === 375) await p.screenshot({ path: "/tmp/ps2/shops.png" });
  }
  await p.setViewportSize({ width: 360, height: 800 });
  await button("Coop").click();
  assert.deepEqual(await chosen(), [
    "365discount",
    "brugsen",
    "kvickly",
    "superbrugsen",
  ]);
  await close();
  await button("Butikker · 4").waitFor();
  await text().fill("Hakket oksekød");
  await p.waitForSelector("article");
  assert.ok(
    (await p.locator("article .seller").allTextContents()).every((t) =>
      /365discount|Brugsen|Kvickly/.test(t),
    ),
  );
  await open();
  await button("Salling").click();
  assert.deepEqual(await chosen(), ["bilka", "bilkatogo", "fotex", "netto"]);
  await criteria.fill("foetex");
  assert.equal(await shops.count(), 1);
  await button("Vælg kun Føtex").click();
  await close();
  await button("Butikker · 1").waitFor();
  assert.ok(
    (await p.locator("article .seller").allTextContents()).every((t) =>
      /Føtex/.test(t),
    ),
  );
  await open();
  await button("Online").click();
  assert.ok((await shops.count()) > 5 && (await shops.count()) < national);
  await criteria.fill("sartorvet");
  assert.equal(await shops.count(), 1);
  await button("Vælg kun Sartorvet").click();
  await close();
  await text().fill("aspargessnitter");
  const asp = p.locator("article").filter({ hasText: "First Price" }).first();
  await asp.waitFor();
  assert.match(await asp.innerText(), /17,50 kr/);
  assert.doesNotMatch(await asp.innerText(), /13,95|kr\.\/kg/);
  await asp.locator(".product").click();
  await dialog.getByText(/Drænet vægt er ukendt/).waitFor();
  await button("Luk").click();
  await p.waitForURL(/\?q=/);
  await open();
  await button("Vælg alle").click();
  await button("Alle").click();
  await close();
  await text().fill("Smirnoff red vodka");
  await p.locator("article").filter({ hasText: "Bevco" }).first().waitFor();
  await text().fill("Pathumthani");
  const rice = p.locator("article").filter({ hasText: "Jware" }).first();
  await rice.waitFor();
  assert.match(await rice.innerText(), /27,25 kr.\/kg/);
  await p.reload();
  await p.waitForSelector("article");
  await button("Butikker · " + national).waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Store presets, single-shop filter, Danish text, channels, retail VAT, kg price and restored settings passed",
    national,
  );
} finally {
  await browser.close();
}
