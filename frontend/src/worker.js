// The build supplies a versioned list of the current immutable assets.
const shellName = "pricescout-shell-" + self.release;
const files = new Set(self.shell);
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(shellName)
      .then((cache) =>
        cache.addAll(
          self.shell.map(
            (path) =>
              new Request(path, {
                credentials: "omit",
                cache: "reload",
                redirect: "error",
              }),
          ),
        ),
      ),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const name of await caches.keys()) {
        if (name.startsWith("pricescout-shell-") && name !== shellName)
          await caches.delete(name);
      }
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  // Never intercept API calls, user links, photos or private responses for storage.
  if (
    request.mode === "navigate" &&
    ["/", "/index.html"].includes(url.pathname)
  ) {
    event.respondWith(
      fetch(request).catch(async () =>
        (await caches.open(shellName)).match("/index.html"),
      ),
    );
  } else if (
    !url.search &&
    files.has(url.pathname) &&
    url.pathname !== "/index.html"
  ) {
    event.respondWith(
      (async () =>
        (await (await caches.open(shellName)).match(request)) ||
        fetch(request))(),
    );
  }
});
