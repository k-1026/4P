"""켤 때 처리: Supabase '확인 대기'(honbap.check_queue)를 이 컴퓨터의 Aside로 처리하고 결과를 Supabase에 올린다.

python -B -I -u 켤때_처리.py [--최대 40] [--시험답 <폴더>]
(켤때_처리.bat이 부른다. 윈도우에 로그인하면 저절로 돌게 작업 스케줄러에 걸 수 있다.)

하는 일
- 클라우드 매주 갱신(honbap-weekly)이 쌓아 둔 줄 중 볼 날이 된 '대기'를 가져와 '처리중'으로 바꾼다.
- 새가게: 네이버(없으면 카카오) 지도에서 찾아 1인분·혼밥 후기를 판정(동성로 수집과 같은 지시문·감시·캡차 멈춤).
    찾음 + 1인분 + 혼밥 후기 5명 이상 + 좌표 → honbap.restaurants 등에 넣음(같은 지도 가게가 이미 있으면 넣지 않음)
    찾음 + 1인분 + 후기 모자람 → honbap.recheck_targets에 '새가게'로(클라우드가 2·4·8주 뒤 후기 다시 보기를 쌓음)
    못 찾음·애매 → 결과만 남김(클라우드가 2·4·8주 뒤 다시 찾기를 쌓음)
- 후기다시보기: 링크로 열어 '혼밥하기 좋아요' 수만 봄 → honbap.recheck_log에 적고, 5명 이상이면 판정 자료로 가게를 넣음.
- 끝난 줄은 '완료'와 결과(result: 찾음·판정·혼밥수·처리)를, 못 끝낸 줄은 다시 '대기'로 돌려놓는다(다음에 켤 때 이어서).
- 다른 수집이 돌고 있으면 시작하지 않는다(값 2). 캡차·멈춤이면 알림 창을 띄우고 값 1. 캡차는 사람이 직접 푼다.
- Supabase 쓰기 키는 이 폴더 .env의 SUPABASE_SERVICE_KEY(화면·기록에 찍지 않음).
--시험답: 시험용. <폴더>/새가게, <폴더>/후기 의 out_*.csv를 미리 넣어 Aside 없이 처리 흐름만 돌린다.
"""
import argparse
import csv
import datetime
import glob
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
DBDIR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, DBDIR)
sys.path.insert(0, os.path.join(DBDIR, "supabase"))
from DB_반영 import answers, dishes, place, source  # noqa: E402
from make_db import KEY, price_unit, thousand  # noqa: E402
import 새가게_판정 as judge  # noqa: E402
import 후기_다시보기 as redo  # noqa: E402
from 올리기 import key as service_key  # noqa: E402

URL = "https://<프로젝트ID>.supabase.co/rest/v1"
WORK = os.path.join(HERE, "켤때처리")
LOG = os.path.join(WORK, "기록.txt")


# ---------- Supabase(REST) ----------
def api(method, path, body=None, prefer="return=minimal"):
    k = service_key()
    h = {"apikey": k, "Content-Type": "application/json", "Accept-Profile": "honbap", "Content-Profile": "honbap", "Prefer": prefer}
    if not k.startswith("sb_"):
        h["Authorization"] = f"Bearer {k}"
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, headers=h, method=method)
    for n in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                t = r.read()
                return json.loads(t) if t else None
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            if e.code < 500 or n == 2:
                raise RuntimeError(f"Supabase {method} {path.split('?')[0]} 실패 {e.code}: {msg}")
        except OSError as e:
            if n == 2:
                raise RuntimeError(f"Supabase {method} {path.split('?')[0]} 실패: {type(e).__name__}")
        time.sleep(3)


def q(v):
    return urllib.parse.quote(str(v), safe="")


