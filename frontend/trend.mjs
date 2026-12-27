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
    viewport: { width: 390, height: 844 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(14000);
  await skipImages(p);
  await p.goto(base + "/?item=rema1000-213942");
  await p.locator("dialog .jump-history").click();
  const dlg = p.locator("dialog");
  const trend = dlg.getByRole("region", { name: "Prishistorik" });
  await trend.waitFor();
  assert.equal(
    await trend
      .getByRole("button", { name: "1 år", exact: true })
      .getAttribute("aria-pressed"),
    "true",
  );
  const steps = trend.locator(".graph path");
  assert.ok((await steps.count()) > 1);
  assert.ok(
    await steps.evaluateAll((paths) =>
      paths.every((p) =>
        /^M[\d.,]+ H[\d.]+ V[\d.]+$/.test(p.getAttribute("d")),
      ),
    ),
  );
  const first = await steps.first().getAttribute("d");
  const points = await trend
    .locator(".graph circle")
    .evaluateAll((rows) =>
      rows
        .slice(0, 2)
        .map((el) => [el.getAttribute("cx"), el.getAttribute("cy")]),
    );
  assert.equal(
    first,
    `M${points[1].join(",")} H${points[0][0]} V${points[0][1]}`,
  );
  await trend.getByLabel("Tidligere prisfald").waitFor();
  await p.waitForTimeout(100);
  await p.screenshot({ path: "/tmp/ps2/local-chart.png" });
  const input = dlg.getByLabel("Vælg en dato på prisgrafen");
  const last = await input.getAttribute("aria-valuetext");
  await input.fill("0");
  assert.notEqual(last, await input.getAttribute("aria-valuetext"));
  const calendar = trend.locator("details.season");
  await calendar.locator("summary").click();
  await calendar.getByRole("button", { name: /^December/ }).click();
  assert.equal(await calendar.getByRole("button").count(), 12);
  const real = await (
    await p.request.get(base + "/api/v1/items/rema1000-213942/history?days=30")
  ).json();
  const season = real.series[0].monthly_price_drops;
  assert.equal(season.months.length, 24);
  assert.ok(season.repeated_months.includes(12));
  const picked = calendar.locator(".chosen");
  const december = season.months.filter((m) => m.month.endsWith("-12"));
  assert.equal(
    await picked.locator(".event").count(),
    december.flatMap((m) => m.starts).length,
  );
  assert.match(await picked.innerText(), /December 2024/);
  assert.match(await picked.innerText(), /Lavest 8,00 kr/);
  for (const width of [320, 375, 430, 810, 1440]) {
    await p.setViewportSize({ width, height: 840 });
    assert.ok(
      await dlg.evaluate((d) => d.scrollWidth <= d.clientWidth + 1),
      "month layout " + width,
    );
    if (width === 375) {
      await calendar.evaluate((e) => e.scrollIntoView({ block: "center" }));
      await p.screenshot({ path: "/tmp/ps2/season.png" });
    }
  }
  await p.setViewportSize({ width: 390, height: 844 });
  await calendar.getByRole("button", { name: /^Januar/ }).click();
  assert.match(await picked.innerText(), /Januar 2026/);
  await calendar.locator("summary").click();
  const mode = dlg.getByLabel("Sammenlign historik");
  await mode.selectOption({ index: 1 });
  assert.equal(await calendar.count(), 0);
  console.log("switched", (await trend.innerText()).slice(0, 240), errors);
  await dlg.getByText("Kun dage med registrerede priser").waitFor();
  await p.screenshot({ path: "/tmp/ps2/multi-chart.png" });
  assert.ok((await trend.locator("svg circle").count()) > 10);
  for (const w of [320, 375, 430, 810, 1440]) {
    await p.setViewportSize({ width: w, height: 820 });
    assert.ok(
      await dlg.evaluate((d) => d.scrollWidth <= d.clientWidth + 1),
      "dialog overflow " + w,
    );
  }
  await dlg.getByRole("button", { name: "Alle", exact: true }).click();
  await trend
    .locator("summary")
    .filter({ hasText: /Se\s+\d+\s+registreringer/ })
    .click();
  assert.ok((await trend.locator("details .line").count()) > 50);
  assert.deepEqual(errors, []);
  console.log("Touch chart, all stores, dates and history passed");
} finally {
  await browser.close();
}
