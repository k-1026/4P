// 홍보영상용 앱 화면 찍기 (2026-12-02)
// 실제 앱(honbap-live/index.html)을 이 컴퓨터에서만 띄우고, 가게·일기·추천 결과는 지어낸 예시로 바꿔서 찍는다.
// 실제 사용자·이메일·키는 쓰지 않는다 (로그인 없이 띄움, 서버 API는 이 스크립트가 예시로 대신 답함).
// 결과: public/app/*.png + public/app/shots.json  (영상 Promo.tsx 가 읽음)
// 실행: node capture/capture.mjs
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const LIVE = path.resolve(ROOT, "../../honbap-live");
const OUT = path.join(ROOT, "public", "app");
const PORT = 8010; // 카카오 지도 키가 허용한 주소. 앱이 이 주소에선 API를 8770으로 보내므로 아래에서 같은 주소로 돌린다
const CDP_PORT = 9333;
const VW = 390, VH = 605, DPR = 2;
const CHROME = fs.readdirSync(path.join(ROOT, "node_modules/.remotion/chrome-headless-shell")).map((v) =>
  path.join(ROOT, "node_modules/.remotion/chrome-headless-shell", v, "win64/chrome-headless-shell-win64/chrome-headless-shell.exe")).find((p) => fs.existsSync(p));
const ONLY = process.argv[2] || "all"; // chat | map | diary | my | all
fs.mkdirSync(OUT, { recursive: true });

