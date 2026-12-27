import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { money } from "./src/search.js";

const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const page = await browser.newPage({
    viewport: { width: 320, height: 820 },
    hasTouch: true,
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(15500);
  await skipImages(page);
  const api = async (path) => {
    const r = await page.request.get(base + "/api/v1/" + path);
    assert.ok(r.ok(), path + " HTTP " + r.status());
    return r.json();
  };
  const origin = (await api("info")).shareOrigin || base;
  const dialog = page.locator("dialog[open]");
  const panel = page.locator("details.packs");
  const detail = dialog.locator("details.piece-detail[open]");
  const fits = async (width) => {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(
      await page.evaluate(
        () =>
          document.documentElement.scrollWidth <= innerWidth + 1 &&
          [
            ...document.querySelectorAll(
              "dialog[open], details.packs[open], details.piece-detail[open]",
            ),
          ].every((e) => e.scrollWidth <= e.clientWidth + 1),
      ),
      "overflow at " + width,
    );
  };
  for (const [text, product, amount, ml, container] of [
    ["24 dåser Coke Zero", "Coca-Cola Zero", 24, 330, "can"],
    ["9 Red Bull", "Red Bull Original", 9, 250, ""],
    ["6 Faxe Kondi 0 kalorier", "Faxe Kondi 0 kalorier", 6, 330, ""],
    ["8 Monster Original", "Monster Original", 8, 500, ""],
  ]) {
    await page.goto(base + "/?q=" + encodeURIComponent(text));
    await panel
      .locator("summary")
      .getByText(new RegExp(product + " · " + ml + " ml"))
      .waitFor();
    const link = await panel.getByLabel("Link til pakkepriser").inputValue();
    const p = new URL(link).searchParams;
    assert.equal(p.get("pieces"), String(amount));
    assert.equal(p.get("container") || "", container);
    const quote = await api(
      "items/" +
        p.get("item") +
        "/packs?pieces=" +
        amount +
        (container ? "&container=" + container : ""),
    );
    assert.equal(quote.piece_ml, ml);
    assert.equal(link, origin + quote.product_path);
    const win = quote.plans[0];
    assert.equal(
      win.parts.reduce((n, part) => n + part.packs * part.pieces_per_pack, 0),
      amount,
    );
    if (container)
      assert.ok(win.parts.every((part) => part.container === container));
    const total = money(win.with_deposit) + " kr. inkl. pant";
    await panel
      .locator(".option")
      .first()
      .getByText(total, { exact: true })
      .waitFor();
    await fits(320);
    await page.goto(base + quote.product_path);
    await detail
      .locator(".option")
      .first()
      .getByText(total, { exact: true })
      .waitFor();
    assert.equal(await dialog.getByLabel("Varelink").inputValue(), link);
    assert.equal(
      (await dialog.locator(".product-summary .detail h2").innerText()).trim(),
      product,
    );
    assert.equal(
      await detail.getByLabel(/Antal (stk\.|dåser)/).inputValue(),
      String(amount),
    );
    if (product === "Coca-Cola Zero") {
      assert.equal(await detail.getByLabel("Emballage").inputValue(), "can");
      assert.ok(
        await dialog.locator(".product-source a[href*='.pdf#page=']").count(),
      );
    }
    for (const width of [320, 375, 430, 810, 1440, 320]) await fits(width);
    console.log(text, quote.product_path, win.store, total);
  }
  for (const text of [
    "8 Red Bull 250 ml",
    "Coke Zero 24-pak 7,92 l",
    "8 White Monster 500 ml",
  ]) {
    const { items } = await api("search?q=" + encodeURIComponent(text));
    assert.ok(items.length, text);
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
