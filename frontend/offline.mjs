import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdtemp, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const context = await browser.newContext({
    viewport: { width: 375, height: 812 },
    hasTouch: true,
    acceptDownloads: true,
  });
  const p = await context.newPage();
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(16000);
  await skipImages(p);
  await p.goto(base + "/?q=5701234567899");
  await p.locator(".shelf summary").click();
  await p.getByLabel("Samlet pris i kr.").fill("11,25");
  await p.getByLabel("Varenavn").fill("Privat vare");
  await p.getByLabel("Butik på hyldeskiltet").selectOption("kvickly");
  await p.getByRole("button", { name: "Gem hyldepris", exact: true }).click();
  await p.locator(".shelf .observation").waitFor();
  await p.goto(base + "/?q=5740700987182");
  await p.waitForSelector("article");
  await p.getByRole("button", { name: "Gem vare" }).first().click();
  await p.getByRole("button", { name: "Tilføj til kurv" }).first().click();
  await p.getByRole("button", { name: "DK", exact: true }).click();
  await p.getByRole("button", { name: "Fysisk butik", exact: true }).click();
  const dlPromise = p.waitForEvent("download");
  await p
    .getByRole("button", { name: /Hent offlinekopi med min liste/ })
    .click();
  const dl = await dlPromise;
  const name = join(
    await mkdtemp(join(tmpdir(), "ps-offline-")),
    dl.suggestedFilename(),
  );
  await dl.saveAs(name);
  const html = await readFile(name, "utf8");
  assert.ok(html.includes("window.portablePrefs="));
  assert.ok(html.includes('lang="en"'));
  assert.ok(html.includes('"language":"da"'));
  assert.ok(!html.includes("__SNAPSHOT__"));
  await context.setOffline(true);
  await p.goto(pathToFileURL(name).href);
  await p.waitForSelector("article");
  assert.equal(await p.locator("html").getAttribute("lang"), "da");
  await p.getByRole("button", { name: "Gemte" }).click();
  await p.locator(".check-log summary").click();
  const entry = await p.locator(".check-log .observation").innerText();
  assert.match(entry, /Privat vare/);
  assert.match(entry, /Kvickly · 11,25 kr./);
  assert.match(await p.locator("article").first().innerText(), /Carlsberg/i);
  await p.locator("nav button").last().click();
  assert.match(await p.locator("main").innerText(), /I alt 7,00/);
  await p.getByRole("button", { name: "Købt", exact: true }).click();
  await p.reload();
  await p.waitForSelector("article");
  await p.locator("nav button").last().click();
  assert.equal(await p.locator("button.checked").count(), 1);
  await p.getByRole("button", { name: "DK", exact: true }).click();
  assert.equal(
    await p.locator("dialog .channel .chosen").innerText(),
    "Fysisk butik",
  );
  await p.getByRole("button", { name: "Luk", exact: true }).click();
  await p.locator(".locale select").selectOption("en");
  await p.reload();
  await p.waitForSelector("article");
  assert.equal(await p.locator("html").getAttribute("lang"), "en");
  assert.deepEqual(errors, []);
  console.log(
    "Personal offline copy passed including basket, ticked items, favourites and filters",
  );
} finally {
  await browser.close();
}
