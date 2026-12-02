"""Aside가 준 빠른 방식(지시문_v2) CSV를 읽어 빠진 가게·잘못된 값을 확인하고 판정을 붙인다.

python -I 결과읽기_v2.py <결과함> [--key 10] [--bowl 모름|업종기준]
결과함에는 대상목록.csv와, Aside 답을 그대로 저장한 .csv/.txt를 넣는다(앞뒤에 다른 글이 있어도 됨).

사용자 결정 (2026-11-25): 주요 요리 기준, 하나라도 혼자 시킬 수 있으면 가능, 크기·세트뿐이면 불가능,
크기에 1인이 들어 있거나 무게로 파는 것은 가능, 시간이 붙은 말은 세지 않음.
아직 정하지 않음: --key(혼밥하기 좋아요 몇 명부터 가능인지), --bowl(메뉴 정보가 없는 한 그릇 업종).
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
d = os.path.dirname(os.path.abspath(__file__))   # 이 파일보다 위쪽에서 judge_signals.py가 있는 폴더(매칭도구)를 찾는다
while not os.path.exists(os.path.join(d, "judge_signals.py")):
    if d == os.path.dirname(d):
        raise SystemExit("judge_signals.py를 찾지 못함 (매칭도구 폴더 안에서 실행)")
    d = os.path.dirname(d)
sys.path.insert(0, d)
from judge_signals import ENTRY_NO  # noqa: E402
from judge_web_pilot import DISTRUST  # noqa: E402

VAL = ("전체조건", "1인표기", "일부조건", "단품가격", "크기1인", "크기세트만", "없음")
PLACE = ("네이버메뉴", "네이버사진", "카카오메뉴", "카카오사진", "사장님글", "없음")
COLS = ("수집ID", "찾음", "플랫폼_상호", "주문판정", "주문근거", "근거위치", "최소인분", "주요요리", "혼자주문메뉴", "안되는메뉴",
        "다른메뉴", "혼자문구", "혼밥키워드수", "링크", "메모")
TIMEW = re.compile(r"런치|디너|점심|저녁|아침|브레이크|피크|평일|주말|공휴일|[월화수목금토일]요일|오전|오후|시간대|\d{1,2}\s*시(?!간)|\d{1,2}:\d{2}"
                   r"|(?<![가-힣])[월화수목금토일]\s*[~\-–,·/]\s*[월화수목금토일](?![가-힣])"
                   r"|(?<![가-힣])[월화수목금토일]([\s~\-–,·/]*[월화수목금토일])*\s*(한정|에만|만(?![가-힣]))")
SOLO_NO = re.compile(r"금지|사절|불가|거절|안\s*(받|돼|됩|되|된)|받지\s*(않|못)|못\s*(받|드|오|먹)|어렵|어려|힘들|곤란|삼가|죄송|자제")
NEG = re.compile(r"(거절|거부|사절|금지|제한)\s*(하지[는도]?|을?\s*하지)?\s*(않|안\s*해|안\s*합)|(어렵|힘들|곤란하)지[는도]?\s*(도\s*)?않|불가능?\s*하지\s*않|부담\s*(갖지|가지지)\s*(마|말|않)")   # 거절을 부정하는 말
SOLO_OK = re.compile(r"가능|환영|좋|편하|편히|메뉴|세트|정식|한상|나홀로|부담\s*없|괜찮|OK|오케이|혼밥러|혼밥족|혼밥하", re.I)


def rows_of(path):
    """글 속에서 머리줄을 찾아 (머리줄, 줄들, 중단 여부)."""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        t = f.read()
    stopped = "중단: 접속 확인" in t
    pos, first = 0, None
    for line in t.splitlines(True):   # 칸 이름이 모두 있는 줄이 머리줄. 설명 글에 '수집ID'가 나와도 건너뛴다
        if "수집ID" in line:
            head = [h.split("(")[0].strip() for h in next(csv.reader([line]))]
            first = first or head
            if all(c in head for c in COLS):
                return head, [r for r in csv.reader(io.StringIO(t[pos + len(line):].split("```")[0])) if r], stopped
        pos += len(line)
    return first, [], stopped


def num(s):
    m = re.search(r"\d+", (s or "").replace(",", ""))
    return int(m.group()) if m else None


def judge(r, t, key, bowl):
    """(주문 판정, 근거 수준, 혼자 입장, 따로 확인)."""
    if r["찾음"] != "예":
        why = {"애매": "같은 가게인지 애매함"}.get(r["찾음"], "지도에서 못 찾음")
        return "모름", why, "모름", "예" if r["찾음"] == "애매" else ""
    v, distrust, check = r["주문판정"], t["업종_소분류"] in DISTRUST, ""
    if v in ("1인표기", "크기1인") and TIMEW.search(r["주문근거"]):   # 시간이 붙은 1인 표기는 세지 않는다
        v, check = "없음", "예"
    if v == "전체조건":
        o = ("불가능", "확인됨(조건 문구)")
    elif v == "크기세트만":
        o = ("불가능", "크기·세트뿐")
    elif v == "1인표기":
        o = ("1인분 가능", "확인됨(1인 표기)")
    elif v == "일부조건":
        o = ("1인분 가능", "추정(다른 주요 요리에 조건 없음)")
        check = "예" if distrust else ""   # 11-24 결정: 불신 업종은 팀이 따로 확인
    elif v == "크기1인":
        o = ("1인분 가능", "추정(1인 크기·무게)")
    elif v == "단품가격" and not distrust:
        o = ("1인분 가능", "추정(단품 가격)")
    elif v == "단품가격":
        o = ("모름", "1인분 가격을 믿기 어려운 업종")
    elif bowl == "업종기준" and t["업종_갈래"] == "한 그릇 업종":
        o = ("1인분 가능", "업종 기준")
    else:
        o = ("모름", "시간이 붙은 1인 표기뿐" if check else "근거 없음")
    n, w = num(r["혼밥키워드수"]), r["혼자문구"].strip()
    if TIMEW.search(w):
        w = ""
    plain = NEG.sub(" ", w)
    if ENTRY_NO.search(plain) or SOLO_NO.search(plain):
        solo = "어려움"
    elif w and (SOLO_OK.search(w) or plain != w):
        solo = "가능(확인)"
    else:
        solo = "가능(추정)" if n is not None and n >= key else "모름"
        check = "예" if w else check   # 환영인지 거절인지 알 수 없는 말은 사람이 본다
    return o[0], o[1], solo, check


def problems(r, i, T, seen):
    bad = [] if i in T else ["모르는 수집ID"]
    if i in seen:
        bad.append("같은 가게가 두 번")
    if r["찾음"] not in ("예", "애매", "아니오"):
        bad.append("찾음 값이 다름: " + r["찾음"])
    if r["찾음"] != "예":
        return bad
    if r["주문판정"] not in VAL:
        bad.append("주문판정 값이 다름: " + r["주문판정"])
    if r["근거위치"] not in PLACE:
        bad.append("근거위치 값이 다름: " + r["근거위치"])
    if r["주문판정"] in VAL[:6]:
        if not r["주문근거"].strip():
            bad.append("근거 문구가 빔")
        if not r["주요요리"].strip():
            bad.append("주요 요리가 빔")
    if r["주문판정"] in ("전체조건", "일부조건") and not num(r["최소인분"]):
        bad.append("최소인분이 빔")
    if r["주문판정"] in ("1인표기", "일부조건", "크기1인") and not r["혼자주문메뉴"].strip():
        bad.append("혼자주문메뉴가 빔")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--key", type=int, default=10)
    ap.add_argument("--bowl", choices=("업종기준", "모름"), default="모름")
    a = ap.parse_args()
    with open(os.path.join(a.dir, "대상목록.csv"), encoding="utf-8-sig", newline="") as f:
        T = {r["수집ID"]: r for r in csv.DictReader(f)}
    out, seen = [], set()
    for p in sorted(glob.glob(os.path.join(a.dir, "*.csv")) + glob.glob(os.path.join(a.dir, "*.txt"))):
        b = os.path.basename(p)
        if b in ("대상목록.csv", "판정결과.csv", "진행.txt") or b.startswith("err_"):
            continue
        head, R, stopped = rows_of(p)
        if stopped:
            print("중단됨(접속 확인):", b)
        if not head or any(c not in head for c in COLS):
            print("머리줄이 없거나 다름:", b, [c for c in COLS if c not in (head or [])])
            continue
        for x in R:
            if len(x) != len(head):
                if not x[0].startswith("중단"):
                    print("칸 수가 다름:", b, x[0][:40])
                continue
            r = {h: v.strip() for h, v in zip(head, x)}
            i = r["수집ID"]
            bad = problems(r, i, T, seen)
            if bad:
                print("확인:", b, r["플랫폼_상호"][:20] or i, "/", ", ".join(bad))
            if i in T and i not in seen:
                seen.add(i)
                o, lv, s, c = judge(r, T[i], a.key, a.bowl)
                out.append({"수집ID": i, "상호": T[i]["상호"], "업종": T[i]["업종_소분류"], "주문": o, "근거수준": lv, "혼자": s, "따로_확인": c,
                            "형식_확인": "; ".join(bad), **{k: r[k] for k in COLS[1:]}})
    miss = [T[i]["상호"] for i in T if i not in seen]
    print(f"읽은 가게 {len(out)}/{len(T)}", ("빠진 가게: " + ", ".join(miss)) if miss else "")
    if not out:
        return
    with open(os.path.join(a.dir, "판정결과.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), quoting=csv.QUOTE_ALL)
        w.writeheader()
        w.writerows(out)
    for c in ("주문", "근거수준", "혼자", "찾음"):
        print(c, dict(Counter(r[c] for r in out)))
    print("따로 확인", sum(r["따로_확인"] == "예" for r in out), "형식 확인", sum(bool(r["형식_확인"]) for r in out))


if __name__ == "__main__":
    main()
