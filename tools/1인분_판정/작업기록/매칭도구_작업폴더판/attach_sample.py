"""1인분·2인분이상 합본에 우리 무작위 표본(904곳) 판정을 붙인다 (2026-11-23).

쓰는 법:
  python -I attach_sample.py 합본.csv 표본판정.csv 달서구_최종판정.csv 작업폴더 결과.csv [결과.xlsx]

- 합본·표본 파일은 읽기만 하고 새 파일을 쓴다.
- 표본(왼쪽) ↔ 합본(오른쪽)을 store_match.py(상호+도로명주소)로 맞춘다. A·B·C만 같은 가게로 잇는다.
- 달서구(DS/DC)는 2인분식당_최종판정_20261121.csv 값(A·D 대조+손확인)을 쓴다.
- 합본에 없는 표본 가게는 출처 '표본만'으로 새 줄을 붙인다.
- 출처 칸은 그대로 두고, '표본에도 있음' 칸과 '표본_*' 칸을 더한다.
"""
import csv, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def col(row, prefix):
    for k in row:
        if k.startswith(prefix):
            return row[k]
    return ""


def main():
    merged, sample, final, work, out_csv = sys.argv[1:6]
    out_xlsx = sys.argv[6] if len(sys.argv) > 6 else ""
    os.makedirs(work, exist_ok=True)
    m_csv = os.path.join(work, "매칭결과_표본_vs_합본.csv")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "store_match.py"), sample, merged, m_csv,
                    "--l-name", "상호", "--l-addr", "도로명주소", "--l-gu", "구군",
                    "--r-name", "상호", "--r-addr", "도로명주소", "--r-gu", "구군", "--r-id", "통합ID", "--r-branch", "-"],
                   check=True)
    U = list(csv.DictReader(open(merged, encoding="utf-8-sig")))
    base_cols = list(U[0].keys())
    Uby = {u["통합ID"]: u for u in U}
    fin = {r["수집ID"]: r for r in csv.DictReader(open(final, encoding="utf-8-sig"))}
    add_cols = ["표본에도_있음", "표본_수집ID", "표본_층", "표본_매칭단계", "표본_최소주문", "표본_인분", "표본_적용범위",
                "표본_1인입장", "표본_시간대조건", "표본_혼밥유형", "표본_근거1_원문", "표본_근거1_URL", "표본_판정출처"]
    extra = []
    # D단계(주소만 같음) 손확인: 작업폴더의 손확인_표본_D단계_같은가게_*.csv
    manual = {}
    for fn in sorted(os.listdir(work)):
        if fn.startswith("손확인_표본_D단계_같은가게") and fn.endswith(".csv"):
            for r in csv.DictReader(open(os.path.join(work, fn), encoding="utf-8-sig")):
                if r["판단"] == "같은 가게":
                    manual[r["수집ID"]] = r["통합ID"]
    for s in csv.DictReader(open(m_csv, encoding="utf-8-sig")):
        sid = s["수집ID"]
        p = sid.split("-")
        layer = "2인분 후보" if (p[0] == "DS" or (len(p) > 2 and p[1] == "S")) else "비교 업종"
        if sid in fin:
            f = fin[sid]
            v = dict(표본_최소주문=col(f, "최종_최소"), 표본_인분=col(f, "최종_인분"), 표본_적용범위=col(f, "최종_범위"),
                     표본_1인입장=col(f, "최종_1인"), 표본_시간대조건=col(f, "최종_시간"), 표본_혼밥유형=col(f, "최종_혼밥"),
                     표본_근거1_원문="", 표본_근거1_URL="", 표본_판정출처="달서구 최종판정(A·D 대조+손확인)")
        else:
            v = dict(표본_최소주문=col(s, "최소주문_판정") or "수집 결과 없음", 표본_인분=col(s, "최소주문_인분"),
                     표본_적용범위=col(s, "조건_적용범위"), 표본_1인입장=col(s, "1인입장_판정"), 표본_시간대조건=col(s, "시간대"),
                     표본_혼밥유형=col(s, "혼밥_유형"), 표본_근거1_원문=col(s, "근거1_원문"), 표본_근거1_URL=col(s, "근거1_URL"),
                     표본_판정출처="Aside 지도 수집 판정" + (" + 블로그" if col(s, "블로그_판정경로") else ""))
        v.update(표본에도_있음="예", 표본_수집ID=sid, 표본_층=layer, 표본_매칭단계=s["매칭_단계"])
        uid = s.get("매칭_ID", "") if s["매칭_단계"][:1] in "ABC" else ""
        if not uid and sid in manual:
            uid = manual[sid]; v["표본_매칭단계"] = s["매칭_단계"] + "→손확인(같은 가게)"
        if uid and uid in Uby and not Uby[uid].get("표본_수집ID"):
            Uby[uid].update(v)
        else:
            row = {"출처": "표본만", "구군": s["구군"], "상호": s["상호"], "도로명주소": s["도로명주소"],
                   "인허가_관리번호": col(s, "관리번호"), "손확인_후보": s.get("매칭_같은주소_다른상호", "")}
            row.update(v); extra.append(row)
    out = U + extra
    for i, r in enumerate(out, 1):
        r.setdefault("통합ID", "")
        if not r["통합ID"]:
            r["통합ID"] = f"U-S{i:04d}"
    cols = base_cols + add_cols
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(out)

    from collections import Counter
    order = ["중구", "동구", "서구", "남구", "북구", "수성구", "달서구", "달성군", "군위군"]
    summ = [["구군", "합친 가게 수", "양쪽", "2인분이상쪽만", "1인분쪽만(혼밥 검색)", "표본만", "표본과 겹친 합본 가게"]]
    c = Counter((r["구군"], r["출처"]) for r in out)
    ov = Counter(r["구군"] for r in U if r.get("표본_수집ID"))
    for g in order:
        summ.append([g, sum(v for (gg, _), v in c.items() if gg == g), c[(g, "양쪽")], c[(g, "2인분이상쪽만")],
                     c[(g, "1인분쪽만(혼밥 검색)")], c[(g, "표본만")], ov[g]])
    summ.append(["합계"] + [sum(r[i] for r in summ[1:]) for i in range(1, 7)])
    for s in summ:
        print(s)
    # 겹친 곳의 판정 대조
    cmp = Counter((r["출처"], r.get("2인분쪽_최소주문", "") or "-", r["표본_최소주문"]) for r in U if r.get("표본_수집ID"))
    print("겹친 곳 (합본 출처, 2인분쪽 판정, 표본 판정):", cmp.most_common())

    if out_xlsx:
        import openpyxl
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "요약"
        for s in summ:
            ws.append(s)
        ws.append([])
        for note in ["출처: 1인분쪽 = 네이버·카카오 '혼밥' 검색 종합 / 2인분이상쪽 = 다른 세션 844곳 / 표본 = 인허가 무작위 표본 904곳(우리 판정)",
                     "표본 매칭: 상호+도로명주소(store_match.py A·B·C). 합본에 없는 표본 가게는 '표본만' 줄로 붙임",
                     "달서구 표본은 최종판정(A·D 대조+손확인), 나머지 구·군은 지도 수집 판정(+블로그 확인)",
                     "비율은 무작위 표본(구·군별 정리 파일)에서만 보고, 이 합본은 가게 목록·대조용(리뷰·메뉴 수집 D등급)"]:
            ws.append([note])
        for name, cond in [("합본", lambda r: True), ("표본과겹침", lambda r: r.get("표본_수집ID") and r["출처"] != "표본만"),
                           ("표본만", lambda r: r["출처"] == "표본만")]:
            s = wb.create_sheet(name); s.append(cols)
            for r in out:
                if cond(r):
                    s.append([r.get(k, "") for k in cols])
        wb.save(out_xlsx)
    print("→", out_csv, out_xlsx)


if __name__ == "__main__":
    main()
