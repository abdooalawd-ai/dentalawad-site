/* Clinic admin service worker — caches the app shell so the installed PWA opens quickly/offline. */
const CACHE_NAME = 'clinic-admin-shell-v3';
const SHELL_URLS = [
  '/admin',
  '/admin/manifest.webmanifest',
  '/admin-assets/admin.css?v=20261224c',
  '/admin-assets/admin.js?v=20261224c',
  '/admin-assets/logo.png?v=20261224c',
  '/admin-assets/logo.png',
  '/admin-assets/favicon.svg',
  '/admin-assets/icon-192.png',
  '/admin-assets/icon-512.png',
  '/admin-assets/apple-touch-icon.png',
  '/admin-assets/fonts/plex-arabic-400.woff2',
  '/admin-assets/fonts/plex-arabic-500.woff2',
  '/admin-assets/fonts/plex-arabic-600.woff2',
  '/admin-assets/fonts/plex-arabic-700.woff2',
  '/admin-assets/fonts/plex-latin-400.woff2',
  '/admin-assets/fonts/plex-latin-500.woff2',
  '/admin-assets/fonts/plex-latin-600.woff2',
  '/admin-assets/fonts/plex-latin-700.woff2'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => Promise.allSettled(SHELL_URLS.map((url) => cache.add(url))))
      .catch(() => undefined)
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Admin page shell: network first, fallback to cached shell when offline.
  if (url.pathname === '/admin' || url.pathname === '/admin/') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put('/admin', copy)).catch(() => undefined);
          }
          return response;
        })
        .catch(() => caches.match('/admin').then((cached) => cached || new Response(
          '<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><body style="font-family:Tahoma,Arial,sans-serif;text-align:center;padding:48px 20px;color:#0A2927;background:#F3F6F4"><h1 style="font-size:20px">لا يوجد اتصال بالإنترنت</h1><p>افتح لوحة الإدارة مرة واحدة وأنت متصل بالإنترنت لتجهيز التطبيق للعمل دون اتصال.</p></body></html>',
          { headers: { 'Content-Type': 'text/html; charset=utf-8' } }
        )))
    );
    return;
  }

  // Static admin assets: serve from cache immediately, refresh in the background (stale-while-revalidate).
  if (url.pathname.startsWith('/admin-assets/')) {
    event.respondWith(
      caches.match(request).then((cached) => {
        const network = fetch(request).then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => undefined);
          }
          return response;
        }).catch(() => cached);
        return cached || network;
      })
    );
  }
  // API requests, PDFs, images and anything else always go to the network.
});
