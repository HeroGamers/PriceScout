import { chromium } from "playwright";
import { skipImages } from "./test-local.mjs";
import assert from "node:assert/strict";
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
if (!["127.0.0.1", "localhost", "[::1]"].includes(new URL(base).hostname))
  throw new Error("Run the live basket test on an isolated local instance");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const errors = [];
const seen = [];
const button = (page, name) => page.getByRole("button", { name, exact: true });
const storage = (page, key) =>
  page.evaluate((k) => JSON.parse(localStorage.getItem("ps-" + k)), key);
const id = "rema1000-211240";
async function shopper(small, personal) {
  const page = await browser.newPage({
    viewport: { width: small ? 375 : 1280, height: small ? 824 : 920 },
    colorScheme: small ? "light" : "dark",
  });
  page.setDefaultTimeout(45000);
  await skipImages(page, small ? "da" : "en");
  await page.addInitScript((cart) => {
    if (!localStorage.getItem("ps-cart"))
      localStorage.setItem("ps-cart", JSON.stringify(cart));
  }, personal);
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => seen.push(request.url()));
  return page;
}
const current = (page, revision) =>
  page.waitForFunction(
    (rev) =>
      JSON.parse(localStorage.getItem("ps-live-basket"))?.revision === rev,
    revision,
  );
const shot = async (page, size) => {
  await page.evaluate(() => window.scrollTo(0, 0));
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  if (process.env.SHOTS)
    await page.screenshot({
      path: process.env.SHOTS + "/live-basket-" + size + ".png",
    });
};
try {
  const original = { [id]: 2 };
  const personal = { "fotex-40065": 1 };
  const owner = await shopper(false, original);
  const guest = await shopper(true, personal);
  await owner.goto(base);
  await owner.locator("nav button").last().click();
  await owner.getByText("Shop together", { exact: true }).focus();
  await owner.keyboard.press("Enter");
  await button(owner, "Start live basket").click();
  await current(owner, 1);
  const { token, owner: secret } = await storage(owner, "live-basket");
  assert.ok(token && secret && token !== secret);
  await shot(owner, "desktop");
  const link = await owner
    .getByLabel("Basket link", { exact: true })
    .inputValue();
  assert.ok(link === base + "/#live=" + token);
  const actions = [];
  guest.on("request", (r) => {
    if (r.url().endsWith("/baskets/live"))
      actions.push(r.postDataJSON().action);
  });
  await guest.goto(link);
  await button(guest, "Deltag i fælles kurv").waitFor();
  assert.equal(guest.url(), base + "/");
  assert.deepEqual(actions, []);
  await button(guest, "Deltag i fælles kurv").click();
  await current(guest, 1);
  assert.ok(!(await storage(guest, "live-basket")).owner);
  await shot(guest, "mobile");
  await button(guest, "Købt").click();
  await current(guest, 2);
  await button(owner, "Sync now").click();
  await current(owner, 2);
  assert.equal(
    await button(owner, "Bought").getAttribute("aria-pressed"),
    "true",
  );
  // Force competing offline edits to the same line.
  await guest.context().setOffline(true);
  await guest.locator(".line .step button").first().click();
  await owner.locator(".line .step button").last().click();
  await current(owner, 3);
  await guest.context().setOffline(false);
  await guest.getByText("Gennemgå ændringer", { exact: true }).waitFor();
  await guest.reload();
  await guest.locator("nav button").last().click();
  await guest.getByRole("button", { name: /^Fælles · 3/ }).click();
  await guest.getByText("Synkroniseret", { exact: true }).waitFor();
  assert.deepEqual(await storage(guest, "cart"), personal);
  assert.deepEqual(await storage(owner, "cart"), original);
  assert.equal((await storage(guest, "live-basket")).pending[id].count, 3);
  owner.once("dialog", (dialog) => dialog.accept());
  await button(owner, "Stop sharing").click();
  await owner.getByText("Shop together", { exact: true }).waitFor();
  await button(guest, "Tilbage til min kurv").click();
  await guest.getByText("Køb ind sammen", { exact: true }).waitFor();
  assert.equal(await storage(guest, "live-basket"), null);
  assert.equal(await storage(owner, "live-basket"), null);
  assert.deepEqual(await storage(guest, "cart"), personal);
  assert.deepEqual(await storage(owner, "cart"), original);
  assert.ok(seen.every((url) => !url.includes(token) && !url.includes(secret)));
  assert.deepEqual(errors, []);
  console.log(
    "Live baskets: opt-in, sync, conflict recovery, stop sharing and personal baskets passed",
  );
} finally {
  await browser.close();
}
