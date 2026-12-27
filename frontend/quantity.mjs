import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const dk = (ore) => (ore / 100).toFixed(2).replace(".", ",") + " kr.";
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const p = await browser.newPage({
    viewport: { width: 320, height: 780 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(16000);
  await skipImages(p);
  const id = "rema1000-213942";
  const url = base + "/api/v1/items/" + id + "/offers?packs=";
  const response = await p.request.get(url + 8);
  assert.equal(response.status(), 200);
  const catalog = await response.json();
  const prices = catalog.quantity;
  assert.equal(prices.packs, 8);
  const shared = "/?item=" + id + "&packs=8";
  assert.equal(prices.product_path, shared);
  assert.equal((await p.request.get(url + "0")).status(), 422);
  assert.equal((await p.request.get(url + "2.5")).status(), 422);
  assert.equal((await p.request.get(url + "1000")).status(), 422);
  const soda = prices.now.find((r) => r.item_id === id);
  assert.equal(soda.deposit, 2400);
  assert.equal(soda.total, 8906);
  assert.equal(soda.packs_over_limit, 2);
  const later = prices.announced.find((r) => r.item_id === id);
  assert.equal(later.change_from_same_listing, 7518);
  const inShop = await (await p.request.get(url + "8&channel=store")).json();
  assert.ok(inShop.quantity.now.every((r) => r.channel === "store"));
  const plan = inShop.quantity.two_stores;
  assert.equal(plan.total, 8390);
  assert.equal(plan.savings_vs_single, 516);
  assert.equal(plan.with_deposit, 10790);
  assert.equal(
    plan.basket_path,
    "/#basket=1~rema1000-213942,6~spar-5741000123676,2",
  );
  assert.equal(prices.two_stores, null);
  const feeQuery = await (
    await p.request.get(url + "8&fee=bilkatogo:2995&fee=nemlig:2995")
  ).json();
  assert.equal(feeQuery.quantity.two_stores.basket_path, plan.basket_path);
  assert.equal(feeQuery.quantity.now[0].store, "rema1000");
  assert.equal(feeQuery.quantity.product_path, shared);
  for (const entry of [
    "bad",
    "abc:-1",
    "unknown:200",
    "nemlig:200&fee=nemlig:100",
    "spar:4.20",
    "spar:10000000",
  ]) {
    assert.equal((await p.request.get(url + "8&fee=" + entry)).status(), 422);
  }
  await p.goto(base + "/?item=" + id);
  const panel = p.locator("dialog details.quantity");
  await panel.locator("summary").click();
  const amount = panel.getByLabel("Antal pakninger", { exact: true });
  const share = p.getByLabel("Varelink");
  assert.equal(
    new URL(await share.inputValue()).searchParams.has("packs"),
    false,
  );
  await amount.fill("0");
  await panel.getByText("Vælg et helt antal", { exact: false }).waitFor();
  await amount.fill("7");
  await panel.getByLabel("Én pakning mere").click();
  assert.equal(await amount.inputValue(), "8");
  await p.waitForURL(base + shared);
  assert.ok((await share.inputValue()).endsWith(shared));
  await p.reload();
  await amount.waitFor();
  assert.equal(await amount.inputValue(), "8");
  assert.ok((await share.inputValue()).endsWith(shared));
  await panel.locator("summary").click();
  await p.waitForURL(base + "/?item=" + id);
  await panel.locator("summary").click();
  await p.waitForURL(base + shared);
  const pricesInPage = panel.locator(".offer");
  assert.equal(await pricesInPage.count(), prices.now.length);
  for (const [j, entry] of prices.now.entries()) {
    const row = await pricesInPage.nth(j).innerText();
    assert.ok(row.includes(dk(entry.total)), row);
    assert.ok(row.includes(dk(entry.deposit)), row);
  }
  const rema = pricesInPage.filter({ hasText: "REMA 1000" });
  assert.match(await rema.innerText(), /2 til 20,53 kr./);
  assert.ok(
    (await panel.locator(".later").innerText()).includes("75,18 kr. mere"),
  );
  for (const width of [320, 375, 430, 810, 1440]) {
    await p.setViewportSize({ width, height: 800 });
    assert.ok(
      await p
        .locator("dialog")
        .evaluate((d) => d.scrollWidth <= d.clientWidth + 1),
      "Overflow at " + width,
    );
    if (width === 375) {
      await panel.evaluate((d) => d.scrollIntoView({ block: "start" }));
      await p.screenshot({ path: "/tmp/ps2/quantity.png" });
    }
  }
  await p.setViewportSize({ width: 320, height: 740 });
  const inStore = panel.getByLabel("Kun fysiske butikker");
  const split = panel.getByLabel("Fordel på to butikker");
  await inStore.check();
  await split.waitFor();
  for (const key of [
    "REMA 1000",
    "SPAR",
    dk(plan.total),
    dk(plan.with_deposit),
    dk(plan.savings_vs_single),
  ]) {
    assert.ok((await split.innerText()).includes(key), key);
  }
  assert.equal(await pricesInPage.count(), inShop.quantity.now.length);
  await split.evaluate((el) => el.scrollIntoView({ block: "center" }));
  await p.screenshot({ path: "/tmp/ps2/quantity-split.png" });
  assert.ok(
    await p
      .locator("dialog")
      .evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
  );
  await inStore.uncheck();
  assert.equal(await split.count(), 0);
  await rema.getByLabel("Læg 8 pakninger fra REMA 1000 i kurven").click();
  await p.getByText("Indkøbskurv", { exact: true }).waitFor();
  const total = await p.locator(".total").innerText();
  assert.match(total, /8 stk/);
  assert.match(total, /113,06/);
  const dated = p.locator("details.dated-costs");
  await dated.locator("summary").click();
  assert.match(await dated.innerText(), /75,18 kr./);
  assert.match(await dated.innerText(), /164,24 kr./);
  await p.screenshot({ path: "/tmp/ps2/quantitycart.png" });
  assert.ok(
    await p.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  );
  await p.getByRole("button", { name: "Købt", exact: true }).click();
  assert.equal(await dated.count(), 0);
  await p.getByRole("button", { name: "Købt", exact: true }).click();
  await p.locator(".compare-cart summary").click();
  const better = p
    .getByRole("button", { name: "Brug kurv fra BilkaToGo", exact: true })
    .first();
  await better.click();
  const changed = await p.locator(".total").innerText();
  assert.match(changed, /88,00/);
  assert.equal(await dated.count(), 0);
  await p.getByRole("button", { name: "Fortryd", exact: true }).click();
  await dated.waitFor();
  // An implicitly chosen count from the recipient's own basket stays private.
  await p.goto(base + "/?item=" + id + "&packs=1000");
  await panel.locator("summary").click();
  assert.equal(await amount.inputValue(), "8");
  assert.equal(
    new URL(await share.inputValue()).searchParams.has("packs"),
    false,
  );
  await amount.fill("7");
  await p.waitForURL(base + "/?item=" + id + "&packs=7");
  await pricesInPage
    .filter({ hasText: "BilkaToGo" })
    .locator("button.info")
    .click();
  await p.waitForURL(/item=bilkatogo-.*&packs=7$/);
  assert.equal(await amount.inputValue(), "7");
  await p.keyboard.press("Escape");
  await p.waitForURL(base + "/");
  await p.evaluate(() => {
    localStorage.removeItem("ps-cart");
    localStorage.setItem(
      "ps-fees",
      JSON.stringify({ bilkatogo: 2995, nemlig: 2995 }),
    );
  });
  await p.goto(base + "/?vare=" + id + "&antal=8");
  await p.reload();
  await split.waitFor();
  assert.ok((await share.inputValue()).endsWith(shared));
  await split.getByRole("button", { name: "Læg begge i kurven" }).click();
  assert.match(await p.locator(".total").innerText(), /107,90/);
  await p.getByRole("button", { name: "Fortryd", exact: true }).click();
  assert.equal(await p.locator(".total").count(), 0);
  assert.deepEqual(errors, []);
  console.log(
    "Exact prices per requested quantity",
    prices.now.map((r) => [r.store, r.total, r.deposit]),
  );
  console.log(
    "Caps, pant, dated increases, bought lines, basket switch and undo passed",
  );
} finally {
  await browser.close();
}
