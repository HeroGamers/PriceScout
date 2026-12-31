import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";

const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  for (const width of [375, 1280]) {
    const mobile = width === 375;
    const page = await browser.newPage({
      locale: mobile ? "da-DK" : "en-GB",
      colorScheme: "dark",
      viewport: { width, height: 820 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await skipImages(page, mobile ? "da-DK" : null);
    const check = async (mode) => {
      await page.waitForFunction(
        (value) =>
          getComputedStyle(document.documentElement).colorScheme === value,
        mode,
      );
      assert(
        await page.evaluate(() =>
          [
            document.documentElement,
            ...document.querySelectorAll("dialog[open]"),
          ].every((el) => el.scrollWidth <= el.clientWidth + 1),
        ),
      );
    };
    const storage = () => page.evaluate(() => localStorage.getItem("ps-theme"));
    const capture = async (name) => {
      if (process.env.SHOTS)
        await page.screenshot({
          animations: "disabled",
          path: process.env.SHOTS + "/theme-" + name + "-" + width + ".png",
        });
    };
    await page.goto(base + "/?q=Pepsi+Max");
    const result = page.locator("article").first();
    await result.waitFor();
    await check("dark");
    assert.equal(await storage(), null);
    await capture("dark");
    await page.emulateMedia({ colorScheme: "light" });
    await check("light");
    await capture("light");
    await page.locator(".region").click();
    const picker = page.getByLabel(mobile ? "Tema" : "Theme", { exact: true });
    assert.equal(await picker.inputValue(), "auto");
    await picker.selectOption("dark");
    await check("dark");
    await capture("settings");
    assert.equal(await storage(), "dark");
    await page.reload();
    await result.waitFor();
    await check("dark");
    await page.locator(".region").click();
    assert.equal(await picker.inputValue(), "dark");
    await picker.selectOption("light");
    await page.emulateMedia({ colorScheme: "dark" });
    await check("light");
    await picker.selectOption("auto");
    await check("dark");
    assert.equal(await storage(), null);
    await page.goto(base + "/?item=rema1000-213942");
    await page.locator("dialog .jump-history").click();
    const line = page.locator("dialog .graph path").first();
    await line.waitFor();
    await check("dark");
    const stroke = () => line.evaluate((el) => getComputedStyle(el).stroke);
    const night = await stroke();
    assert.notEqual(night, "none");
    await capture("history");
    await page.emulateMedia({ colorScheme: "light" });
    await check("light");
    assert.notEqual(await stroke(), night);
    assert.deepEqual(errors, []);
    await page.close();
    console.log("Theme preference, system changes and layout passed at", width);
  }
} finally {
  await browser.close();
}
