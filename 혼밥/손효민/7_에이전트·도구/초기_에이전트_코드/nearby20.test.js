const test = require('node:test');
const assert = require('node:assert');
const { findNearest, localSource, openingMessage, searchWarnings, isServiceRegion, isServicePlace, isMealPlace, isEligiblePlace, excludedReason } = require('./nearby20.js');
const { buildReport } = require('./distance_agent.js');

const ORIGIN = { lat: 35.8693, lng: 128.5976, accuracy_m: 20, source: 'test' };
const M_PER_DEG = 111320;

// 중심에서 북쪽으로 distM 떨어진 가게
const shopAt = (id, distM) => ({ id: String(id), place_name: `가게${id}`, category_name: '음식점 > 한식',
  y: String(ORIGIN.lat + distM / M_PER_DEG), x: String(ORIGIN.lng) });
const shops = (n, from = 50, gap = 20) => Array.from({ length: n }, (_, i) => shopAt(i, from + i * gap));

test('1km 안에 20곳 이상이면 가까운 20곳', async () => {
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(shops(40)) });
  assert.strictEqual(r.places.length, 20);
  assert.deepStrictEqual(r.places.map(p => p.id), Array.from({ length: 20 }, (_, i) => String(i)));
  assert.strictEqual(r.search.fallback, false);
  assert.strictEqual(r.search.available, '20+');
});

test('20곳이 안 되면 10곳으로 확정 (청송: 1km 안 12곳 → 10곳)', async () => {
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(shops(12)) });
  assert.strictEqual(r.places.length, 10);
  assert.deepStrictEqual(r.places.map(p => p.id), Array.from({ length: 10 }, (_, i) => String(i)));
  assert.strictEqual(r.search.fallback, true);
  assert.strictEqual(r.search.available, 12);
});

test('딱 20곳이면 20곳, 딱 10곳이면 10곳, 19곳이면 10곳', async () => {
  for (const [n, want] of [[20, 20], [19, 10], [10, 10]]) {
    const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(shops(n)) });
    assert.strictEqual(r.places.length, want, `${n}곳`);
  }
});

test('반경은 넓히지 않는다: 1km 밖 가게는 안 넣는다', async () => {
  const data = [...shops(5), ...Array.from({ length: 30 }, (_, i) => shopAt(100 + i, 1500))];
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(data) });
  assert.strictEqual(r.places.length, 5);
  assert.strictEqual(r.search.short, true);
  assert.ok(r.places.every(p => Number(p.distance) <= 1000));
});

test('경고 문구', async () => {
  const fb = await findNearest({ origin: ORIGIN, fetchWithin: localSource(shops(12)) });
  assert.deepStrictEqual(searchWarnings(fb.search), ['1km 안에 12곳뿐이라 가까운 10곳으로 정했어요.']);
  const sh = await findNearest({ origin: ORIGIN, fetchWithin: localSource(shops(3)) });
  assert.deepStrictEqual(searchWarnings(sh.search), ['1km 안에 3곳뿐이에요. 10곳이 안 돼요.']);
  const ok = await findNearest({ origin: ORIGIN, fetchWithin: localSource(shops(30)) });
  assert.deepStrictEqual(searchWarnings(ok.search), []);
});

async function reportFor(data) {
  const { places, search } = await findNearest({ origin: ORIGIN, fetchWithin: localSource(data) });
  const rep = buildReport(places, ORIGIN, { truncated: false });
  rep.search = search;
  return rep;
}

test('첫 발언: 20곳', async () => {
  const msg = openingMessage(await reportFor(shops(30)));
  assert.match(msg, /^🚶 주변 20곳을 찾았어요\. 도보 약 1~\d+분 거리예요\. 가장 가까운 곳: 가게0 \(약 1분\)$/);
});

test('첫 발언: 10곳으로 정한 경우', async () => {
  const msg = openingMessage(await reportFor(shops(12)));
  assert.match(msg, /주변 10곳을 찾았어요\. 1km 안에 12곳뿐이라 10곳으로 정했어요\./);
});

test('첫 발언: 10곳도 안 되는 경우 / 0곳', async () => {
  assert.match(openingMessage(await reportFor(shops(3))), /주변 3곳을 찾았어요\. 1km 안에 이것뿐이에요\./);
  assert.strictEqual(openingMessage(await reportFor([])), '🚶 반경 1km 안에서 가게를 찾지 못했어요.');
});

// ---------- 대구 한정 ----------
test('대구 판별: 지역 이름', () => {
  assert.strictEqual(isServiceRegion('대구광역시'), true);
  assert.strictEqual(isServiceRegion('경상북도'), false);
  assert.strictEqual(isServiceRegion('서울특별시'), false);
  assert.strictEqual(isServiceRegion(undefined), false);
});

