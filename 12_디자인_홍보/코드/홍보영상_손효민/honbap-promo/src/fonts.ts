import { continueRender, delayRender, staticFile } from "remotion";

// 앱(honbap-live/index.html)에 들어 있는 Pretendard 1.3.9 서브셋 (SIL OFL 1.1). 앱 화면 글꼴을 똑같이 쓴다.
export const APP_FONT = `"PretendardApp", "Malgun Gothic", sans-serif`;

const handle = delayRender("Pretendard 글꼴 불러오기");
Promise.all(
  [400, 500, 600, 700, 800].map((w) =>
    new FontFace("PretendardApp", `url(${staticFile(`fonts/Pretendard-${w}.woff2`)}) format("woff2")`, { weight: String(w) })
      .load()
      .then((f) => document.fonts.add(f)),
  ),
)
  .then(() => continueRender(handle))
  .catch((e) => {
    console.error(e);
    continueRender(handle);
  });
