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
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(16000);
  await skipImages(p);
  await p.goto(base + "/?item=fotex-40065");
  const dialog = p.locator("dialog");
  await dialog.getByRole("button", { name: "Tilføj til kurv" }).click();
  await dialog.getByLabel("Luk", { exact: true }).click();
  await p.locator("nav button").last().click();
  await p.locator(".compare-cart summary").click();
  const saved = () =>
    p.evaluate(() => JSON.parse(localStorage.getItem("ps-cart")));
  assert.equal((await saved())["fotex-40065"], 1);
  await p
    .locator("select[aria-label='Historisk periode']")
    .selectOption({ label: "120 dage" });
  await p.screenshot({ path: "/tmp/ps2/quote.png" });
  await p
    .getByRole("button", { name: /Brug kurv fra REMA/ })
    .first()
    .click();
  assert.deepEqual(await saved(), { "rema1000-213942": 1 });
  assert.match(await p.locator("main .total").innerText(), /11,00/);
  await p.getByRole("button", { name: "Fortryd", exact: true }).click();
  assert.deepEqual(await saved(), { "fotex-40065": 1 });
  await p.getByRole("button", { name: "Købt", exact: true }).click();
  assert.equal(
    await p.getByRole("button", { name: /Brug kurv fra REMA/ }).count(),
    0,
  );
  assert.deepEqual(errors, []);
  console.log("Compare, apply, undo, deposit and purchased line checks passed");
} finally {
  await browser.close();
}
