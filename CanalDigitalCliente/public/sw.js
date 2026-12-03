/* Service worker: guarda SOLO el armazon de la app para abrir sin red. Las llamadas al ESB (/esb/) nunca se cachean. */
const V = "micaja-v2", ARMAZON = ["./", "index.html", "css/app.css", "js/app.js", "js/api.js", "js/ui.js", "js/bitacora.js", "js/chat.js", "manifest.webmanifest", "img/icono-192.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(V).then(c => c.addAll(ARMAZON)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== V).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.pathname.includes("/esb/") || u.origin !== location.origin) return;
  e.respondWith(fetch(e.request).then(r => { const c = r.clone(); caches.open(V).then(x => x.put(e.request, c)); return r; }).catch(() => caches.match(e.request)));
});
