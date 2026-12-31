import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";

const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const context = await browser.newContext({
    viewport: { width: 375, height: 812 },
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await skipImages(page, "en");
  await page.goto(base + "/?q=Pepsi");
  await page.locator("article").first().waitFor();
  const open = async () => {
    await page.getByRole("button", { name: /Stores ·/ }).click();
    await page.locator(".offline-app summary").click();
  };
  await open();
  assert.deepEqual(await page.evaluate(() => caches.keys()), []);
  await page.getByRole("button", { name: "Keep prices offline" }).click();
  await page.getByText("Prices saved for offline use.").waitFor();
  const urls = await page.evaluate(async () =>
    (
      await Promise.all(
        (await caches.keys()).map(async (key) =>
          (await (await caches.open(key)).keys()).map(
            (r) => new URL(r.url).pathname,
          ),
        ),
      )
    ).flat(),
  );
  assert.ok(
    urls.includes("/index.html") && urls.includes("/offline-prices"),
    urls.join(", "),
  );
  assert.ok(!urls.some((path) => path.startsWith("/api/")));
  if (process.env.SHOTS)
    await page.screenshot({ path: process.env.SHOTS + "/install-mobile.png" });
  await context.setOffline(true);
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.getByText("Offline. Showing previous prices.").waitFor();
  await page.locator("article").first().waitFor();
  await page
    .getByPlaceholder("Search products or barcodes")
    .first()
    .fill("carrots");
  await page.locator("article").first().waitFor();
  await context.setOffline(false);
  await page.getByRole("button", { name: "Update prices" }).click();
  await page
    .getByText("Offline. Showing previous prices.")
    .waitFor({ state: "hidden" });
  await open();
  await page.getByRole("button", { name: "Remove offline prices" }).click();
  await page.getByRole("button", { name: "Keep prices offline" }).waitFor();
  assert.equal(
    await page.evaluate(async () => !!(await caches.match("/offline-prices"))),
    false,
  );
  assert.deepEqual(errors, []);
  console.log(
    "Public offline copy, disconnected reload, reconnect and opt-out passed",
  );
} finally {
  await browser.close();
}
