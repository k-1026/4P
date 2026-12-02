// 영역 분할 검색 (area search)
// 카카오 검색은 한 번에 최대 45곳만 준다. 그래서 1km 원을 감싸는 사각형을 칸으로 나눠 검색하고,
// 한 칸의 결과가 45곳을 넘으면 그 칸을 4등분해서 다시 검색한다(쿼드트리). 마지막에 중복을 지우고
// 원 안(반경 이내)에 있는 곳만 남긴다.
(function (root) {
  const KAKAO_MAX = 45;
  const M_PER_DEG_LAT = 111320;

  function haversineM(lat1, lng1, lat2, lng2) {
    const R = 6371000, toRad = d => d * Math.PI / 180;
    const dLat = toRad(lat2 - lat1), dLng = toRad(lng2 - lng1);
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }

  // 반경 radiusM 원을 감싸는 사각형 {south, west, north, east}
  function boundsAround(lat, lng, radiusM) {
    const dLat = radiusM / M_PER_DEG_LAT;
    const dLng = radiusM / (M_PER_DEG_LAT * Math.cos(lat * Math.PI / 180));
    return { south: lat - dLat, west: lng - dLng, north: lat + dLat, east: lng + dLng };
  }

  function split4(b) {
    const midLat = (b.south + b.north) / 2, midLng = (b.west + b.east) / 2;
    return [
      { south: b.south, west: b.west, north: midLat, east: midLng },
      { south: b.south, west: midLng, north: midLat, east: b.east },
      { south: midLat, west: b.west, north: b.north, east: midLng },
      { south: midLat, west: midLng, north: b.north, east: b.east }
    ];
  }

  // 칸이 원과 겹치는지 (칸 안에서 중심에 가장 가까운 점까지 거리로 판단)
  function cellTouchesCircle(b, lat, lng, radiusM) {
    const cLat = Math.min(Math.max(lat, b.south), b.north);
    const cLng = Math.min(Math.max(lng, b.west), b.east);
    return haversineM(lat, lng, cLat, cLng) <= radiusM;
  }

  // fetchCell(bounds) -> Promise<{ docs, totalCount, rest }>
  //   docs: 첫 페이지 장소들, totalCount: 카카오가 알려준 그 칸의 전체 개수,
  //   rest(): 나머지 페이지까지 받아 { docs: 전체(최대 45), pages } 를 돌려주는 함수
  async function searchAll({ lat, lng, radiusM, fetchCell, maxDepth = 6, onProgress }) {
    const found = new Map();
    const stats = { calls: 0, cells: 0, incompleteCells: 0 };

    async function visit(b, depth) {
      if (!cellTouchesCircle(b, lat, lng, radiusM)) return;
      const first = await fetchCell(b);
      stats.calls++;
      // SDK의 totalCount는 실제 개수가 아니라 최대 45로 잘린 값이라, 45곳이 꽉 차면 넘친 것으로 보고 쪼갠다
      if (first.totalCount >= KAKAO_MAX && depth < maxDepth) {
        for (const child of split4(b)) await visit(child, depth + 1);   // 너무 많으면 4등분
        return;
      }
      const all = await first.rest();
      stats.calls += Math.max(0, (all.pages || 1) - 1);
      stats.cells++;
      if (first.totalCount >= KAKAO_MAX) stats.incompleteCells++; // 최대 깊이에서도 45곳 초과: 일부 누락 가능
      for (const d of all.docs) found.set(String(d.id), d);
      if (onProgress) onProgress({ ...stats, found: found.size });
    }

    await visit(boundsAround(lat, lng, radiusM), 0);

    const places = [];
    for (const d of found.values()) {
      const dist = haversineM(lat, lng, Number(d.y), Number(d.x));
      if (dist <= radiusM) places.push({ ...d, distance: String(Math.round(dist)) });
    }
    places.sort((a, b) => Number(a.distance) - Number(b.distance));
    return { places, stats: { ...stats, complete: stats.incompleteCells === 0 } };
  }

  const api = { searchAll, boundsAround, split4, haversineM, cellTouchesCircle, KAKAO_MAX };
  root.AreaSearch = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
