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
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(8000);
  const info = await (await p.request.get(base + "/api/v1/info")).json();
  assert.ok(info.catalogueETag);
  assert.equal(
    (
      await p.request.get(base + "/api/v1/catalog?compact=true", {
        headers: { "if-none-match": info.catalogueETag },
      })
    ).status(),
    304,
  );
  await skipImages(p);
  const code = "5741000123676";
  const lookups = [];
  await p.route("**/api/v1/checks", (route) => {
    lookups.push(route.request().postDataJSON());
    return route.fulfill({ json: { status: "unavailable", items: [] } });
  });
  let version = 1,
    loads = 0,
    checks = 0,
    broken = false;
  await p.clock.install({ time: new Date("2026-12-27T13:00:00Z") });
  await p.route("**/api/v1/info", (r) => {
    checks++;
    return r.fulfill({ json: { catalogueETag: '"v' + version + '"' } });
  });
  await p.route("**/api/v1/discoveries", (r) =>
    r.fulfill({ json: { items: [], stores: {} } }),
  );
  await p.route("**/api/v1/catalog?compact=true", (r) => {
    loads++;
    if (broken) return r.abort();
    const price = Math.min(version, 2) * 1000;
    const observed = version === 3 ? "2027-01-04" : "2026-12-27";
    return r.fulfill({
      headers: { etag: '"v' + version + '"' },
      json: {
        day: observed,
        stores: { rema1000: "REMA 1000" },
        dates: { rema1000: observed },
        areas: {},
        upcoming: [],
        items: [
          {
            id: "rema1000-test",
            name: "Testvare",
            store: "rema1000",
            codes: [code],
            price,
            qty: 500,
            unit: "g",
            sale: true,
            h: [["20261227", price]],
          },
        ],
      },
    });
  });
  await p.goto(base + "/?item=rema1000-test");
  const dialog = p.locator("dialog");
  await dialog.waitFor();
  await dialog.getByLabel("Tilføj til kurv").click();
  assert.match(await dialog.innerText(), /10,00 kr/);
  version = 2;
  await p.clock.fastForward(11 * 60000);
  const update = dialog.getByRole("button", { name: "Opdatér priser" });
  await update.waitFor();
  assert.equal(loads, 1);
  assert.equal(checks, 2);
  broken = true;
  await update.click();
  await dialog.getByText(/Tidligere priser vises/).waitFor();
  assert.match(await dialog.innerText(), /10,00 kr/);
  broken = false;
  await update.click();
  await update.waitFor({ state: "hidden" });
  assert.match(await dialog.innerText(), /20,00 kr/);
  assert.equal(loads, 3);
  assert.equal(new URL(p.url()).search, "?item=rema1000-test");
  await dialog.getByRole("button", { name: "Luk", exact: true }).click();
  await p.locator("nav button").last().click();
  await p.locator(".total").waitFor();
  assert.match(await p.locator(".total").innerText(), /20,00/);
  await p.clock.fastForward(11 * 60000);
  assert.equal(loads, 3);
  const day = 86400000;
  await p.clock.fastForward(3 * day);
  assert.match(await p.locator(".total").innerText(), /20,00/);
  await p.clock.fastForward(day);
  await p.getByText("Ældre pris", { exact: true }).waitFor();
  assert.equal(await p.locator(".total").count(), 0);
  await p.locator("nav button").first().click();
  await p.getByLabel("Søg efter varer").fill("Testvare");
  await p.locator("article a.product").first().click();
  const same = dialog.getByRole("button", { name: "Find samme stregkode" });
  await same.press("Enter");
  const check = p.getByRole("button", { name: "Tjek manglende butikker" });
  await check.waitFor();
  assert.deepEqual(lookups, []);
  await check.click();
  await p.getByText(/Kunne ikke hente priser/).waitFor();
  assert.equal(lookups.length, 1);
  assert.equal(lookups[0].code, code);
  assert.ok(lookups[0].stores.includes("rema1000"));
  await p.locator("nav button").last().click();
  await p.clock.fastForward(3 * day);
  await p.getByText("Ældre pris", { exact: true }).waitFor();
  await p.clock.fastForward(day);
  await p.getByText("Ingen aktuel pris", { exact: true }).waitFor();
  await p.getByText(/sidst blev tjekket for over 7 dage/).waitFor();
  assert.equal(loads, 3);
  version = 3;
  await p.clock.fastForward(11 * 60000);
  await p.getByRole("button", { name: "Opdatér priser" }).click();
  assert.match(await p.locator(".total").innerText(), /20,00/);
  assert.equal(loads, 4);
  assert.equal(lookups.length, 1);
  assert.deepEqual(errors, []);
  console.log(
    "A silent source ages out across midnight. A confirmed unchanged price restores the basket.",
  );
} finally {
  await browser.close();
}
