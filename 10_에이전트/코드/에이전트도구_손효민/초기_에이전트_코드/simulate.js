// 에이전트 상의 시뮬레이션
// - 거리 담당: 실제 코드 (distance_agent.js, nearby20.js)
// - 날씨 / 취향기록 / 혼밥편의 / 예산 / 조율자: 시뮬레이션용 가짜 규칙 (실제 데이터 아님)
//
// 실행:
//   node simulate.js scenario            가상 상황(A~E)을 그대로 넣어 돌린다 (네트워크 안 씀)
//   node simulate.js scenario-table      위와 같지만 거리 점수를 처음 점수표로 (비교용)
//   node simulate.js scenario-urgent     위와 같지만 "시간이 없어요" (거리 점수 1분마다 2점)
//   node simulate.js daegu               228기념중앙공원 기준 카카오 실제 가게로 돌린다
//                                        (환경변수 KAKAO_REST_KEY 필요, 걷는 길은 OSM)
const DA = require('./distance_agent.js');
const NB = require('./nearby20.js');

const WEIGHTS = { solo: 0.35, distance: 0.20, budget: 0.20, taste: 0.15, weather: 0.10 };
const CONTEXT = { temp_c: 4, delta_c: -6, likes: '국밥', yesterday: '라면', budget: 10000, urgent: false };

const say = (who, msg) => console.log(`${who}: ${msg}`);
const line = t => console.log(`\n${'─'.repeat(8)} ${t} ${'─'.repeat(8)}`);
const r1 = x => Math.round(x * 10) / 10;
const eun = w => DA.josa(w, '은', '는'), ga = w => DA.josa(w, '이', '가'), reul = w => DA.josa(w, '을', '를');

// ---------------- 가짜 담당들 (규칙만 흉내) ----------------
const weatherAgent = {
  speak: ctx => `${ctx.temp_c}도이고 어제보다 ${Math.abs(ctx.delta_c)}도 낮아요. 따뜻한 국물을 추천합니다.`,
  score: s => s.soup == null ? 5 : (s.soup ? 10 : 5)
};
const tasteAgent = {
  speak: ctx => `${ctx.likes}을 좋아하고, 어제 ${ctx.yesterday}을 드셨어요. 면은 후순위로 할게요.`,
  score: (s, ctx) => s.menu === ctx.likes ? 10 : s.noodle ? 2 : 5
};
const soloAgent = {
  check: s => s.single == null ? { pass: true, note: '1인분 주문 여부 확인하지 못함' }
    : s.single ? { pass: true, note: s.seat ? `${s.seat}, 1인분 확인` : '1인분 확인, 좌석 알 수 없음' }
    : { pass: false, note: '"2인분부터" 확인' },
  score: s => s.single == null ? 5 : s.seat ? 10 : 5
};
const budgetAgent = {
  check: (s, ctx) => s.price == null ? { pass: true, note: '가격 확인하지 못함' }
    : s.price <= ctx.budget ? { pass: true, note: `${s.price.toLocaleString()}원` }
    : { pass: false, note: `${s.price.toLocaleString()}원 (예산 초과)` },
  score: s => s.price == null ? 5 : s.price <= 8000 ? 10 : 5
};

