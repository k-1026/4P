"""대구 전역 판정 결과를 구·군별로 정리한다 (2026-11-23).

쓰는 법:
  python -I summarize_daegu.py 대구전역_판정.csv 달서구_최종판정.csv 출력_요약.csv 출력_목록.csv

- 달서구(DS/DC)는 이미 A·D 대조와 손확인을 거친 `2인분식당_최종판정_20261121.csv` 값을 쓴다.
- 나머지 구·군은 judge_signals.py 판정 그대로(Aside 지도 수집만, 블로그·손확인 전).
- 동성로(DSR)는 구·군 무작위 표본이 아니라 '방문객 동선' 층이라 따로 한 줄로 둔다.
- 리뷰·메뉴 수집은 D등급이라 비율을 내지 않고 가게 수만 센다.
칸 이름이 길어서 앞부분(접두어)으로 찾는다.
"""
import csv, sys
from collections import Counter, OrderedDict

AREA = OrderedDict([("JG", "중구"), ("DG", "동구"), ("SG", "서구"), ("NG", "남구"), ("BG", "북구"),
                    ("SS", "수성구"), ("DS", "달서구"), ("DSG", "달성군"), ("GW", "군위군"), ("DSR", "동성로(방문객 동선)")])


def col(row, prefix):
    for k in row:
        if k.startswith(prefix):
            return row[k]
    return ""


def area_layer(sid):
    p = sid.split("-")
    if p[0] == "DS":
        return "DS", "S"
    if p[0] == "DC":
        return "DS", "C"
    return p[0], p[1]


def main():
    judged, final, out_sum, out_list = sys.argv[1:5]
    rows = list(csv.DictReader(open(judged, encoding="utf-8-sig")))
    fin = {r["수집ID"]: r for r in csv.DictReader(open(final, encoding="utf-8-sig"))}
    recs = []
    for r in rows:
        sid = r["수집ID"]
        a, layer = area_layer(sid)
        if a == "DS" and sid in fin:
            f = fin[sid]
            rec = dict(min=col(f, "최종_최소"), entry=col(f, "최종_1인"), scope=col(f, "최종_범위"), n=col(f, "최종_인분"),
                       time=col(f, "최종_시간"), kind=col(f, "최종_혼밥"), src="달서구 최종판정(A·D 대조+손확인)",
                       ev="", url="", memo=col(f, "최종_메모"))
        else:
            rec = dict(min=col(r, "최소주문_판정"), entry=col(r, "1인입장_판정"), scope=col(r, "조건_적용범위"),
                       n=col(r, "최소주문_인분"), time=col(r, "시간대조건"), kind=col(r, "혼밥_유형"),
                       src="Aside 지도 수집 판정(블로그·손확인 전)", ev=col(r, "근거1_원문"), url=col(r, "근거1_URL"),
                       memo=col(r, "검토필요"))
        rec.update(id=sid, area=AREA.get(a, a), layer="2인분 후보" if layer == "S" else "비교 업종",
                   name=r["상호"], cat=col(r, "상권_업종소분류"), dong=col(r, "행정동"), addr=col(r, "도로명주소"))
        recs.append(rec)

    keys = ["2인분이상_확정", "2인분이상_추정", "1인분가능_확정", "미상"]
    with open(out_sum, "w", encoding="utf-8-sig", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["구·군", "층", "표본 가게 수", "2인분이상 합계(확정+추정)", "2인분이상_확정", "2인분이상_추정",
                    "ㄴ가게 전체", "ㄴ일부 메뉴", "ㄴ3인분 이상 조건", "1인분가능_확정", "미상", "수집 결과 없음",
                    "1인입장_불가", "1인입장_가능", "시간대 조건 있음", "판정 출처"])
        for a in AREA.values():
            for layer in ["2인분 후보", "비교 업종"]:
                g = [x for x in recs if x["area"] == a and x["layer"] == layer]
                if not g:
                    continue
                c = Counter(x["min"] if x["min"] in keys else ("수집없음" if not x["min"].strip() else "미상") for x in g)
                two = [x for x in g if x["min"].startswith("2인분이상")]
                w.writerow([a, layer, len(g), len(two), c["2인분이상_확정"], c["2인분이상_추정"],
                            sum(x["scope"] == "가게 전체" for x in two), sum(x["scope"] == "일부 메뉴" for x in two),
                            sum(x["n"].isdigit() and int(x["n"]) >= 3 for x in two), c["1인분가능_확정"], c["미상"], c["수집없음"],
                            sum(x["entry"] == "불가" for x in g), sum(x["entry"] == "가능" for x in g),
                            sum(bool(x["time"].strip()) for x in g), g[0]["src"]])

    with open(out_list, "w", encoding="utf-8-sig", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["수집ID", "구·군", "층", "상호", "업종소분류", "행정동", "도로명주소", "최소주문_판정", "최소주문_인분",
                    "조건_적용범위", "1인입장_판정", "시간대조건", "혼밥_유형", "근거1_원문", "근거1_URL", "메모", "판정 출처"])
        for x in recs:
            if x["min"].startswith("2인분이상") or x["entry"] == "불가":
                w.writerow([x["id"], x["area"], x["layer"], x["name"], x["cat"], x["dong"], x["addr"], x["min"], x["n"],
                            x["scope"], x["entry"], x["time"], x["kind"], x["ev"], x["url"], x["memo"], x["src"]])
    print("가게", len(recs), "→", out_sum, out_list)


if __name__ == "__main__":
    main()
