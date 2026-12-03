"""수집 장부 만들기 (2026-11-23).

네이버·카카오 가게 페이지 번호(place ID)마다, 어느 작업이 언제 열었고 무엇을 봤는지 한 곳에 모은다.
같은 페이지를 여러 작업이 다시 여는 중복(병목·자동화_점검 B2)을 막기 위한 것.

쓰는 법 (매칭도구 폴더에서):
  python -I build_ledger.py 출력폴더
  (openpyxl이 사용자 폴더에만 깔려 있으면 혼밥 xlsx를 읽지 못하므로, 그때는 --honbap-csv 로
   작업기록_20261123_합치기/혼밥검색종합_음식점.csv 를 준다. 기본값이 그 파일이다.)

넣는 자료 (모두 읽기만 함):
  1) 다른 세션 844곳 원자료: 원본자료/다른세션_대구2인분이상_20261123/원자료/x2_{nv,kk}_{cand,res}.json
  2) 혼밥 검색 종합(혼밥_대구_네이버카카오_종합.xlsx → 작업기록_20261123_합치기/혼밥검색종합_음식점.csv)
  3) 우리 표본 수집: 작업기록_20261121/신호수집_Aside/sig_out_*.csv(달서구), 작업기록_20261123_대구전역/지도수집/out_*.csv

출력:
  수집장부_기록_YYYYMMDD.csv   한 작업이 한 페이지(또는 한 표본 가게)를 연 기록 한 줄
  수집장부_페이지별_YYYYMMDD.csv 장부키(N:번호 / K:번호 / S:표본수집ID)마다 한 줄로 모은 것

장부키: 페이지 번호를 알면 N:네이버번호, K:카카오번호. 우리 표본 중 결과에 페이지 주소가 없는 가게는 S:수집ID.
'2인문구' 칸: 예 = 2인 조건 문구를 찾음 / 아니오 = 열었지만 못 찾음 / 확인 안 함 = 목록만 모음.
이 장부는 '누가 무엇을 봤는지' 기록일 뿐 판정이 아니다. 판정 기준은 바꾸지 않는다.
"""
import csv, glob, io, json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import judge_signals as J

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OTHER = os.path.join(ROOT, "원본자료", "다른세션_대구2인분이상_20261123", "원자료")
NV = re.compile(r"(?:place|restaurant)/(\d{5,})")
KK = re.compile(r"place\.map\.kakao\.com/(\d+)")
cut = lambda s, n=100: re.sub(r"\s+", " ", s or "").strip()[:n]

COLS = ["장부키", "플랫폼", "페이지ID", "작업", "수집일", "상호", "구군", "도로명주소", "카테고리",
        "본_메뉴수", "본_리뷰수", "2인문구", "2인문구_예시", "혼자관련", "연결ID", "링크"]


def link(plat, pid):
    return f"https://map.naver.com/p/entry/place/{pid}" if plat == "네이버" else f"https://place.map.kakao.com/{pid}"


def from_other(rows):
    for plat, tag in (("네이버", "nv"), ("카카오", "kk")):
        cand = json.load(open(os.path.join(OTHER, f"x2_{tag}_cand.json"), encoding="utf-8"))
        res = json.load(open(os.path.join(OTHER, f"x2_{tag}_res.json"), encoding="utf-8"))
        for pid, r in res.items():
            c = cand.get(pid, {})
            hits = (r.get("menuHits") or []) + (r.get("revHits") or []) + (r.get("replyHits") or []) + (r.get("blogHits") or [])
            if plat == "네이버":
                solo = f"혼자태그 {r.get('alone', '')}/동행태그 {r.get('withPeople', '')}"
            else:
                solo = "혼밥 언급" if r.get("compAlone") else ""
            rows.append({"장부키": ("N:" if plat == "네이버" else "K:") + pid, "플랫폼": plat, "페이지ID": pid,
                         "작업": "다른세션 2인분이상 검색(844곳)", "수집일": "2026-11-23",
                         "상호": c.get("name", ""), "구군": c.get("gu", ""), "도로명주소": c.get("road") or r.get("road", ""),
                         "카테고리": c.get("cat") or r.get("cat", ""), "본_메뉴수": r.get("nMenu", ""),
                         "본_리뷰수": r.get("nRev", "") if plat == "네이버" else "",
                         "2인문구": "예" if hits else "아니오", "2인문구_예시": cut(hits[0].get("ctx") or hits[0].get("item", "")) if hits else "",
                         "혼자관련": solo, "연결ID": "", "링크": link(plat, pid)})


