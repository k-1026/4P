const test = require('node:test');
const assert = require('node:assert');
const { searchAll, boundsAround, haversineM } = require('./area_search.js');

const CENTER = { lat: 35.8693, lng: 128.5976 };

// 가짜 카카오: 원 주변에 장소를 격자로 흩뿌리고, 칸마다 최대 45곳만 돌려준다.
function fakeKakao(places) {
  let calls = 0;
  const fetchCell = async b => {
    calls++;
    const inCell = places.filter(p => p.y >= b.south && p.y < b.north && p.x >= b.west && p.x < b.east);
    const pages = Math.min(3, Math.ceil(inCell.length / 15)) || 1;
    return {
      docs: inCell.slice(0, 15),
      totalCount: Math.min(inCell.length, 45), // 카카오 SDK처럼 45에서 잘린 값
      rest: async () => ({ docs: inCell.slice(0, 45), pages })
    };
  };
  return { fetchCell, calls: () => calls };
}

function grid(n) {
  const b = boundsAround(CENTER.lat, CENTER.lng, 1100);
  const out = [];
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    out.push({
      id: `${i}-${j}`, place_name: `p${i}-${j}`,
      y: b.south + (b.north - b.south) * (i + 0.5) / n,
      x: b.west + (b.east - b.west) * (j + 0.5) / n
    });
  }
  return out;
}

test('45곳을 넘는 지역도 1km 안의 장소를 빠짐없이 찾는다', async () => {
  const places = grid(40); // 1600곳
  const expected = places.filter(p => haversineM(CENTER.lat, CENTER.lng, p.y, p.x) <= 1000).map(p => p.id).sort();
  assert.ok(expected.length > 45 * 10);

  const kakao = fakeKakao(places);
  const { places: got, stats } = await searchAll({ ...CENTER, radiusM: 1000, fetchCell: kakao.fetchCell });
  assert.deepStrictEqual(got.map(p => p.id).sort(), expected);
  assert.strictEqual(stats.complete, true);
});

test('결과는 중복이 없고 가까운 순이며 distance가 채워진다', async () => {
  const kakao = fakeKakao(grid(30));
  const { places } = await searchAll({ ...CENTER, radiusM: 1000, fetchCell: kakao.fetchCell });
  assert.strictEqual(new Set(places.map(p => p.id)).size, places.length);
  for (let i = 1; i < places.length; i++) assert.ok(Number(places[i - 1].distance) <= Number(places[i].distance));
  assert.ok(places.every(p => Number(p.distance) <= 1000));
});

test('장소가 적으면 한 번만 검색한다', async () => {
  const kakao = fakeKakao(grid(5)); // 25곳
  const { stats } = await searchAll({ ...CENTER, radiusM: 1000, fetchCell: kakao.fetchCell });
  assert.strictEqual(kakao.calls(), 1);
  assert.strictEqual(stats.cells, 1);
});

test('최대 깊이에서도 45곳이 넘으면 불완전하다고 표시한다', async () => {
  const dense = Array.from({ length: 100 }, (_, i) => ({ id: String(i), y: CENTER.lat, x: CENTER.lng }));
  const kakao = fakeKakao(dense);
  const { stats } = await searchAll({ ...CENTER, radiusM: 1000, fetchCell: kakao.fetchCell, maxDepth: 2 });
  assert.strictEqual(stats.complete, false);
});
