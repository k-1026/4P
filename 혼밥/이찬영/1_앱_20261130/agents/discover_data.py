"""디자인 개편 화면(/discover/)이 읽는 데이터 파일을 만든다.

실행: python agents/discover_data.py
만드는 것:
  public/discover/stores.js      가게 목록 (window.DISCOVER_STORES)
  public/discover/admin_data.js  관리자 화면 지표 (window.DISCOVER_ADMIN)
가게 데이터를 바꾸면(README 6절) 이 파일도 다시 돌린다.
"""
import json
import os
import sqlite3
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import real_stores  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "public", "discover")


def stores(db=real_stores.DB):
    """화면용 가게 목록. id는 DB 식당ID(찜·일기에 쓰는 고정 번호), rid는 앱 번호(서버 추천의 일기 연결에 씀)."""
    app, made = real_stores.app_stores(db)
    order = sorted(app, key=lambda s: -(s["cnt"] or 0))
    out = []
    for i, s in enumerate(order):
        names = [m["name"] for m in s["menus"]][:3]
        out.append({"id": s["sid"], "rid": s["id"], "name": s["name"], "cat": s["cat"], "grp": real_stores.category(s["cat"]),
                    "dong": s["dong"], "lat": s["lat"], "lng": s["lng"], "cnt": s["cnt"] or 0, "menu": s["menu"],
                    "price": s["pp"], "lv": 8 - int(i * 8 / len(order)), "menuList": names or [s["menu"]]})
    return out, made


def admin(db=real_stores.DB):
    """관리자 화면 지표. 1인 가격은 stores()와 같은 pp."""
    S, made = stores(db)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    q = lambda sql: [tuple(r) for r in con.execute(sql).fetchall()]
    try:
        queue = [dict(r) for r in con.execute(
            "select g.근거ID gid, h.상호 name, g.메뉴명 menu, g.가격 price, g.판단 judge, g.출처 src, g.본날 seen "
            "from 근거 g join 혼밥가게 h using(식당ID) where g.상태='검토전' and g.항목='일인메뉴' "
            "order by case when g.판단 like '추정(1인 크기%' then 0 else 1 end, h.혼밥후기수 desc limit 8")]
        return {
            "total": len(S), "byDong": Counter(s["dong"] for s in S), "byGrp": Counter(s["grp"] for s in S),
            "evStatus": dict(q("select 상태, count(*) from 근거 group by 1")),
            "seat": q("select count(*) from 혼밥가게 where 일인석 is not null")[0][0],
            "noPrice": [s["name"] for s in S if not s["price"]],
            "checked": q("select 마지막확인일, count(*) from 식당 group by 1"),
            "settings": dict(q("select 이름, 값 from 설정")),
            "cntBuckets": [sum(1 for s in S if lo <= s["cnt"] < hi) for lo, hi in ((5, 20), (20, 50), (50, 100), (100, 300), (300, 10**9))],
            "priceBuckets": [sum(1 for s in S if s["price"] and lo <= s["price"] < hi) for lo, hi in ((0, 8001), (8001, 12001), (12001, 10**9))],
            "queue": queue, "menus": q("select count(*) from 주요메뉴")[0][0],
        }
    finally:
        con.close()


def write(db=real_stores.DB):
    os.makedirs(OUT, exist_ok=True)
    S, made = stores(db)
    head = f"/* 혼밥DB 동성로 ({made.get('만든날', '')}) {len(S)}곳. agents/discover_data.py 로 만든 파일 — 직접 고치지 말 것 */\n"
    for name, var, data in (("stores.js", "DISCOVER_STORES", S), ("admin_data.js", "DISCOVER_ADMIN", admin(db))):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(head + f"window.{var}=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    return len(S)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(f"/discover/ 데이터 파일에 가게 {write()}곳을 넣었어요.")
