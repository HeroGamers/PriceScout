import { skipImages } from "./test-local.mjs";
import {
  BinaryBitmap,
  HybridBinarizer,
  QRCodeReader,
  RGBLuminanceSource,
} from "@zxing/library";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const p = await browser.newPage({ viewport: { width: 1200, height: 910 } });
  p.setDefaultTimeout(16000);
  const errors = [];
  p.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  await skipImages(p);
  const info = await (await p.request.get(base + "/api/v1/info")).json();
  if (!info.shareOrigin)
    await p.route("**/api/v1/info", (r) =>
      r.fulfill({ json: { shareOrigin: "http://192.168.10.2:8767" } }),
    );
  const lan = info.shareOrigin || "http://192.168.10.2:8767";
  async function decode() {
    const canvas = p.locator("canvas[aria-label='QR-kode til PriceScout']");
    await p.waitForFunction(
      () => document.querySelector("canvas[aria-label]")?.height >= 200,
    );
    const { w, h, data } = await canvas.evaluate((c) => {
      const rgba = c
        .getContext("2d")
        .getImageData(0, 0, c.width, c.height).data;
      return {
        w: c.width,
        h: c.height,
        data: Array.from(rgba.filter((_, k) => k % 4 === 0)),
      };
    });
    const bitmap = new BinaryBitmap(
      new HybridBinarizer(
        new RGBLuminanceSource(Uint8ClampedArray.from(data), w, h),
      ),
    );
    return new QRCodeReader().decode(bitmap).getText();
  }
  const path = "/?item=rema1000-213942";
  await p.goto(base + path);
  const dialog = p.locator("dialog");
  await dialog.getByLabel("Vis QR-kode").click();
  assert.equal(await decode(), lan + path);
  assert.equal(await p.getByLabel("Varelink").inputValue(), lan + path);
  await p.screenshot({ path: "/tmp/ps2/qr.png" });
  await dialog.getByLabel("Luk", { exact: true }).click();
  await p.getByRole("button", { name: "DK", exact: true }).click();
  await p.getByText("Åbn PriceScout på telefonen").click();
  assert.equal(await decode(), lan + "/");
  assert.deepEqual(errors, []);
  // One desktop basket, including a checked purchase. The phone starts
  // with an unrelated checked item and one fewer bottle of Pepsi.
  await dialog.getByLabel("Luk", { exact: true }).click();
  await p.evaluate(() => {
    localStorage.setItem(
      "ps-cart",
      JSON.stringify({
        "rema1000-213942": 2,
        "fotex-40065": 1,
        "nemlig-5003525": 1,
      }),
    );
    localStorage.setItem("ps-done", JSON.stringify(["fotex-40065"]));
    localStorage.setItem("ps-draft", "private draft");
  });
  await p.reload();
  await p.waitForSelector("article");
  await p.locator("nav button").last().click();
  await p.getByLabel("Del kurv", { exact: true }).click();
  const url = await dialog.getByLabel("Kurvlink", { exact: true }).inputValue();
  const hash = "#basket=1~rema1000-213942,2~nemlig-5003525,1";
  assert.equal(url, lan + "/" + hash);
  assert.equal(await decode(), url);
  await p.screenshot({ path: "/tmp/ps2/cart-link.png" });

  const m = await browser.newPage({
    viewport: { width: 320, height: 740 },
    hasTouch: true,
  });
  m.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  m.setDefaultTimeout(16000);
  await skipImages(m);
  const requests = [];
  m.on("request", (r) => requests.push(r.url()));
  const initial = { "rema1000-213942": 1, "fotex-40065": 1 };
  await m.addInitScript((initial) => {
    if (!localStorage.getItem("ps-cart")) {
      localStorage.setItem("ps-cart", JSON.stringify(initial));
      localStorage.setItem("ps-done", JSON.stringify(["fotex-40065"]));
    }
  }, initial);
  const stored = () =>
    m.evaluate(() => JSON.parse(localStorage.getItem("ps-cart")));
  await m.goto(base + "/" + hash.replace("#basket=", "#kurv="));
  const md = m.locator("dialog[open]");
  const add = md.getByRole("button", { name: "Tilføj 2 varer til min kurv" });
  await add.waitFor();
  assert.match(await md.innerText(), /Pepsi Max/);
  assert.match(await md.innerText(), /Tilføjer 1 mere/);
  assert.deepEqual(await stored(), initial);
  await m.screenshot({ path: "/tmp/ps2/cart-preview.png" });
  assert.ok(await md.evaluate((el) => el.scrollWidth <= el.clientWidth));
  await add.click();
  const expected = { ...initial, "rema1000-213942": 2, "nemlig-5003525": 1 };
  assert.deepEqual(await stored(), expected);
  assert.equal(new URL(m.url()).hash, "");
  assert.equal(await m.locator("button.checked").count(), 1);
  await m.getByRole("button", { name: "Fortryd", exact: true }).click();
  assert.deepEqual(await stored(), initial);
  await m.goto(base + "/" + hash);
  await add.click();
  await m.goto(base + "/" + hash);
  await md.getByText("Der er ingen nye varer at tilføje.").waitFor();
  await md.getByLabel("Luk", { exact: true }).click();
  assert.deepEqual(await stored(), expected);
  await m.goto(base + "/#basket=1~constructor,7");
  await md.getByRole("alert").waitFor();
  assert.deepEqual(await stored(), expected);
  assert.ok(
    requests.every(
      (url) => !url.includes("basket=") && !url.includes("213942,2"),
    ),
  );
  assert.deepEqual(errors, []);
  console.log(
    "Home, product and open basket QR links decoded. Mobile consent, merge, undo, repeat, invalid link and privacy passed.",
  );
} finally {
  await browser.close();
}
