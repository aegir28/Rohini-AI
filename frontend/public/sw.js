/*
 * Agent Jenny service worker: keeps the app shell's static files (scripts, styles, fonts, brand images) and one
 * offline page so the app opens calmly without a connection.
 *
 * It NEVER caches: API calls, reports, case data, documents, pages (HTML is per person), anything cross-origin,
 * anything that is not a GET, and anything carrying credentials or an Authorization header. Caching is by
 * allow-list: a request is stored only if its path is on the list below.
 */
const VERSION = "v1";
const CACHE = `jenny-shell-${VERSION}`;
const OFFLINE_URL = "/offline";
const STATIC_PREFIXES = ["/_next/static/", "/brand/", "/landing/"];

function isCacheable(request, scope) {
  if (request.method !== "GET") return false;
  if (request.headers.has("authorization")) return false;
  if (request.credentials === "include") return false;
  const url = new URL(request.url);
  if (url.origin !== scope) return false;
  if (url.search) return false;
  return STATIC_PREFIXES.some((p) => url.pathname.startsWith(p));
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.add(new Request(OFFLINE_URL, { credentials: "omit" }))).then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  // Pages: always the network. Only when it is unreachable, show the offline page.
  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(() => caches.match(OFFLINE_URL)));
    return;
  }
  if (!isCacheable(request, self.location.origin)) return; // not ours: the browser handles it, nothing stored
  event.respondWith(
    caches.match(request).then(
      (hit) =>
        hit ||
        fetch(request).then((response) => {
          if (response.ok && response.type === "basic") {
            const copy = response.clone();
            caches.open(CACHE).then((cache) => cache.put(request, copy));
          }
          return response;
        }),
    ),
  );
});
