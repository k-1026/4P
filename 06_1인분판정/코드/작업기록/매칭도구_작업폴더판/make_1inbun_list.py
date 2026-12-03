"""1인분 가능으로 판정된 가게만 모은 목록 (2026-11-23).

쓰는 법 (매칭도구 폴더에서):
  python -I make_1inbun_list.py 출력.csv [출력.xlsx] [--sample 대구전역_판정.csv]

넣는 자료 (읽기만 함):
  - 달서구 최종판정 ../원본자료/2인분식당_최종판정_20261121.csv  (최종_최소주문 = 1인분가능_확정)
  - 대구 전역 표본 판정(--sample, 있을 때만)                    (최소주문_판정 = 1인분가능_확정, 달서구 줄은 위 최종판정 값을 씀)
  - 혼밥 검색 종합 작업기록_20261123_합치기/혼밥검색종합_음식점.csv (1인분_최소주문판정 = 1인분가능_확정)

시트:
  1인분가능_확정       최소주문 판정이 1인분가능_확정인 가게 (판정 기준: 수집안내 3장)
  참고_혼자입장가능    최소주문은 미상이지만 1인입장이 '가능'으로 판정된 가게 (1인분 가능 근거는 아님)
같은 가게가 여러 자료에 있으면 줄을 나누지 않고 그대로 둔다(출처 칸으로 구분). 비율은 내지 않는다(D등급).
"""
import csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AREA = {"JG": "중구", "DG": "동구", "SG": "서구", "NG": "남구", "BG": "북구", "SS": "수성구", "DS": "달서구", "DC": "달서구",
        "DSG": "달성군", "GW": "군위군", "DSR": "중구(동성로 층)"}
COLS = ["출처", "ID", "구군", "상호", "업종", "도로명주소", "최소주문_판정", "1인입장_판정", "혼밥_유형", "근거", "근거_링크", "메모"]


def col(row, prefix):
    for k in row:
        if k.startswith(prefix):
            return row[k] or ""
    return ""


def main():
    a = sys.argv[1:]
    sample = a[a.index("--sample") + 1] if "--sample" in a else ""
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--sample")]
    out_csv = pos[0]; out_xlsx = pos[1] if len(pos) > 1 else ""

    form = {r["수집ID"]: r for r in csv.DictReader(open(os.path.join(ROOT, "원본자료", "2인분식당_수집양식_대구전역표본_사전입력.csv"), encoding="utf-8-sig"))}
    fin = list(csv.DictReader(open(os.path.join(ROOT, "원본자료", "2인분식당_최종판정_20261121.csv"), encoding="utf-8-sig")))
    one, entry = [], []

    def add(rec, mo, en):
        if mo.startswith("1인분가능"):
            one.append(rec)
        elif en == "가능":
            entry.append(rec)

    for r in fin:
        f = form.get(r["수집ID"], {})
        rec = {"출처": "우리 표본(달서구 최종판정)", "ID": r["수집ID"], "구군": "달서구", "상호": r["상호"],
               "업종": r["상권_업종소분류"], "도로명주소": f.get("도로명주소", ""), "최소주문_판정": r["최종_최소주문"],
               "1인입장_판정": r["최종_1인입장"], "혼밥_유형": r["최종_혼밥유형"], "근거": r.get("블로그_근거", ""),
               "근거_링크": "", "메모": r["최종_메모"]}
        add(rec, r["최종_최소주문"], r["최종_1인입장"])

    if sample:
        for r in csv.DictReader(open(sample, encoding="utf-8-sig")):
            sid = r["수집ID"]
            if sid.startswith(("DS-", "DC-")):
                continue  # 달서구는 최종판정 값을 씀
            mo, en = col(r, "최소주문_판정"), col(r, "1인입장_판정")
            rec = {"출처": "우리 표본(대구 전역 지도 수집 판정)", "ID": sid, "구군": AREA.get(sid.split("-")[0], ""),
                   "상호": r["상호"], "업종": col(r, "상권_업종소분류"), "도로명주소": col(r, "도로명주소"),
                   "최소주문_판정": mo, "1인입장_판정": en, "혼밥_유형": col(r, "혼밥_유형"),
                   "근거": col(r, "근거1_원문"), "근거_링크": col(r, "근거1_URL"),
                   "메모": "; ".join(x for x in (col(r, "검토필요"), col(r, "블로그_판정경로")) if x)}
            add(rec, mo, en)

    hb = os.path.join(HERE, "작업기록_20261123_합치기", "혼밥검색종합_음식점.csv")
    for r in csv.DictReader(open(hb, encoding="utf-8-sig")):
        rec = {"출처": "혼밥 검색 종합(1인분 쪽 자료)", "ID": r["혼밥ID"], "구군": r["구군"], "상호": r["상호명"],
               "업종": r["카테고리"], "도로명주소": r["도로명주소"], "최소주문_판정": r["1인분_최소주문판정"],
               "1인입장_판정": r["1인입장판정"], "혼밥_유형": "", "근거": r["판정근거_원문"],
               "근거_링크": r["네이버링크"] or r["카카오링크"], "메모": r["판정근거"]}
        add(rec, r["1인분_최소주문판정"], r["1인입장판정"])

    order = ["중구", "중구(동성로 층)", "동구", "서구", "남구", "북구", "수성구", "달서구", "달성군", "군위군"]
    key = lambda r: (order.index(r["구군"]) if r["구군"] in order else 99, r["출처"], r["ID"])
    one.sort(key=key); entry.sort(key=key)
    with open(out_csv, "w", encoding="utf-8-sig", newline="", errors="replace") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(one)

    from collections import Counter
    print("1인분가능_확정", len(one), Counter((r["구군"], r["출처"]) for r in one).most_common())
    print("참고_혼자입장가능", len(entry))
    if out_xlsx:
        import openpyxl
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "안내"
        for line in ["대구 '1인분 가능' 판정 가게 목록",
                     f"1인분가능_확정 {len(one)}곳 / 참고_혼자입장가능 {len(entry)}곳",
                     "1인분가능_확정 기준(수집안내 3장): '1인 세트·혼밥 메뉴·1인분 주문 가능'처럼 혼자 주문을 직접 말하는 메뉴 표기나 사장님 답글, '1인 1메뉴' 가게 규칙",
                     "'안창살(1인분)'처럼 값 단위로만 쓴 1인분, 배달앱 메뉴, 리뷰 키워드는 근거로 보지 않음",
                     "참고_혼자입장가능: 최소주문은 미상이고 혼자 가도 된다는 근거만 있는 곳(1인분 가능 근거 아님)",
                     "출처별로 수집 방법이 달라 합쳐서 비율을 내지 않음(리뷰·메뉴 수집 D등급)"]:
            ws.append([line])
        for name, rows in (("1인분가능_확정", one), ("참고_혼자입장가능", entry)):
            s = wb.create_sheet(name); s.append(COLS)
            for r in rows:
                s.append([r.get(k, "") for k in COLS])
        wb.save(out_xlsx)
    print("→", out_csv, out_xlsx)


if __name__ == "__main__":
    main()
