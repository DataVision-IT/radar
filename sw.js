// Service worker: network-first con ripiego in cache. cache: no-cache = si chiede sempre al server se il file è cambiato (304 se uguale): la cache del browser (10 minuti su GitHub Pages) non serve più una versione vecchia.
const SHELL = "tradingradar-v3", FILES = ["./", "index.html", "manifest.webmanifest", "icon.svg"];
self.addEventListener("install", e => { e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== SHELL).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  const isData = e.request.url.includes("/data/");
  e.respondWith(fetch(e.request, {cache: "no-cache"}).then(r => { if (r.ok && r.type === "basic") { const copy = r.clone(); caches.open(SHELL).then(c => c.put(e.request, copy)); } return r; })
    .catch(() => caches.match(e.request).then(r => r || (isData ? new Response("{}", {headers: {"content-type": "application/json"}}) : caches.match("index.html")))));
});
