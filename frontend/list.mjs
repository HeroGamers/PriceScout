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
    viewport: { width: 360, height: 800 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  p.setDefaultTimeout(12000);
  await skipImages(p);
  await p.goto(base);
  await p.waitForSelector("article");
  await p.context().setOffline(true);
  await p.locator("nav button").last().click();
  const list = p.getByRole("region", { name: "Beregn fra liste" });
  const open = list.locator(".toggle");
  const field = list.getByLabel("Én vare pr. linje");
  const plans = list.getByLabel("Vælg indkøbsplan");
  const button = (name) => p.getByRole("button", { name, exact: true });
  await open.click();
  await button("Prøv en liste").click();
  await plans.waitFor();
  const text = await list.innerText();
  console.log(text.slice(0, 660));
  assert.match(text, /102,97 kr/);
  assert.match(text, /14,98 kr/);
  assert.match(text, /REMA 1000/);
  assert.match(text, /Løvbjerg/);
  assert.equal(await list.locator(".choice").count(), 3);
  for (const width of [320, 360, 412, 760, 820, 1280]) {
    await p.setViewportSize({ width, height: 900 });
    assert.equal(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
      true,
      "page " + width,
    );
    assert.equal(
      await list.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
      true,
      "list " + width,
    );
    if (width === 360 || width === 1280)
      await list.screenshot({ path: "/tmp/ps2/list" + width + ".png" });
  }
  await p.setViewportSize({ width: 360, height: 800 });
  await plans.selectOption({ label: "SPAR · 129,10 kr." });
  assert.match(await list.innerText(), /129,10 kr/);
  assert.match(await list.innerText(), /SPAR/);
  await list.locator(".choice-product").first().click();
  await p.locator("dialog").waitFor();
  assert.match(await p.locator("dialog").innerText(), /SPAR/);
  await button("Luk").click();
  await p.locator("dialog").waitFor({ state: "hidden" });
  await plans.selectOption({ index: 0 });
  await button("Skift minimælk").click();
  await list.getByLabel("Vælg vare til minimælk").selectOption({ index: 2 });
  assert.match(await list.innerText(), /Valgt vare/);
  await button("Beregn priser").click();
  await button("Tilføj listen til kurven").click();
  await p.locator(".total").waitFor();
  assert.match(await p.locator(".total").innerText(), /102,97 kr/);
  await button("Fortryd").click();
  assert.equal(await p.locator(".total").count(), 0);
  await open.click();
  await field.fill("2 l minimælk\n1 kg zzzzFindesIkke");
  await button("Beregn priser").click();
  await p.getByText("Listen mangler priser").waitFor();
  assert.equal(await button("Tilføj listen til kurven").count(), 0);
  await field.fill("8 dåser Monster Ultra White\nPepsi Max 1,5 l\n1 agurk");
  await button("Beregn priser").click();
  await list.locator(".headline").waitFor();
  assert.match(await list.innerText(), /11,00 kr. pant/);
  await button("Tilføj listen til kurven").click();
  assert.match(await p.locator(".total").innerText(), /11,00 kr/);
  await p.locator("nav button").first().click();
  const search = p.getByLabel("Søg efter varer");
  await search.fill("æg");
  await button("Pr. æg").click();
  const first = p.locator("article").first();
  assert.match(await first.innerText(), /kr.\/stk/);
  await search.fill("ris");
  assert.match(await first.innerText(), /ris/i);
  assert.doesNotMatch(await first.innerText(), /brød|yoghurt/i);
  assert.deepEqual(errors, []);
  console.log(
    "List parsing, shopping plans, selection, missing items, totals, units and undo work offline",
  );
} finally {
  await browser.close();
}
