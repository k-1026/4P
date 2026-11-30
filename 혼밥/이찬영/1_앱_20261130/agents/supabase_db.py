"""혼밥 Supabase(honbap-dongseongro)에서 가게 데이터와 혼밥 점수를 읽는다. 표준 라이브러리만 쓴다.

환경 변수 (둘 다 있어야 Supabase를 쓴다. 없거나 실패하면 real_stores가 data/혼밥_동성로.db 파일을 쓴다)
  SUPABASE_URL        https://<프로젝트>.supabase.co
  SUPABASE_ANON_KEY   공개(publishable/anon) 키. 읽기만 되는 키라 화면에 보여도 되지만, 그래도 .env에만 둔다

읽는 곳 (혼밥 에이전트 구역 honbap, 이름 대응은 팀 'Supabase 안내' 3장)
  restaurant_summary  가게 보기 (혼밥후기수·일인메뉴·일인석)
  restaurants         겹친ID(merged_ids)
  evidence            1인 메뉴 근거 (item='일인메뉴')
  main_menus          주요 메뉴
  settings            설정 (만든날 등)
  rpc honbap_score    후보 가게들의 혼밥 점수 (후기 순위 8칸 + 1인석 2점)

rows()는 real_stores._rows(SQLite)와 같은 모양(한글 열 이름)으로 돌려준다.
"""
import concurrent.futures
import http.client
import json
import os
import time
import urllib.error
import urllib.request

TIMEOUT = 5          # 초. 요청 하나의 한도
BUDGET = 7           # 초. 가게 자료(표 5개를 한꺼번에 읽음) 전체의 한도. 넘으면 파일 DB로 간다
SCORE_TIMEOUT = 4    # 초. 혼밥 점수(honbap_score) 한도. 넘으면 직접 계산한다
                     # Vercel 함수 제한은 30초: Supabase 7 + 날씨 8 + 점수 4 = 19초 안에 끝나게 잡았다
TTL = 600            # 초. 같은 서버가 다시 쓰면 10분 동안은 다시 읽지 않는다
RETRY_AFTER = 120    # 초. 한 번 실패하면 이 동안은 Supabase를 부르지 않고 바로 파일 DB·직접 계산으로 간다
                     # (한 추천 요청이 가게 목록을 여러 번 읽으므로, 실패마다 기다리면 Vercel 30초를 넘긴다)
PAGE = 1000          # PostgREST 한 번에 받는 줄 수
_CACHE = {}


class Unavailable(Exception):
    """Supabase를 쓸 수 없음 (설정 없음·네트워크·권한). 부르는 쪽은 파일 DB로 대신한다."""


def settings():
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    return (url, key) if url and key and url.startswith("https://") and key.isascii() else None


def configured():
    return settings() is not None


def _down(now=None):
    failed = _CACHE.get("failed_at")
    return failed is not None and (time.time() if now is None else now) - failed < RETRY_AFTER