def set_queue(qid, status, result=None):
    body = {"status": status}
    if result is not None:
        body["result"] = result
    if status == "완료":
        body["done_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    api("PATCH", f"/check_queue?queue_id=eq.{qid}", body)


# ---------- 기록·알림 ----------
def say(x):
    os.makedirs(WORK, exist_ok=True)
    x = time.strftime("%Y-%m-%d %H:%M:%S ") + x
    print(x, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(x + "\n")


def alert(msg):
    code = "import ctypes,sys; ctypes.windll.user32.MessageBoxW(0, sys.argv[1], '혼밥 켤 때 처리', 0x41030)"
    try:
        subprocess.Popen([sys.executable, "-I", "-c", code, msg], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=0x00000008 | 0x00000200)
    except (OSError, ValueError):
        pass


# ---------- 가게 넣기 ----------
def full_link(link):
    """naver.me 짧은 링크를 정식 네이버 지도 주소로(넘어가는 주소만 봄). 못 풀면 그대로."""
    link = (link or "").strip().strip('"')
    if "naver.me" not in link:
        return link

    class NoRedir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    try:
        try:
            r = urllib.request.build_opener(NoRedir).open(urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"}), timeout=15)
            loc = r.headers.get("Location", "")
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location", "")
        m = re.search(r"/(?:entry/)?(?:place|restaurant|cafe|food)/(\d{5,})", loc)
        return f"https://map.naver.com/p/entry/place/{m.group(1)}" if m else link
    except OSError:
        return link


def new_judgment(row, ans, today):
    """새 가게 한 줄의 판정 자료(기존대기_판정올리기.py와 같은 모양)."""
    info = row.get("info") or {}
    rid = "L" + re.sub(r"[^0-9A-Za-z]", "", row["target_key"])
    link = full_link(ans["링크"])
    ds = dishes(ans["주요요리"])
    flat = re.sub(r"\s", "", ans["근거문구"])
    hit = [x for x in ds if re.sub(r"\s", "", x[0]) in flat]
    name, price = max(hit, key=lambda x: len(x[0])) if hit else (None, None)
    return {
        "restaurant_id": rid, "name": row["name"], "category": info.get("kind") or None, "dong": info.get("dong") or None,
        "road_address": (row.get("road_address") or "").split(",")[0].split("(")[0].strip(),
        "lat": info.get("lat"), "lng": info.get("lng"), "map_url": link or None, "map_place_id": place(link) or None,
        "one_menu": {"menu_name": name, "price": price, "summary": ans["근거문구"] or "1인 메뉴", "judgment": "켤 때 처리(Aside)",
                     "source": source(ans["메모"]), "seen_on": today, "checker": None},
        "main_menus": [{"menu_name": mn, "price": mp, "price_unit": price_unit(f"{n} {p or ''}"), "maybe_side": False}
                       for n, p in ds for mn, mp in [thousand(n, p)]],
    }


def insert_shop(j, count, today):
    """판정 자료로 가게를 honbap에 넣는다. 같은 식당ID나 같은 지도 가게가 이미 있으면 넣지 않고 그 이유를 돌려준다."""
    if not (j.get("lat") and j.get("lng")):
        return "좌표 없음"
    cond = f"restaurant_id.eq.{q(j['restaurant_id'])}" + (f",map_place_id.eq.{q(j['map_place_id'])}" if j.get("map_place_id") else "")
    if api("GET", f"/restaurants?select=restaurant_id&or=({cond})&limit=1", prefer="return=representation"):
        return "이미 있는 가게"
    m = j["one_menu"]
    api("POST", "/restaurants", {
        "restaurant_id": j["restaurant_id"], "name": j["name"], "category": j.get("category"), "gu": "중구", "dong": j.get("dong"),
        "road_address": j["road_address"], "lat": j["lat"], "lng": j["lng"], "map_url": j.get("map_url"),
        "map_place_id": j.get("map_place_id"), "first_added": today, "last_checked": today})
    try:   # 여러 줄을 한꺼번에 넣을 때는 모든 줄의 칸이 같아야 해서 칸을 맞춘다
        ev = [{"restaurant_id": j["restaurant_id"], "item": "일인메뉴", "menu_name": m.get("menu_name"), "servings": 1, "price": m.get("price"),
               "count_value": None, "summary": m.get("summary") or "1인 메뉴", "judgment": m.get("judgment"),
               "source": m.get("source") or "메뉴글", "source_url": j.get("map_url"), "seen_on": m.get("seen_on") or today,
               "status": "사람확인" if m.get("checker") else "검토전", "checker": m.get("checker")},
              {"restaurant_id": j["restaurant_id"], "item": "혼밥후기수", "menu_name": None, "servings": None, "price": None,
               "count_value": count, "summary": f"네이버 '혼밥하기 좋아요' {count}명", "judgment": None, "source": "리뷰키워드",
               "source_url": j.get("map_url"), "seen_on": today, "status": "검토전", "checker": None}]
        api("POST", "/evidence", ev)
        if j.get("main_menus"):
            api("POST", "/main_menus", [{"restaurant_id": j["restaurant_id"], "menu_name": x.get("menu_name"), "price": x.get("price"),
                                         "price_unit": x.get("price_unit"), "maybe_side": bool(x.get("maybe_side")), "seen_on": today}
                                        for x in j["main_menus"] if x.get("menu_name")])
        api("POST", "/search_log", {"restaurant_id": j["restaurant_id"], "searched_on": today, "place": "네이버 지도", "result": "있음",
                                    "memo": "켤 때 처리"})
    except Exception:   # 근거 등을 못 넣으면 가게 줄도 지워서 반쪽짜리 가게가 남지 않게(근거·메뉴는 함께 지워짐)
        api("DELETE", f"/restaurants?restaurant_id=eq.{q(j['restaurant_id'])}")
        raise
    return "넣음"


# ---------- Aside 돌리기 ----------
def run_new(d, rows, sample):
    """새가게 줄들을 Aside로 판정. 돌려주는 값: (답 {관리번호: 답}, 멈췄는지)."""
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "새가게_후보.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["관리번호", "사업장명", "도로명주소", "업태", "행정동_추정"])
        for r in rows:
            info = r.get("info") or {}
            w.writerow([r["target_key"], r["name"], r.get("road_address") or "", info.get("kind", ""), info.get("dong", "")])
    J, _ = judge.prepare(d)
    if sample:
        for p in glob.glob(os.path.join(sample, "새가게", "out_*.csv")):
            shutil.copy2(p, J)
    rc = subprocess.run([sys.executable, "-I", "-u", os.path.join(J, "간단_실행.py")], cwd=J, stdin=subprocess.DEVNULL).returncode
    stopped = rc != 0 or os.path.exists(os.path.join(J, "막힘.txt"))
    return answers(J), stopped


def run_redo(d, rows, kinds, sample):
    """후기다시보기 줄들을 Aside로. 돌려주는 값: ({키: [키, 찾음, 혼밥수, 링크, 메모]}, 멈췄는지)."""
    J = os.path.join(d, "후기")
    items = [(0, datetime.date.fromisoformat(r["due_on"]), r["target_key"], kinds.get(r["target_key"], "기존"), r["name"],
              r.get("road_address") or "", r.get("map_url") or "") for r in rows]
    redo.prepare(J, items)
    if sample:
        for p in glob.glob(os.path.join(sample, "후기", "out_*.csv")):
            shutil.copy2(p, J)
    subprocess.run([sys.executable, "-I", "-u", os.path.join(J, "화면수집.py")], cwd=J, stdin=subprocess.DEVNULL)
    spec = importlib.util.spec_from_file_location("화면수집_켤때", os.path.join(J, "화면수집.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    got = {}
    for p in sorted(glob.glob(os.path.join(J, "prompt_*.txt"))):
        tag = os.path.basename(p)[7:-4]
        ids = {r[0] for r in json.loads(open(p, encoding="utf-8").read().split("입력:\n", 1)[1])}
        out = os.path.join(J, f"out_{tag}.csv")
        if os.path.exists(out):
            for r in redo.last_table(open(out, encoding="utf-8", errors="replace").read()):
                if r[0] in ids and r[1] in ("예", "아니오"):
                    got[r[0]] = r
    tags = [os.path.basename(p)[7:-4] for p in glob.glob(os.path.join(J, "prompt_*.txt"))]
    stopped = os.path.exists(os.path.join(J, "막힘.txt")) or any(not m.done(t) for t in tags)
    return got, stopped


# ---------- 본체 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--최대", type=int, default=40, help="한 번에 처리할 최대 줄 수")
    ap.add_argument("--시험답", default="")
    a = ap.parse_args()
    today = datetime.date.today().isoformat()
    api("PATCH", "/check_queue?status=eq." + q("처리중"), {"status": "대기"})   # 지난번에 끝내지 못한 줄은 다시 대기로
    due = api("GET", f"/check_queue?select=*&status=eq.{q('대기')}&due_on=lte.{today}&order=kind.desc,due_on.asc,queue_id.asc"
                     f"&limit={a.최대}", prefer="return=representation") or []
    if not due:
        say("할 일 없음(볼 날이 된 확인 대기 없음)")
        return 0
    if judge.busy():
        say(f"다른 수집이 돌고 있어 시작하지 않음(대기 {len(due)}줄은 그대로)")
        return 2
    new = [r for r in due if r["kind"] == "새가게"]
    rc_rows = [r for r in due if r["kind"] == "후기다시보기"]
    for r in due:
        set_queue(r["queue_id"], "처리중")
    d = os.path.join(WORK, time.strftime("%Y%m%d_%H%M%S"))
    say(f"시작: 새가게 {len(new)}줄, 후기다시보기 {len(rc_rows)}줄 → {d}")
    stats = {"넣음": 0, "후기대기": 0, "못 찾음": 0, "조건 미달": 0, "후기 기록": 0, "되돌림": 0}
    stopped = False
    try:
        if new:
            got, s1 = run_new(d, new, a.시험답)
            stopped |= s1
            for r in new:
                ans = got.get(r["target_key"])
                if not ans:
                    set_queue(r["queue_id"], "대기")
                    stats["되돌림"] += 1
                    continue
                n = int(ans["혼밥수"]) if ans["혼밥수"].isdigit() else None
                res = {"찾음": ans["찾음"], "판정": ans["판정"], "혼밥수": ans["혼밥수"], "링크": ans["링크"], "메모": ans["메모"]}
                if ans["찾음"] != "예":
                    res["처리"] = "못 찾음"
                    stats["못 찾음"] += 1
                elif ans["판정"] != "1인분":
                    res["처리"] = "조건 미달(" + (ans["판정"] or "판정 없음") + ")"
                    stats["조건 미달"] += 1
                else:
                    j = new_judgment(r, ans, today)
                    if n is not None and n >= KEY:
                        res["처리"] = insert_shop(j, n, today)
                        stats["넣음"] += res["처리"] == "넣음"
                    else:
                        api("POST", "/recheck_targets?on_conflict=target_key", {
                            "target_key": j["restaurant_id"], "kind": "새가게", "name": r["name"], "road_address": j["road_address"],
                            "map_url": j.get("map_url"), "first_seen": today, "judgment": j},
                            prefer="return=minimal,resolution=merge-duplicates")
                        res["처리"] = f"후기대기(혼밥 {ans['혼밥수'] or '없음'}, 기준 {KEY}명)"
                        stats["후기대기"] += 1
                set_queue(r["queue_id"], "완료", res)
        if rc_rows and not stopped:   # 새 가게에서 캡차 등으로 멈췄으면 후기 다시 보기는 다음에(남은 줄은 끝에서 '대기'로 돌아감)
            keys =",".join(q(r["target_key"]) for r in rc_rows)
            tg = {t["target_key"]: t for t in api("GET", f"/recheck_targets?select=target_key,kind,judgment&target_key=in.({keys})",
                                                   prefer="return=representation") or []}
            got, s2 = run_redo(d, rc_rows, {k: v["kind"] for k, v in tg.items()}, a.시험답)
            stopped |= s2
            for r in rc_rows:
                ans = got.get(r["target_key"])
                if not ans:
                    set_queue(r["queue_id"], "대기")
                    stats["되돌림"] += 1
                    continue
                _, found, cnt, link, memo = ans[:5]
                n = int(cnt) if cnt.isdigit() else None
                if r["target_key"] in tg:
                    api("POST", "/recheck_log", {"target_key": r["target_key"], "seen_on": today, "found": found,
                                                 "count_value": n, "link": link or None, "memo": memo or None})
                    stats["후기 기록"] += 1
                res = {"찾음": found, "혼밥수": cnt, "링크": link, "메모": memo}
                j = (tg.get(r["target_key"]) or {}).get("judgment")
                if found == "예" and n is not None and n >= KEY and j and not re.search("폐업|휴업", memo):
                    res["처리"] = insert_shop(j, n, today)
                    stats["넣음"] += res["처리"] == "넣음"
                else:
                    res["처리"] = "후기 기록만"
                set_queue(r["queue_id"], "완료", res)
    except Exception as e:   # 어디서 멈추든 '처리중'은 다시 '대기'로
        api("PATCH", "/check_queue?status=eq." + q("처리중"), {"status": "대기"})
        say(f"멈춤: {type(e).__name__}: {str(e)[:200]}")
        alert(f"혼밥 켤 때 처리가 멈췄습니다.\n\n{str(e)[:200]}\n\n기록: {LOG}")
        return 1
    api("PATCH", "/check_queue?status=eq." + q("처리중"), {"status": "대기"})
    say("끝: " + ", ".join(f"{k} {v}" for k, v in stats.items()) + (" | 중간에 멈춘 묶음이 있어 남은 줄은 다음에 이어서" if stopped else ""))
    if stopped:
        alert(f"혼밥 켤 때 처리가 중간에 멈췄습니다(캡차·로그인 등).\n\n캡차면 Aside에서 직접 풀고 막힘.txt를 지운 뒤 다시 켜면 이어서 합니다.\n\n작업 폴더: {d}")
        return 1
    return 0


RUNNING = os.path.join(WORK, "도는중.txt")   # 이 파일이 남아 있으면 지난번 처리가 끝나지 않고 꺼진 것(창 닫힘·컴퓨터 끔 등)


def guarded():
    """main()을 돌리고, 지난번이 중간에 꺼졌으면 기록에 남긴다. 12-01 아침 처리가 2곳째에서 기록 없이 꺼진 일 때문에 더함."""
    os.makedirs(WORK, exist_ok=True)
    if os.path.exists(RUNNING):
        try:
            prev = open(RUNNING, encoding="utf-8").read().strip()
        except OSError:
            prev = "?"
        say(f"알림: 지난번 처리({prev})가 끝나지 않고 꺼졌음. 남은 줄은 이번에 다시 대기로 돌려 이어서 함")
    with open(RUNNING, "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S") + f" pid {os.getpid()}")
    try:
        return main()
    finally:
        try:
            os.remove(RUNNING)
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(guarded())
