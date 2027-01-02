// Only the shop's own anonymous category and public product-list responses.
import { createRequire } from "node:module";
import { setTimeout as wait } from "node:timers/promises";
const { chromium } = createRequire(
  new URL("../../frontend/package.json", import.meta.url),
)("playwright");
const paths = JSON.parse(process.argv[2]);
if (
  !Array.isArray(paths) ||
  paths.length > 20 ||
  paths.some((p) =>
    Array.isArray(p)
      ? !p.length || p.length > 36 || p.some((id) => !/^[0-9]{1,13}$/.test(id))
      : !/^[a-z0-9-]+(?:\/[a-z0-9-]+)*$/.test(p),
  )
)
  throw Error("Invalid BilkaToGo pages");
// An anonymous collector never needs the desktop session or its keyring.
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM,
  args: ["--password-store=basic"],
  env: {
    ...process.env,
    DBUS_SESSION_BUS_ADDRESS: "unix:path=/dev/null",
    GSETTINGS_BACKEND: "memory",
  },
});
try {
  const page = await browser.newPage({
    locale: "da-DK",
    serviceWorkers: "block",
  });
  let stopped = false;
  let retryAt = 0;
  const scripts = new Map();
  await page.route("**/*", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    if (
      stopped ||
      ["image", "media", "font"].includes(req.resourceType()) ||
      /analytics|tagmanager|doubleclick|facebook|hotjar|adhese|datadoghq/.test(
        url.hostname,
      )
    )
      return route.abort();
    // Routing disables Chromium's cache. Reuse the shop's JS bundles
    // across pages, never a search response.
    if (
      req.resourceType() === "script" &&
      url.origin === "https://www.bilkatogo.dk"
    ) {
      if (!scripts.has(req.url()))
        scripts.set(
          req.url(),
          route.fetch({ timeout: 18000 }).catch(() => null),
        );
      const response = await scripts.get(req.url());
      return response ? route.fulfill({ response }) : route.abort();
    }
    return route.continue();
  });
  page.on("response", (r) => {
    const retry = r.headers()["retry-after"];
    if (
      /(^|\.)(bilkatogo\.dk|algolia\.net|algolianet\.com)$/.test(
        new URL(r.url()).hostname,
      ) &&
      ([403, 429].includes(r.status()) || (r.status() >= 400 && retry))
    ) {
      stopped = true;
      const until = /^\d+$/.test(retry)
        ? Date.now() + Number(retry) * 1000
        : Date.parse(retry);
      if (Number.isFinite(until)) retryAt = Math.max(retryAt, until);
    }
  });
  for (const path of paths) {
    if (stopped) break;
    const ids = Array.isArray(path) ? new Set(path) : null;
    const url = ids ? "s?pl=id%20" + path.join(",") : "kategori/" + path + "/";
    const matches = (entry) =>
      ids
        ? entry.hits?.length &&
          entry.hits.every((hit) => ids.has(String(hit.objectID)))
        : !!entry.hits?.[0]?.storeData;
    const result = page
      .waitForResponse(
        async (r) => {
          if (
            !r.headers()["content-type"]?.includes("json") ||
            !/\.(algolia\.net|algolianet\.com)$/.test(new URL(r.url()).hostname)
          )
            return false;
          try {
            return (await r.json()).results?.some(matches);
          } catch {
            return false;
          }
        },
        { timeout: 18000 },
      )
      .catch(() => null);
    const pageResponse = await page
      .goto("https://www.bilkatogo.dk/" + url, {
        waitUntil: "domcontentloaded",
        timeout: 20000,
      })
      .catch(() => null);
    const response = await result;
    if (!pageResponse?.ok() || stopped || (!response && !ids)) break;
    // A public list can contain only discontinued items. Missing hits
    // supply no information and do not invalidate earlier stock checks.
    const hits = response
      ? (await response.json()).results.find(matches).hits
      : [];
    console.log(
      JSON.stringify({
        path,
        hits: hits.map((hit) => {
          const {
            objectID,
            name,
            brand,
            netcontent,
            storeData,
            cpOffer,
            images,
          } = hit;
          const infos = Array.isArray(hit.infos)
            ? hit.infos.filter((section) => section?.code === "product_details")
            : [];
          if (ids)
            return {
              objectID,
              infos,
              storeData: Object.fromEntries(
                Object.entries(storeData ?? {}).map(([id, s]) => [
                  id,
                  { inStock: s?.inStock },
                ]),
              ),
            };
          return {
            objectID,
            name,
            brand,
            netcontent,
            storeData,
            cpOffer,
            infos,
            images: Array.isArray(images) ? images.slice(0, 1) : [],
          };
        }),
      }),
    );
    await wait(5000);
  }
  if (stopped) {
    console.error(Math.ceil(retryAt / 1000));
    process.exitCode = 2;
  }
} finally {
  await browser.close();
}