def from_honbap(rows, path):
    for h in csv.DictReader(open(path, encoding="utf-8-sig")):
        for plat, rx, col in (("네이버", NV, "네이버링크"), ("카카오", KK, "카카오링크")):
            for pid in set(rx.findall(h.get(col, ""))):
                rows.append({"장부키": ("N:" if plat == "네이버" else "K:") + pid, "플랫폼": plat, "페이지ID": pid,
                             "작업": "혼밥 검색 종합(목록)", "수집일": "2026-11-19",
                             "상호": h["상호명"], "구군": h["구군"], "도로명주소": h["도로명주소"], "카테고리": h.get("카테고리", ""),
                             "본_메뉴수": "", "본_리뷰수": h.get("리뷰수집건수", ""),
                             "2인문구": "확인 안 함", "2인문구_예시": "",
                             "혼자관련": f"혼밥하기좋아요 {h['혼밥하기좋아요_태그수']}" if h.get("혼밥하기좋아요_태그수") else "",
                             "연결ID": h["혼밥ID"], "링크": link(plat, pid)})


def read_aside(path):
    t = open(path, encoding="utf-8", errors="replace").read()
    s = t.find('"수집ID"')
    if s < 0:
        return []
    return [{k.split("(")[0]: (v or "") for k, v in r.items() if k} for r in csv.DictReader(io.StringIO(t[s:].split("```")[0]))]


def from_ours(rows):
    form = {r["수집ID"]: r for r in csv.DictReader(open(os.path.join(ROOT, "원본자료", "2인분식당_수집양식_대구전역표본_사전입력.csv"), encoding="utf-8-sig"))}
    files = [(p, "2026-11-21") for p in sorted(glob.glob(os.path.join(HERE, "작업기록_20261121", "신호수집_Aside", "sig_out_*.csv")))]
    files += [(p, "2026-11-23") for p in sorted(glob.glob(os.path.join(HERE, "작업기록_20261123_대구전역", "지도수집", "out_*.csv")))]
    by = defaultdict(list)
    date = {}
    for p, d in files:
        for r in read_aside(p):
            # Aside 결과에는 초안 표·머리줄이 섞여 있을 수 있다 → 수집양식에 있는 수집ID 줄만 쓴다
            if r.get("수집ID") in form:
                by[r["수집ID"]].append(r); date[r["수집ID"]] = d
    for sid, rs in by.items():
        f = form.get(sid, {})
        urls = " ".join(r.get("근거_URL", "") for r in rs)
        texts = [r.get("근거_원문", "") for r in rs if r.get("근거_원문")]
        cond = [t for t in texts if J.COND2.search(t)]
        n_rev = max([int(x) for x in (r.get("확인한_리뷰수", "") for r in rs) if x.isdigit()] or [0]) or ""
        found = any(r.get("찾음", "") == "예" for r in rs)
        base = {"작업": "우리 표본 지도 수집(Aside)", "수집일": date[sid], "상호": f.get("상호", ""), "구군": f.get("구군", ""),
                "도로명주소": f.get("도로명주소", ""), "카테고리": f.get("상권_업종소분류", ""), "본_메뉴수": "", "본_리뷰수": n_rev,
                "2인문구": ("예" if cond else "아니오") if found else "가게 못 찾음", "2인문구_예시": cut(cond[0]) if cond else "",
                "혼자관련": f"혼자태그 {rs[0].get('혼자_태그수', '')}" if rs[0].get("혼자_태그수") else "", "연결ID": sid}
        ids = [("네이버", p) for p in sorted(set(NV.findall(urls)))] + [("카카오", p) for p in sorted(set(KK.findall(urls)))]
        if not ids:
            rows.append(dict(base, 장부키="S:" + sid, 플랫폼="", 페이지ID="", 링크=""))
        for plat, pid in ids:
            rows.append(dict(base, 장부키=("N:" if plat == "네이버" else "K:") + pid, 플랫폼=plat, 페이지ID=pid, 링크=link(plat, pid)))


