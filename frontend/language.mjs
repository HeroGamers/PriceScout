import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const page = await browser.newPage({
    locale: "da-DK",
    viewport: { width: 375, height: 820 },
  });
  const errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.log(e.message);
  });
  await skipImages(page, null);
  await page.goto(base + "/?q=Kryznikox");
  const card = page.locator("article a.product");
  await card.first().waitFor();
  const language = page.locator(".locale select");
  const lang = () => page.locator("html").getAttribute("lang");
  assert.equal(await lang(), "en");
  assert.equal(await language.inputValue(), "en");
  assert.equal(
    await page.evaluate(() => localStorage.getItem("ps-language")),
    null,
  );
  assert.equal(await card.count(), 1);
  assert.match(await card.innerText(), /Kryznikox Vodka/);
  async function check(name) {
    for (const width of [320, 375, 1280]) {
      await page.setViewportSize({ width, height: 820 });
      assert.ok(
        await page.evaluate(() =>
          [
            document.documentElement,
            ...document.querySelectorAll("dialog[open]"),
          ].every((el) => el.scrollWidth <= el.clientWidth + 1),
        ),
        name + " overflow " + width,
      );
      if (process.env.PS_CAPTURE)
        await page.screenshot({
          path: process.env.PS_CAPTURE + name + width + ".png",
        });
    }
  }
  await check("search");
  await card.click();
  const dialog = page.locator("dialog[open]");
  await dialog.getByText("Price history", { exact: true }).waitFor();
  assert.equal(
    await dialog
      .locator(".offer:not(.secondary)")
      .filter({ hasText: "Netto" })
      .count(),
    1,
  );
  assert.ok((await dialog.locator(".graph path").count()) > 0);
  assert.equal(
    await dialog
      .getByRole("button", { name: "1 year", exact: true })
      .getAttribute("aria-pressed"),
    "true",
  );
  assert.doesNotMatch(await dialog.innerText(), /More prices at Netto/);
  await check("detail");
  await dialog.getByRole("button", { name: "Close", exact: true }).click();
  await page.waitForURL(/q=Kryznikox/);
  await language.selectOption("da");
  assert.equal(await lang(), "da");
  await page.getByLabel("Søg efter varer", { exact: true }).waitFor();
  await page.reload();
  await page.locator("article").first().waitFor();
  assert.equal(await lang(), "da");
  await language.selectOption("auto");
  assert.equal(await lang(), "da");
  assert.equal(
    await page.evaluate(() => localStorage.getItem("ps-language")),
    "auto",
  );
  await page.reload();
  await page.locator("article").first().waitFor();
  assert.equal(await language.inputValue(), "auto");
  assert.equal(await lang(), "da");
  await page.evaluate(() => {
    Object.defineProperty(navigator, "languages", { value: ["de", "en-GB"] });
    window.dispatchEvent(new Event("languagechange"));
  });
  assert.equal(await lang(), "en");
  await language.selectOption("en");
  assert.equal(await lang(), "en");
  assert.equal(
    await page.evaluate(() => localStorage.getItem("ps-language")),
    null,
  );
  const search = page.getByLabel("Search products", { exact: true });
  for (const variants of [
    ["smør", "smor", "smoer", "smör", "smōr", "smõr", "smòr", "smór"],
    ["sødmælk", "soedmaelk", "sodmalk", "sodmaelk"],
    ["æbler", "abler", "aebler"],
  ]) {
    let expected;
    for (const text of variants) {
      await search.fill(text);
      const urls = await card.evaluateAll((nodes) =>
        nodes.map((node) => node.getAttribute("href")),
      );
      assert.ok(urls.length, text);
      expected ??= urls;
      assert.deepEqual(urls, expected, text);
    }
  }
  await search.fill("");
  await page.getByText("Find the best price", { exact: false }).waitFor();
  await check("home");
  await page.getByRole("button", { name: "Minced beef", exact: true }).click();
  assert.equal(await search.inputValue(), "Minced beef");
  await page.getByLabel("Fat", { exact: true }).waitFor();
  await search.fill("");
  await page.getByRole("button", { name: /^Stores ·/ }).click();
  await dialog.getByText("Include member prices").waitFor();
  await check("filters");
  assert.deepEqual(errors, []);
  console.log(
    "English default, saved Danish, automatic mode, product shortcuts and layout passed",
  );
} finally {
  await browser.close();
}
