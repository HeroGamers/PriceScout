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
    viewport: { width: 375, height: 812 },
    hasTouch: true,
  });
  const errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.log(e.message);
  });
  await skipImages(page);
  const path = "/?produkt=fireball-70-cl";
  const result = await (
    await page.request.get(
      base + "/api/v1/search?q=Fireball&group_by_product=true",
    )
  ).json();
  assert.equal(result.total, 1);
  assert.equal(result.items[0].product_group.path, path);
  await page.goto(base + "/?q=Fireball");
  const card = page.locator('article a[href="' + path + '"]');
  await card.waitFor();

  assert.equal(await page.locator("article").count(), 1);
  assert.match(await card.innerText(), /3 butikker/);
  assert.match(await card.innerText(), /129,00/);
  await card.click();
  const panel = page.locator("dialog[open] .overview");
  await panel.waitFor();

  assert.equal(await panel.locator("a.offer:not(.secondary)").count(), 3);
  assert.equal(await panel.locator("select option").count(), 3);
  for (const width of [320, 375, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(
      await panel.evaluate(
        (el) =>
          el.closest("dialog").scrollWidth <=
          el.closest("dialog").clientWidth + 1,
      ),
    );
    if (process.env.PS_CAPTURE)
      await page.screenshot({ path: process.env.PS_CAPTURE + width + ".png" });
  }
  await panel.locator("select").selectOption("fotex-71209");
  await panel.locator("a.offer").first().click();
  await page.waitForURL(/vare=/);
  await page.goBack();
  await panel.waitFor();
  await page.evaluate(() =>
    localStorage.setItem("ps-stores", JSON.stringify(["fotex"])),
  );
  await page.reload();
  await panel.waitFor();
  await panel.getByText("1 butik", { exact: true }).waitFor();
  await panel.getByText("Alle butikker", { exact: true }).click();
  await panel.getByText("3 butikker", { exact: true }).waitFor();
  assert.deepEqual(
    await page.evaluate(() => JSON.parse(localStorage.getItem("ps-stores"))),
    ["fotex"],
  );
  await page.goto(base + "/?q=Fireball");
  assert.match(await card.innerText(), /1 butik/);
  await page
    .getByRole("group", { name: "Søgeresultater" })
    .getByRole("button", { name: /^Alle/ })
    .click();
  assert.equal(await page.locator("article").count(), 3);
  // Only the intercepted browser response has a scheduled drop.
  await page.evaluate(() => {
    localStorage.removeItem("ps-stores");
    localStorage.removeItem("ps-grouped");
  });
  await page.route("**/api/v1/catalog?compact=true", async (route) => {
    const snapshot = await (await route.fetch()).json();
    snapshot.items = snapshot.items.filter(
      (r) => r.productKey === "fireball-70-cl",
    );
    const offer = snapshot.items.find((r) => r.store === "bilkatogo");
    const date = new Date(snapshot.day);
    date.setUTCDate(date.getUTCDate() + 2);
    snapshot.upcoming = [
      {
        ...offer,
        id: "later-test",
        upcoming: true,
        price: 10600,
        starts: date.toISOString().slice(0, 10),
      },
    ];
    await route.fulfill({ json: snapshot });
  });
  await page.reload();
  assert.match(await card.innerText(), /−23,00 kr. om 2 dage/);
  await card.click();
  assert.match(
    await panel.locator(".deal").innerText(),
    /Spar 23,00 kr. om 2 dage/,
  );
  assert.deepEqual(errors, []);
  console.log(
    "Grouped search, shared links, store filters and combined history passed",
  );
} finally {
  await browser.close();
}
