import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { money } from "./src/search.js";

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const page = await browser.newPage({
    viewport: { width: 320, height: 780 },
    hasTouch: true,
  });
  const errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  page.setDefaultTimeout(15500);
  await skipImages(page);
  const api = async (path) => {
    const r = await page.request.get(base + "/api/v1/" + path);
    assert.ok(r.ok());
    return await r.json();
  };
  const origin = (await api("info")).shareOrigin || base;
  const dialog = page.locator("dialog[open]");
  const detail = dialog.locator("details.piece-detail");
  const share = dialog.getByLabel("Varelink");
  const packageCount = dialog.locator("details.quantity");
  const calculator = page.locator("details.packs");
  const nine = await api("items/nemlig-5071552/packs?pieces=9");
  assert.equal(nine.product_path, "/?item=nemlig-5071552&pieces=9");
  await page.goto(base + "/?q=White+Monster");
  await calculator.getByLabel("Antal dåser").selectOption("9");
  const box = calculator.getByLabel("Link til pakkepriser");
  assert.equal(await box.inputValue(), origin + nine.product_path);
  await calculator.getByLabel("Del pakkepriser").click();
  await calculator.getByText(/Link kopieret|Kopiér linket/).waitFor();
  await page.goto(base + "/?vare=nemlig-5071552&stk=9");
  const count = detail.getByLabel("Antal dåser");
  await count.waitFor();
  assert.equal(await count.inputValue(), "9");
  assert.ok(
    (await detail.innerText()).includes(money(nine.plans[0].total) + " kr."),
  );
  assert.match(await detail.innerText(), /1 løs/);
  assert.match(await detail.innerText(), /8-pak/);
  assert.equal(await share.inputValue(), origin + nine.product_path);
  assert.equal(await packageCount.evaluate((el) => el.open), false);
  for (const width of [320, 375, 430, 810, 1440]) {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(
      await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
      "overflow " + width,
    );
    await detail.evaluate((el) => el.scrollIntoView({ block: "center" }));
    if (width === 320 || width === 1440)
      await page.screenshot({ path: "/tmp/ps2/piece-link" + width + ".png" });
  }
  await page.setViewportSize({ width: 320, height: 800 });
  await count.selectOption("8");
  await page.waitForURL(/&pieces=8$/);
  await detail.getByLabel("Tilbudsaviser").waitFor();
  assert.match(await detail.innerText(), /79,00/);
  await detail.getByLabel("Se tilbud fra SPAR").click();
  await page.waitForURL(/item=spar-tu-/);
  await page.goBack();
  await count.waitFor();
  assert.equal(await count.inputValue(), "8");
  assert.ok((await share.inputValue()).endsWith("&pieces=8"));
  await packageCount.locator("summary").click();
  await packageCount.getByLabel("Antal pakninger").fill("3");
  await page.waitForURL(/&packs=3$/);
  assert.equal(await detail.evaluate((el) => el.open), false);
  await detail.locator("summary").click();
  await page.waitForURL(/&pieces=8$/);
  assert.equal(await packageCount.evaluate((el) => el.open), false);
  await detail.locator("summary").click();
  await page.waitForURL(base + "/?item=nemlig-5071552");
  const cans = await api("items/nemlig-5605602/packs?pieces=24&container=can");
  assert.equal(
    cans.product_path,
    "/?item=nemlig-5605602&pieces=24&container=can",
  );
  await page.goto(base + cans.product_path);
  const format = detail.getByLabel("Emballage");
  await format.waitFor();
  assert.equal(await format.inputValue(), "can");
  assert.match(await detail.innerText(), /93,00/);
  await format.selectOption("bottle");
  await page.waitForURL(/pieces=24&container=bottle$/);
  await page.reload();
  await format.waitFor();
  assert.equal(await format.inputValue(), "bottle");
  assert.match(await detail.innerText(), /105,00/);
  assert.ok((await share.inputValue()).endsWith("&pieces=24&container=bottle"));
  await detail.locator(".option .add").first().click();
  await page.locator(".total").waitFor();
  assert.match(await page.locator(".total").innerText(), /105,00/);
  await page.goto(base + "/?item=nemlig-5605602&pieces=49");
  await detail.locator("summary").waitFor();
  assert.equal(await detail.evaluate((el) => el.open), false);
  assert.equal(await share.inputValue(), origin + "/?item=nemlig-5605602");
  assert.deepEqual(errors, []);
  console.log(
    "Search share, case vs loose links, flyers, Back, ceiling, packaging and cart passed",
  );
} finally {
  await browser.close();
}