/* ---------------- 지어낸 가게 목록 (실제 가게 이름·주소·링크·사진을 쓰지 않는다) ---------------- */
const html0 = fs.readFileSync(path.join(LIVE, "index.html"), "utf8");
const lines = html0.split("\n");
const rIdx = lines.findIndex((l) => l.startsWith("const R = ["));
const REAL = JSON.parse(lines[rIdx].slice(lines[rIdx].indexOf("["), lines[rIdx].lastIndexOf("]") + 1));
const SUFFIX = {
  "국/탕/찌개류": ["국밥", "해장국", "찌개"], "국수/칼국수": ["칼국수", "국수"], "백반/한정식": ["백반", "밥상", "식당", "정식"],
  "김밥/만두/분식": ["분식", "김밥", "떡볶이"], 경양식: ["돈까스", "경양식"], "일식 회/초밥": ["초밥", "스시"], "베트남식 전문": ["쌀국수", "포"],
  "일식 면 요리": ["라멘", "우동"], 중국집: ["반점", "짬뽕"], "마라탕/훠궈": ["마라탕"], "냉면/밀면": ["냉면", "밀면"], 버거: ["버거"],
  "파스타/스테이크": ["파스타", "키친"], "토스트/샌드위치/샐러드": ["토스트", "샐러드"], "일식 카레/돈가스/덮밥": ["카레", "덮밥"],
};
const DISH = {
  "국/탕/찌개류": ["순대국밥", "돼지국밥"], "국수/칼국수": ["칼국수", "얼큰칼국수"], "백반/한정식": ["제육 정식", "김치찌개 백반"],
  "김밥/만두/분식": ["김밥", "떡볶이"], 경양식: ["돈까스", "치즈돈까스"], "일식 회/초밥": ["모둠초밥", "연어초밥"], "베트남식 전문": ["쌀국수", "분짜"],
  "일식 면 요리": ["돈코츠 라멘", "쇼유 라멘"], 중국집: ["짜장면", "짬뽕"], "마라탕/훠궈": ["마라탕", "마라샹궈"], "냉면/밀면": ["물냉면", "비빔냉면"],
  버거: ["치즈버거", "새우버거"], "파스타/스테이크": ["토마토 파스타", "크림 파스타"], "토스트/샌드위치/샐러드": ["햄치즈 토스트", "닭가슴살 샐러드"],
  "일식 카레/돈가스/덮밥": ["카레라이스", "규동"],
};
const PRE = ["골목", "소담", "온기", "햇살", "두레", "마루", "다온", "하루", "봄날", "달빛", "동네", "작은", "푸른", "정성", "밥심", "한입", "새벽", "고운", "모퉁이", "느린"];
const SPECIAL = [ // 영상에서 추천·일기로 나오는 가게 (cat, 이름, 대표 메뉴, 가격, 거리 m)
  ["국/탕/찌개류", "든든국밥", "순대국밥", 9000, 120],
  ["국수/칼국수", "얼큰 칼국수", "얼큰칼국수", 9500, 260],
  ["백반/한정식", "한그릇 백반", "제육 정식", 8500, 330],
  ["일식 면 요리", "소담 라멘", "돈코츠 라멘", 9000, 210],
];
const used = new Set();
const pool = [...REAL].sort((a, b) => a.dist - b.dist).slice(0, 140);
let n = 0;
const FAKE = pool.map((r, i) => {
  const sp = SPECIAL.find((s) => s[0] === r.cat && !used.has(s[1]));
  let name, dish, price = r.price, dist = r.dist;
  if (sp) { [, name, dish, price, dist] = sp; }
  else {
    const suf = SUFFIX[r.cat] || ["식당", "밥집"];
    do { name = `${PRE[n % PRE.length]} ${suf[Math.floor(n / PRE.length) % suf.length]}`; n++; } while (used.has(name));
    dish = (DISH[r.cat] || ["정식"])[i % 2];
  }
  used.add(name);
  const jit = (k) => ((Math.sin(i * 12.9898 + k) * 43758.5453) % 1) * 0.0004;
  return {
    ...r, id: 5000 + i, sid: "EX" + i, name, addr: "대구 중구 동성로 일대 (예시 가게)", link: "", menu: dish, price, dist,
    menus: [{ name: dish, price, unit: "1인분", side: false }], lat: r.lat + jit(1), lng: r.lng + jit(2),
    tags: sp ? ["1인분 가능", `혼밥 좋아요 ${[24, 11, 9, 15][SPECIAL.indexOf(sp)]}`, "1인석"] : r.tags, cnt: sp ? [24, 11, 9, 15][SPECIAL.indexOf(sp)] : r.cnt,
    seat: sp ? true : r.seat, kiosk: sp ? sp[1] === "소담 라멘" : r.kiosk, priceNote: "", basis: "예시", source: "예시", real: false,
  };
});
const ID = Object.fromEntries(SPECIAL.map((s) => [s[1], FAKE.find((f) => f.name === s[1]).id]));
console.log("fake stores", FAKE.length, ID);

// 앱 HTML: 가게 목록만 예시로 바꾸고, 예시 일기에 붙는 '예시' 표시는 영상에서 빼고, 서비스워커는 막는다
const PATCH = `<script>
window.__capReady=true;
</script>`;
const html1 = lines.map((l, i) => (i === rIdx ? "const R = " + JSON.stringify(FAKE) + ";" : l)).join("\n")
  .replaceAll("location.port==='8010'", "false") // API를 다른 서버(8770)가 아니라 이 스크립트 서버로
  .replace("의 실제 가게예요", "의 가게예요") // 영상의 가게는 지어낸 예시
  .replace("</body>", PATCH + "</body>");
if (html1.includes("localhost:8770'+p:p") && html1.includes("location.port==='8010'")) throw new Error("API 주소를 못 바꿈");

