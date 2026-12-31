// Observe only the public category results the shop loads for an anonymous visitor.
import { createRequire } from "node:module";
import { setTimeout as wait } from "node:timers/promises";
const { chromium } = createRequire(
  new URL("../../frontend/package.json", import.meta.url),
)("playwright");
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
try {
  const page = await browser.newPage({ locale: "da-DK" });
  let stopped = false;
  await page.route("**/*", (route) => {
    const req = route.request();
    if (
      ["image", "media", "font"].includes(req.resourceType()) ||
      /analytics|tagmanager|doubleclick|facebook|hotjar|adhese|datadoghq/.test(
        new URL(req.url()).hostname,
      )
    )
      return route.abort();
    return route.continue();
  });
  page.on("response", (r) => {
    if (
      /(^|\.)(bilkatogo\.dk|algolia\.net)$/.test(new URL(r.url()).hostname) &&
      [403, 429].includes(r.status())
    )
      stopped = true;
  });
  for (const path of JSON.parse(process.argv[2])) {
    if (stopped) break;
    const result = page
      .waitForResponse(
        async (r) => {
          if (
            !r.headers()["content-type"]?.includes("json") ||
            !new URL(r.url()).hostname.endsWith(".algolia.net")
          )
            return false;
          try {
            return !!(await r.json()).results?.[0]?.hits?.[0]?.storeData;
          } catch {
            return false;
          }
        },
        { timeout: 18000 },
      )
      .catch(() => null);
    const pageResponse = await page
      .goto("https://www.bilkatogo.dk/kategori/" + path + "/", {
        waitUntil: "domcontentloaded",
        timeout: 20000,
      })
      .catch(() => null);
    const response = await result;
    if (!pageResponse?.ok() || !response || stopped) break;
    const hits = (await response.json()).results[0].hits;
    console.log(
      JSON.stringify({
        path,
        hits: hits.map(
          ({
            objectID,
            name,
            brand,
            netcontent,
            storeData,
            cpOffer,
            infos,
            images,
          }) => ({
            objectID,
            name,
            brand,
            netcontent,
            storeData,
            cpOffer,
            // Keep the labelled fields for this product only. The same
            // response also includes descriptions and nutrition panels.
            infos: Array.isArray(infos)
              ? infos.filter((section) => section?.code === "product_details")
              : [],
            images: Array.isArray(images) ? images.slice(0, 1) : [],
          }),
        ),
      }),
    );
    await wait(5000);
  }
  if (stopped) process.exitCode = 2;
} finally {
  await browser.close();
}
