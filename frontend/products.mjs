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
  // Reproduce an in-store search with two flyer listings and one coded bottle.
  await page.goto(base);
  await page.evaluate(() =>
    localStorage.setItem(
      "ps-stores",
      JSON.stringify(["meny", "lovbjerg", "fotex"]),
    ),
  );
  await page.goto(base + "/?q=Raastoff+salty");
  const bottle = page.locator(
    'article a[href="/?product=05706844515322-700ml-1"]',
  );
  await bottle.waitFor();
  for (const q of ["Raastoff salty", "rastoff salty", "Råstoff salty"]) {
    await page.getByLabel("Søg efter varer", { exact: true }).fill(q);
    assert.equal(await page.locator("article").count(), 1);
    assert.match(await bottle.innerText(), /Råstoff Salty Caramel Shots/);
    assert.match(await bottle.innerText(), /99,95 kr/);
    assert.match(await bottle.innerText(), /3 butikker/);
  }
  await bottle.click();
  const prices = page.locator("dialog[open] .overview .offer:not(.secondary)");
  await prices.first().waitFor();
  assert.deepEqual(
    await prices.locator("div:first-child strong").allTextContents(),
    ["MENY", "Løvbjerg", "Føtex"],
  );
  await page.evaluate(() =>
    localStorage.setItem(
      "ps-stores",
      JSON.stringify(["netto", "rema1000", "fotex", "365discount"]),
    ),
  );
  await page.goto(base + "/?q=Bacardi+Carta+Blanca");
  const carta = page.locator(
    'article a[href="/?product=05010677013147-700ml-1"]',
  );
  await carta.waitFor();
  assert.equal(await page.locator("article").count(), 1);
  assert.match(await carta.innerText(), /75,00 kr/);
  assert.match(await carta.innerText(), /4 butikker/);
  await carta.click();
  await prices.first().waitFor();
  assert.deepEqual(
    (await prices.locator("div:first-child strong").allTextContents()).sort(),
    ["365discount", "Føtex", "Netto", "REMA 1000"],
  );
  assert.doesNotMatch(
    await page.locator("dialog[open] .overview").innerText(),
    /Spiced/,
  );
  await page.evaluate(() => localStorage.removeItem("ps-stores"));
  const path = "/?product=fireball-70-cl";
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
  const benchmark = panel.locator(".benchmark");
  const history = await (
    await page.request.get(base + "/api/v1/products/fireball-70-cl")
  ).json();
  await benchmark.locator("summary").click();
  assert.equal(await benchmark.locator(".low").count(), 4);
  for (const low of history.prior_lows) {
    const row = benchmark
      .locator(".low")
      .filter({ hasText: new RegExp("^" + low.days + " dage") });
    assert.ok(
      (await row.innerText()).includes(
        (low.price / 100).toFixed(2).replace(".", ","),
      ),
    );
  }
  assert.deepEqual(
    history.prior_lows.map((low) => low.days),
    [30, 60, 120, 365],
  );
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
  await page.waitForURL(/item=/);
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
  await page.evaluate(() => localStorage.removeItem("ps-stores"));
  await page.goto(base + "/?produkt=05734455006014-700ml-1");
  await panel.waitFor();
  assert.match(await panel.innerText(), /Navn og størrelse/);
  assert.match(await panel.innerText(), /Kvickly/);
  await page.goto(base + "/?q=Fireball");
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
