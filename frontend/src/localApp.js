import { readSnapshot } from "./snapshot.js";

const catalogue = "pricescout-public-dk-v1";
const slot = "/offline-prices";
export const supported = () =>
  window.isSecureContext && "serviceWorker" in navigator && "caches" in window;

export async function registerWorker() {
  const reg = await navigator.serviceWorker.register("/worker.js", {
    updateViaCache: "none",
  });
  const worker = reg.installing;
  if (worker && !reg.active) {
    await new Promise((resolve, reject) => {
      function changed() {
        if (worker.state === "activated") resolve();
        else if (worker.state === "redundant")
          reject(Error("Installation failed"));
        else return;
        worker.removeEventListener("statechange", changed);
      }
      worker.addEventListener("statechange", changed);
      changed();
    });
  }
  return navigator.serviceWorker.ready;
}

export const forgetPrices = () => caches.delete(catalogue);

async function checked(response, day, progress) {
  if (!response?.ok) throw Error("Catalogue unavailable");
  const parsed = await readSnapshot(response, day, progress);
  if (!parsed.data.items?.length || !parsed.data.stores || !parsed.data.day)
    throw Error("Empty catalogue");
  return parsed;
}

export async function prices(fetchCurrent, day, progress, keep, first) {
  try {
    const response = await fetchCurrent();
    const cacheable =
      keep &&
      response.headers.get("X-PriceScout-Catalogue") === "public" &&
      !/private|no-store/i.test(response.headers.get("Cache-Control") || "");
    const copy = cacheable ? response.clone() : null;
    const parsed = await checked(response, day, progress);
    // Replace the previous good copy only after the complete body has passed validation.
    let stored = false;
    if (copy) {
      try {
        await (await caches.open(catalogue)).put(slot, copy);
        stored = true;
      } catch {
        // Storage limits must never prevent online shopping.
      }
    }
    return {
      ...parsed,
      version: response.headers.get("etag") || "",
      stored,
      publicPrices: response.headers.get("X-PriceScout-Catalogue") === "public",
      offline: false,
    };
  } catch (error) {
    if (!keep || !first) throw error;
    const cached = await (await caches.open(catalogue)).match(slot);
    if (!cached) throw error;
    const parsed = await checked(cached, day, progress);
    return {
      ...parsed,
      version: cached.headers.get("etag") || "",
      stored: true,
      offline: true,
    };
  }
}
