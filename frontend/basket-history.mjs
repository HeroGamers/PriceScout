import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const p = await browser.newPage({
    viewport: { width: 320, height: 800 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(16000);
  await skipImages(p);
  const ids = ["rema1000-213942", "rema1000-213865"];
  for (const id of ids) {
    await p.goto(base + "/?item=" + id);
    await p
      .locator("dialog")
      .getByRole("button", { name: "Tilføj til kurv" })
      .click();
  }
  await p.getByLabel("Luk", { exact: true }).click();
  await p.locator("nav button").last().click();
  await p.locator(".compare-cart summary").click();
  const section = p.getByRole("region", { name: "Kurvens prishistorik" });
  const period = section.getByLabel("Historisk periode");
  const chosen = section.locator(".historic").first(),
    cross = section.locator(".historic").last();
  const quote = async (range, stores = []) => {
    const res = await p.request.post(base + "/api/v1/baskets/quote", {
      data: {
        lines: ids.map((item_id) => ({ id: item_id, item_id })),
        history_days: range,
        stores,
      },
    });
    assert.equal(res.status(), 200);
    return (await res.json()).history;
  };
  const price = (n) => (n / 100).toFixed(2).replace(".", ",") + " kr.";
  for (const days of [30, 60, 120, 365]) {
    await period.selectOption({ label: days + " dage" });
    const only = (await quote(days, ["rema1000"])).chosen;
    const across = (await quote(days)).same_code;
    for (const [view, record] of [
      [chosen, only],
      [cross, across],
    ]) {
      const read = await view.innerText();
      assert.ok(read.includes(price(record.independent_low.total)), read);
      assert.ok(read.includes(price(record.same_day_low.total)), read);
      assert.ok(read.includes(record.shared_days + " fælles dato"), read);
    }
  }
  await period.selectOption({ label: "120 dage" });
  const sample = await quote(120);
  console.log(JSON.stringify(sample.same_code));
  assert.equal(sample.same_code.same_day_low.day, "2026-09-25");
  await cross.getByRole("button").click();
  await cross.getByText("Coca-Cola Zero · 1,5 l").waitFor();
  assert.equal(await cross.locator(".basis strong").count(), 2);
  for (const width of [320, 375, 1280]) {
    await p.setViewportSize({ width, height: 900 });
    assert.equal(
      await p.evaluate(() => document.documentElement.scrollWidth),
      width,
    );
    if (process.env.PS_CAPTURE)
      await section.screenshot({
        path: process.env.PS_CAPTURE + "history" + width + ".png",
      });
  }
  assert.deepEqual(errors, []);
  console.log(
    "Historical basket windows, pack matches, common dates and API parity passed",
  );
} finally {
  await browser.close();
}
