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
    viewport: { width: 375, height: 844 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => {
    console.error(e.message);
    errors.push(e.message);
  });
  p.setDefaultTimeout(16000);
  await skipImages(p);
  await p.goto(base + "/?q=Monster");
  const pack = p.locator("details.packs");
  await pack.waitFor();
  const count = pack.getByLabel("Antal dåser");
  assert.equal(await count.inputValue(), "8");
  const eight = await (
    await p.request.get(base + "/api/v1/items/nemlig-5071552/packs?pieces=8")
  ).json();
  const ads = pack.locator(".adverts");
  if (eight.flyers_check_variant.length) {
    await ads.waitFor();
    assert.equal(
      await ads.locator("button").count(),
      eight.flyers_check_variant.length,
    );
    assert.ok(
      eight.plans.every((plan) =>
        plan.parts.every(
          (part) =>
            !eight.flyers_check_variant.some((i) => i.id === part.item_id),
        ),
      ),
    );
    assert.ok(
      (await ads.innerText()).includes(
        (eight.flyers_check_variant[0].price / 100)
          .toFixed(2)
          .replace(".", ","),
      ),
    );
    await p.screenshot({ path: "/tmp/ps2/pack-leads.png" });
    await ads.locator("button").first().click();
    const item = eight.flyers_check_variant[0];
    if (item.picturedVariant)
      await p
        .getByText("Avisen viser " + item.picturedVariant, { exact: false })
        .waitFor();
    await p
      .locator("dialog")
      .getByRole("button", { name: "Luk", exact: true })
      .click();
    await p.waitForURL(/\?q=Monster/);
    console.log(
      "Flyers separately matched",
      eight.flyers_check_variant.map((r) => [r.store, r.price, r.deposit]),
    );
  }
  await count.selectOption({ label: "9 dåser" });
  assert.equal(await ads.count(), 0);
  const offer = pack.locator(".option").first();
  await offer.getByText("1 løs").waitFor();
  const mix = await offer.innerText();
  console.log("mixed:", mix);
  const r = await p.request.get(
    base + "/api/v1/items/nemlig-5071552/packs?pieces=9",
  );
  assert.equal(r.status(), 200);
  const result = await r.json();
  const plan = result.plans[0];
  assert.equal(
    plan.parts.reduce((n, part) => n + part.packs * part.pieces_per_pack, 0),
    9,
  );
  assert.ok(mix.includes((plan.total / 100).toFixed(2).replace(".", ",")));
  for (const width of [320, 375, 430, 810, 1440]) {
    await p.setViewportSize({ width, height: 844 });
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
      "Page overflow " + width,
    );
    if (width === 375) await p.screenshot({ path: "/tmp/ps2/pack.png" });
  }
  await offer.locator("button.add").click();
  await p.getByText("Indkøbskurv").waitFor();
  assert.deepEqual(
    await p.evaluate(() => JSON.parse(localStorage.getItem("ps-cart"))),
    Object.fromEntries(plan.parts.map((part) => [part.item_id, part.packs])),
  );
  assert.match(await p.locator(".total").innerText(), /9,00/);
  await p.getByRole("button", { name: "Fortryd" }).click();
  assert.deepEqual(
    await p.evaluate(() => JSON.parse(localStorage.getItem("ps-cart"))),
    {},
  );
  await p.goto(base + "/?q=pepsi+max");
  await pack.locator("summary").click();
  await pack.getByLabel("Antal stk.").selectOption({ label: "24 stk." });
  assert.ok((await pack.innerText()).includes("24-pak"));
  await pack.getByLabel("Volumen pr. stk.").selectOption({ label: "1,5 l" });
  await pack.getByLabel("Antal stk.").selectOption({ label: "2 stk." });
  const pair = await pack.locator(".option").first().innerText();
  assert.match(pair, /2 løse/);
  assert.match(pair, /6,00 kr. pant/);
  await p.setViewportSize({ width: 360, height: 800 });
  await p.goto(base + "/?q=9+White+Monster");
  await p.getByText("Kombinationer", { exact: true }).waitFor();
  await pack.locator(".option").first().getByText("1 løs").waitFor();
  assert.equal(await count.inputValue(), "9");
  assert.match(await pack.locator(".option").first().innerText(), /8-pak/);
  await p.screenshot({ path: "/tmp/ps2/pack-nine.png" });
  await p.getByLabel("Søg efter varer").fill("8 x Monster Ultra Vice Guava");
  await pack.getByText(/Monster Ultra Vice Guava · 500 ml/).waitFor();
  assert.equal(await count.inputValue(), "8");
  assert.equal(await ads.count(), 0);
  await p.getByLabel("Søg efter varer").fill("8 flasker Pepsi Max");
  const volume = pack.getByLabel("Volumen pr. stk.");
  assert.deepEqual(await volume.locator("option").allTextContents(), [
    "1,5 l",
    "500 ml",
    "330 ml",
  ]);
  await volume.selectOption({ label: "500 ml" });
  assert.equal(await pack.getByLabel("Antal stk.").inputValue(), "8");
  console.log(
    "Drink count search, sizes, flavours and exact quantity fallback passed",
  );
  await p.goto(base + "/?vare=nemlig-5003525");
  const older = p.locator("dialog details.uncertain");
  await older.locator("summary").click();
  assert.match(await older.innerText(), /Madpris/);
  const history = await p.request.get(
    base + "/api/v1/items/nemlig-5003525/history?days=0",
  );
  const series = (await history.json()).series[0];
  assert.equal(
    series.older_assumed_size.length,
    await older.locator(".line").count(),
  );
  await p.goto(base + "/?vare=nemlig-5016248");
  await p.getByText("Vis alle år").click();
  assert.ok((await p.locator("dialog svg circle").count()) > 4);
  assert.deepEqual(errors, []);
  console.log("Mixed packs, exact quote, add, undo, Pepsi and archive passed");
} finally {
  await browser.close();
}
