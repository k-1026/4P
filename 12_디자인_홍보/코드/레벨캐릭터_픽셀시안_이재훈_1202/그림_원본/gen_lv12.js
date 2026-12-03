// Lv.1 삼각김밥 · Lv.2 김밥 (Claude가 직접 그림)  →  node gen_lv12.js  →  sprites_lv12.js
// sprites_low.js 다음에 불러와서 Lv.1·2를 덮어씀
const fs = require('fs');
const N = 48, OL = '#2a1a12';

function grid() {
  const g = Array.from({ length: N }, () => Array(N).fill(null));
  const inb = (x, y) => x >= 0 && x < N && y >= 0 && y < N;
  const d = {
    g,
    px(x, y, c) { x = Math.round(x); y = Math.round(y); if (inb(x, y)) g[y][x] = c; },
    get(x, y) { return inb(x, y) ? g[y][x] : null; },
    rect(x, y, w, h, c) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) d.px(i, j, c); },
    ell(cx, cy, rx, ry, c, test) {
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
        const a = (x + .5 - cx) / rx, b = (y + .5 - cy) / ry;
        if (a * a + b * b <= 1 && (!test || test(x, y, a, b))) g[y][x] = c;
      }
    },
    fill(test, c) { for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (test(x, y)) g[y][x] = typeof c === 'function' ? c(x, y) : c; },
    outline(c = OL) {
      const add = [];
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
        if (g[y][x]) continue;
        if (d.get(x, y - 1) || d.get(x, y + 1) || d.get(x - 1, y) || d.get(x + 1, y)) add.push([x, y]);
      }
      add.forEach(([x, y]) => g[y][x] = c);
    },
  };
  return d;
}
// 매번 같은 난수
const rnd = (a, b) => { const v = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return v - Math.floor(v); };

// 점 p와 선분 ab 사이 거리
function segDist(px, py, ax, ay, bx, by) {
  const vx = bx - ax, vy = by - ay, wx = px - ax, wy = py - ay;
  const t = Math.max(0, Math.min(1, (wx * vx + wy * vy) / (vx * vx + vy * vy)));
  const dx = px - (ax + vx * t), dy = py - (ay + vy * t);
  return Math.hypot(dx, dy);
}
// 둥근 삼각형: 안쪽 삼각형까지 거리 ≤ r
function roundTri(A, B, C, r) {
  const sign = (p, q, s) => (p[0] - s[0]) * (q[1] - s[1]) - (q[0] - s[0]) * (p[1] - s[1]);
  return (x, y) => {
    const P = [x + .5, y + .5];
    const d1 = sign(P, A, B), d2 = sign(P, B, C), d3 = sign(P, C, A);
    const inside = !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
    if (inside) return -1;
    return Math.min(segDist(P[0], P[1], ...A, ...B), segDist(P[0], P[1], ...B, ...C), segDist(P[0], P[1], ...C, ...A)) - r;
  };
}

