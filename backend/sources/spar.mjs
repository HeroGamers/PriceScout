// SPARtid and Min Købmand build product cards in the browser. Read only the
// visible offers and their public product links, with no account or cart.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { setTimeout as wait } from "node:timers/promises";
const { chromium } = createRequire(
  new URL("../../frontend/package.json", import.meta.url),
)("playwright");
const branches = JSON.parse(
  readFileSync(
    new URL("../../shared/dk-click-collect.json", import.meta.url),
    "utf8",
  ),
);
const shops = JSON.parse(process.argv[3] || '["spar-risskov-web"]');
if (
  !Array.isArray(shops) ||
  shops.length > 5 ||
  shops.some(
    (key) =>
      !Object.hasOwn(branches, key) ||
      !/^[a-z-]+\.(spar|minkobmand)\.dk$/.test(branches[key].host),
  )
)
  throw Error("Unknown branch");
const paths = JSON.parse(process.argv[2]);
// A manual retry can skip already collected (department, branch) pairs.
let skip = Number(process.argv[4] ?? 0);
if (!Number.isSafeInteger(skip) || skip < 0 || skip > 90)
  throw new Error("Invalid page offset");
if (
  !Array.isArray(paths) ||
  paths.length > 18 ||
  paths.some((p) => !/^\/(?:produkter\/[a-z-]+(?:\/[a-z-]+)?)?$/.test(p))
)
  throw new Error("Invalid SPAR departments");
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "chromium",
});
const cache = new Map();
let denied = false;
try {
  const clients = new Map();
  async function visit(host) {
    if (clients.has(host)) return clients.get(host);
    const context = await browser.newContext({
      locale: "da-DK",
      serviceWorkers: "block",
    });
    const page = await context.newPage();
    page.on("response", (r) => {
      if (
        [403, 429].includes(r.status()) &&
        ["document", "fetch", "xhr", "script"].includes(
          r.request().resourceType(),
        )
      )
        denied = true;
    });
    await page.route("**/*", async (r) => {
      const req = r.request();
      const url = new URL(req.url());
      if (
        denied ||
        !["GET", "HEAD", "OPTIONS"].includes(req.method()) ||
        ["image", "media", "font"].includes(req.resourceType()) ||
        url.protocol !== "https:" ||
        /facebook|google|segment|hotjar|doubleclick|analytics|cookiebot/.test(
          url.hostname,
        )
      )
        return r.abort();
      if (req.resourceType() === "script" && url.hostname === host) {
        // Playwright routing turns off the browser cache. Reuse SPA bundles.
        if (!cache.has(req.url()))
          cache.set(
            req.url(),
            r.fetch({ timeout: 20000 }).catch(() => null),
          );
        const response = await cache.get(req.url());
        if (!response) return r.abort();
        if ([403, 429].includes(response.status())) denied = true;
        return r.fulfill({ response });
      }
      return r.continue();
    });
    clients.set(host, page);
    return page;
  }
  // Each branch asks for 100 seconds between page visits. Rotate across
  // the named shops sequentially, also spacing visits to different shops.
  const visited = new Map(),
    stopped = new Set();
  let next = 0;
  outer: for (const path of paths) {
    for (const shop of shops) {
      if (denied) break outer;
      if (stopped.has(shop)) continue;
      const { host, name } = branches[shop];
      if (path === "/" && host.endsWith(".minkobmand.dk")) continue;
      if (skip > 0) {
        skip--;
        continue;
      }
      await wait(
        Math.max(0, next - Date.now(), (visited.get(host) || 0) - Date.now()),
      );
      if (denied) break outer;
      const page = await visit(host);
      visited.set(host, Date.now() + 101000);
      next = Date.now() + 30000;
      try {
        const res = await page.goto("https://" + host + path, {
          waitUntil: "domcontentloaded",
          timeout: 30000,
        });
        if (!res?.ok() || denied || new URL(page.url()).hostname !== host) {
          stopped.add(shop);
          console.error(shop, "unexpected response", res?.status());
          continue;
        }
        await page
          .locator("app-product-card .buttons")
          .first()
          .waitFor({ state: "attached", timeout: 12000 });
        if (
          denied ||
          !(await page.title()).toLowerCase().includes(name.toLowerCase())
        ) {
          console.error(shop, "unexpected store", await page.title());
          stopped.add(shop);
          continue;
        }
        const rows = await page
          .locator("app-product-card")
          .evaluateAll((cards) =>
            cards.slice(0, 120).flatMap((c) => {
              const node = (s) => c.querySelector(s);
              const text = (s) =>
                (node(s)?.textContent || "").replace(/\s+/gu, " ").trim();
              const money = (s) => {
                const el = node(s);
                return el
                  ? [
                      el.firstChild?.textContent?.trim() || "",
                      text(s + " sup"),
                      el.textContent.trim(),
                    ]
                  : [];
              };
              if (
                !node(".buttons button:not(:disabled)") ||
                !text(".buttons").includes("Læg i kurv")
              )
                return [];
              return [
                {
                  name: text(".product-card-name"),
                  price: money(".product-card-price app-price"),
                  size: text(".product-card-summary"),
                  link: node('a[href^="/produkter/"]')?.getAttribute("href"),
                  image: node(
                    ".product-card-image-container img",
                  )?.getAttribute("src"),
                  limit: text("app-max-quantity .hidden"),
                  badge: text("app-savings b"),
                  deal: money("app-savings app-price"),
                },
              ];
            }),
          );
        if (rows.length && !denied)
          process.stdout.write(JSON.stringify({ shop, path, rows }) + "\n");
      } catch (error) {
        console.error("Could not read grocery shelf", shop, path, error.name);
        if (denied || error.name === "TimeoutError") stopped.add(shop);
      }
    }
  }
  if (denied) process.exitCode = 2;
} finally {
  await browser.close();
}