/* ---------------- 예시 추천 결과 (서버 대신 답함) ---------------- */
const RECO = {
  ok: true,
  final: [
    { id: ID["든든국밥"], head: "1순위: 든든국밥 (도보 약 2분, 9,000원) - 8.6점", notes: ["1인석이 있고 혼밥 좋아요가 많아요.", "쌀쌀한 날씨에 따뜻한 국물 요리예요."] },
    { id: ID["얼큰 칼국수"], head: "2순위: 얼큰 칼국수 (도보 약 4분, 9,500원) - 7.9점", notes: ["국물 요리라 쌀쌀한 날에 잘 맞아요.", "예산 1만원 안이에요."] },
    { id: ID["한그릇 백반"], head: "3순위: 한그릇 백반 (도보 약 5분, 8,500원) - 7.4점", notes: ["예산 안이고 음식이 빨리 나와요."] },
  ],
  log: [{ step: "⑥ 최종 추천", agent: "조율자", text: "오늘은 든든국밥을 추천해요. 2순위는 얼큰 칼국수예요." }],
  notes: ["1·2위 점수 차이가 0.70점이라, 조건이 바뀌면 순위가 바뀔 수 있어요."],
  crew: {
    provider: "제미나이",
    opinions: [
      { agent: "날씨", pick: "든든국밥", comment: "쌀쌀한 날엔 뜨끈한 국밥이지!" },
      { agent: "취향", pick: "든든국밥", comment: "좋아하는 국밥·탕이라 딱이에요." },
      { agent: "거리", pick: "든든국밥", comment: "걸어서 2분이면 도착!" },
      { agent: "혼밥", pick: "든든국밥", comment: "1인석이 있어서 혼자 앉기 편해요." },
      { agent: "가격", pick: "든든국밥", comment: "9,000원, 예산 딱 맞아!" },
      { agent: "메뉴", pick: "든든국밥", comment: "순대국밥 1인분이 있어요." },
    ],
    summary: "쌀쌀한 날, 가깝고 따뜻한 국밥집 위주로 골랐어요.",
  },
  verify: { decision: "approve", total: 8, passed: 8, checks: ["예산 안", "1km 안", "1인분 메뉴", "업종 맞음", "싫은 음식 빼기", "영업 중", "점수 순서", "중복 없음"].map((label) => ({ label, ok: true })) },
};
let recoDelay = 0;

/* ---------------- 이 컴퓨터에서만 쓰는 서버 ---------------- */
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json", ".png": "image/png", ".webp": "image/webp", ".svg": "image/svg+xml", ".css": "text/css" };
const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://x");
  const p = decodeURIComponent(url.pathname);
  if (p === "/api/recommend") {
    setTimeout(() => { res.writeHead(200, { "Content-Type": "application/json" }); res.end(JSON.stringify(RECO)); }, recoDelay);
    return;
  }
  if (p.startsWith("/__food/")) { res.writeHead(200, { "Content-Type": "image/jpeg" }); fs.createReadStream(path.join(HERE, "food", path.basename(p))).pipe(res); return; }
  if (p === "/api/auth-config") { res.writeHead(200, { "Content-Type": "text/plain" }); res.end("no login"); return; } // JSON이 아니면 앱이 '로그인 없는 미리보기'로 연다
  if (p.startsWith("/api/") || p === "/sw.js") { res.writeHead(404, { "Content-Type": "application/json" }); res.end('{"ok":false}'); return; }
  if (p === "/" || p === "/index.html") { res.writeHead(200, { "Content-Type": TYPES[".html"] }); res.end(html1); return; }
  const file = p === "/config.js" ? path.resolve(LIVE, "../config.js") : path.join(LIVE, p);
  if (!file.startsWith(path.resolve(LIVE, "..")) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" });
  fs.createReadStream(file).pipe(res);
});
await new Promise((ok) => server.listen(PORT, "127.0.0.1", ok));

