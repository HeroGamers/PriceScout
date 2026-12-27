import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";

const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const page = await browser.newPage({
    viewport: { width: 360, height: 800 },
    hasTouch: true,
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(15500);
  await skipImages(page);
  const stores = ["bilkatogo", "rema1000"];
  const lines = [{ id: "soda", item_id: "rema1000-213942", amount: 8 }];
  const quote = (store_fees) =>
    page.request.post(base + "/api/v1/baskets/quote", {
      data: { stores, lines, store_fees },
    });
  assert.equal((await quote({ bilkatoogo: 5000 })).status(), 422);
  const plain = (await (await quote({})).json()).best;
  assert.equal(plain.stores[0], "bilkatogo");
  const fees = { bilkatogo: 2995 };
  const charged = await (await quote(fees)).json();
  const bilka = charged.single_store.find((p) => p.stores[0] === "bilkatogo");
  const rema = charged.best;
  assert.equal(rema.stores[0], "rema1000");
  assert.equal(plain.basket_path, bilka.basket_path);
  assert.equal(plain.total + 2995, bilka.total);
  const amount = (n) => (n / 100).toFixed(2).replace(".", ",") + " kr.";
  const check = async (target, n) => {
    const s = await target.innerText();
    assert.ok(s.includes(amount(n)), s + " expected " + amount(n));
  };
  await page.addInitScript(
    (stores) => localStorage.setItem("ps-stores", JSON.stringify(stores)),
    stores,
  );
  await page.goto(base);
  const cart = page.locator("nav button").last();
  await cart.click();
  const editor = page.locator(".fees");
  await editor.locator("summary").click();
  await editor.getByLabel("Butik med tillæg").selectOption("bilkatogo");
  await editor.getByText("Se BilkaToGos gebyrer", { exact: false }).waitFor();
  const input = editor.getByLabel("Tillæg i kr.");
  await input.fill("-20");
  await editor.getByText("Gem tillæg").click();
  await editor.getByRole("alert").waitFor();
  await input.fill("29,95");
  await editor.getByText("Gem tillæg").click();
  await check(editor, 2995);
  assert.deepEqual(
    await page.evaluate(() => JSON.parse(localStorage.getItem("ps-fees"))),
    fees,
  );
  const planner = page.locator(".planner");
  await planner.locator(".toggle").click();
  await planner.locator("textarea").fill("8 x 5741000123676");
  await planner.getByText("Beregn priser").click();
  await check(planner.locator(".headline"), rema.total);
  await page.goto(base + plain.basket_path);
  const modal = page.locator("dialog[open]");
  await modal.getByText("Ændring i kurven").waitFor();
  await check(modal.locator(".summary"), bilka.with_known_deposit);
  await check(modal.locator(".summary"), 2995);
  await modal.getByRole("button", { name: /Tilføj .* til min kurv/ }).click();
  const total = page.locator(".total");
  await check(total, bilka.with_known_deposit);
  await page.getByLabel("Del kurv", { exact: true }).click();
  const url = new URL(
    await page.getByLabel("Kurvlink", { exact: true }).inputValue(),
  );
  assert.equal(url.pathname + url.search + url.hash, plain.basket_path);
  await modal.getByLabel("Luk", { exact: true }).click();
  if (
    (await planner.locator(".toggle").getAttribute("aria-expanded")) === "true"
  )
    await planner.locator(".toggle").click();
  if (!(await editor.evaluate((el) => el.open)))
    await editor.locator("summary").click();
  await editor.getByRole("button", { name: /Ret tillæg for Bilka/ }).click();
  assert.equal(await input.inputValue(), "29,95");
  const compare = page.locator(".compare-cart");
  await compare.locator("summary").click();
  await check(compare.locator("summary"), bilka.total - rema.total);
  await check(compare.locator(".plan").first(), rema.total);
  await check(compare.locator(".plan").last(), bilka.total);
  assert.equal(await compare.locator(".plan").count(), 2);
  for (const width of [320, 375, 430, 810, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
      "viewport " + width,
    );
    if ([375, 1440].includes(width))
      await page.screenshot({
        path: "/tmp/ps2/fees-" + width + ".png",
        fullPage: true,
      });
  }
  await compare.getByRole("button", { name: /Brug kurv fra REMA/ }).click();
  await check(total, rema.with_known_deposit);
  await page.getByRole("button", { name: "Fortryd", exact: true }).click();
  await check(total, bilka.with_known_deposit);
  await page.reload();
  await cart.click();
  await check(total, bilka.with_known_deposit);
  await editor.locator("summary").click();
  await editor.getByRole("button", { name: /Fjern tillæg for Bilka/ }).click();
  await check(total, plain.with_known_deposit);
  assert.deepEqual(errors, []);
  console.log(
    "Per-store estimates agree on list, preview and cart. Link privacy, undo, storage and removal passed",
    plain.total,
    bilka.total,
    rema.total,
  );
} finally {
  await browser.close();
}
