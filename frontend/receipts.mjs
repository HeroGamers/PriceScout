import { chromium } from "playwright";
import { skipImages } from "./test-local.mjs";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const sample =
  "Netto\n21.12.2026\nMælk  12,00\nVand  15,95\nRabat 2,00-\nPant A  2,00\nI alt 27,95\nBetalt med kort 27,95\nMoms 5,59\nKundenr 88888888";
const summary = async (el) => {
  await el.focus();
  await el.press("Enter");
};
try {
  for (const mobile of [true, false]) {
    const page = await browser.newPage({
      viewport: { width: mobile ? 375 : 1280, height: mobile ? 824 : 920 },
      colorScheme: mobile ? "light" : "dark",
    });
    const errors = [],
      unsafe = [],
      assets = [];
    page.setDefaultTimeout(45000);
    await skipImages(page, mobile ? "da" : "en");
    page.on("pageerror", (error) => errors.push(error.message));
    page.context().on("request", (r) => {
      if (!/^https?:/.test(r.url())) return;
      const url = new URL(r.url());
      if (
        url.origin !== base ||
        r.method() !== "GET" ||
        url.href.includes("88888888")
      )
        unsafe.push(url.origin + url.pathname);
      if (url.pathname.includes("receipt-ocr")) assets.push(url.pathname);
    });
    const card = page.locator("details.receipts");
    const button = (en, da) =>
      card.getByRole("button", { name: mobile ? da : en, exact: true });
    const label = (en, da) =>
      card.getByLabel(mobile ? da : en, { exact: true });
    const storage = () =>
      page.evaluate(() => localStorage.getItem("ps-receipts"));
    await page.goto(base + "/#saved");
    await summary(card.locator(":scope > summary"));
    assert.deepEqual(assets, []);
    await button("Add receipt", "Tilføj kvittering").click();
    await summary(card.locator(".paste summary"));
    await label("Receipt text", "Kvitteringstekst").fill(sample);
    await button("Read lines", "Læs linjer").click();
    const total = label("Printed total (kr.)", "Beløb på kvittering (kr.)");
    assert.equal(await total.inputValue(), "27,95");
    await total.fill("27,96");
    assert.ok(await button("Save receipt", "Gem kvittering").isDisabled());
    await total.fill("27,95");
    assert.equal(await storage(), null);
    await button("Save receipt", "Gem kvittering").click();
    const record = await storage();
    assert.ok(!record.includes("88888888") && !record.includes("kort"));
    assert.equal(JSON.parse(record).receipts[0].lines.length, 4);
    await summary(card.locator(".budget summary"));
    await label("Budget (kr.)", "Budget (kr.)").fill("100");
    await button("Save budget", "Gem budget").click();
    await page.reload();
    await summary(card.locator(":scope > summary"));
    await label("Month", "Måned").fill("2026-12");
    const report = await card.locator(".report").innerText();
    for (const price of ["25,95", "27,95", "74,05", "2,00"])
      assert.ok(report.includes(price), report);
    await card.evaluate((el) => el.scrollIntoView({ block: "start" }));
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    if (process.env.SHOTS)
      await page.screenshot({
        path:
          process.env.SHOTS +
          "/receipts-" +
          (mobile ? "mobile" : "desktop") +
          ".png",
      });
    await summary(card.locator(".record summary"));
    await button("Edit receipt", "Rediger kvittering").click();
    await label("Line description 1", "Varenavn 1").fill("Skummetmælk");
    await button("Save receipt", "Gem kvittering").click();
    assert.ok((await storage()).includes("Skummetmælk"));
    await summary(card.locator(".record summary"));
    page.once("dialog", (dialog) => dialog.accept());
    await button("Delete receipt", "Slet kvittering").click();
    assert.deepEqual(JSON.parse(await storage()).receipts, []);
    if (!mobile) {
      // A generated receipt exercises the shipped Danish language model, worker,
      // CSP and WASM instead of stubbing the recognition result.
      const photo = await page.evaluate(() => {
        const canvas = document.createElement("canvas");
        canvas.width = 760;
        canvas.height = 550;
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = "#fff";
        ctx.fillRect(0, 0, 760, 550);
        ctx.fillStyle = "#000";
        ctx.font = "bold 39px monospace";
        [
          "NETTO",
          "21.12.2026",
          "MÆLK             12,00",
          "BRØD             18,00",
          "I ALT            30,00",
        ].forEach((line, i) => ctx.fillText(line, 75, 90 + 80 * i));
        return canvas.toDataURL().split(",")[1];
      });
      await button("Add receipt", "Tilføj kvittering").click();
      await card
        .locator('input[type="file"]')
        .setInputFiles({
          name: "receipt.png",
          mimeType: "image/png",
          buffer: Buffer.from(photo, "base64"),
        });
      await card
        .getByText(/Check the store, date|Could not read the file/)
        .waitFor();
      assert.equal(await total.inputValue(), "30,00");
      assert.equal(await card.locator(".receipt-line").count(), 2);
      assert.ok(await button("Save receipt", "Gem kvittering").isEnabled());
      assert.ok(assets.includes("/receipt-ocr/dan.traineddata.gz"));
      assert.ok(assets.some((name) => name.includes("lstm.wasm.js")));
      assert.deepEqual(JSON.parse(await storage()).receipts, []);
    }
    assert.deepEqual(unsafe, []);
    assert.deepEqual(errors, []);
    await page.close();
  }
  console.log(
    "Private local photo and text receipts, editing, exact totals, budget, persistence and deletion passed",
  );
} finally {
  await browser.close();
}
