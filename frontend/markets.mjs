import { skipImages } from "./test-local.mjs";
import assert from "node:assert/strict";
import { chromium } from "playwright";
import { money } from "./src/search.js";

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const page = await browser.newPage({
    viewport: { width: 320, height: 780 },
    hasTouch: true,
  });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.setDefaultTimeout(16000);
  await skipImages(page);
  const api = async (q, data) => {
    const target = base + "/api/v1/" + q;
    const r = data
      ? await page.request.post(target, { data })
      : await page.request.get(target);
    assert.equal(r.status(), 200);
    return r.json();
  };
  const search = (q, params = "") =>
    api("search?limit=100&q=" + encodeURIComponent(q) + params);
  for (const [key, item] of [
    ["pandasia", "jasminris"],
    ["wakuwaku", "sojasauce"],
    ["vietnamsupermarked", "risnudler"],
    ["denkinesiskekoebmand", "sushiris"],
    ["saigonmarked", "nudler"],
  ]) {
    const found = await search(item, "&stores=" + key);
    assert.ok(found.items.length, key);
    assert.ok(
      found.items.every(
        (r) =>
          r.store === key &&
          r.channel === "online" &&
          r.unit_price > 0 &&
          !r.codes.length,
      ),
      key,
    );
    assert.equal(
      (await search(item, "&stores=" + key + "&channel=store")).items.length,
      0,
    );
  }
  const choice = (name) => page.getByRole("button", { name, exact: true });
  const ask = async (query, kind, unit) => {
    const results = (await search(query, "&sort=unit")).items;
    assert.ok(results.length > 0, query);
    assert.ok(results.every((x) => x.kind === kind && x.unit === unit));
    return results;
  };
  const noodles = await ask("risnudler", "noodles", "g");
  assert.deepEqual(noodles, await ask("rice noodles", "noodles", "g"));
  const milk = await ask("kokosmælk", "coconut-milk", "ml");
  assert.deepEqual(milk, await ask("coconut milk", "coconut-milk", "ml"));
  await page.goto(base + "/?q=risnudler");
  const searchBar = page.getByLabel("Søg efter varer");
  await choice("Kg / liter").click();
  const top = page.locator("article").first();
  assert.ok((await top.innerText()).includes(noodles[0].store_name));
  assert.doesNotMatch(await top.innerText(), /risottoris|sushiris|rismel/i);
  await searchBar.fill("kokosmælk");
  assert.match(await top.innerText(), /kr\.\/l/);
  await top.locator("a.product").click();
  const dialog = page.locator("dialog");
  await dialog.getByText("Sammenlign pr. liter").waitFor();
  await choice("Luk").click();
  await dialog.waitFor({ state: "hidden" });
  await page.locator("nav button").last().click();
  const order = [
    ["jasminris", 1, "kg"],
    ["risnudler", 200, "g"],
    ["kokosmælk", 400, "ml"],
    ["sojasovs", 100, "ml"],
  ];
  const quote = await api("baskets/quote", {
    lines: order.map(([query, amount, unit]) => ({
      id: query,
      query,
      amount,
      unit,
    })),
  });
  assert.equal(quote.complete, true);
  const planner = page.getByRole("region", { name: "Beregn fra liste" });
  await planner.locator(".toggle").click();
  await planner
    .getByLabel("Én vare pr. linje")
    .fill(order.map(([q, n, u]) => [n, u, q].join(" ")).join("\n"));
  await choice("Beregn priser").click();
  await planner.locator(".headline").waitFor();
  assert.ok(
    (await planner.locator(".headline").innerText()).includes(
      money(quote.best.total),
    ),
  );
  assert.equal(await planner.locator(".choice").count(), 4);
  console.log(
    "Whole pack totals for four pantry items agree on device and API",
    quote.best.total,
    quote.best.stores,
  );
  const offers = await search("1000 Stories", "&stores=kvickly&member=true");
  const direct = offers.items.find((r) => r.source === "coop-member");
  assert.equal(direct.price, 7900);
  assert.ok(!offers.items.some((r) => r.member && r.price === 9900));
  const nonmembers = await search("1000 Stories", "&stores=kvickly");
  assert.ok(nonmembers.items.every((r) => !r.member));
  await page.goto(base + direct.product_path);
  await dialog.getByText(/Kræver medlemskab af Coop/).waitFor();
  assert.match(await dialog.innerText(), /79,00 kr/);
  assert.equal(await dialog.getByLabel("Tilføj til kurv").count(), 0);
  assert.equal(
    await dialog
      .getByLabel("Varelink")
      .inputValue()
      .then((u) => new URL(u).search),
    direct.product_path.slice(1),
  );
  assert.ok(
    await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
  );
  await page.screenshot({ path: "/tmp/ps2/coop-member.png" });
  await choice("Vis også medlemspriser").click();
  await dialog.getByLabel("Tilføj til kurv").waitFor();
  const netto = (
    await search("KitKat plade", "&stores=netto&member=true")
  ).items.find((r) => r.source === "netto-plus");
  assert.ok(netto.variants && !netto.codes.length && netto.member);
  await page.goto(base + netto.product_path);
  await dialog.getByText(/Kræver Netto\+ appen/).waitFor();
  assert.match(await dialog.innerText(), /20,00 kr/);
  assert.equal(await choice("Vis også medlemspriser").count(), 0);
  assert.deepEqual(errors, []);
  console.log(
    "Shop scopes, translated ingredient categories, membership prices and direct links passed",
  );
} finally {
  await browser.close();
}
