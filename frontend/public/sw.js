const CACHE_NAME = "nf3-lenta-shell-v2";
const SHELL_ASSETS = [
  "/manifest.webmanifest",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
  );
  self.clients.claim();
});

// Кэшируем только статику (иконки/манифест) — HTML и API намеренно не кэшируем:
// страница мероприятия и лента должны быть всегда актуальны, не устаревшими.
// Полноценная офлайн-очередь загрузок — Фаза 4 по плану, не здесь.
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (!SHELL_ASSETS.includes(url.pathname)) return;

  event.respondWith(caches.match(event.request).then((cached) => cached || fetch(event.request)));
});
