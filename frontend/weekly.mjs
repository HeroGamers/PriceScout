import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const errors = [];
try {
  const p = await browser.newPage({
    viewport: { width: 375, height: 812 },
    hasTouch: true,
  });
  p.setDefaultTimeout(14000);
  await skipImages(p);
  p.on("pageerror", (e) => errors.push(e.message));
  const url = process.env.TEST_URL || "http://127.0.0.1:8765";
  if (url.startsWith("file:")) await p.context().setOffline(true);
  await p.goto(url);
  await p.waitForSelector("article");
  const button = (name) =>
    p.getByRole("button", { name, exact: typeof name === "string" }).first();
  const field = p.getByLabel("Søg efter varer");
  await p.screenshot({ path: "/tmp/ps2/home.png" });
  await button(/Kommende ·/).click();
  await p.waitForSelector("article .starts");
  assert.equal(await p.locator("article .step").count(), 0);
  await p.locator("article .product").first().click();
  await p.getByText(/Gælder først/).waitFor();
  await button("Luk").click();
  await button("Bedste").click();
  await button("Pepsi Max").click();
  await button("Kg / liter").click();
  await p.screenshot({ path: "/tmp/ps2/pepsi.png" });
  console.log((await p.locator("article").allTextContents()).slice(0, 4));
  assert.doesNotMatch(await p.locator("main").innerText(), /SodaStream/i);
  await p
    .getByLabel("Variant", { exact: true })
    .selectOption({ label: "Original" });
  await p
    .getByLabel("Størrelse", { exact: true })
    .selectOption({ label: "1,5 l" });
  const regular = await p.locator("article").allTextContents();
  assert.ok(regular.some((row) => row.includes("1,5 l · Flaske")));
  assert.ok(regular.some((row) => /8\s+butikker/.test(row)));
  await p
    .getByRole("group", { name: "Søgeresultater" })
    .getByRole("button", { name: /^Alle/ })
    .click();
  assert.ok((await p.locator("article").count()) >= 5);
  assert.ok(regular.every((t) => !/lime|sodastream|lemon/i.test(t)));
  await field.fill("Pepsi Max 1,5 l");
  assert.match(await p.locator("main").innerText(), /Lime/i);
  await field.fill("hakket oksekød");
  await button("Kg / liter").click();
  console.log((await p.locator("article").allTextContents()).slice(0, 4));
  await button(/Butikker ·/).click();
  await button("Online").click();
  await button("Vis varer").click();
  assert.ok(
    (await p.locator("article .seller").allTextContents()).every((t) =>
      /Nemlig|BilkaToGo|Online/.test(t),
    ),
  );
  await button(/Butikker ·/).click();
  await p
    .locator("dialog")
    .getByRole("button", { name: "Alle", exact: true })
    .click();
  await button("Vis varer").click();
  await field.fill("monster ultra vice guava");
  assert.ok(await p.locator("article").count());
  console.log((await p.locator("article").allTextContents()).slice(0, 3));
  for (const w of [320, 375, 420, 810, 1440]) {
    await p.setViewportSize({ width: w, height: 820 });
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      "overflow " + w,
    );
  }
  assert.deepEqual(errors, []);
  console.log("weekly and store filters passed");
} finally {
  await browser.close();
}
