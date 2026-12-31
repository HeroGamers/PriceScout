import { chromium } from "playwright";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import assert from "node:assert/strict";
import { skipImages } from "./test-local.mjs";

// Exercise the worker without generating a real device notification.
const events = {};
const shown = [];
const opened = [];
const self = {
  release: "demo",
  shell: [],
  location: { origin: "https://prices.example" },
  clients: { openWindow: (url) => opened.push(url) },
  registration: {
    showNotification: (name, content) => shown.push([name, content]),
  },
  addEventListener: (event, fn) => (events[event] = fn),
};
runInNewContext(readFileSync("src/worker.js", "utf8"), { self, URL });
events.push({
  data: { json: () => ({ language: "da", q: "secret" }) },
  waitUntil() {},
});
assert.match(shown[0][1].body, /gemte/);
assert.ok(!JSON.stringify(shown).includes("secret"));
events.notificationclick({ notification: { close() {} }, waitUntil() {} });
assert.deepEqual(opened, ["https://prices.example/#saved"]);

const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  for (const width of [375, 1280]) {
    const page = await browser.newPage({
      viewport: { width, height: width === 375 ? 824 : 920 },
      colorScheme: width === 375 ? "light" : "dark",
    });
    const errors = [],
      writes = [];
    page.setDefaultTimeout(45000);
    page.on("pageerror", (error) => errors.push(error.message));
    await skipImages(page, width === 375 ? "da" : "en");
    await page.addInitScript(() => {
      localStorage.setItem(
        "ps-searchWatches",
        JSON.stringify([
          {
            q: "Pepsi Max",
            target: 1500,
            unit: "l",
            offers: false,
            member: false,
            size: "",
            flavour: "",
            fat: 0,
          },
        ]),
      );
      Object.defineProperty(window, "Notification", {
        value: {
          permission: "granted",
          requestPermission: async () => {
            window.requests = (window.requests || 0) + 1;
            return "granted";
          },
        },
      });
      const subscription = {
        unsubscribe: async () => {
          window.removed = true;
          return true;
        },
        toJSON: () => ({
          endpoint: "https://example.invalid",
          keys: { auth: "test", p256dh: "test" },
        }),
      };
      Object.defineProperty(window, "PushManager", { value: class {} });
      const registration = {
        active: true,
        pushManager: {
          subscribe: async ({ userVisibleOnly }) => {
            if (!userVisibleOnly) throw Error();
            return subscription;
          },
          getSubscription: async () => subscription,
        },
      };
      Object.defineProperty(navigator, "serviceWorker", {
        value: {
          register: async () => registration,
          ready: Promise.resolve(registration),
          getRegistration: async () => registration,
        },
      });
    });
    await page.route("**/api/v1/alerts", async (route) => {
      const req = route.request();
      if (req.method() === "GET")
        return route.fulfill({
          json: { available: true, key: "BA" + "A".repeat(85) },
        });
      writes.push({
        id: req.headers()["x-pricescout-token"],
        data: req.postDataJSON(),
      });
      return route.fulfill({
        json: { enabled: !!writes.at(-1).data.subscription },
      });
    });
    await page.goto(base + "/#saved");
    const box = page.locator("details.notifications");
    await box.locator("summary").focus();
    await page.keyboard.press("Enter");
    await box.locator(".solid").waitFor();
    assert.equal(await page.evaluate(() => window.requests), undefined);
    assert.equal(writes.length, 0);
    await box.locator(".solid").click();
    await box.locator(".pill").waitFor();
    assert.equal(await page.evaluate(() => window.requests), 1);
    assert.equal(writes.length, 1);
    assert.match(writes[0].id, /^[a-f0-9]{64}$/);
    assert.equal(writes[0].data.preferences.rules[0].q, "Pepsi Max");
    assert.deepEqual(Object.keys(writes[0].data.preferences).sort(), [
      "area",
      "channel",
      "language",
      "member",
      "rules",
      "stores",
      "targets",
    ]);
    assert.ok(
      await page.evaluate(() => document.body.scrollWidth <= innerWidth),
    );
    if (process.env.SHOTS)
      await page.screenshot({
        path: process.env.SHOTS + "/notifications-" + width + ".png",
      });
    await box.locator(".pill").first().click();
    await box.locator(".solid").waitFor();
    assert.equal(await page.evaluate(() => window.removed), true);
    assert.deepEqual(writes.at(-1), {
      id: writes[0].id,
      data: { enabled: false },
    });
    assert.equal(
      await page.evaluate(() => localStorage.getItem("ps-price-alerts")),
      null,
    );
    assert.deepEqual(errors, []);
    await page.close();
  }
  console.log(
    "Price notifications, permission, scoped payload, revocation and worker click passed",
  );
} finally {
  await browser.close();
}
