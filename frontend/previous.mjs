import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  for (const mobile of [true, false]) {
    const p = await browser.newPage({
      viewport: { width: mobile ? 375 : 1280, height: 910 },
      colorScheme: mobile ? "dark" : "light",
    });
    await skipImages(p, mobile ? "en-GB" : "da-DK");
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    let calls = 0;
    await p.route("**/api/v1/checks", (r) => {
      const { code, refresh } = r.request().postDataJSON();
      assert.equal(refresh, true);
      calls++;
      if (calls === 1)
        return r.fulfill({ json: { status: "no_match", items: [] } });
      return r.fulfill({
        json: {
          status: "found",
          stores: { fotex: "Føtex" },
          items: [
            {
              id: "fotex-test-price",
              codes: [code],
              store: "fotex",
              name: "Blossa Gløgg",
              qty: 750,
              unit: "ml",
              sourceDay: new Date().toISOString().slice(0, 10),
              price: 2700,
              h: [],
            },
          ],
        },
      });
    });
    await p.goto(
      (process.env.TEST_URL || "http://127.0.0.1:8765") +
        "/?q=blossa%20gl%C3%B6gg",
    );
    const prev = p.locator(".previous");
    await prev.locator("button").click();
    await prev.locator(".past").first().waitFor();
    assert.match(await prev.innerText(), /Føtex/);
    assert.equal(calls, 0);
    assert.equal(await p.locator(".grid article").count(), 0);
    await prev
      .locator("h3")
      .evaluate((e) => e.scrollIntoView({ block: "center" }));
    if (process.env.SHOTS)
      await p.screenshot({
        path:
          process.env.SHOTS +
          "/previous-" +
          (mobile ? "mobile" : "desktop") +
          ".png",
      });
    await prev.locator("button").first().click();
    await prev.getByText(mobile ? /No new price/ : /Ingen ny pris/).waitFor();
    await prev.locator("button").first().click();
    await p.locator("article").first().waitFor();
    assert.match(await p.locator("article").first().innerText(), /27,00/);
    assert.equal(calls, 2);
    assert.deepEqual(errors, []);
    await p.close();
  }
  console.log("Historical prices, misses and fresh barcode results passed");
} finally {
  await browser.close();
}
