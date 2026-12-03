import raw from "@/data/places.json";

export type Place = {
  id: number;
  name: string;
  kind: string;
  category: string;
  address: string;
  district: string;
  area: string;
  lat: number;
  lng: number;
  hours: string;
  open: string;
  close: string;
  breakStart: string;
  breakEnd: string;
  note: string;
  verified: boolean;
};

export type Scored = Place & {
  score: number; // 0~100 "혼자 가기 편함" 추정 점수
  reasons: { label: string; delta: number }[];
  tags: string[];
  lateNight: boolean;
  hasBreak: boolean;
};

// 1인 1메뉴가 자연스러운 메뉴 단서 (이름 기준)
const SOLO_FRIENDLY =
  /국밥|해장국|칼국수|국수|수제비|우동|라멘|라면|덮밥|돈까스|돈카츠|백반|비빔밥|보리밥|순두부|설렁탕|곰탕|순대|김밥|분식|떡볶이|쌀국수|막국수|냉면|밀면|짜장|짬뽕|반점|죽|샌드위치|버거|도시락|한그릇|정식|식당/;
// 2인 이상 주문·모임 위주일 가능성이 큰 단서
const GROUP_ORIENTED =
  /갈비|삼겹|곱창|막창|족발|보쌈|양꼬치|샤브|전골|찜|뷔페|회타운|무침회|횟집|물회|장어|매운탕|닭볶음|닭갈비|오리|한방요리|전문점|주점|술집|포차|호프|바베큐|BBQ/i;

const toMin = (t: string): number | null => {
  const m = /^(\d{1,2}):(\d{2})/.exec(t);
  return m ? Number(m[1]) * 60 + Number(m[2]) : null;
};

export function scorePlace(p: Place): Scored {
  const reasons: Scored["reasons"] = [];
  const tags: string[] = [];
  let score = 50;
  const add = (label: string, delta: number) => {
    reasons.push({ label, delta });
    score += delta;
  };

  // 1) 메뉴 구조
  if (SOLO_FRIENDLY.test(p.name)) {
    add("1인 1메뉴가 자연스러운 메뉴", 20);
    tags.push("1인 메뉴");
  }
  if (GROUP_ORIENTED.test(p.name)) {
    add("2인 이상 주문·모임 위주일 가능성", -20);
    tags.push("2인 이상 위주");
  }
  if (p.category === "특별한 술집") add("술집 중심", -15);
  if (p.category === "디저트/베이커리" || p.category === "전통차/커피전문점") {
    add("혼자 머물기 쉬운 업종", 10);
  }

  // 2) 이용 시간
  const open = toMin(p.open);
  let close = toMin(p.close);
  if (open !== null && close !== null && /\(\+1\)/.test(p.close)) close += 24 * 60;
  const is24 = /24시간/.test(p.note) || (p.open === "00:00" && p.close === "24:00");
  const hasBreak = !!p.breakStart;
  const lateNight = is24 || (close !== null && close >= 23 * 60);

  if (is24) {
    add("24시간 영업", 12);
    tags.push("24시간");
  } else if (lateNight) {
    add("늦게까지 영업", 8);
    tags.push("심야 가능");
  }
  if (hasBreak) {
    add("브레이크타임 있음", -6);
  } else if (open !== null && close !== null) {
    add("브레이크타임 없음", 6);
    tags.push("브레이크 없음");
  }
  if (open !== null && open <= 11 * 60 && close !== null && close >= 20 * 60) {
    add("점심·저녁 모두 이용 가능", 6);
  }

  // 3) 정보 신뢰도
  if (!p.verified) add("영업정보 확인 필요", -8);

  score = Math.max(0, Math.min(100, Math.round(score)));
  return { ...p, score, reasons, tags, lateNight, hasBreak };
}

export const places: Scored[] = (raw as Place[])
  .map(scorePlace)
  .sort((a, b) => b.score - a.score);

export const AREAS = Array.from(new Set(places.map((p) => p.area)));
export const CATEGORIES = Array.from(new Set(places.map((p) => p.category)));