/* ============ Lv.1 삼각김밥 ============ */
function onigiri() {
  const d = grid();
  const A = [24, 18], B = [15, 35.5], C = [33, 35.5], R = 6;
  const sd = roundTri(A, B, C, R);
  const IN = (x, y) => sd(x, y) <= 0;
  // 가장자리까지 거리(대략): 안쪽일수록 큼
  const depth = (x, y) => { for (let k = 1; k < 5; k++) { if (!IN(x - k, y) || !IN(x + k, y) || !IN(x, y - k) || !IN(x, y + k) || !IN(x - k, y - k) || !IN(x + k, y + k)) return k; } return 5; };

  // 밥: 왼쪽 위가 밝고 오른쪽 아래가 따뜻한 그늘
  d.fill(IN, (x, y) => {
    const k = depth(x, y), lx = (x - 24) / 14, ly = (y - 29) / 12, light = -lx * .6 - ly * .8;
    if (k <= 1 && (lx > .15 || ly > .45)) return '#d8ccb4';       // 오른쪽·아래 가장자리 진한 그늘
    if (k <= 2 && (lx > .25 || ly > .55)) return '#e7dcc8';
    if (light < -.55) return '#efe7d8';
    if (k <= 2 && lx < -.1 && ly < .3) return '#ffffff';             // 왼쪽 위 가장자리 빛
    return '#fbf8f1';
  });
  // 밥알 결: 작은 밥알 모양 (밝은 윗점 + 그늘 아랫점)
  for (let gy = 10; gy < 44; gy += 3) for (let gx = 6; gx < 42; gx += 3) {
    const x = gx + Math.floor(rnd(gx, gy) * 3), y = gy + Math.floor(rnd(gy, gx) * 3);
    if (!IN(x, y) || depth(x, y) < 2 || rnd(x, y) < .25) continue;
    const base = d.get(x, y); if (base === '#ffffff') continue;
    const dark = base === '#efe7d8' || base === '#e7dcc8' ? '#ddd1bb' : '#ebe3d3';
    if (rnd(y, x) < .5) { d.px(x, y, dark); d.px(x + 1, y, dark); d.px(x, y - 1, '#ffffff'); }
    else { d.px(x, y, dark); d.px(x, y + 1, dark); d.px(x - 1, y, '#ffffff'); }
  }
  // 반짝이는 윤기
  [[19, 22], [20, 22], [19, 23], [21, 21], [17, 26], [18, 25]].forEach(([x, y]) => d.px(x, y, '#ffffff'));

  // 김: 아래 가운데를 감싸는 띠 (밥 모양 안에서만)
  const NX0 = 18, NX1 = 29, NY = 31;
  d.fill((x, y) => IN(x, y) && x >= NX0 && x <= NX1 && y >= NY, (x, y) => {
    if (y === NY) return '#3c5446';                                   // 접힌 윗단 빛
    if (x === NX0 || x === NX0 + 1) return '#34493c';                 // 왼쪽 반사광
    if (x >= NX1 - 1) return '#121a15';                               // 오른쪽 그늘
    if ((x + y * 2) % 7 === 0) return '#26372c';                      // 김 결
    return '#1b261f';
  });
  // 김 위 반짝 (참기름 윤기)
  [[20, 33], [21, 32], [20, 34], [23, 36]].forEach(([x, y]) => d.px(x, y, '#5f7d68'));
  // 김 가장자리 그늘 (밥 위에 드리운 그림자)
  for (let y = NY; y < 44; y++) { if (IN(NX0 - 1, y)) d.px(NX0 - 1, y, '#e2d6c0'); }
  for (let x = NX0; x <= NX1; x++) if (IN(x, NY - 1) && d.get(x, NY - 1) !== '#ffffff') d.px(x, NY - 1, '#ece3d2');

  // 맨 위에 살짝 보이는 속 재료 (연어)
  d.ell(24, 14.6, 3, 1.8, '#f08a5d');
  d.px(22, 14, '#ffc7a8'); d.px(23, 13, '#ffc7a8'); d.px(25, 15, '#d9643a'); d.px(26, 14, '#d9643a'); d.px(24, 14, '#ffe2d0');
  d.outline();
  return d.g;
}

