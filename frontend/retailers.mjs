import { chromium } from "playwright";
import { skipImages } from "./test-local.mjs";
import assert from "node:assert/strict";
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  for (const mobile of [true, false]) {
    const page = await browser.newPage({
      viewport: { width: mobile ? 375 : 1280, height: mobile ? 824 : 920 },
      colorScheme: mobile ? "dark" : "light",
    });
    const errors = [],
      external = [];
    page.setDefaultTimeout(45000);
    await skipImages(page, mobile ? "da" : "en");
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("request", (r) => {
      if (/^https?:/.test(r.url()) && new URL(r.url()).origin !== base)
        external.push(r.url());
    });
    await page.addInitScript(() => {
      localStorage.setItem(
        "ps-cart",
        JSON.stringify({
          "nemlig-5071552": 2,
          "bilkatogo-44560": 3,
          "fotex-40065": 1,
        }),
      );
      localStorage.setItem("ps-done", '["fotex-40065"]');
    });
    await page.goto(base);
    await page.locator("nav button").last().click();
    const card = page.locator("details.online");
    await card.locator("summary").focus();
    await page.keyboard.press("Enter");
    const link = card.getByRole("link");
    const inspect = async (store) => {
      if (await card.getByRole("button").count())
        await card
          .getByRole("button", { name: new RegExp(store, "i") })
          .click();
      const url = new URL(await link.getAttribute("href"));
      if (store === "Nemlig") {
        assert.equal(url.origin, "https://www.nemlig.com");
        assert.equal(url.searchParams.get("skus"), "5071552-2");
      } else {
        assert.equal(url.origin, "https://www.bilkatogo.dk");
        assert.equal(url.searchParams.get("pl"), "id 44560");
      }
      assert.equal(await link.getAttribute("target"), "_blank");
      assert.match(await link.getAttribute("rel"), /noreferrer/);
      assert.match(await card.innerText(), /1\/2/);
      assert.doesNotMatch(await card.innerText(), /1\.5 l|1,5 l/);
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
    };
    await inspect("Nemlig");
    await card.evaluate((el) => el.scrollIntoView({ block: "center" }));
    if (process.env.SHOTS)
      await page.screenshot({
        path:
          process.env.SHOTS +
          "/retailers-" +
          (mobile ? "mobile" : "desktop") +
          ".png",
      });
    await inspect("BilkaToGo");
    assert.deepEqual(external, []);
    assert.deepEqual(errors, []);
    await page.close();
  }
  console.log(
    "Store previews and retailer review URLs verified without opening any external links",
  );
} finally {
  await browser.close();
}
