"""요청 흐름별 조회와 잘못된 값 막기 시험. 임시 DB에서만 돈다."""
import os
import sqlite3
import tempfile

from find import detail, search
from make_db import A, build

c = build(os.path.join(tempfile.mkdtemp(), "t.db"))
count = 0


def names(r, box):
    return [x[0] for x in r[box]]


def check(label, cond):
    global count
    print("통과" if cond else "실패", label)
    assert cond, label
    count += 1


INS = ("INSERT INTO 근거(식당ID,항목,적용범위,메뉴명,인분,값,요지,출처,본날,상태) VALUES(?,?,?,?,?,?,?,?,?,?)")


def rejected(*a):
    try:
        c.execute(INS, a)
        return False
    except sqlite3.IntegrityError:
        return True
    finally:
        c.rollback()


r = search(c, "중구", budget=15000)
for k, v in r.items():
    print("  ", k, v)
check("신규 탐색: 1인 메뉴가 예산 안이면 검토전에 나옴", names(r, "검토전") == ["박가네소갈비찜"])
check("사람이 확인한 것이 없으면 확인 칸은 비어 있음", r["확인"] == [])
check("추정은 따로 나옴", names(r, "추정") == ["강릉참쭈꾸미"])
check("가게 전체 3인분은 이유와 함께 빠짐", ("안동갈비", "최소 3인분") in r["뺌"])
check("특정 메뉴 조건을 가게 전체로 넓히지 않음", "어부손씨" in names(r, "확인안됨"))
check("범위 모르는 조건으로 빼지 않음", "온돌방" in names(r, "확인안됨"))
check("근거 없음은 불가가 아님", "기와집생고기" in names(r, "확인안됨"))
check("주소가 다르면 추천에 안 넣음", "후포실비횟집" in names(r, "확인안됨"))
r2 = search(c, "중구", budget=11000)
check("예산 변경: 12,000원 메뉴는 빠지고 11,000원만 남음", "12000" not in str(r2["검토전"]) and "11000" in str(r2["검토전"]))
check("예산 변경: 10,000원이면 빠짐", "박가네소갈비찜" in names(search(c, "중구", budget=10000), "뺌"))
r3 = search(c, "중구", budget=15000, portions=3)
check("조건 완화: 3인분 허용하면 돌아옴(총액 확인 필요)", "안동갈비" in names(r3, "확인안됨"))
check("다른 데: 이미 본 곳 제외", "박가네소갈비찜" not in str(search(c, "중구", skip=(A["박가네"],))))
check("특정 식당: 혼자 입장이 엇갈림", detail(c, A["봉산"])["혼자입장"] == "엇갈림")
check("3년 지난 글은 근거에서 빠짐", detail(c, A["라쿵푸"])["일인메뉴"] == [])
check("근거 부족: 이미 찾아본 기록이 보임", detail(c, A["기와"])["마지막검색"] == ("없음", "2026-11-25"))
check("막음: 확인자 없는 사람확인", rejected(A["기와"], "일인메뉴", None, None, 1, None, "x", "리뷰", "2026-11-25", "사람확인"))
check("막음: 메뉴 이름 없는 특정메뉴", rejected(A["기와"], "최소주문", "특정메뉴", None, 2, None, "x", "리뷰", "2026-11-25", "검토전"))
check("막음: 없는 식당", rejected("없는곳", "혼자입장", None, None, None, "가능", "x", "리뷰", "2026-11-25", "검토전"))
check("막음: 인분 없는 최소주문", rejected(A["기와"], "최소주문", "가게전체", None, None, None, "x", "리뷰", "2026-11-25", "검토전"))
c.execute(INS, (A["안동"], "최소주문", "첫주문", None, 2, None, "시험", "배달메뉴", "2026-11-25", "검토전"))
check("배달 메뉴는 매장 판정에 안 씀", detail(c, A["안동"])["최소주문"] == 3)
c.execute(INS, (A["안동"], "최소주문", "첫주문", None, 2, None, "시험", "사장답글", "2026-11-25", "검토전"))
check("인분이 다르면 엇갈림", detail(c, A["안동"])["최소주문"] == "엇갈림")
c.rollback()
c.close()
print(count, "개 모두 통과")
