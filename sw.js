// Seewetter – Service Worker
// App-Dateien: zuerst Netz (neue Versionen kommen sofort an), ohne Netz aus dem Cache.
// Bibliotheken und Küstenlinien von CDNs: zuerst Cache (ändern sich nicht, sparen Datenvolumen an Bord).
// Wetterdaten (Open-Meteo) und Kartenkacheln gehen unverändert ans Netz; den letzten Bericht hält die App selbst.
const VERSION = "seewetter-v2.5.1";
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./icon.svg", "./icon-180.png", "./icon-192.png", "./icon-512.png"];
const CDN = "seewetter-cdn";
const CDN_HOSTS = ["cdnjs.cloudflare.com", "cdn.jsdelivr.net"];
const NET_TIMEOUT_MS = 5000;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION && k !== CDN).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

async function networkFirst(req) {
  const cache = await caches.open(VERSION);
  try {
    const res = await Promise.race([
      fetch(req),
      new Promise((_, reject) => setTimeout(() => reject(new Error("timeout")), NET_TIMEOUT_MS)),
    ]);
    if (res.ok) cache.put(req, res.clone()).catch(() => undefined);
    return res;
  } catch {
    const hit = (await cache.match(req, { ignoreSearch: req.mode === "navigate" })) ||
      (req.mode === "navigate" ? await cache.match("./index.html") : undefined);
    if (hit) return hit;
    return new Response("offline", { status: 503, statusText: "offline" });
  }
}

async function cacheFirst(req) {
  const cache = await caches.open(CDN);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === "opaque") cache.put(req, res.clone()).catch(() => undefined);
  return res;
}

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  if (CDN_HOSTS.includes(url.hostname)) { e.respondWith(cacheFirst(e.request)); return; }
  if (url.origin === location.origin) e.respondWith(networkFirst(e.request));
});
