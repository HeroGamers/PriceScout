import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const errors = [];
try {
  const p = await browser.newPage({
    viewport: { width: 390, height: 844 },
    hasTouch: true,
  });
  p.on("pageerror", (e) => {
    errors.push(e.message);
    console.log(e.message);
  });
  p.setDefaultTimeout(40000);
  await skipImages(p);
  const url = process.env.TEST_URL || "http://127.0.0.1:8765";
  if (url.startsWith("file:")) await p.context().setOffline(true);
  await p.goto(url);
  await p.waitForSelector("article");
  const button = (name) => p.getByRole("button", { name, exact: true }).first();
  const field = p.getByLabel("Søg efter varer");
  await button("Monster").click();
  await p.waitForSelector(".packs");
  assert.match(await p.locator(".packs").innerText(), /89,95/);
  await p.screenshot({ path: "/tmp/ps-monster.png" });
  await field.fill("hakket oksekød");
  await button("Kg / liter").click();
  await p
    .getByLabel("Fedt", { exact: true })
    .selectOption({ label: "Maks. 12 %" });
  console.log((await p.locator("article").allTextContents()).slice(0, 3));
  await field.fill("apargessnitter");
  await p.locator("article .product").first().click();
  await button("Alle").click();
  await p.locator("dialog").screenshot({ path: "/tmp/ps-detail.png" });
  await button("Luk").click();
  await field.fill("5740700987182");
  await button("Gem vare").click();
  await button("Tilføj til kurv").click();
  await p.locator("nav button").last().click();
  assert.match(await p.locator("main").innerText(), /I alt 7,00/);
  await p.locator(".compare-cart summary").click();
  // With one item, the cheapest split and the single-store plan coincide.
  const plans = p.locator("details.compare-cart .plan");
  assert.match(
    await plans.first().innerText(),
    /REMA 1000[\s\S]*6,00 kr.[\s\S]*7,00 kr./,
  );
  assert.equal(await plans.filter({ hasText: "REMA 1000" }).count(), 1);
  assert.ok((await plans.count()) > 1);
  await p.getByLabel("Historisk periode").selectOption({ label: "120 dage" });
  await p.reload();
  await p.waitForSelector("article");
  await button("Gemte").click();
  assert.match(await p.locator("article").first().innerText(), /Carlsberg/i);
  const checks = [];
  await p.route("**/api/v1/checks", async (route) => {
    checks.push(route.request().postDataJSON().code);
    await route.fulfill({
      json: { status: "no_match", items: [], coverage: {} },
    });
  });
  await button("Scan").click();
  await p
    .locator("dialog input[type=text], dialog input[inputmode]")
    .fill("7312040017683");
  await p.locator("dialog input[inputmode]").press("Enter");
  await p.waitForTimeout(500);
  console.log((await p.locator("body").innerText()).slice(0, 320), p.url());
  assert.match(await p.locator("main").innerText(), /absolut/i);
  console.log("manual passed");
  await button("Scan").click();
  // EAN-13, leading 5 selects LGGLLG.
  const left = [
    "0001101",
    "0011001",
    "0010011",
    "0111101",
    "0100011",
    "0110001",
    "0101111",
    "0111011",
    "0110111",
    "0001011",
  ];
  const invert = (s) => s.replace(/[01]/g, (d) => (d === "1" ? "0" : "1"));
  const bars =
    "101" +
    [..."740700"]
      .map((d, j) =>
        "LGGLLG"[j] === "L"
          ? left[d]
          : invert(left[d]).split("").reverse().join(""),
      )
      .join("") +
    "01010" +
    [..."987182"].map((d) => invert(left[d])).join("") +
    "101";
  const bits = Array.from(
    { length: 480 },
    (_, x) => bars[Math.floor((x - 48) / 4)] === "1",
  );
  const image = await p.evaluate((bits) => {
    const c = document.createElement("canvas");
    c.width = 480;
    c.height = 240;
    const ctx = c.getContext("2d");
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, 480, 240);
    ctx.fillStyle = "black";
    bits.forEach((v, x) => {
      if (v) ctx.fillRect(x, 20, 1, 200);
    });
    return c.toDataURL();
  }, bits);
  await p.locator("input[type=file]").setInputFiles({
    name: "code.png",
    mimeType: "image/png",
    buffer: Buffer.from(image.split(",")[1], "base64"),
  });
  await p.waitForFunction(
    () => document.querySelector("main input")?.value === "5740700987182",
  );
  if (!url.startsWith("file:")) {
    await p.getByRole("button", { name: "Scan igen" }).waitFor();
    await p.waitForFunction(
      () =>
        !document
          .querySelector(".lookup [role=status]")
          ?.textContent.includes("Tjekker"),
    );
    assert.deepEqual(checks, ["7312040017683", "5740700987182"]);
  }
  console.log("barcode image passed");
  await p.setViewportSize({ width: 1280, height: 840 });
  await button("Søg").click();
  await p.waitForTimeout(1000);
  await p.screenshot({ path: "/tmp/ps-desktop.png" });
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
