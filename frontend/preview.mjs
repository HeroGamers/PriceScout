import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const product = base + "/?item=rema1000-213942";
  const p = await browser.newPage({
    viewport: { width: 320, height: 680 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(16000);
  await skipImages(p);
  const snapshot = "**/api/v1/catalog?compact=true";
  const summary = p.getByLabel("Delt vare", { exact: true });
  const live = p.getByRole("dialog");
  const response = await p.request.get(base + "/api/v1/items/rema1000-213942");
  const item = (await response.json()).item;
  assert.equal(item.store_name, "REMA 1000");
  const expected = (item.price / 100).toFixed(2).replace(".", ",") + " kr.";
  // Hold the 7 MB response. A product link must work from the local item
  // endpoint before search, comparisons and add-to-cart are safe to enable.
  let release;
  let gate = new Promise((resolve) => (release = resolve));
  await p.route(snapshot, async (r) => {
    await gate;
    return r.continue();
  });
  await p.goto(product, { waitUntil: "domcontentloaded" });
  await summary.getByText("Pepsi Max", { exact: true }).waitFor();
  assert.ok((await summary.innerText()).includes(expected));
  assert.ok((await summary.innerText()).includes("3,00 kr. pant"));
  assert.equal(await summary.getByLabel("Tilføj til kurv").count(), 0);
  assert.equal(await live.count(), 0);
  assert.ok(
    await p.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  );
  await p.screenshot({ path: "/tmp/ps2/preview.png" });
  release();
  await live.getByText("Pepsi Max", { exact: true }).first().waitFor();
  assert.equal(await summary.count(), 0);
  assert.equal(await live.getByLabel("Varelink").count(), 1);
  assert.ok((await live.innerText()).includes(expected));
  gate = new Promise((resolve) => (release = resolve));
  await p.goto(product, { waitUntil: "domcontentloaded" });
  await summary.getByText("Pepsi Max", { exact: true }).waitFor();
  await summary.getByRole("button", { name: "Luk vare" }).click();
  const input = p.getByLabel("Søg efter varer");
  await input.fill("Pepsi Max");
  release();
  await p
    .locator("article a[href*='product=']")
    .filter({ hasText: /Pepsi Max/i })
    .first()
    .waitFor();
  assert.equal(await live.count(), 0);
  assert.equal(await input.inputValue(), "Pepsi Max");
  await p.unroute(snapshot);
  // A valid header and a full block are insufficient without the JSON trailer.
  await p.route(snapshot, (r) =>
    r.fulfill({
      contentType: "application/json",
      body:
        '{"day":"2026-12-27","stores":{"rema1000":"REMA 1000"},"itemCount":2,"items":[\n' +
        JSON.stringify(item) +
        ",\n",
    }),
  );
  await p.goto(product, { waitUntil: "domcontentloaded" });
  await summary.getByText("Pepsi Max", { exact: true }).waitFor();
  await p.getByText("Kunne ikke hente priserne.", { exact: false }).waitFor();
  assert.equal(await live.count(), 0);
  await p.unroute(snapshot);
  await p.getByRole("button", { name: "Prøv igen" }).click();
  await live.getByText("Pepsi Max", { exact: true }).first().waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Fast shared price, cancel, interrupted transfer, retry and exact product passed",
  );
} finally {
  await browser.close();
}
