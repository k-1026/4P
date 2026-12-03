// 주변 가게 찾기: 사용자 위치 기준 반경 1km 안에서
//   - 20곳 이상 있으면 가까운 20곳
//   - 20곳이 안 되면 가까운 10곳으로 확정
//   - 10곳도 안 되면 있는 만큼 (경고)
// 반경은 넓히지 않는다 (시골에서 반경을 넓히면 걸어가기엔 너무 멀어지기 때문).
// 가게 데이터 출처는 fetchWithin 으로 바꿔 끼운다:
//   - 지금: 카카오 장소 검색
//   - 나중: 직접 넣은 가게 데이터 (localSource)
(function (root) {
  const COUNTS = [20, 10];     // 먼저 20곳, 안 되면 10곳
  const RADIUS_M = 1000;

  function haversineM(lat1, lng1, lat2, lng2) {
    const R = 6371000, toRad = d => d * Math.PI / 180;
    const dLat = toRad(lat2 - lat1), dLng = toRad(lng2 - lng1);
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(h));
  }

  // fetchWithin(origin, radiusM, count) -> Promise<places>
  //   반경 안의 가게를 가까운 순으로 최대 count곳. 각 가게에 distance(m) 포함.
  // filter: 남길 가게만 true (예: 대구 가게만). 걸러질 것을 생각해 fetchLimit곳까지 넉넉히 받아 온다.
  async function findNearest({ origin, fetchWithin, counts = COUNTS, radius_m = RADIUS_M, filter = null, fetchLimit = 45 }) {
    const want = Math.max(...counts);
    const fetched = await fetchWithin(origin, radius_m, filter ? Math.max(fetchLimit, want) : want);
    const got = fetched
      .filter(p => !filter || filter(p))
      .map(p => ({ ...p, distance: String(Math.round(Number(p.distance))) }))
      .filter(p => Number(p.distance) <= radius_m)
      .sort((a, b) => Number(a.distance) - Number(b.distance));

    const sorted = [...counts].sort((a, b) => b - a);           // 20, 10
    const count = sorted.find(n => got.length >= n);           // 채울 수 있는 가장 큰 개수
    const places = got.slice(0, count ?? got.length);

    return {
      places,
      search: {
        method: 'nearest_in_radius',
        radius_m,
        available: got.length >= want ? `${want}+` : got.length,  // 반경 안에 있던 수 (want 이상이면 "20+")
        count_rule: sorted,
        count: places.length,
        fallback: count != null && count < sorted[0],              // 20곳이 안 돼서 10곳으로 정함
        short: count == null,                                      // 10곳도 안 됨
        filtered_out: filter ? fetched.length - fetched.filter(filter).length : 0,
        excluded_by_category: fetched.filter(p => excludedReason(p)).map(p => ({ name: p.place_name, reason: excludedReason(p) }))
      }
    };
  }

  // ---------- 서비스 지역: 대구 ----------
  // 카카오 주소는 "대구 중구 ..." 처럼 시작한다 (군위군도 2023년부터 "대구 군위군").
  const SERVICE_AREA = { name: '대구', regionName: '대구광역시', addressPrefix: '대구' };

  function isServiceRegion(regionName) {
    return typeof regionName === 'string' && (regionName === SERVICE_AREA.regionName || regionName.startsWith(SERVICE_AREA.addressPrefix));
  }

  function isServicePlace(p) {
    const addr = p.address_name || p.road_address_name || '';
    return addr.startsWith(SERVICE_AREA.addressPrefix + ' ');
  }

  // ---------- 식사 가게만: 카페 / 베이커리 / 술집 제외 ----------
  // 카카오 분류 예: "음식점 > 술집 > 호프,요리주점", "음식점 > 간식 > 제과,베이커리", "음식점 > 카페"
  const EXCLUDED_CATEGORIES = ['카페', '제과,베이커리', '베이커리', '술집'];

  function excludedReason(p) {
    const parts = String(p.category_name || '').split('>').map(x => x.trim());
    return EXCLUDED_CATEGORIES.find(k => parts.includes(k)) || null;
  }

  function isMealPlace(p) {
    return excludedReason(p) === null;
  }

  // 대구 가게이면서 식사 가게인 곳만
  function isEligiblePlace(p) {
    return isServicePlace(p) && isMealPlace(p);
  }

  // 나중에 넣을 가게 데이터용: [{ id, place_name, category_name, x(경도), y(위도), ... }]
  function localSource(allPlaces) {
    return async (origin, radiusM, count) => allPlaces
      .map(p => ({ ...p, distance: haversineM(origin.lat, origin.lng, Number(p.y), Number(p.x)) }))
      .filter(p => p.distance <= radiusM)
      .sort((a, b) => a.distance - b.distance)
      .slice(0, count);
  }

  function radiusText(m) {
    return m >= 1000 ? `${Math.round(m / 100) / 10}km` : `${m}m`;
  }

  // 상황에 맞는 경고 문구 (조율자와 화면에 같이 씀)
  function searchWarnings(search) {
    const r = radiusText(search.radius_m);
    if (search.count === 0) return [];
    const area = search.filtered_out ? `${r} 안 식사 가게가 ` : `${r} 안에 `;
    if (search.fallback) return [`${area}${search.available}곳뿐이라 가까운 ${search.count}곳으로 정했어요.`];
    if (search.short) return [`${area}${search.count}곳뿐이에요. ${search.count_rule[search.count_rule.length - 1]}곳이 안 돼요.`];
    return [];
  }

  // 상의에서 거리 담당이 가장 먼저 하는 말
  function openingMessage(report) {
    if (!report || !report.ok) return '🚶 위치를 알 수 없어서 주변 가게를 찾지 못했어요.';
    const s = report.search || { radius_m: RADIUS_M };
    const list = report.candidates.filter(c => c.walk_min != null);
    if (list.length === 0) return `🚶 반경 ${radiusText(s.radius_m)} 안에서 가게를 찾지 못했어요.`;
    const near = list[0], far = list[list.length - 1];
    const parts = [`🚶 주변 ${list.length}곳을 찾았어요.`];
    if (s.fallback) parts.push(`${radiusText(s.radius_m)} 안에 ${s.available}곳뿐이라 ${s.count}곳으로 정했어요.`);
    if (s.short) parts.push(`${radiusText(s.radius_m)} 안에 이것뿐이에요.`);
    parts.push(`도보 약 ${near.walk_min}~${far.walk_min}분 거리예요. 가장 가까운 곳: ${near.name} (${near.walk_label})`);
    return parts.join(' ');
  }

  const api = { EXCLUDED_CATEGORIES, excludedReason, isMealPlace, isEligiblePlace, SERVICE_AREA, isServiceRegion, isServicePlace, findNearest, localSource, openingMessage, searchWarnings, haversineM, COUNTS, RADIUS_M };
  root.Nearby = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
