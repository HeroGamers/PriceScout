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
  const page = await browser.newPage({
    viewport: { width: 320, height: 820 },
    hasTouch: true,
  });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.setDefaultTimeout(15500);
  await skipImages(page);
  async function api(path, body) {
    const url = base + "/api/v1/" + path;
    const response = body
      ? await page.request.post(url, { data: body })
      : await page.request.get(url);
    assert.ok(response.ok(), path + " " + response.status());
    return response.json();
  }
  async function size(width) {
    await page.setViewportSize({ width, height: 820 });
    assert.ok(
      await page.evaluate(
        () =>
          document.documentElement.scrollWidth <= window.innerWidth + 1 &&
          [
            ...document.querySelectorAll("dialog[open],details.packs[open]"),
          ].every((el) => el.scrollWidth <= el.clientWidth + 1),
      ),
      "overflow " + width,
    );
  }
  const path = "items/nemlig-5605602/packs?pieces=24&container=";
  const types = [
    ["can", "dåser"],
    ["bottle", "flasker"],
  ];
  const compare = async (type) => {
    const data = await api(path + type);
    const winner = data.plans[0];
    assert.ok(data.plans.length);
    for (const plan of data.plans)
      assert.ok(plan.parts.every((part) => part.container === type));
    assert.ok(winner.deposit > 0);
    assert.equal(winner.with_deposit, winner.total + winner.deposit);
    return winner;
  };
  await page.goto(base + "/?q=Pepsi+Max");
  const panel = page.locator("details.packs");
  await panel.locator("summary").click();
  const first = panel.locator(".option").first();
  for (const [type, label] of types) {
    const plan = await compare(type);
    const q = "24 " + label + " Pepsi Max 33 cl";
    const results = await api("search?q=" + encodeURIComponent(q));
    assert.ok(
      results.items.every((i) => i.container === type && i.pieces === 24),
    );
    assert.ok(results.items.length);
    const basket = await api("baskets/quote", {
      lines: [{ id: "soda", amount: 24, unit: type, query: "Pepsi Max" }],
      stores: ["spar", "nemlig"],
    });
    assert.ok(basket.best.basket_path);
    await panel.getByLabel("Emballage").selectOption(type);
    await first
      .getByText(money(plan.with_deposit) + " kr. inkl. pant", { exact: true })
      .waitFor();
    assert.ok((await first.innerText()).includes(money(plan.total)));
    for (const w of [320, 375, 780, 1280]) {
      await size(w);
      if (w === 320)
        await page.screenshot({ path: "/tmp/ps2/pack-" + type + ".png" });
    }
    await first.locator(".parts button").first().click();
    const dialog = page.locator("dialog[open]");
    await dialog.waitFor();
    await size(320);
    assert.ok(
      (await dialog.getByLabel("Varelink").inputValue()).includes(
        "item=" + plan.parts[0].item_id,
      ),
    );
    if (type === "bottle") {
      await dialog.getByText(/Pant beregnet/).waitFor();
      await page.screenshot({ path: "/tmp/ps2/bottle-price.png" });
    }
    await dialog.getByRole("button", { name: "Luk", exact: true }).click();
    await page.waitForURL(/\?q=Pepsi/);
    console.log(type, plan.store, plan.total, plan.with_deposit);
  }
  const search = page.getByLabel("Søg efter varer");
  await search.fill("24 dåser Pepsi Max 33 cl");
  await panel
    .locator("summary")
    .getByText(/330 ml · Dåse/)
    .waitFor();
  assert.equal(await panel.locator("#pack-type").count(), 0);
  await search.fill("24 flasker Pepsi Max 33 cl");
  await panel
    .locator("summary")
    .getByText(/330 ml · Flaske/)
    .waitFor();
  assert.equal(await panel.locator("#pack-type").count(), 0);
  for (const [id, note] of [
    ["fotex-72937", /24 stk\. i pakken · 7,92 l i alt/],
    ["bilkatogo-110466", /tjekket på butikkens billede/],
    ["bilkatogo-40085", /Pant for både kasse og flasker/],
    ["fotex-19737", /3 stk\. i pakken · 105 g i alt/],
    ["mxevent-pepsi-max-24x33cl-pant", /Bestil på forhånd/],
    ["bodyman-FP8765-4", /sælges uden dansk pant/],
    ["koebogspar-54511060353351", /vises\s+panten separat/],
    ["justmore-2847", /Mindstekøb på 24/],
    ["wolt-kobenhavn-19674d57c569bbccc997639e", /Tjek pant ved betaling/],
  ]) {
    await page.goto(base + "/?item=" + id);
    await page.locator("dialog[open]").waitFor();
    const text = await page
      .locator("dialog[open] .product-summary")
      .innerText();
    assert.match(text.replace(/\s+/g, " "), note);
    await size(320);
  }
  await page.evaluate(() =>
    localStorage.setItem("ps-fees", JSON.stringify({ spar: 500 })),
  );
  await page.goto(base + "/?q=24+d%C3%A5ser+Pepsi+Max+33+cl");
  await first.getByText("MENY", { exact: true }).waitFor();
  await panel.getByRole("button", { name: /^Vis alle/ }).click();
  const spar = panel.locator(".option").filter({ hasText: "SPAR" });
  await spar.first().waitFor();
  for (const option of await spar.all())
    assert.equal(
      await option
        .getByText("Heraf 5,00 kr. i tillæg", { exact: true })
        .count(),
      1,
    );
  assert.ok((await spar.first().innerText()).includes("98,00 kr. inkl. pant"));
  await size(320);
  assert.deepEqual(errors, []);
  console.log(
    "Public seller terms, packaging, deposits, cart, personal fees and product links passed",
  );
} finally {
  await browser.close();
}
