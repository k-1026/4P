// 거리 담당을 다른 프로그램(예: 파이썬 조율자)에서 부르기 위한 입구.
// 입력과 출력은 모두 JSON (표준 입력 / 표준 출력).
//
//   node distance_cli.js report    < {"urgent": false}
//       → 거리 담당 리포트 (후보, 도보 시간, 거리 점수, 첫 발언)
//   node distance_cli.js objection < {"report": ..., "first_ranking": [{"id": "A", "score": 7.6}], "weather": {"temp_c": 4}}
//       → 거리 담당 반론 (없으면 null)
//   node distance_cli.js rebut     < {"report": ..., "sender": "예산", "proposed": "D", "current": "A", "weather": {"temp_c": 4}}
//       → 다른 담당이 민 가게에 대한 거리 담당의 답 (동의 / 반대 / 판단 안 함)
//
// 지금은 가상 상황(A~E) 가게로만 리포트를 만든다. 실제 가게 데이터가 생기면 SCENARIO 부분만 바꾸면 된다.
const DA = require('./distance_agent.js');
const NB = require('./nearby20.js');

const ORIGIN = { lat: 35.869317, lng: 128.597574, accuracy_m: 20, source: 'test', label: '228기념중앙공원' };
const SCENARIO = [
  { id: 'A', name: 'A 국밥집', min: 8, category: '음식점 > 한식 > 국밥' },
  { id: 'B', name: 'B 라멘집', min: 3, category: '음식점 > 일식 > 일본식라면' },
  { id: 'C', name: 'C 찌개집', min: 6, category: '음식점 > 한식 > 찌개,전골' },
  { id: 'D', name: 'D 돈까스집', min: 5, category: '음식점 > 일식 > 돈까스,우동' },
  { id: 'E', name: 'E 덮밥집', min: 4, category: '음식점 > 일식 > 덮밥' }
];

async function report({ urgent = false } = {}) {
  // 도보 분에 맞춰 좌표 배치 (직선 = 분 * 70 / 1.3), 걷는 길은 분 * 70m 로 응답
  const data = SCENARIO.map(s => ({ id: s.id, place_name: s.name, category_name: s.category, address_name: '대구 중구 (가상)',
    y: String(ORIGIN.lat + (s.min * 70 / 1.3) / 111320), x: String(ORIGIN.lng) }));
  const route = async (o, d) => {
    const s = SCENARIO[data.findIndex(p => Math.abs(Number(p.y) - d.lat) < 1e-9)];
    return { distance_m: s.min * 70 };
  };
  const { places, search } = await NB.findNearest({ origin: ORIGIN, fetchWithin: NB.localSource(data), filter: NB.isEligiblePlace });
  const rep = DA.buildReport(places, ORIGIN, { radius_m: search.radius_m, truncated: false, urgent });
  rep.search = search;
  await DA.refineWithRoutes(rep, { fetchRoute: route, topN: places.length });
  rep.opening_message = NB.openingMessage(rep);
  return rep;
}

function objection({ report: rep, first_ranking, weather }) {
  return DA.objection(rep, { first_ranking, weather });
}

function rebut({ report: rep, sender, proposed, current, weather, urgent }) {
  return DA.rebut(rep, sender, proposed, current, { weather, urgent });
}

async function readStdin() {
  let s = '';
  for await (const chunk of process.stdin) s += chunk;
  return s.trim() ? JSON.parse(s) : {};
}

(async () => {
  const cmd = process.argv[2];
  const input = await readStdin();
  let out;
  if (cmd === 'report') out = await report(input);
  else if (cmd === 'objection') out = objection(input);
  else if (cmd === 'rebut') out = rebut(input);
  else throw new Error('사용법: node distance_cli.js report | objection | rebut');
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stderr.write(String(e && e.message || e)); process.exit(1); });
