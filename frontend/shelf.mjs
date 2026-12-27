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
    viewport: { width: 320, height: 740 },
    hasTouch: true,
  });
  const errors = [],
    sent = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("request", (r) => {
    if (r.method() === "POST" || r.url().includes("Privat")) sent.push(r.url());
  });
  await skipImages(p);
  p.setDefaultTimeout(12000);
  const known = base + "/?vare=rema1000-213942";
  const unknown = "5701234567899";
  const shelf = p.locator(".shelf");
  const price = shelf.getByLabel("Samlet pris i kr.");
  const save = shelf.getByRole("button", {
    name: "Gem hyldepris",
    exact: true,
  });
  await p.goto(known);
  await p.locator("dialog .shelf summary").click();
  await price.fill("96,00");
  await shelf.getByLabel("Pakker på hyldeskiltet").fill("8");
  await shelf.getByRole("checkbox").check();
  await shelf.getByLabel("Butik på hyldeskiltet").selectOption("superbrugsen");
  const text = await shelf.locator(".estimate").innerText();
  assert.match(text, /9,00 kr.\/pk. · 6,00 kr.\/l/);
  assert.match(text, /8,00 kr. dyrere/);
  assert.match(text, /BilkaToGo online · 64,00 kr./);
  assert.match(text, /REMA 1000 · 89,06 kr./);
  assert.match(text, /Typisk lav pris hos REMA 1000 · 12,00 kr./);
  await save.click();
  await shelf.locator(".observation").waitFor();
  assert.match(await shelf.innerText(), /SuperBrugsen · 72,00 kr./);
  assert.equal(p.url(), known);
  for (const width of [320, 390, 1280]) {
    await p.setViewportSize({ width, height: 840 });
    assert.ok(
      await p
        .locator("dialog")
        .evaluate((n) => n.scrollWidth <= n.clientWidth + 1),
    );
    if (process.env.PS_CAPTURE)
      await shelf.screenshot({
        path: process.env.PS_CAPTURE + "shelf" + width + ".png",
      });
  }
  await p.reload();
  await p.locator("dialog .shelf summary").click();
  assert.match(await shelf.innerText(), /SuperBrugsen · 72,00 kr./);
  await p.setViewportSize({ width: 320, height: 740 });
  await p.goto(base + "/?q=" + unknown);
  await shelf.locator("summary").click();
  await price.fill("3,01");
  await shelf.getByLabel("Varenavn").fill("Privat <prøve>");
  await shelf.getByLabel("Butik på hyldeskiltet").selectOption("kvickly");
  await save.click();
  await shelf.locator(".observation").waitFor();
  await p.getByRole("button", { name: "Gemte" }).click();
  const log = p.locator(".check-log");
  await log.locator("summary").click();
  assert.equal(await log.locator(".observation").count(), 2);
  assert.equal(
    await p.evaluate(() => document.documentElement.scrollWidth),
    320,
  );
  await log.getByText("Privat <prøve>").click();
  assert.equal(await p.getByLabel("Søg efter varer").inputValue(), unknown);
  await shelf.locator("summary").click();
  await shelf.getByRole("button", { name: /Slet hyldepris/ }).click();
  await p.getByRole("button", { name: "Gemte" }).click();
  await log.locator("summary").click();
  assert.equal(await log.locator(".observation").count(), 1);
  await log.getByRole("button", { name: /Slet hyldepris/ }).click();
  assert.equal(await log.count(), 0);
  assert.equal(await p.evaluate(() => localStorage.getItem("ps-checks")), "[]");
  assert.deepEqual(errors, []);
  assert.deepEqual(sent, []);
  console.log(
    "Known and unknown shelf checks, limits, pant, local history, removal and privacy passed",
  );
} finally {
  await browser.close();
}
