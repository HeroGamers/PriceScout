import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";

const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const p = await browser.newPage({
    viewport: { width: 375, height: 835 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(15500);
  await skipImages(p);
  const api = async (path) => {
    const r = await p.request.get(base + "/api/v1/" + path);
    assert.ok(r.ok(), path + " HTTP " + r.status());
    return r.json();
  };
  const info = await api("info");
  const regular = "fotex-avis-20261227-monster-ultra-vice-guava";
  const plus = "fotex-tu-11458607";
  const guava = "Monster Ultra Vice Guava";
  const code = "5056784919958";
  const search = "search?q=monster+ultra+vice+guava&stores=fotex";
  const regularOffers = await api(search);
  assert.equal(regularOffers.items.length, 1);
  assert.equal(regularOffers.hidden_member_count, 1);
  assert.equal((await api(search + "&member=true")).hidden_member_count, 0);
  assert.equal((await api(search + "&channel=online")).hidden_member_count, 0);
  const row = regularOffers.items[0];
  assert.equal(row.id, regular);
  assert.deepEqual(
    [row.price, row.deposit, row.flyerPage, row.memberOffer.price],
    [1600, 100, 28, 1400],
  );
  assert.deepEqual(
    (await api(search + "&member=true")).items.map((i) => i.price).sort(),
    [1400, 1600],
  );
  assert.deepEqual(row.codes, []);
  const byCode = await api("barcodes/" + code + "?stores=fotex");
  assert.equal(byCode.items.length, 0);
  assert.deepEqual(
    byCode.flyer_matches.map((r) => r.id),
    [regular],
  );
  const popup = p.locator("dialog[open]");
  const fits = async (width) => {
    await p.setViewportSize({ width, height: 835 });
    assert.ok(
      await p.evaluate(
        () =>
          document.documentElement.scrollWidth <= innerWidth + 1 &&
          [
            ...document.querySelectorAll(
              "dialog[open], .ad-matches, .ad-choice",
            ),
          ].every((e) => e.scrollWidth <= e.clientWidth + 1),
      ),
      "overflow at " + width,
    );
  };
  await p.goto(base + "/?q=Monster+Ultra+Vice+Guava");
  await p
    .getByRole("group", { name: "Søgeresultater" })
    .getByRole("button", { name: /^Alle/ })
    .click();
  const result = p.locator('article a[href*="' + regular + '"]');
  await result.waitFor();
  assert.match(await result.innerText(), /Føtex Plus · 14,00 kr/);
  assert.equal(await p.locator('article a[href*="' + plus + '"]').count(), 0);
  await fits(320);
  const toggle = p.locator(".member-toggle");
  assert.match(await toggle.innerText(), /Vis 1 medlemspris/);
  await toggle.click();
  await p.locator('article a[href*="' + plus + '"]').waitFor();
  assert.match(await toggle.innerText(), /Skjul 1 medlemspris/);
  await toggle.click();
  assert.equal(await p.locator('article a[href*="' + plus + '"]').count(), 0);
  if (process.env.PS_CAPTURE)
    await p.screenshot({ path: "/tmp/ps2/guava-search.png" });
  await result.click();
  await popup.getByRole("link", { name: /Se side 28/ }).waitFor();
  assert.equal(
    await popup.getByLabel("Varelink").inputValue(),
    (info.shareOrigin || base) + row.product_path,
  );
  assert.match(await popup.innerText(), /16,00 kr\./);
  await popup.getByText(/Gælder ikke i føtex Go eller føtex City/).waitFor();
  const choices = popup.getByLabel("Varianter i tilbuddet");
  assert.equal(await choices.locator("option").count(), 7);
  for (const w of [320, 375, 430, 820, 1440, 375]) await fits(w);
  if (process.env.PS_CAPTURE)
    await p.screenshot({ path: "/tmp/ps2/guava-detail.png" });
  await choices.selectOption({ label: "Monster Rio Punch" });
  await p.waitForURL(/monster-rio-punch/);
  await p.goBack();
  const button = popup.getByRole("button", { name: /Føtex Plus · 14,00/ });
  await button.click();
  await p.waitForURL(/fotex-tu-11458607/);
  await popup.getByText(/Kræver Føtex Plus/).waitFor();
  assert.equal(
    await popup.getByRole("button", { name: "Tilføj til kurv" }).count(),
    0,
  );
  await popup.getByRole("button", { name: /Uden app/ }).click();
  await popup.getByRole("button", { name: "Tilføj til kurv" }).first().click();
  assert.equal(
    await p.evaluate(
      (key) => JSON.parse(localStorage.getItem("ps-cart"))[key],
      regular,
    ),
    1,
  );
  await popup.getByLabel("Luk", { exact: true }).click();
  await p.locator("nav button").last().click();
  await p
    .locator("main")
    .getByText(/Gælder ikke i føtex Go eller føtex City/)
    .waitFor();
  await p.goto(base + "/?q=" + code);
  const ad = p.getByRole("region", { name: "Tilbud på varianten" });
  await ad.getByText(new RegExp(guava)).waitFor();
  assert.match(await ad.innerText(), /Stregkoden står ikke i avisen/);
  await fits(320);
  if (process.env.PS_CAPTURE)
    await p.screenshot({ path: "/tmp/ps2/guava-scan.png" });
  await ad.getByRole("link").click();
  await popup.getByRole("button", { name: /Føtex Plus · 14,00/ }).click();
  await popup.getByRole("button", { name: "Vis også medlemspriser" }).click();
  await popup
    .getByRole("button", { name: "Tilføj til kurv" })
    .first()
    .waitFor();
  const potatoes = (
    await api("search?q=babykartofler&stores=fotex&member=true")
  ).items;
  const bag = potatoes.find((r) => r.memberOffer);
  assert.deepEqual(
    [bag.price, bag.qty, bag.printedRate, bag.memberOffer.price],
    [1800, 700, 2571, 1600],
  );
  assert.equal(
    potatoes.find((r) => r.id === bag.memberOffer.id).printedRate,
    2286,
  );
  await p.goto(base + bag.product_path);
  await popup.getByRole("link", { name: /Se side 16/ }).waitFor();
  await popup.getByRole("button", { name: /Føtex Plus · 16,00/ }).click();
  await popup.getByText(/Kræver Føtex Plus/).waitFor();
  assert.match(await popup.innerText(), /22,86 kr.\/kg/);
  const dessert = (await api("search?q=creme+brûlée&stores=bilka")).items.find(
    (r) => r.source === "salling-flyer",
  );
  assert.equal(dessert.flyerPage, 34);
  await p.goto(base + dessert.product_path);
  await popup.getByRole("link", { name: /Se side 34/ }).waitFor();
  assert.match(await popup.innerText(), /2 × 100 g/);
  assert.deepEqual(errors, []);
  console.log(
    "Guava flyer, public and Plus prices, seven variants, basket, scans and links passed",
  );
} finally {
  await browser.close();
}
