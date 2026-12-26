// Service worker: network-first con ripiego in cache. cache: no-cache = si chiede sempre al server se il file è cambiato (304 se uguale): la cache del browser (10 minuti su GitHub Pages) non serve più una versione vecchia.
const SHELL = "tradingradar-v3", FILES = ["./", "index.html", "manifest.webmanifest", "icon.svg"];
self.addEventListener("install", e => { e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== SHELL && k.startsWith("tradingradar-v")).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  const isData = e.request.url.includes("/data/");
  const net = fetch(e.request, {cache: "no-cache"}).then(r => { if (r.ok && r.type === "basic") { const copy = r.clone(); caches.open(SHELL).then(c => c.put(e.request, copy)); } return r; });
  // pagina: se la rete tarda oltre 1,5 secondi si apre la copia salvata, quella nuova resta in cache per la volta dopo
  const lenta = !isData && e.request.mode === "navigate" ? new Promise((ok, no) => setTimeout(() => caches.match(e.request).then(r => r || caches.match("index.html")).then(r => r ? ok(r) : no(0)), 1500)) : null;
  if (lenta) e.waitUntil(net.catch(() => 0));
  e.respondWith((lenta ? Promise.any([net, lenta]) : net)
    .catch(() => caches.match(e.request).then(r => r || (isData ? new Response("{}", {headers: {"content-type": "application/json"}}) : caches.match("index.html")))));
});
// Notifiche: il testo arriva già decifrato dal browser. Un tocco apre l'app sul titolo.
self.addEventListener("push", e => {
  let d = {}; try { d = e.data.json() || {}; } catch (x) {}
  const s = (v, n, z) => typeof v === "string" && v ? v.slice(0, n) : z;
  const ico = ["stop", "target", "livello", "riepilogo", "su", "giu"].includes(d.i) ? "avviso-" + d.i + ".png" : "icon-192.png?v=2";
  e.waitUntil(self.registration.showNotification(s(d.t, 90, "TradingRadar"), {body: s(d.b, 900, "C'è un avviso nuovo."), icon: ico, badge: "badge.png", tag: s(d.g, 80, "avviso"), renotify: true, lang: "it", data: {k: s(d.k, 12, "")}}));
});
self.addEventListener("notificationclick", e => {
  e.notification.close(); const k = (e.notification.data || {}).k || "", v = /^[\^A-Z0-9.\-]{1,12}$/.test(k) ? k : "";
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(L => {
    const c = L.find(x => x.url.startsWith(self.registration.scope)); if (!c) return self.clients.openWindow("./" + (v ? "#apri=" + v : ""));
    if (v) c.postMessage({apri: v}); return c.focus(); }));
});
