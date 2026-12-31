import { chromium } from "playwright";
import assert from "node:assert/strict";
import { skipImages } from "./test-local.mjs";

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
try {
  for (const mobile of [false, true]) {
    const page = await browser.newPage({
      viewport: mobile
        ? { width: 375, height: 812 }
        : { width: 1280, height: 840 },
      hasTouch: mobile,
      colorScheme: mobile ? "dark" : "light",
    });
    await skipImages(page, mobile ? "da" : "en");
    page.setDefaultTimeout(60000);
    const errors = [];
    page.on("pageerror", (err) => errors.push(err.message));
    const id = mobile ? "rema1000-21499" : "rema1000-211240";
    let requests = 0;
    await page.route("**/api/v1/items/*/label", async (route) => {
      assert.equal(
        route.request().url(),
        base + "/api/v1/items/" + id + "/label",
      );
      requests++;
      if (process.env.REAL_LABELS) return route.continue();
      return route.fulfill({
        json: {
          id,
          status: "label_evidence",
          matched_code: mobile ? "05700426293912" : "05741000119020",
          declaration: mobile ? "Mælk" : "Vand",
          declaration_source: "REMA 1000",
          emphasised_terms: [],
          nutrition: { fat_100g: 0, salt_100g: 0.1 },
          nutrition_basis: mobile ? "100g" : "100ml",
          nutrition_modifiers: { salt_100g: "<" },
          allergens: mobile ? ["en:milk"] : null,
          sources: [
            {
              name: "Open Food Facts",
              licence: "ODbL",
              url: "https://world.openfoodfacts.org/",
            },
          ],
        },
      });
    });
    await page.goto(base + "/?item=" + id);
    const label = page.locator("dialog .food-label");
    const toggle = label.locator("summary");
    await toggle.waitFor();
    assert.equal(requests, 0);
    await toggle.press("Enter");
    await label.locator("table").waitFor();
    assert.match(
      await label.locator("caption").innerText(),
      mobile ? /Næringsindhold pr. 100 g/ : /Nutrition per 100 ml/,
    );
    const text = await label.innerText();
    assert.match(
      text,
      mobile ? /Allergener · mælk/ : /Possible traces · Unknown/,
    );
    assert.match(text, /ODbL/);
    if (!process.env.REAL_LABELS)
      assert.ok(text.includes(mobile ? "<0,1" : "<0.1"));
    assert.ok(
      await label.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    );
    await label.evaluate((el) => el.scrollIntoView({ block: "start" }));
    if (process.env.SHOTS)
      await page.screenshot({
        path:
          process.env.SHOTS +
          "/nutrition-" +
          (mobile ? "mobile" : "desktop") +
          ".png",
      });
    await toggle.press("Enter");
    await toggle.press("Enter");
    await label.locator("table").waitFor();
    assert.equal(requests, 1);
    assert.deepEqual(errors, []);
    await page.close();
  }
  console.log(
    "Product declarations, nutrition units and lazy loading passed on desktop and phone",
  );
} finally {
  await browser.close();
}
