import { chromium } from "playwright";
import assert from "node:assert/strict";
import { replayDay } from "./test-local.mjs";
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const page = await browser.newPage({
    locale: "da-DK",
    viewport: { width: 1200, height: 815 },
    hasTouch: true,
  });
  page.setDefaultTimeout(20000);
  await replayDay(page);
  const external = [],
    requests = [],
    errors = [],
    headers = [];
  page.on("pageerror", (err) => errors.push(err.message));
  page.on("response", (response) =>
    headers.push(response.headerValue("set-cookie")),
  );
  page.on("console", (msg) => {
    if (/Content Security Policy/i.test(msg.text())) errors.push(msg.text());
  });
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (!["http:", "https:"].includes(url.protocol)) return route.continue();
    if (url.origin !== base) {
      external.push(url.href);
      return route.abort();
    }
    requests.push(url.href);
    if (url.pathname.startsWith("/api/v1/photos/"))
      return route.fulfill({ status: 204 });
    return route.continue();
  });
  const result = await page.goto(base + "/?q=Pepsi+Max");
  assert.equal(await result.headerValue("referrer-policy"), "no-referrer");
  assert.ok(
    (await result.headerValue("content-security-policy")).includes(
      "img-src 'self'",
    ),
  );
  await page.locator("article").first().waitFor();
  await page.waitForFunction(() =>
    document.querySelector('img[src^="/api/v1/photos/"]'),
  );
  const keys = () => page.evaluate(() => Object.keys(localStorage));
  assert.deepEqual(await keys(), []);
  const dialog = page.locator("dialog[open]");
  const open = () => page.getByRole("button", { name: /Stores ·/ }).click();
  await open();
  await dialog.getByText("Privacy and product images", { exact: true }).click();
  await dialog.getByLabel("Show product images").uncheck();
  assert.deepEqual(await keys(), ["ps-photos"]);
  await dialog.locator(".branches > summary").click();
  const input = dialog.getByLabel("Postcode or city");
  const api = async (place) =>
    (
      await page.request.get(
        base + "/api/v1/branches?place=" + encodeURIComponent(place),
      )
    ).json();
  for (const place of ["Århus", "Aarhus", "8000"]) {
    await input.fill(place);
    const d = await api(place);
    assert.ok(d.total > 0);
    assert.equal(await dialog.locator(".chain").count(), d.stores.length);
    assert.match(
      await dialog.locator(".branches [role=status]").innerText(),
      new RegExp("^" + d.total + " stores"),
    );
  }
  await dialog.locator(".chain summary").first().click();
  for (const width of [320, 375, 860, 1440, 375]) {
    await page.setViewportSize({ width, height: 815 });
    assert.ok(
      await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    );
  }
  if (process.env.PS_CAPTURE)
    await page.screenshot({ path: "/tmp/ps2/branches.png" });
  const data = await api("8000");
  const selected = () =>
    page.evaluate(() => JSON.parse(localStorage.getItem("ps-stores")).sort());
  await dialog.locator(".branches .solid").click();
  assert.deepEqual(await selected(), data.stores);
  await dialog.getByRole("button", { name: "Show products" }).click();
  assert.ok(
    !requests.some(
      (url) =>
        url.includes("8000") ||
        url.includes("Aarhus") ||
        url.includes("/branches?"),
    ),
  );
  assert.ok(
    !(await page.evaluate(() => JSON.stringify(localStorage).includes("8000"))),
  );
  const count = () => requests.filter((url) => url.includes("/photos/")).length;
  const before = count();
  await page.setViewportSize({ width: 1200, height: 815 });
  await page.reload();
  await page.locator("article").first().waitFor();
  assert.equal(count(), before);
  assert.deepEqual(await selected(), data.stores);
  await open();
  assert.equal(await input.inputValue(), "");
  await page.goto(base + "/docs");
  await page.locator(".swagger-ui .opblock").first().waitFor();
  assert.deepEqual(await page.context().cookies(), []);
  assert.ok((await Promise.all(headers)).every((v) => v === null));
  assert.deepEqual(errors, []);
  assert.deepEqual(external, []);
  console.log(
    "Cookie-free UI, local API docs, photo preference, private postcode filtering and chain selection passed",
  );
} finally {
  await browser.close();
}
