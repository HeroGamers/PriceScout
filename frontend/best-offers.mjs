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
    const mobile = width === 375;
    const p = await browser.newPage({
      viewport: { width, height: mobile ? 1060 : 1140 },
      colorScheme: mobile ? "dark" : "light",
    });
    await skipImages(p, mobile ? "en-GB" : "da-DK");
    const errors = [];
    p.on("pageerror", (err) => errors.push(err.message));
    await p.goto(base);
    const top = p.locator(".offer-tabs");
    const first = p.locator(".grid article").first();
    await first.locator(".deal-gap").waitFor();
    assert.match(
      await first.innerText(),
      mobile ? /Save .* kr.*stores/ : /Spar .* kr.*butikker/,
    );
    assert.match(await first.locator(".deal-badge").innerText(), /30|90/);
    assert.equal(
      await p.locator(".grid article").count(),
      await p.locator(".grid .deal-gap").count(),
    );
    const comparisons = await p.locator(".grid .deal-history").allInnerTexts();
    assert.equal(comparisons.length, await p.locator(".grid article").count());
    for (const text of comparisons)
      assert.match(
        text,
        mobile
          ? /(Matches|kr. (above|below)) (30|90)-day low/
          : /(Samme som|kr. (over|under)) (30|90)-dages lavpris/,
      );
    const frequencies = await p
      .locator(".grid .deal-frequency")
      .allInnerTexts();
    assert.equal(frequencies.length, comparisons.length);
    for (const text of frequencies)
      assert.match(
        text,
        mobile
          ? /≤ .* kr. · \d+ of \d+ tracked days/
          : /≤ .* kr. · \d+ ud af \d+ registrerede dage/,
      );
    for (const chart of await p.locator(".deal-timeline").all()) {
      assert.ok(await chart.isVisible());
      assert.ok(await chart.locator('rect[height="14"]').count());
    }
    if (process.env.SHOTS)
      await p.screenshot({
        path:
          process.env.SHOTS +
          "/offers-" +
          (mobile ? "mobile" : "desktop") +
          ".png",
      });
    if (mobile) await p.setViewportSize({ width: 320, height: 780 });
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    );
    assert.ok(await top.evaluate((el) => el.scrollWidth <= el.clientWidth + 1));
    await top.locator("button").nth(1).click();
    assert.equal(await p.locator(".deal-gap").count(), 0);
    await top.locator("button").first().click();
    await first.locator(".product").click();
    await p.locator("dialog").waitFor();
    await p.evaluate(() => {
      localStorage.setItem("ps-stores", '["rema1000"]');
      localStorage.setItem("ps-all-stores", "false");
    });
    await p.goto(base);
    await first.waitFor();
    assert.ok(await top.locator("button").first().isDisabled());
    assert.equal(await p.locator(".deal-gap").count(), 0);
    assert.deepEqual(errors, []);
    await p.close();
  }
  console.log(
    "Best offers, regular feed, product links and single-shop fallback passed",
  );
} finally {
  await browser.close();
}
