/* Service worker: makes the site installable and usable offline.
 *
 * Strategy: NETWORK FIRST for everything on this site.
 *   online  -> fetch from the network (current data), and save a copy in the cache
 *   offline -> answer from the cache (the last data this device loaded)
 * The app shell (pages, CSS, JS, icons) is also pre-cached at install time so
 * the site opens offline even before every page has been visited.
 * Bump VERSION when the list of shell files changes.
 */
const VERSION = "jw-v7";
const SHELL = [
  "./", "index.html", "browse.html", "market.html",
  "css/style.css", "js/metrics.js", "js/common.js", "js/today.js", "js/browse.js", "js/market.js",
  "vendor/chart.umd.min.js", "manifest.webmanifest",
  "icons/icon-192.png", "icons/icon-512.png", "icons/icon-maskable-512.png",
  "fonts/inter-latin-wght-normal.woff2",
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  event.respondWith(networkFirst(req));
});

async function networkFirst(req) {
  const cache = await caches.open(VERSION);
  try {
    const res = await fetch(req, { cache: "no-cache" });
    if (res.ok) await cache.put(req, res.clone());
    return res;
  } catch (err) {
    const cached = await cache.match(req, { ignoreSearch: true }) ||
      (req.mode === "navigate" ? await cache.match("index.html") : undefined);
    if (!cached) throw err;
    // Tell the page this answer came from the offline copy (it shows a banner).
    const headers = new Headers(cached.headers);
    headers.set("X-From-SW-Cache", "1");
    return new Response(await cached.blob(), { status: cached.status, statusText: cached.statusText, headers });
  }
}
