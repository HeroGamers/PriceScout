import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
const base = process.env.TEST_URL || "http://127.0.0.1:8765";
const p = await browser.newPage({
  viewport: { width: 320, height: 720 },
  hasTouch: true,
});
const errors = [];
p.on("pageerror", (e) => errors.push(e.message));
p.setDefaultTimeout(15000);
await skipImages(p);
try {
  let observations;
  if (base.startsWith("file:")) {
    await p.goto(base);
    await p.getByLabel("Søg efter varer").fill("5701205001582");
    await p
      .locator("article")
      .filter({ hasText: "REMA 1000" })
      .first()
      .locator("a.product")
      .click();
  } else {
    const endpoint = base + "/api/v1/community/prices?code=05701205001582";
    const snapshot = await p.request.get(endpoint);
    assert.ok(snapshot.ok());
    const data = await snapshot.json();
    assert.equal(data.licence, "ODbL 1.0");
    observations = data.observations;
    assert.ok(observations.length >= 16);
    assert.ok(
      observations.every((r) => r.code.padStart(14, "0") === "05701205001582"),
    );
    assert.equal(
      (
        await p.request.get(endpoint, {
          headers: { "If-None-Match": snapshot.headers().etag },
        })
      ).status(),
      304,
    );
    await p.goto(base + "/?item=rema1000-61505");
  }
  const panel = p.locator("dialog details.community");
  await panel.locator("summary").click();
  const list = panel.locator(".observation");
  assert.ok((await list.count()) >= 16);
  if (observations) {
    assert.equal(await list.count(), observations.length);
    assert.ok((await list.first().innerText()).includes(observations[0].store));
  }
  assert.match(await panel.innerText(), /Ulfborg/);
  assert.equal(await panel.locator("button").count(), 0);
  assert.equal(await panel.locator("a[href^='https://']").count(), 3);
  assert.ok(await panel.evaluate((el) => el.scrollWidth <= el.clientWidth + 1));
  assert.deepEqual(errors, []);
  console.log(
    "Community sightings, source attribution and mobile layout passed",
    await list.count(),
  );
} finally {
  await browser.close();
}
