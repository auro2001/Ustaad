/* Ustaad service worker. Generated at build time from frontend/pwa/sw.template.js by the
 * `ustaadPwa` plugin in vite.config.ts, which fills in VERSION and PRECACHE.
 *
 * Strategy:
 *   - App shell (index, JS, CSS, fonts, icons, manifest): precached at install, served cache-first,
 *     so the app opens on a plant floor with no signal.
 *   - Page navigations: network-first, falling back to the cached shell when offline.
 *   - Other same-origin static files: cache-first, then network (and stored for next time).
 *   - Never cached: /api/*, /ws, /healthz (live data, auth and the voice stream always go to the
 *     server), and anything cross-origin.
 */
const VERSION = "__VERSION__";
const PRECACHE = __PRECACHE__;
const CACHE = `ustaad-${VERSION}`;
const SHELL = "/";

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((c) => c.addAll([SHELL, ...PRECACHE])),
  );
  // do not skipWaiting automatically: the page asks first, so a live voice session is not cut
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(keys.filter((k) => k.startsWith("ustaad-") && k !== CACHE).map((k) => caches.delete(k)));
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

function isLive(url) {
  return url.pathname.startsWith("/api/") || url.pathname === "/ws" || url.pathname === "/healthz";
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || isLive(url)) return; // straight to the network

  if (req.mode === "navigate") {
    event.respondWith(
      (async () => {
        try {
          const fresh = await fetch(req);
          if (fresh.ok) {
            const c = await caches.open(CACHE);
            c.put(SHELL, fresh.clone());
          }
          return fresh;
        } catch {
          return (await caches.match(SHELL)) || new Response("Offline", { status: 503, headers: { "Content-Type": "text/plain" } });
        }
      })(),
    );
    return;
  }

  event.respondWith(
    (async () => {
      const hit = await caches.match(req, { ignoreSearch: url.pathname.startsWith("/assets/") });
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok && res.type === "basic") {
        const c = await caches.open(CACHE);
        c.put(req, res.clone());
      }
      return res;
    })(),
  );
});
