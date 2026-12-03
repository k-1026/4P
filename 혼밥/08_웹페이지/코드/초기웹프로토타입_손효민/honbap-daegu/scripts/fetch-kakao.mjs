// 카카오 로컬 API로 대구 음식점을 수집해 data/places.kakao.json 으로 저장합니다.
// 사용법(PowerShell): $env:KAKAO_REST_KEY="발급받은키"; node scripts/fetch-kakao.mjs
// 키 발급: https://developers.kakao.com → 앱 생성 → REST API 키
// 주의: 영업시간·가격은 로컬 API가 주지 않으므로 이 데이터는 위치·업종·전화·URL 보강용입니다.
import fs from "node:fs";

const key = process.env.KAKAO_REST_KEY;
if (!key) {
  console.error("KAKAO_REST_KEY 환경변수가 필요합니다.");
  process.exit(1);
}

// 대구 중심 좌표와 반경 20km 안을 격자로 나눠 검색 (API는 쿼리당 최대 45건)
const CENTERS = [
  [35.8714, 128.6014], // 동성로
  [35.8286, 128.6196], // 수성못 부근
  [35.8590, 128.5600], // 두류·이월드
  [35.8830, 128.6830], // 동촌
  [35.8140, 128.5750], // 앞산
];
const QUERIES = ["국밥", "칼국수", "분식", "김밥", "돈까스", "라멘", "덮밥", "백반", "냉면", "혼밥"];

const out = new Map();
for (const [y, x] of CENTERS) {
  for (const query of QUERIES) {
    for (let page = 1; page <= 3; page++) {
      const url = new URL("https://dapi.kakao.com/v2/local/search/keyword.json");
      url.search = new URLSearchParams({
        query, x: String(x), y: String(y), radius: "5000", category_group_code: "FD6",
        page: String(page), size: "15",
      }).toString();
      const res = await fetch(url, { headers: { Authorization: `KakaoAK ${key}` } });
      if (!res.ok) {
        console.error(res.status, await res.text());
        process.exit(1);
      }
      const json = await res.json();
      for (const d of json.documents) {
        out.set(d.id, {
          kakaoId: d.id, name: d.place_name, category: d.category_name,
          address: d.road_address_name || d.address_name, phone: d.phone,
          lat: Number(d.y), lng: Number(d.x), url: d.place_url,
        });
      }
      if (json.meta.is_end) break;
      await new Promise((r) => setTimeout(r, 150));
    }
  }
}
fs.writeFileSync("data/places.kakao.json", JSON.stringify([...out.values()], null, 1), "utf-8");
console.log(`${out.size}곳 저장 → data/places.kakao.json`);
