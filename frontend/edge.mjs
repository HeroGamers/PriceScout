// Emulate the tunnel on loopback. Never resolve or contact the public host.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { setTimeout as sleep } from "node:timers/promises";
const origin = "https://pricescout.example.org";
const local = "http://127.0.0.1:8766";
const server = spawn("../pricescout", ["origin", origin], { stdio: "inherit" });
const stopped = once(server, "exit");
let browser;
try {
  browser = await chromium.launch({
    executablePath:
      process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
    args: ["--no-sandbox"],
  });
  const page = await browser.newPage({ viewport: { width: 375, height: 850 } });
  const headers = {
    Host: new URL(origin).host,
    "CF-Connecting-IP": "192.0.2.10",
  };
  for (let i = 0; i < 40 && server.exitCode === null; i++) {
    if (
      await page.request
        .get(local + "/api/v1/info", { headers })
        .then((r) => r.ok())
        .catch(() => false)
    )
      break;
    await sleep(200);
  }
  assert.equal(server.exitCode, null);
  const loads = [];
  const failures = [];
  page.on("pageerror", (e) => failures.push(e.message));
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== origin || url.pathname.startsWith("/api/v1/photos/"))
      return route.abort();
    loads.push(url.pathname);
    const response = await page.request.get(local + url.pathname + url.search, {
      headers,
      maxRedirects: 0,
    });
    await route.fulfill({ response });
  });
  await page.goto(origin);
  await page.locator(".grid article").first().waitFor();
  assert.equal(
    loads.filter((path) => path.startsWith("/catalog/dk/")).length,
    1,
  );
  assert.ok(!loads.includes("/api/v1/catalog"));
  assert.deepEqual(failures, []);
  console.log(
    "Public origin loaded one immutable snapshot without the LAN export.",
  );
} finally {
  await browser?.close();
  server.kill();
  await stopped;
}
