// Krikbuzz service worker: caches only the app shell and static files.
// It never touches /api (auth, chat, scores) or /ws; the offline scorecard is kept by the app itself.
const CACHE = "krikbuzz-shell-v1";
const SHELL = ["/", "/index.html", "/manifest.json", "/icon-192.png", "/icon-512.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const cacheable = (url, req) =>
  req.method === "GET" && url.origin === self.location.origin &&
  !url.pathname.startsWith("/api") && !url.pathname.startsWith("/ws") && !url.pathname.startsWith("/wds-hmr") &&
  !url.pathname.includes("hot-update");

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (!cacheable(url, e.request)) return; // network only, never cached
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        if (res.ok && res.type === "basic") {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request.mode === "navigate" ? "/index.html" : e.request, copy));
        }
        return res;
      })
      .catch(() => caches.match(e.request.mode === "navigate" ? "/index.html" : e.request)),
  );
});
