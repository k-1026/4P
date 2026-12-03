"""수집 장부 조회: 가게 목록을 주면 가게마다 장부에 이미 있는지, 누가 언제 무엇을 봤는지 붙인다 (2026-11-23).

쓰는 법 (매칭도구 폴더에서):
  python -I ledger_check.py 가게목록.csv 수집장부_페이지별.csv 결과.csv [--id 수집ID] [--name 상호] [--addr 도로명주소] [--gu 구군]

맞추는 순서:
  1) 가게목록의 ID 칸(기본 '수집ID')이 장부 '연결ID들'에 있으면 그 장부 줄 (우리가 이미 수집한 가게)
  2) 아니면 store_match.py로 상호+도로명주소 → 장부 페이지(A·B·C 단계만)
결과 칸:
  장부_상태     우리가 수집함 / 다른 작업만 봄 / 장부에 없음
  장부_작업들, 장부_마지막수집일, 장부_최대리뷰수, 장부_2인문구, 장부_2인문구_예시, 장부키
  수집_권장     건너뜀(우리가 수집함) / 수집 필요
  메모          다른 작업이 본 내용(참고). 다른 작업 결과를 판정에 쓸지는 사용자 결정이라 여기서 판정하지 않는다.
"""
import argparse, csv, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stores"); p.add_argument("ledger"); p.add_argument("out")
    p.add_argument("--id", default="수집ID"); p.add_argument("--name", default="상호")
    p.add_argument("--addr", default="도로명주소"); p.add_argument("--gu", default="구군")
    a = p.parse_args()
    S = list(csv.DictReader(open(a.stores, encoding="utf-8-sig")))
    L = list(csv.DictReader(open(a.ledger, encoding="utf-8-sig")))
    Lby = {r["장부키"]: r for r in L}
    by_link = {}
    for r in L:
        for x in r["연결ID들"].split():
            by_link.setdefault(x, []).append(r)

    tmp = tempfile.mkdtemp()
    m_csv = os.path.join(tmp, "m.csv")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "store_match.py"), a.stores, a.ledger, m_csv,
                    "--l-name", a.name, "--l-addr", a.addr, "--l-gu", a.gu,
                    "--r-name", "상호", "--r-addr", "도로명주소", "--r-gu", "구군", "--r-id", "장부키", "--r-branch", "-"],
                   check=True, stdout=subprocess.DEVNULL)
    M = list(csv.DictReader(open(m_csv, encoding="utf-8-sig")))

    out = []
    for s, m in zip(S, M):
        hits = list(by_link.get(s.get(a.id, ""), []))
        how = "ID" if hits else ""
        if m.get("매칭_단계", "")[:1] in "ABC" and m.get("매칭_ID") in Lby:
            k = Lby[m["매칭_ID"]]
            if k not in hits:
                hits.append(k); how = how or "상호+주소(" + m["매칭_단계"] + ")"
        ours = [h for h in hits if "우리 표본" in h["작업들"]]
        r = dict(s)
        if hits:
            revs = [int(h["최대_본_리뷰수"]) for h in hits if h["최대_본_리뷰수"].isdigit()]
            r.update({"장부_상태": "우리가 수집함" if ours else "다른 작업만 봄", "장부_찾은방법": how,
                      "장부키": " ".join(h["장부키"] for h in hits),
                      "장부_작업들": " | ".join(sorted({h["작업들"] for h in hits})),
                      "장부_마지막수집일": max(h["마지막 수집일"] for h in hits),
                      "장부_최대리뷰수": max(revs) if revs else "",
                      "장부_2인문구": "예" if any(h["2인문구(종합)"] == "예" for h in hits) else
                                     ("아니오" if any(h["2인문구(종합)"] == "아니오" for h in hits) else "확인 안 함"),
                      "장부_2인문구_예시": next((h["2인문구_예시"] for h in hits if h["2인문구_예시"]), ""),
                      "수집_권장": "건너뜀(우리가 수집함)" if ours else "수집 필요"})
            if not ours:
                r["메모"] = "다른 작업이 이미 열어 봄 — 결과 재사용 여부는 사용자 결정"
        else:
            r.update({"장부_상태": "장부에 없음", "수집_권장": "수집 필요"})
        out.append(r)
    cols = list(S[0].keys()) + ["장부_상태", "장부_찾은방법", "장부키", "장부_작업들", "장부_마지막수집일", "장부_최대리뷰수",
                                "장부_2인문구", "장부_2인문구_예시", "수집_권장", "메모"]
    with open(a.out, "w", encoding="utf-8-sig", newline="", errors="replace") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(out)
    from collections import Counter
    print("가게", len(out), Counter(r["장부_상태"] for r in out).most_common())
    print("다른 작업만 본 곳의 2인문구:", Counter(r["장부_2인문구"] for r in out if r["장부_상태"] == "다른 작업만 봄").most_common())
    print("→", a.out)


if __name__ == "__main__":
    main()
