// 혼밥친구 서비스 워커: "홈 화면에 추가"가 뜨려면 최소한 이 파일이 있어야 한다.
// 화면(index.html)은 가게 수가 많아 자주 바뀌므로, 통째로 캐시해 두지 않고 그때그때 네트워크로 받는다.
// 대신 아이콘처럼 거의 안 바뀌는 파일만 짧게 캐시해 완전히 네트워크가 끊겼을 때도 설치한 모양은 뜨게 한다.
const CACHE = "honbap-shell-v2";   // 12-01 아이콘 캐릭터 키움
const SHELL = ["/icons/icon-192.png", "/icons/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((names) => Promise.all(names.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;   // 로그인·일기 저장 같은 POST는 손대지 않는다
  event.respondWith(
    fetch(event.request).catch(() => caches.match(event.request))
  );
});
