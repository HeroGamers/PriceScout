import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { money } from "./src/search.js";
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const p = await browser.newPage({
    viewport: { width: 320, height: 740 },
    hasTouch: true,
  });
  p.setDefaultTimeout(15500);
  const errors = [];
  p.on("pageerror", (error) => errors.push(error.message));
  await skipImages(p);
  async function api(path) {
    const r = await p.request.get(base + "/api/v1/" + path);
    assert.ok(r.ok(), path);
    return r.json();
  }
  const search = (q) =>
    api("search?sort=unit&limit=100&q=" + encodeURIComponent(q));
  const [beer, free, zero, six, ipa, gin, whisky] = await Promise.all(
    [
      "øl",
      "alkoholfri øl",
      "øl 0,0 %",
      "øl 6 x 33 cl",
      "ipa",
      "gin",
      "whiskey",
    ].map(search),
  );
  for (const [rs, kind] of [
    [beer, "beer"],
    [free, "beer-free"],
    [zero, "beer-free"],
    [six, "beer"],
    [ipa, "beer"],
    [gin, "spirits"],
    [whisky, "spirits"],
  ]) {
    assert.ok(rs.total > 0);
    assert.ok(
      rs.items.every(
        (x) => x.kind === kind && x.unit === "ml" && !x.strengthConflict,
      ),
    );
    assert.ok(
      rs.items.every(
        (r, i) => !i || r.unit_price + 0.001 >= rs.items[i - 1].unit_price,
      ),
    );
  }
  assert.ok(beer.total > free.total && free.total > zero.total);
  assert.ok(zero.items.every((x) => x.abv === 0));
  assert.ok(free.items.some((x) => x.abv > 0));
  assert.ok(six.items.every((x) => x.pieces === 6 && x.pieceSize === 330));
  assert.ok(ipa.items.every((x) => x.form === "IPA"));
  assert.ok(gin.items.every((x) => x.form === "Gin"));
  assert.ok(whisky.items.every((x) => x.form === "Whisky"));
  assert.deepEqual(whisky, await search("whisky"));

  await p.goto(base + "/?q=" + encodeURIComponent("øl"));
  const choose = (name) => p.getByRole("button", { name, exact: true });
  await choose("Kg / liter").click();
  // Compare individual seller links with the ungrouped API response.
  await p
    .getByRole("group", { name: "Søgeresultater" })
    .getByRole("button", { name: /^Alle/ })
    .click();
  const first = p.locator("article").first();
  const compare = async (result) => {
    const listing = result.items[0];
    assert.ok(
      (await first.innerText()).includes(money(listing.price)),
      listing.id,
    );
    assert.ok(
      (await first.innerText()).includes(money(listing.unit_price) + " kr./l"),
    );
    assert.equal(
      await first.locator("a.product").getAttribute("href"),
      listing.product_path,
    );
  };
  const width = async () =>
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    );
  await compare(beer);
  const group = p.getByRole("group", { name: "Vælg øl" });
  await group.getByText("Alkoholfri", { exact: true }).click();
  await compare(free);
  await group.getByText("Kun 0,0 %", { exact: true }).click();
  await compare(zero);
  await width();
  await p.screenshot({ path: "/tmp/ps2/beer-320.png" });
  assert.match(await first.innerText(), /0,0 %/);
  await first.locator("a.product").click();
  const dialog = p.locator("dialog[open]");
  await dialog.getByText("Sammenlign pr. liter").waitFor();
  await choose("Luk").click();
  await dialog.waitFor({ state: "hidden" });
  const bar = p.getByLabel("Søg efter varer");
  assert.equal(await bar.inputValue(), "Øl 0,0 %");
  await group.getByText("Øl", { exact: true }).click();
  await p.getByLabel("Variant", { exact: true }).selectOption({ label: "IPA" });
  await compare(ipa);
  for (const [q, data] of [
    ["øl 6 x 33 cl", six],
    ["Gin", gin],
    ["Whisky", whisky],
  ]) {
    await bar.fill(q);
    await compare(data);
    await width();
  }
  await p.setViewportSize({ width: 1280, height: 920 });
  await bar.fill("øl");
  await compare(beer);
  await width();
  await p.screenshot({ path: "/tmp/ps2/beer-1280.png" });
  const { item: juice } = await api("items/fotex-71771");
  assert.deepEqual(
    [juice.preparedMl, juice.qty, juice.unit, juice.unit_price],
    [5000, 500, "ml", 4190],
  );
  await p.goto(base + juice.product_path);
  await dialog.getByText(/Giver 5 l efter opblanding/).waitFor();
  assert.match(await dialog.innerText(), /41,90 kr\.\/l/);
  assert.deepEqual(errors, []);
  console.log(
    "Drink categories, labelled 0%, unit prices, six-packs and diluted volume passed",
    beer.total,
    free.total,
    zero.total,
    six.total,
    gin.total,
    whisky.total,
  );
} finally {
  await browser.close();
}
