import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  for (const width of [375, 1280]) {
    const p = await browser.newPage({
      viewport: { width, height: width === 375 ? 815 : 900 },
    });
    p.setDefaultTimeout(18000);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("request", (r) => {
      if (r.method() === "POST") errors.push(r.url());
    });
    await skipImages(p, width === 375 ? "en-GB" : "da-DK");
    await p.goto(base + "/?q=Pepsi+Max");
    await p.locator(".watch-link").first().click();
    const editor = p.locator("form.check-log");
    await editor.locator("input").fill("15");
    await editor.locator("select").selectOption("l");
    await editor.locator(".primary").click();
    await editor.waitFor({ state: "detached" });
    await p.reload();
    await p.locator(".watch-link").first().waitFor();
    await p.getByRole("button", { name: /^(Gemte|Saved)$/ }).click();
    const watch = p.locator(".watch.hit");
    await watch.locator(".match").first().waitFor();
    assert.match(await watch.innerText(), /15,00 kr.\/l/);
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    if (process.env.SHOTS)
      await p.screenshot({
        path:
          process.env.SHOTS +
          "/alerts-" +
          (width === 375 ? "mobile" : "desktop") +
          ".png",
      });
    await watch.locator(".query").click();
    await p.locator(".watch-link").first().click();
    assert.equal(await editor.locator("select").inputValue(), "l");
    await editor.locator("button").last().click();
    assert.deepEqual(
      await p.evaluate(() =>
        JSON.parse(localStorage.getItem("ps-searchWatches")),
      ),
      [],
    );
    await p.goto(base + "/?item=rema1000-213942");
    const report = p.locator("dialog .report");
    await report.locator("summary").click();
    await report.locator("select").selectOption("size");
    const result = JSON.parse(await report.locator("textarea").inputValue());
    assert.deepEqual(Object.keys(result).sort(), [
      "listing",
      "observed",
      "priceOre",
      "reason",
      "source",
    ]);
    assert.equal(result.listing, "rema1000-213942");
    assert.equal(result.reason, "size");
    await report.locator("button").click();
    await report.locator("[role=status]:not(:empty)").waitFor();
    assert.deepEqual(errors, []);
    await p.close();
  }
  console.log("Search watches and local reports passed");
} finally {
  await browser.close();
}
