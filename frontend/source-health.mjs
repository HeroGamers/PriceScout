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
    const english = width === 375;
    const page = await browser.newPage({ viewport: { width, height: 840 } });
    page.setDefaultTimeout(60000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await skipImages(page, english ? "en-GB" : "da-DK");
    await page.goto(base + "/?q=pepsi");
    await page.locator("footer button").first().click();
    const modal = page.locator("dialog[open]");
    const report = page.waitForResponse((response) =>
      response.url().endsWith("/api/v1/sources"),
    );
    await modal
      .getByText(
        english
          ? /Source health and flyer archive/
          : /Kildestatus og tilbudsarkiv/,
      )
      .press("Enter");
    const archive = modal.getByRole("searchbox");
    await archive.waitFor();
    const { totals } = await (await report).json();
    const counts = await modal.locator(".figures strong").allTextContents();
    assert.deepEqual(
      counts.map((s) => Number(s.replace(/\D/g, ""))),
      [
        totals.current - totals.stale,
        totals.upcoming,
        totals.stale,
        totals.aged_out,
      ],
    );
    assert.match(
      await modal.innerText(),
      english ? /Hidden prices/ : /Skjulte priser/,
    );
    assert.equal(await modal.locator("meter").count(), 1);
    const fits = () =>
      modal.evaluate((el) => el.scrollWidth <= el.clientWidth + 1);
    assert(await fits());
    if (process.env.SHOTS)
      await page.screenshot({
        path: process.env.SHOTS + "/sources-" + width + ".png",
      });
    await modal.locator("summary").first().click();
    for (const url of [
      "https://365discount.coop.dk/365avis/",
      "https://superbrugsen.coop.dk/avis/",
    ]) {
      assert.equal(
        await modal.locator('a[rel="noreferrer"][href="' + url + '"]').count(),
        1,
      );
    }
    assert(await fits());
    await modal.locator("summary").first().click();
    await archive.fill("pepsi");
    const result = page.waitForResponse((r) =>
      r.url().includes("/api/v1/flyers/history?"),
    );
    await archive.press("Enter");
    const { day, ads } = await (await result).json();
    assert(ads.every((ad) => ad.ends < day));
    if (ads.length) await modal.locator("article").first().waitFor();
    assert(await fits());
    assert.deepEqual(errors, []);
    console.log(width, ads.length, "archived Pepsi ads");
    await page.close();
  }
} finally {
  await browser.close();
}
