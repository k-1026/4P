// 기존 대구 맛집 CSV(맛집_영업시간정리.csv)를 앱용 JSON으로 변환합니다.
// 사용법: node scripts/import-csv.mjs [csv경로]
import fs from "node:fs";
import path from "node:path";

const src = process.argv[2] ?? path.resolve("..", "맛집_영업시간정리.csv");
const out = path.resolve("data", "places.json");

function parseCsv(text) {
  const rows = [];
  let row = [], cell = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') q = false;
      else cell += c;
    } else if (c === '"') q = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; }
    else if (c !== "\r") cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  return rows;
}

const text = fs.readFileSync(src, "utf-8").replace(/^﻿/, "");
const [header, ...rows] = parseCsv(text);
const idx = Object.fromEntries(header.map((h, i) => [h, i]));
const get = (r, k) => (r[idx[k]] ?? "").trim();

const places = rows
  .filter((r) => r.length > 5 && get(r, "업소명"))
  .map((r) => ({
    id: Number(get(r, "No")),
    name: get(r, "업소명"),
    kind: get(r, "구분"), // 음식점 | 카페
    category: get(r, "업종"),
    address: get(r, "주소"),
    district: get(r, "구"),
    area: get(r, "기준장소"),
    lat: Number(get(r, "위도")),
    lng: Number(get(r, "경도")),
    hours: get(r, "영업시간(원문)"),
    open: get(r, "오픈"),
    close: get(r, "마감"),
    breakStart: get(r, "브레이크시작"),
    breakEnd: get(r, "브레이크종료"),
    note: get(r, "비고"),
    verified: get(r, "정리상태") === "OK",
  }))
  .filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lng));

fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(places, null, 1), "utf-8");
console.log(`${places.length}개 장소 → ${out}`);
