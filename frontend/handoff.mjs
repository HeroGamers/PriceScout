import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { readBasket } from "./src/shareBasket.js";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const amount = (ore) => (ore / 100).toFixed(2).replace(".", ",") + " kr.";
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const p = await browser.newPage({
    viewport: { width: 360, height: 800 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(16000);
  await skipImages(p);
  const request = p.request;
  const body = {
    stores: ["rema1000", "fotex", "netto", "spar"],
    lines: [
      {
        id: "private-dinner",
        query: "hakket oksekød",
        max_fat_percent: 12,
        amount: 800,
        unit: "g",
      },
      {
        id: "private-soda",
        item_id: "rema1000-213942",
        amount: 2,
        unit: "pack",
      },
    ],
  };
  const quote = await (
    await request.post(base + "/api/v1/baskets/quote", { data: body })
  ).json();
  assert.ok(quote.complete);
  const pack = await (
    await request.get(base + "/api/v1/items/nemlig-5071552/packs?pieces=9")
  ).json();
  for (const x of [
    quote.best,
    ...quote.single_store,
    quote.two_stores,
    quote.split,
    pack.plans[0],
  ].filter(Boolean)) {
    assert.ok(x.basket_path.startsWith("/#basket=1~"));
    assert.doesNotMatch(x.basket_path, /private|hakket|%| /);
    assert.deepEqual(
      readBasket(new URL(base + x.basket_path).hash),
      (x.parts || x.assignments).map((i) => ({
        id: i.item_id || i.id,
        count: i.packs,
      })),
    );
  }
  const requests = [];
  p.on("request", (r) => requests.push(r.url()));
  const modal = p.locator("dialog[open]");
  await p.goto(base + quote.best.basket_path);
  const expected = quote.best.total + quote.best.known_deposit;
  await modal.getByText("Ændring i kurven").waitFor();
  assert.ok(
    (await modal.locator(".summary").innerText()).includes(amount(expected)),
  );
  assert.equal(await p.evaluate(() => localStorage.getItem("ps-cart")), null);
  await p.screenshot({ path: "/tmp/ps2/handoff.png" });
  await modal.getByRole("button", { name: /Tilføj .* til min kurv/ }).click();
  await modal.waitFor({ state: "hidden" });
  assert.equal(new URL(p.url()).hash, "");
  assert.ok((await p.locator(".total").innerText()).includes(amount(expected)));
  assert.ok(
    requests.every(
      (url) => !url.includes("basket=") && !url.includes("private-"),
    ),
  );
  const expectedCart = Object.fromEntries(
    quote.best.assignments.map((x) => [x.id, x.packs]),
  );
  assert.deepEqual(
    await p.evaluate(() => JSON.parse(localStorage.getItem("ps-cart"))),
    expectedCart,
  );
  const mix = pack.plans[0];
  await p.goto(base + mix.basket_path);
  await modal.getByText("Ændring i kurven").waitFor();
  assert.ok(
    (await modal.locator(".summary").innerText()).includes(
      amount(mix.total + mix.deposit),
    ),
  );
  await modal.getByRole("button", { name: /Tilføj .* til min kurv/ }).click();
  await modal.waitFor({ state: "hidden" });
  assert.ok(
    (await p.locator(".total").innerText()).includes(
      amount(expected + mix.total + mix.deposit),
    ),
  );
  assert.deepEqual(errors, []);
  console.log(
    "API basket and mixed-pack links open a private preview and match checkout",
    expected,
    mix.total + mix.deposit,
  );
} finally {
  await browser.close();
}