def main():
    a = sys.argv[1:]
    out = a[0]
    hb = a[a.index("--honbap-csv") + 1] if "--honbap-csv" in a else os.path.join(HERE, "작업기록_20261123_합치기", "혼밥검색종합_음식점.csv")
    stamp = a[a.index("--date") + 1] if "--date" in a else "20261123"
    rows = []
    from_other(rows); from_honbap(rows, hb); from_ours(rows)
    os.makedirs(out, exist_ok=True)
    p1 = os.path.join(out, f"수집장부_기록_{stamp}.csv")
    with open(p1, "w", encoding="utf-8-sig", newline="", errors="replace") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)

    # 페이지별 요약
    g = defaultdict(list)
    for r in rows:
        g[r["장부키"]].append(r)
    pcols = ["장부키", "플랫폼", "페이지ID", "상호", "구군", "도로명주소", "카테고리", "연 작업 수", "작업들", "마지막 수집일",
             "최대_본_리뷰수", "2인문구(종합)", "2인문구_예시", "연결ID들", "링크"]
    order = {"예": 3, "아니오": 2, "가게 못 찾음": 1, "확인 안 함": 0}
    P = []
    for k, rs in g.items():
        best = max(rs, key=lambda r: order.get(r["2인문구"], 0))
        name_src = next((r for r in rs if r["상호"]), rs[0])
        revs = [int(r["본_리뷰수"]) for r in rs if str(r["본_리뷰수"]).isdigit()]
        P.append({"장부키": k, "플랫폼": rs[0]["플랫폼"], "페이지ID": rs[0]["페이지ID"], "상호": name_src["상호"],
                  "구군": next((r["구군"] for r in rs if r["구군"]), ""), "도로명주소": next((r["도로명주소"] for r in rs if r["도로명주소"]), ""),
                  "카테고리": next((r["카테고리"] for r in rs if r["카테고리"]), ""),
                  "연 작업 수": len({r["작업"] for r in rs}), "작업들": " / ".join(sorted({r["작업"] for r in rs})),
                  "마지막 수집일": max(r["수집일"] for r in rs), "최대_본_리뷰수": max(revs) if revs else "",
                  "2인문구(종합)": best["2인문구"], "2인문구_예시": next((r["2인문구_예시"] for r in rs if r["2인문구_예시"]), ""),
                  "연결ID들": " ".join(sorted({r["연결ID"] for r in rs if r["연결ID"]})), "링크": rs[0]["링크"]})
    P.sort(key=lambda r: r["장부키"])
    p2 = os.path.join(out, f"수집장부_페이지별_{stamp}.csv")
    with open(p2, "w", encoding="utf-8-sig", newline="", errors="replace") as f:
        w = csv.DictWriter(f, fieldnames=pcols); w.writeheader(); w.writerows(P)

    from collections import Counter
    print("기록", len(rows), "줄 / 장부키", len(P))
    print("작업별 기록:", Counter(r["작업"] for r in rows).most_common())
    print("여러 작업이 연 페이지:", Counter(p["연 작업 수"] for p in P).most_common())
    print("겹침 조합:", Counter(p["작업들"] for p in P if p["연 작업 수"] > 1).most_common())
    print("2인문구(종합):", Counter(p["2인문구(종합)"] for p in P).most_common())
    print("→", p1, p2)


if __name__ == "__main__":
    main()
