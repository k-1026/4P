"""혼밥 DB 시안을 만든다. 원자료는 읽기만 한다.
근거 값은 Claude가 해석한 것이라 모두 '검토전' 또는 '추정'이다. 사람이 본 것은 없다."""
import csv
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(os.path.dirname(HERE), "매칭도구")


def read(*parts):
    with open(os.path.join(TOOL, *parts), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def K(n):
    return "https://place.map.kakao.com/%s" % n


def N(n):
    return "https://map.naver.com/p/entry/place/%s" % n


D = "2026-11-25"
A = dict(온돌="MA010120220808825837", 안동="MA010120220809477963", 어부="MA010120220807994147",
         봉산="MA010120220805052392", 기와="MA0101202512A0038599", 드링크="MA010120220806661059",
         박가네="MA010120220813992865", 후포="MA010120220813560078", 라쿵푸="MA010120220805404794")

# 식당ID, 어디서(v0=중구 목록, d1=1차), 1차ID, 지도상호, 지점상태
STORES = [
    (A["온돌"], "v0", None, "온돌방식당", "맞음"),
    (A["안동"], "v0", None, "안동갈비", "맞음"),
    (A["어부"], "v0", "DG1-00576", "어부손씨", "맞음"),
    (A["봉산"], "v0", None, "봉산동생고기집", "맞음"),
    (A["기와"], "v0", None, "기와집생고기", "맞음"),
    (A["드링크"], "v0", None, None, "못 찾음"),
    (A["박가네"], "v0", "DG1-01510", "박가네소갈비찜", "맞음"),
    (A["후포"], "v0", None, "후포실비횟집", "확인 필요"),
    (A["라쿵푸"], "v0", None, "라쿵푸마라탕 반월당점", "맞음"),
    ("DG1-01340", "d1", "DG1-01340", None, "확인 필요"),
]

# 식당, 항목, 범위, 메뉴, 인분, 값, 가격, 요지, 출처, 링크, 글날짜, 본날, 상태
EV = [
    (A["온돌"], "최소주문", "범위모름", None, 3, None, None, "둘이 갔는데 3인분부터라고 들음. 어떤 메뉴인지 안 적힘", "리뷰", N(15958022), "2025-12-20", D, "검토전"),
    (A["안동"], "최소주문", "가게전체", None, 3, None, None, "기본 주문 3인분부터", "메뉴사진", None, None, D, "검토전"),
    (A["안동"], "최소주문", "가게전체", None, 3, None, None, "기본 주문 3인분부터(네이버와 같은 메뉴판)", "메뉴사진", K(11706638), None, D, "검토전"),
    (A["어부"], "최소주문", "특정메뉴", "산꼼장어 양념볶음", 2, None, 13000, "2인 이상 주문 가능", "메뉴글", K(1816844369), None, D, "검토전"),
    (A["봉산"], "혼자입장", None, None, None, "가능", None, "금요일 저녁에는 혼자 받아 줌", "리뷰", K(1977988495), "2025-03-02", D, "검토전"),
    (A["봉산"], "혼자입장", None, None, None, "불가", None, "토요일 오픈 때는 혼자 안 받아 줌", "리뷰", K(1977988495), "2025-03-02", D, "검토전"),
    (A["박가네"], "일인메뉴", "특정메뉴", "갈비탕", 1, None, 12000, "1인분, 공기밥 포함", "메뉴사진", N(1704521009), None, D, "검토전"),
    (A["박가네"], "일인메뉴", "특정메뉴", "뚝배기소불고기", 1, None, 11000, "1인분, 공기밥 포함", "메뉴사진", N(1704521009), None, D, "검토전"),
    (A["박가네"], "일인메뉴", "특정메뉴", "매운 갈비찜", 1, None, 15000, "혼밥으로 1인분 가능했다는 글", "리뷰", K(236848895), "2025-09-15", D, "검토전"),
    (A["박가네"], "혼자입장", None, None, None, "가능", None, "혼밥하러 들렀다는 글", "리뷰", N(1704521009), "2026-01-16", D, "검토전"),
    (A["후포"], "일인메뉴", "특정메뉴", "장어탕", 1, None, 10000, "1인분 표기. 네이버 주소가 달라 같은 가게인지 확인 필요", "메뉴글", N(1287842920), None, D, "검토전"),
    (A["라쿵푸"], "일인메뉴", "특정메뉴", "마라탕", 1, None, None, "1인용으로는 양이 많다는 글", "리뷰", K(580383920), "2019-04-10", D, "검토전"),
    ("DG1-01340", "일인메뉴", "범위모름", None, 1, None, None, "혼밥 검색에 나옴 + 2인분 자료 없음. 메뉴는 안 봄", "검색추정", K(1380936018), None, "2026-11-23", "추정"),
]

MAP = "네이버·카카오 지도"
LOG = [
    (A["기와"], D, MAP, "없음", "메뉴·사진·리뷰에 인분 표기 없음"),
    (A["드링크"], D, MAP, "못 찾음", "상호·주소로 없음. 폐업인지는 모름"),
    (A["온돌"], D, MAP, "있음", None), (A["안동"], D, MAP, "있음", None), (A["어부"], D, MAP, "있음", None),
    (A["봉산"], D, MAP, "있음", None), (A["박가네"], D, MAP, "있음", None),
    (A["후포"], D, MAP, "있음", "주소 다름"), (A["라쿵푸"], D, MAP, "있음", "3년 지난 글뿐"),
]


def build(path):
    v0 = {r["상가업소번호"]: r for r in read("작업기록_20261125_중구동성로", "웹데이터_중구_v0_20261125.csv")}
    d1 = {r["가게ID"]: r for r in read("작업기록_20261124_대구데이터파일", "대구_혼밥식당_1차_20261124.csv")}
    if os.path.exists(path):
        os.remove(path)
    c = sqlite3.connect(path)
    c.execute("PRAGMA foreign_keys=ON")
    with open(os.path.join(HERE, "schema.sql"), encoding="utf-8") as f:
        c.executescript(f.read())
    c.execute("INSERT INTO 설정 VALUES('글날짜_하한','2023-11-25')")
    for sid, src, one, mapn, st in STORES:
        r = (v0 if src == "v0" else d1)[sid]
        gu, why, kind = ("중구", "상가정보", r["업종_소분류"]) if src == "v0" else (r["구군"], r["좌표_근거"], r["업종_원자료"])
        c.execute("INSERT INTO 식당 VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (sid, r["상호"], mapn, gu, r["도로명주소"], float(r["위도"]) if r["위도"] else None,
                   float(r["경도"]) if r["경도"] else None, why, kind, one, st))
    c.executemany("INSERT INTO 근거(식당ID,항목,적용범위,메뉴명,인분,값,가격,요지,출처,주소링크,글날짜,본날,상태) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", EV)
    c.executemany("INSERT INTO 검색기록(식당ID,찾은날,찾은곳,결과,메모) VALUES(?,?,?,?,?)", LOG)
    c.commit()
    return c


if __name__ == "__main__":
    con = build(os.path.join(HERE, "혼밥_시안.db"))
    for t in ("식당", "근거", "유효근거", "검색기록"):
        print(t, con.execute("SELECT COUNT(*) FROM " + t).fetchone()[0])
    con.close()
