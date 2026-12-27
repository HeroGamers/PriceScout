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
    viewport: { width: 375, height: 815 },
    hasTouch: true,
  });
  const errors = [],
    server = [];
  p.on("pageerror", (err) => errors.push(err.message));
  p.on("request", (r) => {
    if (r.method() === "POST") server.push(r.url());
  });
  await skipImages(p);
  p.setDefaultTimeout(14000);
  await p.goto(base + "/?item=fotex-40065");
  const dialog = p.locator("dialog");
  await dialog.getByLabel("Gem vare").click();
  await dialog.getByText("Sæt prisønske").click();
  const input = dialog.getByLabel(/Prisønske i kr/);
  await input.fill("-7");
  await dialog.getByText("Gem pris").click();
  await dialog.getByRole("alert").waitFor();
  await input.fill("8,00");
  await dialog.getByText("Gem pris").click();
  await dialog.getByText("Prisønske · 8,00 kr.").waitFor();
  assert.equal(
    new URL(await dialog.getByLabel("Varelink").inputValue()).search,
    "?item=fotex-40065",
  );
  await dialog.getByRole("button", { name: "Luk", exact: true }).click();
  await p.getByRole("button", { name: "Gemte", exact: true }).click();
  const card = p.locator(".saved-list article");
  await card.getByText("Prisønske nået").waitFor();
  assert.match(await card.innerText(), /REMA 1000/);
  assert.match(await card.innerText(), /8,00 kr/);
  for (const width of [320, 375, 430, 810, 1440]) {
    await p.setViewportSize({ width, height: 830 });
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    );
    assert.ok(
      await card.evaluate((el) => el.clientWidth + 1 >= el.scrollWidth),
    );
    if (width === 375) await p.screenshot({ path: "/tmp/ps2/wish.png" });
  }
  const cheaper = card.getByRole("group", { name: "Kurv · REMA 1000" });
  await cheaper.getByLabel("Tilføj til kurv").click();
  assert.deepEqual(
    await p.evaluate(() => JSON.parse(localStorage.getItem("ps-cart"))),
    { "rema1000-213942": 1 },
  );
  await cheaper.getByLabel("Fjern én").click();
  await card.locator("a.choice").first().click();
  await p.waitForURL(/item=rema1000-213942/);
  await p.keyboard.press("Escape");
  await dialog.waitFor({ state: "hidden" });
  await p.reload();
  await p.waitForSelector("article");
  await p.getByRole("button", { name: "Gemte", exact: true }).click();
  await card.getByText("Prisønske nået").waitFor();
  await card.getByText("Prisønske · 8,00 kr.").click();
  await card.getByText("Fjern prisønske").click();
  assert.equal(await card.getByText("Prisønske nået").count(), 0);
  await card.getByLabel("Fjern fra gemte").click();
  await p.getByText(/Tryk på hjertet/).waitFor();
  const state = await p.evaluate(() =>
    ["ps-targets", "ps-bookmarks", "ps-saved"].map((k) =>
      JSON.parse(localStorage.getItem(k)),
    ),
  );
  assert.deepEqual(state, [{}, {}, []]);
  assert.deepEqual(errors, []);
  assert.deepEqual(server, []);
  console.log(
    "Price targets, same GTIN, persistence, limits, navigation and privacy passed",
  );
} finally {
  await browser.close();
}
