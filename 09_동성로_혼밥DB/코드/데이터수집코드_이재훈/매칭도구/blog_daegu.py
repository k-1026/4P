"""대구 전역: 최소주문 '미상' 가게 블로그 확인 (2026-11-23). 달서구 때(final_merge.py)와 같은 규칙.

1) 지시문 만들기
  python -I blog_daegu.py prep 대구전역_판정.csv 지시문폴더 [--size 32]
   - 달서구(DS/DC)는 이미 블로그 확인을 했으므로 뺀다.
   - 최소주문_판정이 '미상'인 가게만(지도 수집 결과가 없는 가게는 뺀다).
   - 지시문 형식은 작업기록_20261121/신호수집_Aside/blog_prompt_0.txt 그대로(지역 낱말만 바꿈).

2) 블로그 결과 합치기
  python -I blog_daegu.py merge 대구전역_판정.csv 결과.csv blog_out_00.csv [...]
   - 최소주문 미상 + 서로 다른 블로그 문장(협찬 제외) + 리뷰 1건짜리 단서를 합쳐 2건 이상이 2인 조건 → 2인분이상_추정
     (조건 문장이 '기본·첫 주문' 같은 가게 규칙이면 조건_적용범위 = 가게 전체)
   - 1인입장 미상 + 블로그 2건 이상이 같은 쪽(반대쪽 0건) → 불가/가능
   - 원래 칸은 그대로 두고 판정 칸 값만 바꾼 새 파일을 쓴다. 바뀐 곳은 '블로그_판정경로'에 적는다.
"""
import csv, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import judge_signals as J

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "작업기록_20261121", "신호수집_Aside", "blog_prompt_0.txt")
norm = lambda s: re.sub(r"\s+", " ", s or "").strip()


def col(row, prefix):
    for k in row:
        if k.startswith(prefix):
            return k
    raise KeyError(prefix)


def read(p):
    return list(csv.DictReader(open(p, encoding="utf-8-sig")))


def prep(judged, outdir, size=32):
    rows = read(judged)
    km = col(rows[0], "최소주문_판정")
    targets = [r for r in rows if not r["수집ID"].startswith(("DS-", "DC-")) and r[km] == "미상"]
    head = open(TEMPLATE, encoding="utf-8").read().split("입력:")[0]
    head = head.replace("대구 달서구 식당을", "대구 식당을").replace("동네(주소의 도로명이나 '달서구')", "동네(주소의 도로명이나 구·군 이름)")
    os.makedirs(outdir, exist_ok=True)
    n = 0
    for i in range(0, len(targets), size):
        part = [[r["수집ID"], r["상호"], r[col(r, "도로명주소")], r[col(r, "상권_업종소분류")]] for r in targets[i:i + size]]
        with open(os.path.join(outdir, f"blog_prompt_{n:02d}.txt"), "w", encoding="utf-8") as f:
            f.write(head + "입력:\n" + json.dumps(part, ensure_ascii=False))
        n += 1
    print(f"대상 {len(targets)}곳, 지시문 {n}개 → {outdir}")


def load_blog(paths):
    blog = {}
    for p in paths:
        t = open(p, encoding="utf-8", errors="replace").read()
        s = t.find('"수집ID"')
        if s < 0:
            print("머리줄 없음:", p); continue
        for r in csv.DictReader(io.StringIO(t[s:].split("```")[0])):
            k = {kk.split("(")[0]: v for kk, v in r.items() if kk}
            sid = k.get("수집ID", "")
            blog.setdefault(sid, [])
            if k.get("근거_종류") == "블로그" and k.get("근거_원문"):
                k["협찬"] = "O" if "협찬" in (k.get("메모") or "") else ""
                blog[sid].append(k)
    return blog


def merge(judged, out, blog_paths):
    rows = read(judged)
    km, ke, ks, kn = (col(rows[0], p) for p in ("최소주문_판정", "1인입장_판정", "조건_적용범위", "최소주문_인분"))
    blog = load_blog(blog_paths)
    changed = 0
    for r in rows:
        sid = r["수집ID"]
        B = blog.get(sid)
        r["블로그_확인"] = "" if B is None else ("근거 있음" if B else "관련 문장 없음")
        r["블로그_근거"] = " | ".join(f"{norm(b['근거_원문'])[:70]}({b.get('근거_작성일', '')}{', 협찬' if b['협찬'] else ''})" for b in (B or [])[:4])
        r["블로그_판정경로"] = ""
        if not B:
            continue
        ok_b = [b for b in B if not b["협찬"]]
        b_cond = {norm(b["근거_원문"]) for b in ok_b if J.COND2.search(b["근거_원문"])}
        b_no = {norm(b["근거_원문"]) for b in ok_b if J.ENTRY_NO.search(b["근거_원문"])}
        b_ok = {norm(b["근거_원문"]) for b in ok_b if J.ENTRY_OK.search(b["근거_원문"]) or J.ENTRY_OK_REPLY.search(b["근거_원문"])}
        prior = 1 if "리뷰 1건만 2인 조건" in r.get("비고", "") + r.get("검토필요", "") else 0
        notes = []
        if r[km] == "미상" and len(b_cond) + prior >= 2:
            ns = [int(d) for t in b_cond for d in re.findall(r"([2-5])\s*인", t)]
            r[km] = "2인분이상_추정"
            r[kn] = str(max(ns)) if ns else ""
            r[ks] = "가게 전체" if any(J.STORE_RULE.search(t) for t in b_cond) else ""
            notes.append("최소주문: " + ("블로그+리뷰 1건" if prior else f"블로그 {len(b_cond)}건"))
        elif r[km] == "미상" and b_cond:
            notes.append(f"블로그 2인 조건 {len(b_cond)}건(기준 미달)")
        if r[ke] == "미상":
            if len(b_no) >= 2 and not b_ok:
                r[ke] = "불가"; notes.append(f"1인입장 불가: 블로그 {len(b_no)}건")
            elif len(b_ok) >= 2 and not b_no:
                r[ke] = "가능"; notes.append(f"1인입장 가능: 블로그 {len(b_ok)}건")
            elif b_no or b_ok:
                notes.append(f"1인입장 블로그 단서 불가 {len(b_no)}·가능 {len(b_ok)}건(기준 미달)")
        r["블로그_판정경로"] = "; ".join(notes)
        changed += any(not n.endswith("(기준 미달)") for n in notes)
    with open(out, "w", encoding="utf-8-sig", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    print(f"블로그 결과 {len(blog)}곳, 판정 바뀐 곳 {changed} → {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "prep":
        size = int(a[a.index("--size") + 1]) if "--size" in a else 32
        prep(a[1], a[2], size)
    elif a[0] == "merge":
        merge(a[1], a[2], a[3:])
