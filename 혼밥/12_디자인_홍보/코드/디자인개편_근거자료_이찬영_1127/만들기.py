"""디자인 개편 근거자료의 데이터 파일(01·02·03)을 다시 만든다.

실행: python3 만들기.py
읽는 것 (읽기만 함):
  - 1_앱/data/혼밥_동성로.db           혼밥 DB 동성로 최종본
  - 1_앱/agents/real_stores.py, price_agent.py   앱과 같은 1인 가격 규칙(pp)
  - honbap/대구_끼니별_혼자식사비율_생활시간조사2024_MDIS집계.csv
만드는 것: 01_혼밥DB_요약통계.csv, 02_혼밥DB_가게별지표.csv, 03_대구_혼자식사비율_2024.csv
"""
import csv
import math
import os
import sqlite3
import statistics
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
TEAM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))          # 팀프로젝트 - 혼밥
APP = os.path.join(TEAM, "1_앱")
DB = os.path.join(APP, "data", "혼밥_동성로.db")
MDIS = os.path.abspath(os.path.join(TEAM, "..", "대구_끼니별_혼자식사비율_생활시간조사2024_MDIS집계.csv"))
CENTER = (35.869, 128.5955)   # 앱의 AREAS '동성로' 가운데

sys.path.insert(0, os.path.join(APP, "agents"))
import real_stores  # noqa: E402

GROUPS = real_stores.GROUPS


def meters(lat, lng):
    k = math.pi / 180
    x = (lng - CENTER[1]) * k * math.cos(CENTER[0] * k)
    y = (lat - CENTER[0]) * k
    return round(math.hypot(x, y) * 6371000)


def write(name, header, rows):
    with open(os.path.join(HERE, name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)}줄")


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = lambda s: con.execute(s).fetchall()
    app, _ = real_stores.app_stores(DB)            # 앱 화면과 같은 가게 목록 (pp 포함)
    pp = {s["sid"]: s["pp"] for s in app}
    shops = q("select 식당ID, 상호, 업종, 행정동, 위도, 경도, 혼밥후기수 from 혼밥가게")
    n = len(shops)
    src = "혼밥_동성로.db"

    rows = []
    add = lambda 지표, 구간, 값, 단위, 근거, 메모="": rows.append([지표, 구간, 값, 단위, 근거, 메모])
    add("가게 수", "전체", n, "곳", src, "1인분 메뉴 + 네이버 '혼밥하기 좋아요' 5명 이상")
    for k, v in sorted(Counter(r[3] for r in shops).items()):
        add("행정동", k, v, "곳", src)
    grp = Counter(real_stores.category(r[2]) for r in shops)
    for k in list(GROUPS) + ["기타"]:
        add("업종 묶음(앱 칩 6가지)", k, grp.get(k, 0), "곳", src + " · real_stores.GROUPS")
    d = [meters(r[4], r[5]) for r in shops]
    for lo, hi, t in ((0, 150, "150m 이내"), (150, 300, "150~300m"), (300, 500, "300~500m"), (500, 10**9, "500m 넘음")):
        add("동성로 가운데에서 거리", t, sum(lo <= x < hi for x in d), "곳", src + " · 위도·경도", "직선거리. 도보 1분=67m로 앱과 같게 환산")
    add("동성로 가운데에서 거리", "중앙값", int(statistics.median(d)), "m", src)
    p = [pp[r[0]] for r in shops if pp.get(r[0])]
    for lo, hi, t in ((0, 8001, "8천원 이하"), (8001, 12001, "8천~1.2만원"), (12001, 10**9, "1.2만원 넘음")):
        add("1인 가격(pp)", t, sum(lo <= x < hi for x in p), "곳", src + " · price_agent.person_price", "가격 칩·핀 색 기준")
    add("1인 가격(pp)", "가격 모름", n - len(p), "곳", src, "낱개 값(꼬치·초밥 접시)만 있는 곳")
    qs = statistics.quantiles(p, n=4)
    for t, v in zip(("하위 25%", "중앙값", "상위 25%"), qs):
        add("1인 가격(pp)", t, int(v), "원", src)
    c = [r[6] for r in shops]
    for lo, hi, t in ((5, 20, "5~19명"), (20, 50, "20~49명"), (50, 100, "50~99명"), (100, 300, "100~299명"), (300, 10**9, "300명 이상")):
        add("혼밥하기 좋아요 수", t, sum(lo <= x < hi for x in c), "곳", src)
    add("혼밥하기 좋아요 수", "합계", sum(c), "명(중복 가능)", src, "가게별 수를 더한 값. 같은 사람이 여러 가게에 남겼을 수 있음")
    add("혼밥하기 좋아요 수", "중앙값", int(statistics.median(c)), "명", src)
    for k, v in q("select 상태, count(*) from 근거 group by 1"):
        add("근거 확인 상태", k, v, "건", src + " · 근거 표")
    add("1인석 확인", "값이 있는 가게", q("select count(*) from 혼밥가게 where 일인석 is not null")[0][0], "곳", src)
    for k, v in q("select 가격단위, count(*) from 주요메뉴 group by 1"):
        add("주요메뉴 가격 단위", k, v, "개", src)
    for k, v in q("select 마지막확인일, count(*) from 식당 group by 1"):
        add("마지막 확인일", k, v, "곳", src)
    write("01_혼밥DB_요약통계.csv", ["지표", "구간", "값", "단위", "출처", "메모"], rows)

    order = sorted(shops, key=lambda r: -r[6])
    lv = {r[0]: 8 - int(i * 8 / n) for i, r in enumerate(order)}
    write("02_혼밥DB_가게별지표.csv",
          ["식당ID", "상호", "업종", "업종묶음", "행정동", "혼밥좋아요수", "후기순위_8칸", "1인가격_pp", "가운데까지_m", "도보_분"],
          [[r[0], r[1], r[2], real_stores.category(r[2]), r[3], r[6], lv[r[0]], pp.get(r[0]) or "",
            meters(r[4], r[5]), max(1, round(meters(r[4], r[5]) / 67))] for r in order])

    keep = ("전국 전체", "전국 25~39세", "전국 25~39세 1인가구", "대구 전체", "대구 19~39세", "대구 25~39세",
            "대구 1인가구(전 연령)", "대구 19~39세 1인가구", "대구 25~39세 1인가구")
    with open(MDIS, encoding="utf-8-sig") as f:
        rd = list(csv.DictReader(f))
    cols = ["요일", "집단", "사람수", "점심_혼자비율", "점심_±95%", "저녁_혼자비율", "저녁_±95%", "아침_혼자비율", "아침_±95%"]
    write("03_대구_혼자식사비율_2024.csv", cols,
          [[r[k] for k in cols] for r in rd if r["요일"] == "평일" and r["집단"] in keep])


if __name__ == "__main__":
    main()
