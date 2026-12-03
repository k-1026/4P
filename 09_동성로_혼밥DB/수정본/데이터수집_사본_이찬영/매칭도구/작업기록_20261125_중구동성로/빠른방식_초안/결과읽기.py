"""Aside가 준 빠른 방식 CSV를 읽어 빠진 가게·잘못된 값을 확인하고 판정을 붙인다 (초안, 사용자 확인 전).

python -I 결과읽기.py 결과함 [--key 10] [--bowl 업종기준|모름]
결과함에는 Aside 답을 그대로 저장한 .csv/.txt를 넣는다(앞뒤에 다른 글이 있어도 됨).
"""
import argparse
import csv
import glob
import io
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(BASE))
from judge_signals import ENTRY_NO, TIME  # noqa: E402
# judge_web_pilot.DISTRUST와 같음: 'N인분 가격'을 적고도 2인분부터 받는 곳이 있는 업종
DISTRUST = {"돼지고기 구이/찜", "소고기 구이/찜", "닭/오리고기 구이/찜", "곱창 전골/구이", "요리 주점", "횟집",
            "해산물 구이/찜", "족발/보쌈", "복 요리 전문", "마라탕/훠궈"}
VAL = ("2인분이상", "일부메뉴2인분", "1인표기", "가격만", "없음")
PLACE = ("네이버메뉴", "네이버사진", "카카오메뉴", "카카오사진", "사장님글", "없음")


def rows_of(path):
    """글 속에서 머리줄을 찾아 (머리줄, 줄들)."""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        t = f.read()
    i = t.find("수집ID")
    if i < 0:
        return None, []
    i = t.rfind("\n", 0, i) + 1
    R = [r for r in csv.reader(io.StringIO(t[i:].split("```")[0])) if r]
    return [h.split("(")[0].strip() for h in R[0]], R[1:]


def num(s):
    m = re.search(r"\d+", (s or "").replace(",", ""))
    return int(m.group()) if m else None


def judge(r, t, key, bowl):
    """(1인분, 근거수준, 혼자). 기준은 사용자 확인 전 초안."""
    v = r["주문판정"]
    if r["찾음"] != "예":
        return "모름", "지도에서 못 찾음", "모름"
    one = {"2인분이상": ("2인분 이상", "확인됨"), "일부메뉴2인분": ("1인분 가능", "추정(일부 메뉴 2인분)"), "1인표기": ("1인분 가능", "확인됨")}.get(v)
    if not one and v == "가격만" and t["업종_소분류"] not in DISTRUST:
        one = ("1인분 가능", "추정(한 그릇 가격)")
    if not one and bowl == "업종기준" and t["업종_갈래"] == "한 그릇 업종":
        one = ("1인분 가능", "업종 기준")
    one = one or ("모름", "근거 없음")
    n = num(r["혼밥키워드수"])
    w = r["혼자문구"].strip()
    if w and TIME.search(w):   # 시간 조건은 판정에 쓰지 않음 (사용자 결정 11-25)
        w = ""
    if w and ENTRY_NO.search(w):
        solo = "어려움"
    else:
        solo = "가능(확인)" if w else "가능(추정)" if n is not None and n >= key else "모름"
    return one[0], one[1], solo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--key", type=int, default=10)
    ap.add_argument("--bowl", choices=("업종기준", "모름"), default="모름")
    a = ap.parse_args()
    T = {}
    for p in glob.glob(os.path.join(BASE, "*", "대상목록.csv")) + glob.glob(os.path.join(a.dir, "대상목록.csv")):
        with open(p, encoding="utf-8-sig", newline="") as f:
            T.update({r["수집ID"]: r for r in csv.DictReader(f)})
    out, seen = [], set()
    for p in sorted(glob.glob(os.path.join(a.dir, "*.csv")) + glob.glob(os.path.join(a.dir, "*.txt"))):
        b = os.path.basename(p)
        if b.startswith(("대상목록", "판정결과")):
            continue
        head, R = rows_of(p)
        if not head:
            print("머리줄 없음:", b)
            continue
        for x in R:
            if len(x) != len(head):
                print("칸 수가 다름:", b, x[0][:40])
                continue
            r = dict(zip(head, x))
            i = r["수집ID"].strip()
            bad = [] if i in T else ["모르는 수집ID"]
            if i in seen:
                bad.append("같은 가게가 두 번")
            if r["찾음"] == "예" and r["주문판정"] not in VAL:
                bad.append("주문판정 값이 다름: " + r["주문판정"])
            if r["찾음"] == "예" and r["근거위치"] not in PLACE:
                bad.append("근거위치 값이 다름: " + r["근거위치"])
            if r["주문판정"] in VAL[:4] and r["찾음"] == "예" and not r["주문근거"].strip():
                bad.append("근거 문구가 빔")
            if bad:
                print("확인:", b, r.get("플랫폼_상호", "")[:20], "/", ", ".join(bad))
            if i in T and i not in seen:
                seen.add(i)
                o, lv, s = judge(r, T[i], a.key, a.bowl)
                out.append(dict(수집ID=i, 상호=T[i]["상호"], 업종=T[i]["업종_소분류"], 일인분=o, 근거수준=lv, 혼자=s, 확인할것="; ".join(bad),
                                **{k: r.get(k, "") for k in ("찾음", "주문판정", "주문근거", "근거위치", "대표메뉴", "혼자문구", "혼밥키워드수", "링크", "메모")}))
    if not out:
        print("읽은 가게가 없음")
        return
    with open(os.path.join(a.dir, "판정결과.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(out)
    print("읽은 가게", len(out))
    for c in ("일인분", "근거수준", "혼자", "주문판정"):
        print(c, dict(Counter(r[c] for r in out)))


if __name__ == "__main__":
    main()
