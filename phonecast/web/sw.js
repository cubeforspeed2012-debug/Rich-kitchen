/* PhoneCast — сервис-воркер.
   Нужен ровно для одного: чтобы Android считал страницу приложением
   и дал повесить её на рабочий стол. Кэшируем только оболочку, и то
   по принципу «сначала сеть» — иначе после правок в коде телефон
   показывал бы старую версию. */

const CACHE = 'phonecast-shell-v1';
const SHELL = [
  '/',
  '/css/app.css',
  '/js/app.js',
  '/js/audio-engine.js',
  '/js/pcm-worklet.js',
  '/manifest.webmanifest',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== location.origin) return;
  // Телеметрия и сокеты должны идти мимо кэша всегда.
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/ws/')) return;

  event.respondWith(
    fetch(request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(request, copy)).catch(() => {});
        return response;
      })
      .catch(() => caches.match(request).then((hit) => hit || caches.match('/')))
  );
});