// ---------------- 상의 진행 ----------------
async function run({ title, origin, fetchWithin, fetchRoute, info, pickFive, fixedTable = false, urgent = false }) {
  console.log(`\n████ ${title} ████`);
  console.log(`상황: ${urgent ? '"시간이 없어요" / ' : ''}11월 점심, ${CONTEXT.temp_c}도(어제보다 ${Math.abs(CONTEXT.delta_c)}도 낮음), ${CONTEXT.likes} 좋아함, 어제 ${CONTEXT.yesterday}, 예산 ${CONTEXT.budget.toLocaleString()}원`);

  // 🚶 거리 담당 (실제 코드) - 가장 먼저 말한다
  line('🚶 거리 담당 (첫 발언, 실제 코드)');
  const { places, search } = await NB.findNearest({ origin, fetchWithin, filter: NB.isEligiblePlace });
  const report = DA.buildReport(places, origin, { radius_m: search.radius_m, truncated: false, urgent });
  report.search = search;
  report.warnings.push(...NB.searchWarnings(search));
  await DA.refineWithRoutes(report, { fetchRoute, topN: places.length });
  if (fixedTable) {   // 비교용: 처음 가상 상황의 점수표 (5분 이내 10, 6~10분 5, 11~15분 2, 16분 이상 0)
    for (const c of report.candidates) c.distance_score = DA.distanceScore(c.walk_min, 'normal');
  }
  report.opening_message = NB.openingMessage(report);
  say('🚶 거리', report.opening_message.replace('🚶 ', ''));
  const rc = report.route_check;
  console.log(`   (걷는 길 확인 ${rc.refined}/${rc.requested}곳, ${r1(rc.took_ms / 1000)}초${rc.skipped ? `, 건너뜀 ${rc.skipped}곳` : ''}${rc.failed ? `, 실패 ${rc.failed}곳` : ''})`);
  for (const w of report.warnings) console.log(`   ⚠️ ${w}`);
  if (search.excluded_by_category.length) console.log(`   제외한 업종 ${search.excluded_by_category.length}곳: ` + search.excluded_by_category.map(x => `${x.name}(${x.reason})`).join(', '));
  console.log('   후보 목록:');
  for (const c of report.candidates) console.log(`   - ${c.name.padEnd(16)} 도보 ${c.walk_label.padEnd(5)} 거리 ${String(c.distance_score).padStart(2)}점  [${c.confidence}]  ${c.category || ''}`);

  // ① 날씨 + 취향
  line('① 날씨 + 취향기록 (가짜 담당)');
  say('🌡️ 날씨', weatherAgent.speak(CONTEXT));
  say('📒 취향기록', tasteAgent.speak(CONTEXT));

  // ② 조율자: 거리 담당의 후보 중 5곳
  line('② 조율자: 후보 5곳 선정');
  const five = pickFive(report.candidates);
  console.log('   ' + five.map(c => c.name).join(', '));

  // ③ 거리 + 혼밥편의 + 예산
  line('③ 거리 + 혼밥편의 + 예산');
  const rows = five.map(c => {
    const s = info(c);
    const solo = soloAgent.check(s), bud = budgetAgent.check(s, CONTEXT);
    return { c, s, solo, bud, pass: solo.pass && bud.pass };
  });
  for (const r of rows) console.log(`   ${r.c.name.padEnd(16)} 🚶 ${r.c.walk_label.padEnd(5)} 🪑 ${r.solo.note.padEnd(18)} 💰 ${r.bud.note.padEnd(16)} → ${r.pass ? '통과' : '탈락'}`);

  // ④ 1차 점수
  line('④ 1차 점수 (혼밥 35% · 거리 20% · 예산 20% · 취향 15% · 날씨 10%)');
  const scored = rows.filter(r => r.pass).map(r => {
    const p = { solo: soloAgent.score(r.s), distance: r.c.distance_score, budget: budgetAgent.score(r.s), taste: tasteAgent.score(r.s, CONTEXT), weather: weatherAgent.score(r.s) };
    const total = Object.entries(WEIGHTS).reduce((a, [k, w]) => a + p[k] * w, 0);
    return { ...r, p, total: Math.round(total * 100) / 100 };
  }).sort((a, b) => b.total - a.total);
  for (const r of scored) console.log(`   ${r.c.name.padEnd(16)} 혼밥 ${String(r.p.solo).padStart(2)}  거리 ${String(r.p.distance).padStart(2)}  예산 ${String(r.p.budget).padStart(2)}  취향 ${String(r.p.taste).padStart(2)}  날씨 ${String(r.p.weather).padStart(2)}  → ${r.total.toFixed(2)}`);

  // ⑤ 상의 (반론 1회) - 거리 담당은 실제 코드
  line('⑤ 상의 (반론 1회)');
  const first_ranking = scored.map(r => ({ id: r.c.id, score: r.total }));
  const obj = DA.objection(report, { first_ranking, weather: { temp_c: CONTEXT.temp_c } });
  say('🚶 거리', obj ? obj.message : '거리 쪽은 이견 없어요.');
  if (obj) console.log(`   (근거: ${obj.facts.closer_by_min}분 더 가까움, 점수 차 ${obj.facts.score_gap}, ${obj.facts.temp_c}도, 점수는 바꾸지 않음)`);
  const top = scored[0], prefer = obj && scored.find(r => r.c.id === obj.prefer);
  if (prefer) {
    say('🌡️ 날씨', prefer.s.soup ? `${prefer.c.name}도 따뜻한 국물이라 날씨에는 맞아요.` : `${eun(prefer.c.name)} 국물이 아니라 날씨엔 덜 맞아요.`);
    say('📒 취향기록', prefer.s.noodle ? `${eun(prefer.c.name)} 어제에 이어 또 면이에요. ${reul(top.c.name)} 지지합니다.` : `둘 다 괜찮아요.`);
    say('💰 예산', `둘 다 ${CONTEXT.budget.toLocaleString()}원 이내라 차이는 작아요.`);
  } else {
    const second = scored[1];
    if (second && second.s.noodle && !top.s.noodle) say('📒 취향기록', `${top.c.name} 1순위에 찬성해요. ${eun(second.c.name)} 또 면이에요.`);
    else if (top.s.noodle) say('📒 취향기록', `${eun(top.c.name)} 어제에 이어 또 면이에요. 다른 곳이면 좋겠어요.`);
    else say('📒 취향기록', '이견 없어요.');
  }
  if (top.s.reviewOld) say('🪑 혼밥편의', `${top.c.name}의 후기 하나는 2년 전 글이라 확실도를 '중간'으로 낮출게요.`);

  // ⑥ 조율자 최종 답 (점수 순서 그대로, 반론은 설명에만 반영)
  line('⑥ 조율자의 최종 답');
  scored.slice(0, 3).forEach((r, i) => {
    const price = r.s.price ? `${r.s.price.toLocaleString()}원` : '가격 확인하지 못했어요';
    console.log(`   ${i + 1}순위: ${r.c.name} (도보 ${r.c.walk_label}, ${price}) - ${r.total.toFixed(2)}점`);
  });
  return { report, scored, obj };
}