def _request(path, body=None, profile="honbap", fetch=None, timeout=None):
    conf = settings()
    if conf is None:
        raise Unavailable("SUPABASE_URL / SUPABASE_ANON_KEY 없음")
    if _down():
        raise Unavailable("최근에 실패해서 잠시 쉬는 중")
    url, key = conf
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Accept": "application/json"}
    if body is None:
        headers["Accept-Profile"] = profile
        data = None
    else:
        headers.update({"Content-Profile": profile, "Content-Type": "application/json"})
        data = json.dumps(body).encode("utf-8")
    started = time.time()
    req = urllib.request.Request(f"{url}/rest/v1/{path}", data=data, headers=headers,
                                 method="POST" if body is not None else "GET")
    try:
        with (fetch or urllib.request.urlopen)(req, timeout=timeout or TIMEOUT) as res:
            return json.loads(res.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as error:
        # HTTPError도 URLError, 응답이 중간에 끊기면 IncompleteRead(HTTPException)
        # 한도를 넘겨 버려진 옛 요청이 뒤늦게 실패해도, 그 뒤에 성공한 조회가 있으면 실패로 적지 않는다
        if _CACHE.get("ok_at", 0) < started:
            _CACHE["failed_at"] = time.time()
        raise Unavailable(type(error).__name__) from error


def _all(table, select, order, extra="", fetch=None):
    """표 전체 (PAGE줄씩 나눠 받는다)."""
    out, start = [], 0
    while True:
        part = _request(f"{table}?select={select}&order={order}{extra}&offset={start}&limit={PAGE}", fetch=fetch)
        if not isinstance(part, list):
            raise Unavailable("목록이 아님")
        out += part
        if len(part) < PAGE:
            return out
        start += PAGE


TABLES = {  # 이름: (표, 고를 열, 순서, 조건)
    "summary": ("restaurant_summary", "*", "restaurant_id", ""),
    "restaurants": ("restaurants", "restaurant_id,merged_ids", "restaurant_id", ""),
    # SQLite와 같은 순서: 본날 최근 것 먼저, 같은 날이면 먼저 넣은 근거
    "evidence": ("evidence", "restaurant_id,menu_name,price,status,judgment,source,seen_on",
                 "seen_on.desc,evidence_id.asc", "&item=eq.%EC%9D%BC%EC%9D%B8%EB%A9%94%EB%89%B4"),
    "main_menus": ("main_menus", "restaurant_id,menu_name,price,price_unit,maybe_side", "main_menu_id", ""),
    "settings": ("settings", "name,value", "name", ""),
}


def _read_all(fetch=None):
    """표 5개를 한꺼번에 읽는다. BUDGET 안에 다 못 읽으면 Unavailable (하나씩 읽으면 느릴 때 기다림이 쌓인다)."""
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=len(TABLES))
    try:
        jobs = {name: pool.submit(_all, *spec, fetch) for name, spec in TABLES.items()}
        done, late = concurrent.futures.wait(jobs.values(), timeout=BUDGET)
        if late:
            raise Unavailable("시간 초과")
        return {name: job.result() for name, job in jobs.items()}
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _rows(fetch=None):
    got = _read_all(fetch)
    summary = got["summary"]
    merged = {r["restaurant_id"]: r.get("merged_ids") for r in got["restaurants"]}
    if not summary:
        raise Unavailable("가게가 0곳")
    shops = [{"식당ID": s["restaurant_id"], "상호": s["name"], "업종": s.get("category"), "행정동": s.get("dong"),
              "도로명주소": s.get("road_address"), "위도": s["lat"], "경도": s["lng"], "지도링크": s.get("map_url"),
              "혼밥후기수": s.get("solo_review_count"), "일인메뉴": s.get("one_serving_menus"),
              "마지막확인일": s.get("last_checked"), "일인석": s.get("solo_seat"), "일인석출처": s.get("solo_seat_sources"),
              "겹친ID": merged.get(s["restaurant_id"])} for s in summary]
    one = {}
    for r in got["evidence"]:
        one.setdefault(r["restaurant_id"], {"메뉴명": r.get("menu_name"), "가격": r.get("price"), "상태": r.get("status"),
                                           "판단": r.get("judgment"), "출처": r.get("source"), "본날": r.get("seen_on")})
    mains = {}
    for r in got["main_menus"]:
        mains.setdefault(r["restaurant_id"], []).append({"name": r["menu_name"], "price": r.get("price"),
                                                         "unit": r.get("price_unit"), "side": bool(r.get("maybe_side"))})
    made = {r["name"]: r["value"] for r in got["settings"]}
    # 가게는 왔는데 근거·메뉴·겹친ID·설정이 비어 있으면(권한·노출 설정 문제) 반쪽 데이터라 쓰지 않는다
    empty = [name for name, got in (("restaurants", merged), ("evidence", one), ("main_menus", mains), ("settings", made)) if not got]
    if empty:
        raise Unavailable("빈 표: " + ", ".join(empty))
    made["출처"] = "Supabase"
    return shops, one, mains, made


def rows(fetch=None, now=None):
    """(shops, one, mains, made). TTL 동안은 전에 읽은 것을 다시 쓴다. 실패하면 Unavailable."""
    now = time.time() if now is None else now
    if _CACHE.get("at") and now - _CACHE["at"] < TTL:
        return _CACHE["value"]
    try:
        value = _rows(fetch)
    except Unavailable:
        if not _down():  # 빈 목록·모양이 틀린 응답도 실패로 기억한다. 쉬는 중에 막힌 요청은 시각을 늘리지 않는다
            _CACHE["failed_at"] = time.time()
        raise
    _CACHE.update(at=now, value=value, ok_at=time.time())
    _CACHE.pop("failed_at", None)
    return value


def honbap_score(sids, fetch=None):
    """후보 가게들(식당ID 목록)의 혼밥 점수 {식당ID: {...}}. 혼밥 에이전트 담당(이재훈)이 정한 계산을 Supabase에서 그대로 쓴다."""
    # 소켓 한도만으로는 조금씩 오는 응답을 끊지 못한다. 전체를 SCORE_TIMEOUT 안에 못 받으면 직접 계산으로 간다
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        got = pool.submit(_request, "rpc/honbap_score", {"p_ids": list(sids)}, "honbap", fetch, SCORE_TIMEOUT).result(
            timeout=SCORE_TIMEOUT)
    except concurrent.futures.TimeoutError as error:
        raise Unavailable("점수 시간 초과") from error
    finally:
        pool.shutdown(wait=False)
    if not isinstance(got, list):
        raise Unavailable("점수가 목록이 아님")
    return {r["restaurant_id"]: r for r in got if isinstance(r, dict) and r.get("restaurant_id")}
