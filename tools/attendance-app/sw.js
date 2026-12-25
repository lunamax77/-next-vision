// 画面とスクリプトを同じ版で事前保存する。変更時は index.html / app.js と一緒に版を上げる。
const VERSION = "2.2.0";
const CACHE_NAME = "attendance-shell-v" + VERSION;
const inScope = (path) => new URL(path, self.registration.scope).href;
// 本番の index.html は HTTP に転送されるため、HTTPS のディレクトリURLを使う。
const HOME = inScope("./");
const APP = inScope("app.js?v=" + VERSION);
const CONFIG = inScope("config.js?v=" + VERSION);
const ASSETS = [
  inScope("manifest.json?v=3"), inScope("icon-192.png?v=2"),
  inScope("icon-192.png"), inScope("icon-512.png"), inScope("apple-touch-icon-v2.png"),
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    const fresh = (url) => new Request(url, { cache: "reload" });
    await cache.addAll([HOME, APP, CONFIG].map(fresh));
    // 配置中の版ずれを検出したら、稼働中のキャッシュは残して次の起動で再試行する。
    const html = await (await cache.match(HOME)).text();
    const js = await (await cache.match(APP)).text();
    if (!html.includes(`src="app.js?v=${VERSION}"`) || !js.includes(`const APP_VERSION = "${VERSION}"`)) {
      throw new Error("勤怠画面とスクリプトの版が一致しません");
    }
    // アイコン等の404でログイン画面の更新を止めない。
    await Promise.all(ASSETS.map((url) => cache.add(fresh(url)).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((k) => /^attendance-shell-v\d+(?:\.\d+){0,2}$/.test(k) && k !== CACHE_NAME)
      .map((k) => caches.delete(k)));
    await self.clients.claim();
  })());
});

// 起動時は配信中のHTMLを優先し、通信できない時だけ同じ版の保存データで起動。
// 版なしのJSは古いHTMLからの移行用。HTTPキャッシュを経由しない。
async function networkFirst(request, fallback) {
  try {
    const response = await fetch(request, { cache: "no-store" });
    if (response.status < 500) return response;
    return (await caches.match(fallback, { cacheName: CACHE_NAME })) || response;
  } catch (err) {
    const cached = await caches.match(fallback, { cacheName: CACHE_NAME });
    if (cached) return cached;
    throw err;
  }
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  const path = url.origin + url.pathname;
  if (req.mode === "navigate" && (path === HOME || path === inScope("index.html"))) {
    event.respondWith(networkFirst(path === HOME ? req : HOME + url.search, HOME));
  } else if (req.url === inScope("app.js")) {
    event.respondWith(networkFirst(req, APP));
  } else if (req.url === CONFIG || req.url === inScope("config.js")) {
    event.respondWith(networkFirst(req, CONFIG));
  } else if (req.url === APP || ASSETS.includes(req.url)) {
    event.respondWith(caches.match(req, { cacheName: CACHE_NAME }).then((hit) => hit || fetch(req)));
  }
  // API・管理画面など、それ以外のリクエストはブラウザに任せる。
});
