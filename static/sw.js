/* HSC Borsa Analiz — PWA service worker (salt okunur analiz) */
const CACHE = 'hsc-v2';
const CORE = ['/', '/app/static/manifest.json', '/app/static/icon.svg'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(
    keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))
  )).then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  // Streamlit aktifken agdan al, kopunca cache'den sun (offline fallback).
  e.respondWith(
    fetch(e.request).then((res) => {
      if (!res.ok) return res;            // failed responses cache'lenmez
      const copy = res.clone();
      caches.open(CACHE).then((c) => c.put(e.request, copy));
      return res;
    }).catch(() => caches.match(e.request).then((r) => r || caches.match('/')))
  );
});