/* ============ Lv.2 김밥 ============ */
function kimbap() {
  const d = grid();
  // 접시 (소박한 흰 접시)
  d.ell(24, 36.5, 22, 7.5, '#e4ddd3');
  d.ell(24, 36, 20.5, 6.4, '#fbf9f5');
  d.ell(24, 37.2, 16, 4.2, '#f1ece4');             // 접시 가운데 살짝 그늘
  d.ell(24, 36, 20.5, 6.4, '#ffffff', (x, y, a, b) => b < -.75 && a < -.2);  // 접시 윗가장자리 빛

  // 김밥 한 조각: 옆면(김) + 윗면(단면)
  const slice = (cx, cy) => {
    const rx = 6.6, ry = 5.8;
    d.ell(cx, cy + 2.6, rx, ry, '#141c17');                           // 옆면 김
    d.ell(cx, cy + 2.6, rx, ry, '#2c3d32', (x, y, a, b) => a < -.55 && b > .1); // 옆면 반사광
    d.ell(cx, cy, rx, ry, '#1d2a22');                                 // 단면 바깥 김
    d.ell(cx, cy, rx, ry, '#3f5848', (x, y, a, b) => b < -.6 && a < .2);       // 김 윤기
    d.ell(cx, cy, rx - 1.5, ry - 1.4, '#fbf9f2');                     // 밥
    d.ell(cx, cy, rx - 1.5, ry - 1.4, '#ece5d6', (x, y, a, b) => a + b > .9);  // 밥 그늘 (오른쪽 아래)
    // 밥알·깨
    [[-4, -1], [3, -3], [-2, 3], [4, 1], [-3, -3], [1, 3]].forEach(([ox, oy], k) => {
      const x = cx + ox, y = cy + oy; if (d.get(x, y) === '#fbf9f2' || d.get(x, y) === '#ece5d6') d.px(x, y, k % 3 === 0 ? '#e8cf92' : '#e3dccb');
    });
    d.px(cx - 4, cy - 2, '#ffffff'); d.px(cx - 3, cy - 3, '#ffffff');
    // 속 재료 3×3 (2×2씩)
    const F = [
      [-3, -3, '#f5c518', '#ffe46b'],   // 단무지
      [-1, -3, '#ec7a2c', '#ffa65a'],   // 당근
      [1, -3, '#3f9a3a', '#6fcf5a'],    // 시금치
      [-3, -1, '#8a5a2b', '#b07a44'],   // 우엉
      [-1, -1, '#ffd34d', '#fff0a6'],   // 계란
      [1, -1, '#ef6f86', '#ffb0bd'],    // 햄
      [-3, 1, '#3f9a3a', '#6fcf5a'],    // 시금치
      [-1, 1, '#e8a86a', '#f6cf9e'],    // 어묵
      [1, 1, '#f5c518', '#ffe46b'],     // 단무지
    ];
    F.forEach(([ox, oy, c, hi]) => { d.rect(cx + ox, cy + oy, 2, 2, c); d.px(cx + ox, cy + oy, hi); });
  };
  // 뒷줄 3개 → 앞줄 2개
  [[12, 23], [24, 22], [36, 23]].forEach(([x, y]) => slice(x, y));
  // 앞줄 조각 아래 접시 그림자
  d.ell(18, 38.6, 7, 2.2, '#e6dfd4'); d.ell(30, 38.6, 7, 2.2, '#e6dfd4');
  [[18, 31], [30, 31]].forEach(([x, y]) => slice(x, y));
  // 곁들인 단무지 두 조각 (오른쪽 앞)
  const danmuji = (x, y) => { d.rect(x, y, 4, 2, '#f5c518'); d.px(x, y, '#ffe46b'); d.px(x + 1, y, '#ffe46b'); d.rect(x, y + 2, 4, 1, '#d9a410'); };
  danmuji(38, 36); danmuji(40, 38);
  // 깨 몇 알 (앞 조각 김 위)
  [[15, 27], [21, 26], [27, 27], [33, 26]].forEach(([x, y]) => d.px(x, y, '#e9d6a0'));
  d.outline();
  return d.g;
}

/* ============ 저장 ============ */
function pack(food, g) {
  const colors = [...new Set(g.flat().filter(Boolean))];
  const keys = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  const palette = {}, map = {};
  colors.forEach((c, i) => { palette[keys[i]] = c; map[c] = keys[i]; });
  const rows = g.map(r => r.map(c => c ? map[c] : '.').join(''));
  return { food, palette, rows };
}
const out = { 1: pack('삼각김밥', onigiri()), 2: pack('김밥', kimbap()) };
let js = '// gen_lv12.js가 만든 파일 (Lv.1 삼각김밥 · Lv.2 김밥). sprites_low.js 다음에 불러옴\nwindow.SPRITES = window.SPRITES || {};\n';
for (const k of [1, 2]) js += `window.SPRITES[${k}] = ${JSON.stringify(out[k], null, 1)};\n`;
fs.writeFileSync(__dirname + '/sprites_lv12.js', js);
console.log('sprites_lv12.js 저장');
if (process.argv[2] === 'show') for (const k of [1, 2]) console.log(out[k].rows.join('\n') + '\n');
