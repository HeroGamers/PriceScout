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
    await page.goto(base);
    await page.locator("article").first().waitFor();
    const filters = page.locator(".shelf-filters");
    await filters.locator("summary").press("Enter");
    const category = page.getByRole("combobox", {
      name: mobile ? "Kategori" : "Category",
      exact: true,
    });
    const label = page.getByRole("combobox", {
      name: mobile ? "Varemærkning" : "Product label",
      exact: true,
    });
    await category.selectOption("dairy");
    await label.selectOption("organic");
    const caption = page
      .locator("article .bundle")
      .filter({ hasText: mobile ? "Økologisk" : "Organic" });
    await caption.first().waitFor();
    const field = page.getByLabel(
      mobile ? "Søg efter varer" : "Search products",
      { exact: true },
    );
    await field.fill("mælk");
    await caption.first().waitFor();
    assert.equal(await caption.count(), await page.locator("article").count());
    assert.equal(
      await page.evaluate(() => document.body.scrollWidth <= innerWidth),
      true,
    );
    if (process.env.SHOTS)
      await page.screenshot({
        path:
          process.env.SHOTS +
          "/filters-" +
          (mobile ? "mobile" : "desktop") +
          ".png",
      });
    await page
      .getByRole("button", { name: mobile ? /Kommende/ : /Upcoming/ })
      .first()
      .click();
    assert.equal(await category.inputValue(), "dairy");
    assert.equal(await label.inputValue(), "organic");
    await filters.getByRole("button").click();
    assert.equal(await category.inputValue(), "");
    assert.equal(await label.inputValue(), "");
    await label.selectOption("organic");
    await field.fill("5741000119020");
    await filters.waitFor({ state: "detached" });
    await field.fill("mælk");
    await filters.locator("summary").press("Enter");
    assert.equal(await label.inputValue(), "");
    assert.deepEqual(errors, []);
    await page.close();
  }
  console.log(
    "Category, label and barcode filters passed on desktop and phone",
  );
} finally {
  await browser.close();
}
