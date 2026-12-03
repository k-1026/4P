"""1인분 쪽 목록(네이버·카카오 '혼밥' 검색 종합)과 2인분 이상 목록(다른 세션 844곳)을 가게 한 줄로 합친다 (2026-11-23).

쓰는 법:
  python -I merge_1inbun_2inbun.py 혼밥종합.xlsx 2인분이상.csv 작업폴더 결과.csv [결과.xlsx]

- 두 원본은 읽기만 한다. 혼밥 xlsx는 '종합' 시트에서 '참고 시트(비음식점·카페)' 줄을 뺀다.
- 맞추기는 store_match.py(상호+도로명주소, 매칭규칙.md)로 한다. A·B·C 단계만 같은 가게로 잇고,
  D(주소만 같음)·없음은 잇지 않고 '손확인_후보' 칸에 남긴다.
- 출처 칸: 양쪽 / 1인분쪽만(혼밥 검색) / 2인분이상쪽만.
- 혼밥 검색에 나왔다고 1인분 가능으로 보지 않는다(그쪽 판정 칸 그대로 옮김, 대부분 '미상').
"""
import csv, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def short(col_name):
    return col_name.split("(")[0]


def main():
    xlsx, two_csv, work, out_csv = sys.argv[1:5]
    out_xlsx = sys.argv[5] if len(sys.argv) > 5 else ""
    import openpyxl
    os.makedirs(work, exist_ok=True)

    # 1) 혼밥 종합 → csv (ID 붙이기)
    ws = openpyxl.load_workbook(xlsx, read_only=True)["종합"]
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(h) for h in rows[0]]
    H = []
    for r in rows[1:]:
        d = {k: ("" if v is None else str(v)) for k, v in zip(hdr, r)}
        if not d["상호명"] or d["1인분_최소주문판정"].startswith("(참고"):
            continue
        d["혼밥ID"] = f"H-{len(H) + 1:04d}"
        H.append(d)
    h_csv = os.path.join(work, "혼밥검색종합_음식점.csv")
    with open(h_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["혼밥ID"] + hdr); w.writeheader(); w.writerows(H)

    # 2) 혼밥(왼쪽) ↔ 844(오른쪽) 매칭
    m_csv = os.path.join(work, "매칭결과_혼밥_vs_2인분이상.csv")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "store_match.py"), h_csv, two_csv, m_csv,
                    "--l-name", "상호명", "--l-addr", "도로명주소", "--l-gu", "구군",
                    "--r-name", "상호", "--r-addr", "도로명주소", "--r-gu", "구군", "--r-id", "수집ID", "--r-branch", "-"],
                   check=True)
    M = {r["혼밥ID"]: r for r in csv.DictReader(open(m_csv, encoding="utf-8-sig"))}
    T = [{short(k): v for k, v in r.items()} for r in csv.DictReader(open(two_csv, encoding="utf-8-sig"))]
    Tby = {t["수집ID"]: t for t in T}
    # D단계 손확인(같은 가게로 본 곳). 작업폴더의 손확인_D단계_같은가게_*.csv
    manual = {}
    for fn in sorted(os.listdir(work)):
        if fn.startswith("손확인_D단계_같은가게") and fn.endswith(".csv"):
            for r in csv.DictReader(open(os.path.join(work, fn), encoding="utf-8-sig")):
                if r["판단"] == "같은 가게":
                    manual[r["혼밥ID"]] = r["수집ID"]

    cols = ["통합ID", "출처", "구군", "상호", "도로명주소", "매칭_단계",
            "혼밥ID", "혼밥쪽_상호", "혼밥쪽_카테고리", "혼밥쪽_업종군", "혼밥쪽_1인분판정", "혼밥쪽_1인입장", "상호에_혼밥",
            "혼밥하기좋아요_태그수", "혼밥쪽_근거원문", "네이버링크", "카카오링크", "인허가_관리번호",
            "2인분쪽_수집ID", "2인분쪽_상호", "2인분쪽_최소주문", "2인분쪽_적용범위", "2인분쪽_1인입장", "2인분쪽_시간대제한",
            "2인분쪽_대표메뉴", "2인분쪽_근거1_원문", "2인분쪽_근거1_URL", "2인분쪽_근거2_원문", "손확인_후보"]
    out, used = [], set()

    def two_part(t):
        return {"2인분쪽_수집ID": t["수집ID"], "2인분쪽_상호": t["상호"], "2인분쪽_최소주문": t["최소주문_판정"],
                "2인분쪽_적용범위": t["조건_적용범위"], "2인분쪽_1인입장": t["1인입장_판정"], "2인분쪽_시간대제한": t["시간대제한"],
                "2인분쪽_대표메뉴": t["대표메뉴"], "2인분쪽_근거1_원문": t["근거1_원문"], "2인분쪽_근거1_URL": t["근거1_URL"],
                "2인분쪽_근거2_원문": t["근거2_원문"]}

    for h in H:
        m = M.get(h["혼밥ID"], {})
        step = m.get("매칭_단계", "")
        tid = m.get("매칭_ID", "") if step[:1] in "ABC" else ""
        if not tid and h["혼밥ID"] in manual:
            tid = manual[h["혼밥ID"]]; step = step + "→손확인(같은 가게)"
        rec = {"구군": h["구군"], "상호": h["상호명"], "도로명주소": h["도로명주소"], "매칭_단계": step,
               "혼밥ID": h["혼밥ID"], "혼밥쪽_상호": h["상호명"], "혼밥쪽_카테고리": h["카테고리"], "혼밥쪽_업종군": h["업종군"],
               "혼밥쪽_1인분판정": h["1인분_최소주문판정"], "혼밥쪽_1인입장": h["1인입장판정"], "상호에_혼밥": h["상호에_혼밥"],
               "혼밥하기좋아요_태그수": h["혼밥하기좋아요_태그수"], "혼밥쪽_근거원문": h["판정근거_원문"],
               "네이버링크": h["네이버링크"], "카카오링크": h["카카오링크"], "인허가_관리번호": h["인허가_관리번호"],
               "손확인_후보": "" if tid else (m.get("매칭_같은주소_다른상호", "") or m.get("매칭_같은상호_다른주소", ""))}
        if tid and tid in Tby:
            rec.update(two_part(Tby[tid])); rec["출처"] = "양쪽"; used.add(tid)
        else:
            rec["출처"] = "1인분쪽만(혼밥 검색)"
        out.append(rec)
    for t in T:
        if t["수집ID"] in used:
            continue
        rec = {"출처": "2인분이상쪽만", "구군": t["구군"], "상호": t["상호"], "도로명주소": t["도로명주소"],
               "인허가_관리번호": t["관리번호"]}
        rec.update(two_part(t)); out.append(rec)

    order = ["중구", "동구", "서구", "남구", "북구", "수성구", "달서구", "달성군", "군위군"]
    src_order = {"양쪽": 0, "2인분이상쪽만": 1, "1인분쪽만(혼밥 검색)": 2}
    out.sort(key=lambda r: (order.index(r["구군"]) if r["구군"] in order else 99, src_order[r["출처"]], r["상호"]))
    for i, r in enumerate(out, 1):
        r["통합ID"] = f"U-{i:04d}"
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(out)

    # 요약
    from collections import Counter
    c = Counter((r["구군"], r["출처"]) for r in out)
    summ = [["구군", "합친 가게 수", "양쪽(혼밥 검색에도 나오는 2인분 이상 가게)", "2인분이상쪽만", "1인분쪽만(혼밥 검색)"]]
    for g in order + ["합계"]:
        f = (lambda s: sum(v for (gg, ss), v in c.items() if ss == s)) if g == "합계" else (lambda s, g=g: c[(g, s)])
        a, b, d = f("양쪽"), f("2인분이상쪽만"), f("1인분쪽만(혼밥 검색)")
        summ.append([g, a + b + d, a, b, d])
    for s in summ:
        print(s)
    print("매칭 단계(혼밥 쪽):", Counter(m.get("매칭_단계", "") for m in M.values()).most_common())

    if out_xlsx:
        wb = openpyxl.Workbook()
        ws = wb.active; ws.title = "요약"
        for s in summ:
            ws.append(s)
        ws.append([])
        for note in ["출처: 1인분쪽 = 네이버·카카오 '혼밥' 검색 종합(혼밥_대구_네이버카카오_종합.xlsx, 참고 시트 21곳 제외)",
                     "      2인분이상쪽 = 다른 세션 대구 2인분 이상 식당 844곳(검색으로 찾은 곳, 무작위 표본 아님)",
                     "맞추기: 상호+도로명주소(store_match.py A·B·C 단계). D(주소만 같음) 125곳은 손확인해 8곳만 같은 가게로 이음, 나머지는 '손확인_후보'에 남김",
                     "'양쪽' = 혼밥 검색에 나오지만 2인분 이상 조건 근거가 있는 가게. 혼밥 검색에 나온 것만으로 1인분 가능으로 보지 않음",
                     "두 목록 모두 검색 기반이라 비율·구군 비교에 쓰지 않음(리뷰·메뉴 수집 D등급)"]:
            ws.append([note])
        ws2 = wb.create_sheet("합본")
        ws2.append(cols)
        for r in out:
            ws2.append([r.get(k, "") for k in cols])
        ws3 = wb.create_sheet("양쪽")
        ws3.append(cols)
        for r in out:
            if r["출처"] == "양쪽":
                ws3.append([r.get(k, "") for k in cols])
        wb.save(out_xlsx)
    print("→", out_csv, out_xlsx)


if __name__ == "__main__":
    main()