test('대구 판별: 가게 주소 (군위군 포함, 경산은 제외)', () => {
  assert.strictEqual(isServicePlace({ address_name: '대구 중구 공평동 15' }), true);
  assert.strictEqual(isServicePlace({ address_name: '대구 군위군 군위읍 동부리 1' }), true);
  assert.strictEqual(isServicePlace({ address_name: '경북 경산시 압량읍 1' }), false);
  assert.strictEqual(isServicePlace({ address_name: '', road_address_name: '대구 수성구 달구벌대로 1' }), true);
});

test('대구 경계: 경산 가게를 빼고 대구 가게로 20곳을 채운다', async () => {
  const data = Array.from({ length: 40 }, (_, i) => ({ ...shopAt(i, 50 + i * 20), address_name: i % 2 ? '경북 경산시 1' : '대구 수성구 1' }));
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(data), filter: isServicePlace });
  assert.strictEqual(r.places.length, 20);
  assert.ok(r.places.every(p => p.address_name.startsWith('대구')));
  assert.strictEqual(r.search.filtered_out, 20);
});

test('대구 경계: 대구 가게가 모자라면 10곳, 경고에 "식사 가게" 표시', async () => {
  const data = Array.from({ length: 30 }, (_, i) => ({ ...shopAt(i, 50 + i * 20), address_name: i < 12 ? '대구 동구 1' : '경북 경산시 1' }));
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(data), filter: isServicePlace });
  assert.strictEqual(r.places.length, 10);
  assert.deepStrictEqual(searchWarnings(r.search), ['1km 안 식사 가게가 12곳뿐이라 가까운 10곳으로 정했어요.']);
});

// ---------- 카페 / 베이커리 / 술집 제외 ----------
test('업종 제외: 술집, 제과·베이커리, 카페는 빼고 식사 가게는 남긴다', () => {
  const cat = c => ({ category_name: c });
  assert.strictEqual(excludedReason(cat('음식점 > 술집 > 호프,요리주점')), '술집');
  assert.strictEqual(excludedReason(cat('음식점 > 술집 > 일본식주점')), '술집');
  assert.strictEqual(excludedReason(cat('음식점 > 술집 > 실내포장마차')), '술집');
  assert.strictEqual(excludedReason(cat('음식점 > 간식 > 제과,베이커리')), '제과,베이커리');
  assert.strictEqual(excludedReason(cat('음식점 > 간식 > 제과,베이커리 > 파리바게뜨')), '제과,베이커리');
  assert.strictEqual(excludedReason(cat('음식점 > 카페')), '카페');
  for (const ok of ['음식점 > 한식 > 국밥', '음식점 > 일식 > 돈까스,우동', '음식점 > 분식 > 떡볶이', '음식점 > 치킨', '음식점 > 간식 > 토스트']) {
    assert.strictEqual(isMealPlace(cat(ok)), true, ok);
  }
});

test('업종 제외: 술집·베이커리를 빼고도 식사 가게로 20곳을 채운다', async () => {
  const cats = ['음식점 > 한식', '음식점 > 술집 > 호프,요리주점', '음식점 > 일식', '음식점 > 간식 > 제과,베이커리'];
  const data = Array.from({ length: 45 }, (_, i) => ({ ...shopAt(i, 30 + i * 20), address_name: '대구 중구 1', category_name: cats[i % 4] }));
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(data), filter: isEligiblePlace });
  assert.strictEqual(r.places.length, 20);                       // 45곳 중 식사 가게 23곳 → 20곳
  assert.ok(r.places.every(p => isMealPlace(p)));
});

test('업종 제외: 빼고 나서 20곳이 안 되면 10곳 규칙을 따른다', async () => {
  const cats = ['음식점 > 한식', '음식점 > 술집 > 호프,요리주점', '음식점 > 간식 > 제과,베이커리'];
  const data = Array.from({ length: 45 }, (_, i) => ({ ...shopAt(i, 30 + i * 20), address_name: '대구 중구 1', category_name: cats[i % 3] }));
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(data), filter: isEligiblePlace });
  assert.strictEqual(r.places.length, 10);                       // 식사 가게 15곳 → 10곳
});

test('업종 제외: 제외한 가게와 이유를 기록한다', async () => {
  const data = [
    { ...shopAt(1, 50), address_name: '대구 중구 1', category_name: '음식점 > 한식' },
    { ...shopAt(2, 60), address_name: '대구 중구 1', category_name: '음식점 > 술집 > 일본식주점' },
    { ...shopAt(3, 70), address_name: '대구 중구 1', category_name: '음식점 > 간식 > 제과,베이커리' }
  ];
  const r = await findNearest({ origin: ORIGIN, fetchWithin: localSource(data), filter: isEligiblePlace });
  assert.deepStrictEqual(r.places.map(p => p.id), ['1']);
  assert.deepStrictEqual(r.search.excluded_by_category, [{ name: '가게2', reason: '술집' }, { name: '가게3', reason: '제과,베이커리' }]);
});
