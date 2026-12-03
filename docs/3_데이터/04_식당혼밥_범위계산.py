"""KREI 2025 성인 원자료로 '식당에서 혼자 먹은 횟수'의 가능한 최소·최대를 센다.

실행: python3 04_식당혼밥_범위계산.py <성인_숫자.csv 경로>
개인 응답은 출력하지 않는다. 표준 라이브러리만 쓴다.
"""
import csv
import math
import sys
from itertools import product

POP_DAEGU = 2_017_888  # 대구 20세 이상 (DT_1IN1503, 2025)


def num(row, key):
    return float(row[key]) if row.get(key, "").strip() else 0.0


def bounds(eaten, solo, rest):
    """eaten끼 중 혼자 solo끼, 일반식당 rest끼일 때 겹친 끼니의 최소·최대."""
    return max(0, solo + rest - eaten), min(solo, rest)


def self_check():
    """가능한 배치를 모두 세어 식과 같은지 본다 (0~7끼)."""
    for n in range(8):
        seen = {}
        for a in product((0, 1), repeat=n):
            for b in product((0, 1), repeat=n):
                seen.setdefault((sum(a), sum(b)), set()).add(sum(x & y for x, y in zip(a, b)))
        for (s, r), k in seen.items():
            assert (min(k), max(k)) == bounds(n, s, r), (n, s, r)


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            solo = lo = hi = 0
            for m in "23":  # 2 점심, 3 저녁
                s, q = num(r, f"A1_2_{m}_3"), num(r, f"A1_{m}_2")
                eaten = sum(num(r, f"A1_2_{m}_{k}") for k in "123")
                place = sum(num(r, f"A1_{m}_{k}") for k in range(1, 9))
                assert eaten == place, "끼니 합 불일치"
                a, b = bounds(eaten, s, q)
                solo, lo, hi = solo + s, lo + a, hi + b
            rows.append(dict(w=num(r, "psfwt"), area=r["AREA"], solo=solo, lo=lo, hi=hi, way=num(r, "A1_4"),
                             man1=25 <= num(r, "SQ2") <= 39 and num(r, "J_SQ4") == 1 and num(r, "SQ1") == 1))
    return rows


def share(rows, test):
    total = sum(r["w"] for r in rows)
    p = sum(r["w"] for r in rows if test(r)) / total
    neff = total ** 2 / sum(r["w"] ** 2 for r in rows)
    return p, 1.96 * math.sqrt(p * (1 - p) / neff), sum(map(test, rows))


def main(path):
    self_check()
    rows = load(path)
    for name, g in (("전국", rows), ("대구", [r for r in rows if r["area"] == "22"])):
        print(f"[{name}] {len(g)}명")
        for label, test in (("주 3회 이상 혼밥", lambda r: r["solo"] >= 3),
                            ("그중 식당 혼밥 0회 확정", lambda r: r["solo"] >= 3 and r["hi"] == 0),
                            ("식당 혼밥 1회 이상, 최소", lambda r: r["lo"] >= 1),
                            ("식당 혼밥 1회 이상, 최대", lambda r: r["hi"] >= 1)):
            p, e, n = share(g, test)
            extra = f" = {p * POP_DAEGU:,.0f}명" if name == "대구" else ""
            print(f"  {label}: {100 * p:.1f}% ±{100 * e:.1f} ({n}명){extra}")
        h = [r for r in g if r["solo"] >= 3]
        w = sum(r["w"] for r in h)
        print("  주 3회 이상의 연 식당 혼밥 (52주): {:.1f} ~ {:.1f}회".format(
            *(52 * sum(r["w"] * r[k] for r in h) / w for k in ("lo", "hi"))))
    g = [r for r in rows if r["man1"] and r["way"]]
    p, _, n = share(g, lambda r: r["way"] == 3)
    print(f"[25~39세 1인가구 남성 {len(g)}명] 주된 혼밥 방법 '식당 및 편의점 등 방문': {100 * p:.1f}% ({n}명)")


if __name__ == "__main__":
    main(sys.argv[1])