/* ---------------- 크롬 (화면 없이) + CDP ---------------- */
const prof = fs.mkdtempSync(path.join(os.tmpdir(), "honbap-cap-"));
const chrome = spawn(CHROME, [`--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${prof}`, "--no-first-run", "--hide-scrollbars", "--mute-audio", "--lang=ko-KR", "--autoplay-policy=no-user-gesture-required", "about:blank"], { stdio: "ignore" });
let targets;
for (let t = 0; t < 50; t++) {
  try { targets = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`)).json(); if (targets.length) break; } catch { /* 아직 */ }
  await new Promise((r) => setTimeout(r, 200));
}
const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
await new Promise((ok) => (ws.onopen = ok));
let seq = 0;
const pending = new Map();
ws.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { const { ok, no } = pending.get(m.id); pending.delete(m.id); m.error ? no(new Error(JSON.stringify(m.error))) : ok(m.result); }
};
const send = (method, params = {}) => new Promise((ok, no) => { const id = ++seq; pending.set(id, { ok, no }); ws.send(JSON.stringify({ id, method, params })); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ev = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: `(async()=>{${expr}})()`, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error("page: " + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
  return r.result.value;
};

await send("Page.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: VW, height: VH, deviceScaleFactor: DPR, mobile: true });
await send("Emulation.setGeolocationOverride", { latitude: 35.8692, longitude: 128.5953, accuracy: 20 });
await send("Browser.grantPermissions", { origin: `http://localhost:${PORT}`, permissions: ["geolocation"] }).catch(() => {});
await send("Emulation.setTimezoneOverride", { timezoneId: "Asia/Seoul" }).catch(() => {});

// 페이지 안 도우미: 글자로 버튼 찾기, 위치 재기, 음식 사진(예시 그림) 만들기
const HELPERS = `
window.__vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'};
window.__find=(sel,text)=>{const a=[...document.querySelectorAll(sel)].filter(e=>__vis(e)&&(!text||e.textContent.replace(/\\s+/g,' ').trim().includes(text)));return a[a.length-1]||null};
window.__center=(e,y)=>{let s=e.parentElement;while(s&&!(s.scrollHeight>s.clientHeight+5&&/(auto|scroll)/.test(getComputedStyle(s).overflowY)))s=s.parentElement;if(s){const r=e.getBoundingClientRect();s.scrollTop+=r.top+r.height/2-y}};
window.__rect=e=>{const r=e.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2,r.left,r.top,r.width,r.height]};
window.__img=async(n)=>{const b=await (await fetch('/__food/'+n+'.jpg')).blob();return await new Promise(ok=>{const r=new FileReader();r.onload=()=>ok(r.result);r.readAsDataURL(b)})};
window.__food=(emo,c1,c2,w=480,h=600)=>{const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d');
  const gr=g.createLinearGradient(0,0,w,h);gr.addColorStop(0,c1);gr.addColorStop(1,c2);g.fillStyle=gr;g.fillRect(0,0,w,h);
  g.fillStyle='rgba(255,255,255,.18)';for(let i=0;i<7;i++){g.beginPath();g.arc((i*137)%w,(i*211)%h,40+i*9,0,7);g.fill()}
  g.fillStyle='rgba(0,0,0,.12)';g.beginPath();g.ellipse(w/2,h*.62,w*.36,h*.1,0,0,7);g.fill();
  g.font=Math.round(w*.5)+'px "Segoe UI Emoji","Apple Color Emoji",sans-serif';g.textAlign='center';g.textBaseline='middle';g.fillText(emo,w/2,h*.5);
  return c.toDataURL('image/jpeg',.82)};
`;
const manifest = fs.existsSync(path.join(OUT, "shots.json")) ? JSON.parse(fs.readFileSync(path.join(OUT, "shots.json"), "utf8")) : {};
const save = () => fs.writeFileSync(path.join(OUT, "shots.json"), JSON.stringify(manifest, null, 1));

async function load(state) {
  await send("Page.navigate", { url: `http://localhost:${PORT}/index.html` });
  await sleep(300);
  await ev(`localStorage.clear();sessionStorage.clear();${state ? `localStorage.setItem('honbap3',${JSON.stringify(JSON.stringify(state))});` : ""}return 1`);
  await send("Page.reload", { ignoreCache: true });
  for (let t = 0; t < 60; t++) { await sleep(200); if (await ev("return !!window.__capReady&&document.readyState==='complete'").catch(() => false)) break; }
  await ev(HELPERS + "return 1");
  await sleep(500);
}
// 찍기. tap: 이 화면에서 누를 곳 (CSS px). info: 그 밖에 영상이 쓸 위치
async function shot(name, tap, info) {
  const r = await send("Page.captureScreenshot", { format: "png" });
  fs.writeFileSync(path.join(OUT, name + ".png"), Buffer.from(r.data, "base64"));
  manifest[name] = { f: `app/${name}.png`, ...(tap ? { tap } : {}), ...(info || {}) };
  save();
  console.log("shot", name, tap ? tap.map(Math.round).join(",") : "");
}
// 글자로 찾아 위치를 재고, 찍은 다음 누른다
let BLOCK = "nearest"; // 챗봇은 아래 입력칸에 가려지지 않게 'center'
async function shotTap(name, sel, text, after = 450, info) {
  const r = await ev(`const e=__find(${JSON.stringify(sel)},${JSON.stringify(text)});if(!e)return null;BLOCK==='center'?__center(e,230):e.scrollIntoView({block:'nearest'});document.scrollingElement.scrollTop=0;document.querySelector('.phone').scrollTop=0;return __rect(e)`.replace(/BLOCK/g, JSON.stringify(BLOCK)));
  if (!r) throw new Error(`없음: ${sel} ${text} (${name})`);
  await sleep(BLOCK === "center" ? 450 : 120);
  if (BLOCK === "center") { await ev(`__center(__find(${JSON.stringify(sel)},${JSON.stringify(text)}),230);return 1`); await sleep(150); }
  const r2 = await ev(`return __rect(__find(${JSON.stringify(sel)},${JSON.stringify(text)}))`);
  await shot(name, r2.slice(0, 2), info);
  await ev(`__find(${JSON.stringify(sel)},${JSON.stringify(text)}).click();return 1`);
  await sleep(after);
}
// 스크롤하며 여러 장 (영상에서 한 장씩 넘기면 스크롤처럼 보인다)
async function scrollSeq(name, scroller, to, frames = 20, info) {
  const from = await ev(`return document.querySelector(${JSON.stringify(scroller)}).scrollTop`);
  const target = typeof to === "number" ? to : await ev(`const s=document.querySelector(${JSON.stringify(scroller)});${to}`);
  const files = [];
  for (let i = 0; i < frames; i++) {
    const y = from + ((target - from) * i) / (frames - 1);
    await ev(`document.querySelector(${JSON.stringify(scroller)}).scrollTop=${y};return 1`);
    await sleep(60);
    const r = await send("Page.captureScreenshot", { format: "png" });
    const f = `${name}_${String(i).padStart(2, "0")}.png`;
    fs.writeFileSync(path.join(OUT, f), Buffer.from(r.data, "base64"));
    files.push(`app/${f}`);
  }
  manifest[name] = { seq: files, ...(info || {}) };
  save();
  console.log("seq", name, from, "->", target);
}
const scrollerOf = `return (()=>{const a=[...document.querySelectorAll('*')].filter(e=>__vis(e)&&e.scrollHeight>e.clientHeight+5&&/(auto|scroll)/.test(getComputedStyle(e).overflowY));return a.map(e=>(e.id?'#'+e.id:'')+'.'+[...e.classList].join('.')+' '+e.scrollTop+'/'+(e.scrollHeight-e.clientHeight))})()`;

/* =============== 1. AI 추천 =============== */
if (ONLY === "all" || ONLY === "chat") {
  await load(null);
  BLOCK = "center";
  await ev("const d=document.createElement('div');d.id='capSpacer';d.style.height='300px';document.querySelector('#scroll').appendChild(d);return 1"); // 마지막 버튼도 입력칸 위로 올릴 수 있게 (영상용)
  console.log("scrollers", await ev(scrollerOf));
  await shotTap("c01", "#v-home .opt", "국밥·탕");
  await shotTap("c02", "#v-home button", "다음");
  await shotTap("c03", "#v-home button", "없어요");
  for (const [i, k] of ["자리", "거리", "가격", "취향", "날씨"].entries()) await shotTap(`c04_${i}`, "#v-home button.cw", k, 700);
  await shotTap("c05", "#v-home button", "이 순위로");
  await shotTap("c06", "#v-home .crewbtn", "한식");
  await shotTap("c07", "#v-home .crewbtn", "선택 완료");
  await shotTap("c08", "#v-home .crewbtn", "1만원 이하");
  recoDelay = 2200;
  await shotTap("c09", "#v-home .cta", "추천 시작", 500);
  await shotTap("c10", "#locYes", "허용", 700);
  BLOCK = "nearest";
  await ev("document.querySelector('#capSpacer')?.remove();return 1"); // 결과부터는 앱이 스스로 내려 준 위치 그대로
  await shot("c11");
  await sleep(2400);
  await shot("c12");
  console.log("scrollers", await ev(scrollerOf));
  // 자세히 보기 열기 → 밥톨이 한마디까지 내리기
  BLOCK = "center";
  await shotTap("c13", "#v-home .fmore summary", "자세히 보기", 400);
  BLOCK = "nearest";
  const SC = await ev(`const a=[...document.querySelectorAll('*')].filter(e=>__vis(e)&&e.scrollHeight>e.clientHeight+5&&/(auto|scroll)/.test(getComputedStyle(e).overflowY)&&e.contains(document.querySelector('#v-home')));const e=a[0];e.id=e.id||'capScroll';return '#'+e.id`);
  await scrollSeq("c14", SC, `const p=__find('#v-home .crewnote','밥톨이들의 한마디');return s.scrollTop+p.getBoundingClientRect().top-s.getBoundingClientRect().top-70`, 22);
  const ops = await ev(`const p=__find('#v-home .crewnote','밥톨이들의 한마디');return [...p.querySelectorAll('p')].map(x=>[x.textContent.slice(0,12),...__rect(x)])`);
  manifest.c14.ops = ops; save();
  // 맨 위 세 곳으로 다시 올리기
  await scrollSeq("c15", SC, `const p=__find('#v-home .crewfinal');return s.scrollTop+p.getBoundingClientRect().top-s.getBoundingClientRect().top-60`, 22);
  const picks = await ev(`return [...document.querySelectorAll('#v-home .crewfinal .fpick')].map(x=>__rect(x))`);
  manifest.c15.picks = picks; save();
  BLOCK = "nearest";
  await ev("document.querySelector('#capSpacer')?.remove();return 1");
}

/* =============== 2. 지도 =============== */
if (ONLY === "all" || ONLY === "map") {
  await load(null);
  await ev("go('map');return 1");
  await sleep(4500);
  console.log("map", await ev(`return {kakao:!!window.kakao, pills:[...document.querySelectorAll('#v-map .fb')].map(b=>b.textContent).slice(0,12)}`));
  await shotTap("m01", "#v-map .fb", "업종", 600);
  await shotTap("m02", "#v-map .fb.sub", "한식", 1800);
  await shot("m03");
}
/* =============== 3. 혼밥일기 쓰기 + 피드 =============== */
// 예시 혼밥러의 일기 (지어낸 글·이름. 사진은 이모지로 그린 그림)
const SEEDS = `[
 {id:'p1',rid:${ID["든든국밥"]},rate:5,ts:Date.now()-3600e3,text:'점심시간에도 1인석이 있어서 바로 앉았어요. 혼밥 성지!',points:['🪑 1인석 있음','⚡ 빨리 나옴'],
  imgs:[await __img('gukbap')],nick:'국밥러버',av:'🐻',lvl:4,likes:12,shares:2,cmts:[{nick:'점심탐험가',text:'저도 여기 1인석 좋았어요!'},{nick:'혼밥초보',text:'내일 가 봐야겠어요'},{nick:'밥친구',text:'국물 진짜 진하죠 👍'}]},
 {id:'p2',rid:${ID["소담 라멘"]},rate:4,ts:Date.now()-3*3600e3,text:'키오스크 주문이라 말 안 해도 돼서 좋아요',points:['🖥 키오스크','🤫 조용함'],
  imgs:[await __img('ramen')],nick:'점심탐험가',av:'🐰',lvl:3,likes:8,shares:0,cmts:[{nick:'국밥러버',text:'여기 차슈 맛있어요'}]},
 {id:'p3',rid:${ID["한그릇 백반"]},rate:4,ts:Date.now()-26*3600e3,text:'반찬이 계속 바뀌어서 매일 와도 좋아요',points:['🍚 양 넉넉','😊 사장님 친절'],
  imgs:[await __img('bento')],nick:'밥친구',av:'🦊',lvl:2,likes:5,shares:1,cmts:[]}
]`;
const PREP_DIARY = `SEED.push(...${SEEDS});const _ph=postHTML;postHTML=p=>_ph(p).replace('<span class="private">예시</span>','');return 1`;
if (ONLY === "all" || ONLY === "diary") {
  await load({ nick: "혼밥러", posts: [], saved: [], friends: [], visits: [] });
  await ev(PREP_DIARY);
  await ev("go('diary');return 1");
  await sleep(700);
  console.log("scrollers", await ev(scrollerOf));
  await shotTap("d01", ".writebox", "", 600);
  await shot("d02", await ev(`return __rect(document.querySelector('#wPlace')).slice(0,2)`));
  await ev(`const i=document.querySelector('#wPlace');i.value='든든';i.dispatchEvent(new Event('input',{bubbles:true}));return 1`);
  await sleep(200);
  await shotTap("d03", "#wHits .whit", "든든국밥", 300);
  await shotTap("d04", "#wStars button[data-s='4']", "", 300);
  await shotTap("d05", "#wPts .opt", "눈치 안 보임", 250);
  await shotTap("d06", "#wPts .opt", "1인석 있음", 300);
  await shot("d07");
  await scrollSeq("d08", "#sheetBody", `return s.scrollTop+document.querySelector('#wText').getBoundingClientRect().top-s.getBoundingClientRect().top-30`, 14);
  const REVIEW = "바 좌석이라 혼자 먹기 편했어요. 국물도 진해요!";
  for (const [k, cut] of [[0, 7], [1, 16], [2, REVIEW.length]]) {
    await ev(`const t=document.querySelector('#wText');t.value=${JSON.stringify(REVIEW)}.slice(0,${cut});t.dispatchEvent(new Event('input',{bubbles:true}));return 1`);
    await sleep(120);
    await shot(`d09_${k}`);
  }
  await scrollSeq("d10", "#sheetBody", `return s.scrollTop+document.querySelector('#wPh').getBoundingClientRect().top-s.getBoundingClientRect().top-60`, 14);
  await shot("d11", await ev(`return __rect(__find('.phbtns .opt','앨범에서')).slice(0,2)`));
  await ev(`const f=await (await fetch('/__food/mine.jpg')).blob();const dt=new DataTransfer();dt.items.add(new File([f],'lunch.jpg',{type:'image/jpeg'}));
    const i=document.querySelector('#wFile');i.files=dt.files;i.dispatchEvent(new Event('change',{bubbles:true}));return 1`);
  await sleep(1200);
  await shot("d12");
  await scrollSeq("d13", "#sheetBody", `return s.scrollTop+document.querySelector('#wVis').getBoundingClientRect().top-s.getBoundingClientRect().top-60`, 12);
  await shotTap("d14", "#wVis .opt", "이웃 공유", 350);
  await shotTap("d15", "#wVis .opt", "모두 공유", 350);
  await scrollSeq("d16", "#sheetBody", `return s.scrollHeight-s.clientHeight`, 12);
  await shotTap("d17", "#wSave", "일기 올리기", 350);
  await shot("d18");
  await sleep(1100);
  await shot("d19");
  console.log("after save", await ev(`return {lvup:!!document.querySelector('.lvup'),posts:S.posts.length}`));
  // 레벨업 창 닫고 피드
  await ev(`document.querySelector('.lvup')?.remove();closeSheet&&closeSheet();go('diary');return 1`);
  await sleep(600);
  await shot("f00");
  const SCD = "#scroll";
  await scrollSeq("f01", SCD, `const p=document.querySelector('.post[data-k="ex:p1"]');return s.scrollTop+p.getBoundingClientRect().top-s.getBoundingClientRect().top-8`, 18);
  await ev(`document.querySelector('.post[data-k="ex:p1"] [data-act="like"]').scrollIntoView({block:'nearest'});return 1`);
  await sleep(150);
  await shotTap("f02", `.post[data-k="ex:p1"] [data-act="like"]`, "", 400);
  await shotTap("f03", `.post[data-k="ex:p1"] [data-act="cmt"]`, "", 400);
  await scrollSeq("f04", SCD, `const p=document.querySelector('.post[data-k="ex:p1"] .cmt-in');return s.scrollTop+p.getBoundingClientRect().bottom-s.getBoundingClientRect().bottom+90`, 10);
  const CMT = "저도 내일 가 볼게요! 🙌";
  for (const [k, cut] of [[0, 4], [1, CMT.length]]) {
    await ev(`const i=document.querySelector('.post[data-k="ex:p1"] .cmt-in input');i.value=${JSON.stringify(CMT)}.slice(0,${cut});return 1`);
    await shot(`f05_${k}`);
  }
  await shotTap("f06", `.post[data-k="ex:p1"] [data-act="cmtsend"]`, "", 500);
  await shot("f07");
  await shotTap("f08", `.post[data-k="ex:p1"] [data-act="save"]`, "", 350);
  await shot("f09");
}

/* =============== 4. 마이: 레벨 1 → 10 =============== */
if (ONLY === "all" || ONLY === "my") {
  const LV_AT = [0, 1, 3, 6, 10, 15, 25, 45, 70, 100];
  const ids = FAKE.map((f) => f.id);
  for (let L = 1; L <= 10; L++) {
    const cnt = LV_AT[L - 1];
    const day = 864e5;
    const posts = Array.from({ length: cnt }, (_, i) => ({ id: "m" + i, ts: Date.now() - (cnt - i) * day, rid: i >= cnt - 3 ? [ID["한그릇 백반"], ID["소담 라멘"], ID["든든국밥"]][i - (cnt - 3)] : ids[(i * 3 + 10) % ids.length], rate: 4 + (i % 2), text: "혼자 먹기 편했어요. 다음에 또 올게요!", points: [], img: null, imgs: [], pub: true, vis: "all" }));
    await load({ nick: "혼밥러", posts, saved: [ID["소담 라멘"], ID["얼큰 칼국수"], ID["든든국밥"]], friends: ["ex:국밥러버", "ex:점심탐험가"], visits: [] });
    await ev(`const F=[await __img('bento'),await __img('ramen'),await __img('gukbap')];S.posts.slice(-3).forEach((p,i)=>{p.imgs=[F[i]];p.img=F[i]});go('my');renderMy();return 1`);
    await sleep(700);
    await shot(`my${String(L).padStart(2, "0")}`);
    if (L === 10) {
      await scrollSeq("my_sc1", "#scroll", `const p=document.querySelector('#myLevel');return s.scrollTop+p.getBoundingClientRect().top-s.getBoundingClientRect().top-12`, 18);
      await scrollSeq("my_sc2", "#scroll", `const p=[...document.querySelectorAll('#v-my .mc-h')].find(x=>x.textContent.includes('찜한'));return s.scrollTop+p.getBoundingClientRect().top-s.getBoundingClientRect().top-150`, 18);
    }
  }
}
console.log("done");
ws.close(); chrome.kill(); server.close();
process.exit(0);