// ---------------- 1) 가상 상황 그대로 ----------------
async function scenario(fixedTable = false, urgent = false) {
  const origin = { lat: 35.869317, lng: 128.597574, accuracy_m: 20, source: 'test' };
  const stores = [
    { id: 'A', name: 'A 국밥집',   min: 8, menu: '국밥',   soup: true,  noodle: false, price: 9000,  single: true,  seat: '바 자리', reviewOld: true },
    { id: 'B', name: 'B 라멘집',   min: 3, menu: '라멘',   soup: true,  noodle: true,  price: 9500,  single: true,  seat: '바 자리' },
    { id: 'C', name: 'C 찌개집',   min: 6, menu: '찌개',   soup: true,  noodle: false, price: 9000,  single: false },
    { id: 'D', name: 'D 돈까스집', min: 5, menu: '돈까스', soup: false, noodle: false, price: 8000,  single: true,  seat: null },
    { id: 'E', name: 'E 덮밥집',   min: 4, menu: '덮밥',   soup: false, noodle: false, price: 12000, single: true,  seat: '1인석' }
  ];
  // 좌표는 도보 분에 맞춰 북쪽으로 배치 (직선 = 분 * 70 / 1.3)
  const data = stores.map(s => ({ id: s.id, place_name: s.name, category_name: `음식점 > ${s.menu}`, address_name: '대구 중구 (가상)',
    y: String(origin.lat + (s.min * 70 / 1.3) / 111320), x: String(origin.lng) }));
  const byId = Object.fromEntries(stores.map(s => [s.id, s]));
  return run({
    title: fixedTable ? '시뮬레이션 1-b: 가상 상황 + 처음 점수표 (비교용)' : urgent ? '시뮬레이션 1-c: 가상 상황 + "시간이 없어요" (1분마다 2점)' : '시뮬레이션 1: 가상 상황 + 지금 거리 점수 (1분 = 1점)',
    fixedTable, urgent,
    origin,
    fetchWithin: NB.localSource(data),
    fetchRoute: async (o, d) => { const s = data.find(p => Math.abs(Number(p.y) - d.lat) < 1e-9); return { distance_m: byId[s.id].min * 70 }; },
    info: c => byId[c.id],
    pickFive: list => list.slice(0, 5)
  });
}

// ---------------- 2) 대구 실제 데이터 ----------------
async function daegu() {
  const KEY = process.env.KAKAO_REST_KEY;
  if (!KEY) throw new Error('KAKAO_REST_KEY 환경변수가 필요해요');
  const origin = { lat: 35.869317, lng: 128.597574, accuracy_m: 20, source: 'test', label: '228기념중앙공원' };
  const kakao = async params => (await (await fetch('https://dapi.kakao.com/v2/local/search/category.json?' + new URLSearchParams(params), { headers: { Authorization: 'KakaoAK ' + KEY } })).json());
  const fetchWithin = async (o, radius, count) => {
    const out = [];
    for (let page = 1; page <= 3 && out.length < count; page++) {
      const j = await kakao({ category_group_code: 'FD6', x: o.lng, y: o.lat, radius, sort: 'distance', size: 15, page });
      out.push(...j.documents);
      if (j.meta.is_end) break;
    }
    return out.slice(0, count);
  };
  // 실제 가게에는 혼밥/가격 데이터가 없으므로 업종 이름으로만 대충 흉내 (가격·좌석은 "확인하지 못함")
  const info = c => {
    const cat = c.category || '';
    const noodle = /라면|라멘|국수|우동|짬뽕|냉면|칼국수|면/.test(cat + c.name);
    const soup = /국밥|해장국|곰탕|설렁탕|찌개|전골|탕|국수|라면|라멘|우동|짬뽕|칼국수|육개장/.test(cat + c.name);
    const menu = /국밥|해장국|곰탕|설렁탕|육개장/.test(cat + c.name) ? '국밥' : null;
    return { menu, soup, noodle, price: null, single: null, seat: null };
  };
  // 조율자: 20곳 중 국물/취향에 맞는 곳을 앞에 두고 5곳
  const pickFive = list => [...list]
    .map(c => ({ c, k: (info(c).menu === '국밥' ? 3 : 0) + (info(c).soup ? 2 : 0) + (info(c).noodle ? -1 : 0) }))
    .sort((a, b) => b.k - a.k || a.c.walk_min - b.c.walk_min)
    .slice(0, 5).map(x => x.c);
  return run({ title: '시뮬레이션 2: 대구 228기념중앙공원 실제 가게', origin, fetchWithin, fetchRoute: DA.osmFootRoute, info, pickFive });
}

(async () => {
  const which = process.argv[2] || 'scenario';
  if (which === 'scenario') await scenario();
  else if (which === 'scenario-table') await scenario(true);
  else if (which === 'scenario-urgent') await scenario(false, true);
  else if (which === 'daegu') await daegu();
  else console.log('사용법: node simulate.js scenario | daegu');
})().catch(e => { console.error('오류:', e.message); process.exit(1); });
