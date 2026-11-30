"""기존 대기 가게(1인분은 되는데 혼밥 후기 5명 미만)의 판정 자료를 Supabase honbap.recheck_targets.judgment에 올린다.
후기 다시 보기에서 5명을 넘으면 켤때_처리.py가 이 자료로 가게를 DB에 넣는다. (한 번만 돌리면 됨, 다시 돌려도 덮어씀)

python -I -B 기존대기_판정올리기.py [--점검만]
"""
import argparse
import os
import shutil
import sys
import tempfile
import urllib.parse

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
DBDIR = os.path.dirname(HERE)
sys.path.insert(0, DBDIR)
sys.path.insert(0, HERE)
import make_db  # noqa: E402
import 올리기 as up  # noqa: E402


def judgment(r, mains, checked):
    """수집 결과 한 줄 → 가게를 DB에 넣을 때 쓰는 자료(켤때_처리.py와 같은 모양)."""
    name, price = make_db.dish(r["근거문구"], mains)
    return {
        "restaurant_id": r["수집ID"], "name": r["상호"], "category": r["업종"] or None, "dong": r["행정동"] or None,
        "road_address": r["도로명주소"], "lat": float(r["위도"]), "lng": float(r["경도"]),
        "map_url": r["링크"] or None, "map_place_id": r["지도가게번호"] if r["지도가게번호"][:1] in ("N", "K") else None,
        "one_menu": {"menu_name": name, "price": price, "summary": r["근거문구"], "judgment": r["확실한_정도"] or None,
                     "source": make_db.source(r), "seen_on": r["_본날"], "checker": checked.get(r["수집ID"])},
        "main_menus": [{"menu_name": m["요리명"], "price": make_db.num(m["가격_원"]), "price_unit": m["가격_단위"] or None,
                        "maybe_side": bool(m["곁들임일_수_있음"])} for m in mains],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--점검만", action="store_true")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp()
    try:
        rows, menus = make_db.run_packs(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    day = make_db.seen_days()
    checked = make_db.human(rows)
    byid = {}
    for m in menus:
        byid.setdefault(m["수집ID"], []).append(m)
    rowid = {r["수집ID"]: r for r in rows}
    import csv
    W = [r for r in csv.DictReader(open(os.path.join(DBDIR, "작업용", "대기목록.csv"), encoding="utf-8-sig"))
         if r["다시_볼_것"] == "한 달에 한 번 혼밥 후기 수"]
    out, miss = [], []
    for w in W:
        r = rowid.get(w["수집ID"])
        if not r or not r["위도"] or not r["경도"]:
            miss.append(w["상호"])
            continue
        r["_본날"] = day.get(r["수집ID"], r["확인일"])
        out.append((w["수집ID"], judgment(r, byid.get(r["수집ID"], []), checked)))
    print(f"기존 대기 {len(W)}곳 중 판정 자료 {len(out)}곳, 좌표·자료 없음 {len(miss)}곳 {miss[:5]}")
    if a.점검만:
        print(out[0][1] if out else "")
        return
    for k, j in out:
        up.call("PATCH", "/recheck_targets?target_key=eq." + urllib.parse.quote(k), {"judgment": j})
    print("올림")


if __name__ == "__main__":
    main()
