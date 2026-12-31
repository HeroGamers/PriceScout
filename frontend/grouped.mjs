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
    viewport: { width: 375, height: 844 },
    hasTouch: true,
  });
  page.setDefaultTimeout(15500);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await skipImages(page);
  const api = async (path) => {
    const res = await page.request.get(base + "/api/v1/" + path);
    assert.ok(res.ok(), path);
    return res.json();
  };
  const id = "rema1000-213942";
  const terms = "search?q=Pepsi+Max&group_by_product=true";
  const offers = await api("items/" + id + "/offers?packs=8");
  const cheaper = offers.lower_price_leads.find((x) => x.store === "netto");
  assert.ok(cheaper);
  assert.deepEqual(
    [cheaper.price, cheaper.barcode_price, cheaper.limit],
    [900, 2053, 6],
  );
  assert.equal(cheaper.limitEvidence.through, "2026-12-31");
  assert.ok(!offers.quantity.now.some((p) => p.item_id === cheaper.id));
  assert.deepEqual(
    (await api("items/" + cheaper.id + "/offers?packs=8")).quantity.now,
    [],
  );
  assert.deepEqual(
    (await api("items/" + id + "/offers?stores=rema1000")).lower_price_leads,
    [],
  );
  const search = await api(terms + "&limit=100");
  const original = search.items.find((r) => r.id === id);
  assert.equal(original.qty, 1500);
  const activeStores = new Set([
    original.store,
    ...offers.same_code.filter((row) => !row.stale).map((row) => row.store),
  ]);
  assert.deepEqual(new Set(original.product_group.stores), activeStores);
  assert.equal(original.product_group.listing_ids[0], id);
  assert.equal(original.product_group.stores[0], "rema1000");
  assert.ok(original.product_group.path.startsWith("/?product="));
  assert.ok(search.listing_total > search.total);
  const next = await api(terms + "&limit=5&offset=2");
  assert.deepEqual(next.items, search.items.slice(2, 7));
  const filtered = await api(
    terms + "&stores=netto&stores=bilkatogo&stores=fotex&stores=bilka",
  );
  const reduced = filtered.items.find((r) =>
    r.product_group?.listing_ids.includes("fotex-40065"),
  );
  assert.deepEqual([...reduced.product_group.stores].sort(), [
    "bilkatogo",
    "fotex",
    "netto",
  ]);
  await page.goto(base + "/?q=Pepsi+Max");
  const tabs = page.getByRole("group", { name: "Søgeresultater" });
  const grouped = tabs.getByRole("button", { name: /^Samlet/ });
  await grouped.waitFor();
  assert.equal(await grouped.getAttribute("aria-pressed"), "true");
  assert.match(
    await tabs.innerText(),
    new RegExp("Alle\\s*" + search.listing_total),
  );
  assert.equal(Number(await grouped.locator("span").innerText()), search.total);
  await grouped.click();
  const link = page.locator(
    'article a[href="' + original.product_group.path + '"]',
  );
  assert.match(
    await link.innerText(),
    new RegExp(activeStores.size + " butikker"),
  );
  const checkWidth = async (w) => {
    await page.setViewportSize({ width: w, height: 844 });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
      "overflow " + w,
    );
    if (w === 375 || w === 1280)
      await page.screenshot({ path: "/tmp/ps2/group-" + w + ".png" });
  };
  for (const width of [320, 360, 375, 430, 810, 1280]) await checkWidth(width);
  await page.setViewportSize({ width: 375, height: 844 });
  await link.click();
  const dialog = page.locator("dialog[open]");
  await dialog.locator('a[href="/?item=' + id + '"]').click();
  const exact = dialog.getByRole("button", {
    name: new RegExp("^Samme stregkode " + offers.same_code.length),
  });
  assert.equal(await exact.getAttribute("aria-pressed"), "true");
  await dialog
    .getByLabel("Sammenlign priser")
    .getByRole("link", { name: /^Netto/ })
    .first()
    .waitFor();
  assert.equal(
    new URL(await dialog.getByLabel("Varelink").inputValue()).search,
    "?item=" + id,
  );
  const lead = dialog.getByRole("link", {
    name: /Mulig lavere pris hos Netto/,
  });
  assert.match(await lead.innerText(), /Daglige Priser.*9,00 kr.*Maks. 6/);
  assert.match(await lead.innerText(), /Madpris.*20,53 kr/);
  await page.setViewportSize({ width: 320, height: 740 });
  await lead.scrollIntoViewIfNeeded();
  assert.equal(
    await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    true,
  );
  await page.screenshot({ path: "/tmp/ps2/lead-320.png" });
  const comparisonOffset = await dialog.evaluate((el) => el.scrollTop);
  await lead.click();
  await page.waitForURL(new RegExp("item=" + cheaper.id));
  assert.match(await dialog.innerText(), /grænse i kurven/);
  const flyer = dialog.getByRole("button", { name: "Se tilbuddet i avisen" });
  await flyer.click();
  await page.waitForURL(new RegExp("item=" + cheaper.limitEvidence.id));
  await page.goBack();
  await page.waitForURL(new RegExp("item=" + cheaper.id));
  await dialog
    .getByRole("button", { name: "Tilbage til forrige vare" })
    .click();
  await page.waitForURL(new RegExp("item=" + id));
  await lead.waitFor();
  const restored = await dialog.evaluate((el) => el.scrollTop);
  assert.ok(
    Math.abs(restored - comparisonOffset) < 10,
    [restored, comparisonOffset].join(" != "),
  );
  await page.goForward();
  await page.waitForURL(new RegExp("item=" + cheaper.id));
  await page.setViewportSize({ width: 375, height: 844 });
  await dialog.getByLabel("Luk", { exact: true }).click();
  await page.waitForURL(/\?q=/);
  await page.reload();
  await tabs.waitFor();
  assert.equal(await grouped.getAttribute("aria-pressed"), "true");
  await page.getByRole("button", { name: /^Butikker ·/ }).click();
  await dialog.getByRole("button", { name: "Salling", exact: true }).click();
  await dialog.getByLabel("Luk", { exact: true }).click();
  await tabs.waitFor();
  assert.equal(
    Number(await grouped.locator("span").innerText()),
    filtered.total,
  );
  assert.equal(original.product_group.path, reduced.product_group.path);
  await page
    .locator('article a[href="' + reduced.product_group.path + '"]')
    .filter({ hasText: "3 butikker" })
    .waitFor();
  await page.getByLabel("Søg efter varer").fill("5741000123676");
  assert.equal(await tabs.count(), 0);
  assert.ok((await page.locator("article").count()) >= 3);
  const pack = await api("items/fotex-118644/offers");
  assert.equal(pack.same_code.length, 0);
  assert.ok(pack.pack_conflicts.length > 1);
  await page.goto(base + "/?item=fotex-118644");
  await dialog.locator(".conflicts summary").click();
  await dialog
    .locator(".conflicts")
    .getByRole("link", { name: /^BilkaToGo/ })
    .first()
    .waitFor();
  assert.equal(
    await dialog
      .locator(".conflicts")
      .getByRole("link", { name: /^SPAR/ })
      .count(),
    0,
  );
  await dialog.getByRole("button", { name: "Se alle butikker" }).click();
  await dialog
    .locator(".conflicts")
    .getByRole("link", { name: /^SPAR/ })
    .first()
    .waitFor();
  assert.match(await dialog.innerText(), /Tjek pakkestørrelse/);
  assert.deepEqual(errors, []);
  console.log(
    "Pack grouping, merchant scopes, individual barcode results, conflict disclosure and sharing passed",
    search.listing_total,
    search.total,
  );
} finally {
  await browser.close();
}
