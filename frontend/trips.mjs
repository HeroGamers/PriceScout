import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const p = await browser.newPage({ viewport: { width: 375, height: 815 } });
  const errors = [],
    requests = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("request", (r) => {
    if (r.method() === "POST") requests.push(r.url());
  });
  p.setDefaultTimeout(30000);
  await skipImages(p);
  await p.goto(base);
  await p.waitForSelector("article");
  await p.locator("nav button").last().click();
  await p
    .locator(".toggle")
    .filter({ hasText: "Beregn fra liste" })
    .first()
    .click();
  const input = p.getByLabel("Én vare pr. linje");
  await input.fill("800 g hakket oksekød maks 12 %\n2 l minimælk\n10 æg");
  const panel = p.locator(".trip-planner");
  await panel.locator("summary").click();
  assert.equal(requests.length, 0);
  const run = async () => {
    const response = p.waitForResponse((r) =>
      r.url().endsWith("/baskets/plan"),
    );
    await panel.locator("form button").click();
    const res = await response;
    assert.equal(res.status(), 200, await res.text());
    return await res.json();
  };
  const plan = await run();
  assert.ok(plan.complete);
  await panel.locator("section").first().waitFor();
  assert.equal(
    await panel.locator("section").count(),
    plan.plans[plan.recommended].trips.length,
  );
  assert.ok(
    (await panel.locator("section a").first().getAttribute("href")).startsWith(
      "/#basket=1~",
    ),
  );
  for (const width of [320, 375, 1280]) {
    await p.setViewportSize({ width, height: width === 320 ? 780 : 960 });
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    );
    assert.ok(
      await panel.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    );
    await panel.evaluate((el) => el.scrollIntoView({ block: "start" }));
    if (process.env.SHOTS && width !== 320)
      await p.screenshot({
        path:
          process.env.SHOTS +
          "/trips-" +
          (width === 375 ? "mobile" : "desktop") +
          ".png",
      });
  }
  await panel.locator(".copy-plan summary").click();
  const text = await panel
    .getByLabel("Indkøbsplan", { exact: true })
    .inputValue();
  assert.ok(text.includes(plan.day) && text.includes("#basket=1~"));
  await panel.getByText(/^Færrest ture/).click();
  await panel.getByLabel("Budget (kr.)").fill("1");
  assert.equal(await panel.locator("section").count(), 0);
  assert.equal((await run()).within_budget, false);
  await panel.getByText(/^Over budget/).waitFor();
  await input.fill("nonexistentfoodzzz\n10 æg");
  assert.equal((await run()).complete, false);
  await panel.getByText(/^Ingen komplet plan/).waitFor();
  assert.deepEqual(errors, []);
  console.log(
    "Trip plans, links, budget, missing lines and responsive layout passed",
  );
} finally {
  await browser.close();
}
