"""핸드폰에서 여는 혼밥 앱 서버: 앱 화면(혼밥_홈화면_v2.html)과 AI 추천(조율자 + 에이전트)을 한 주소로 준다.

  GET  /                 앱 화면
  POST /api/recommend    {"location": {"lat", "lng", "accuracy_m"}, "budget", "budget_any", "category", "order", "choice", "pref": {"likes", "dislikes"}}
                         위치를 쓰지 않으면 "area_only": true (동성로 가운데 기준). 순위는 예전 이름 "mbti_order"도 받는다
                         -> 조율자가 이끈 상의 내용과 최종 답 (JSON)

에이전트: 🌡️ 날씨(실제, 내 위치 격자) · 🚶 거리(실제, 내 위치에서 잰 거리) · 📒 취향(실제, 핸드폰 앱의 내 혼밥일기)
          📋 메뉴(실제, 혼밥DB의 주요 메뉴를 정리해서 공유)
          💰 가격(실제, 후보끼리 1인 가격 비교 · price_agent.py)
          🪑 혼밥(실제, 후보 안 '혼밥하기 좋아요' 순위 8점 + 1인석 2점 · solo_agent.py)
가게: 실제 데이터 real_stores.py (혼밥DB 동성로 최종본). 내 위치 1km 안에 가게가 없으면 동성로 가운데에서 잰다

실행: python phone_app.py   (http://localhost:8770, 핸드폰은 cloudflared 터널 주소로)
"""
import json
import os
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import coordinator
import distance_agent
import gemini_chat
import ad_slot
import ads
import auth
import banner_design
import crew
import quota
import diaries
import store
import store_photos
import rank
import menu_agent
import orphan_photos
import feedback
import app_data
import price_agent
import real_stores
import solo_agent
import taste
import taste_agent
import user_location
import weather_agent

PORT = 8770
HERE = os.path.dirname(os.path.abspath(__file__))
APP_HTML = os.path.join(os.path.dirname(HERE), "public", "index.html")
PRIVACY_HTML = os.path.join(os.path.dirname(HERE), "public", "privacy.html")
PWA_ICONS = {"icon-192.png", "icon-512.png", "icon-maskable-512.png"}
PROMO_FILES = {"/promo.mp4": "video/mp4", "/promo-poster.jpg": "image/jpeg"}
MAX_BODY = 300000  # 혼밥일기(사진 없이) 포함
# 내 PC(localhost)와 cloudflared 빠른 터널 주소만 받는다
HOST_OK = re.compile(r"^(localhost|127\.0\.0\.1)(:\d+)?$|^[a-z0-9-]+\.trycloudflare\.com$")
DEV_ORIGINS = {"http://localhost:8010", "http://127.0.0.1:8010"}  # PC에서 미리보기로 연 앱


def wrap(module, state):
    """실제 에이전트를 그대로 쓰되, 준비(prepare)만 미리 만든 값으로 바꾼다 (취향: 샘플 혼밥일기)"""
    names = ("opinion", "share", "candidates", "describe", "check", "score", "propose", "rebut", "weightless")
    parts = {name: staticmethod(getattr(module, name)) for name in names if hasattr(module, name)}
    return type("Agent", (), {**parts, "prepare": staticmethod(lambda ctx: state)})


class rough_weather:
    """날씨 에이전트는 결과 파일(weather_result.json)에 위치를 적으므로, 소수 둘째 자리(약 1km)로 줄인 위치만 넘긴다.
    격자 한 칸이 5km라 날씨 값은 같다."""
    opinion, score, rebut = (staticmethod(getattr(weather_agent, n)) for n in ("opinion", "score", "rebut"))

    @staticmethod
    def prepare(ctx):
        place = ctx.get("origin")
        rough = {**place, "lat": round(place["lat"], 2), "lng": round(place["lng"], 2), "accuracy_m": None} if place else None
        return weather_agent.prepare({**ctx, "origin": rough})


def clean_categories(value):
    """고른 업종 "한식·일식" (하나만 골라도 됨) -> 아는 업종 목록. 없으면 빈 목록 = 상관없음"""
    names = str(value or "").split("·")
    return [c for c in real_stores.CATEGORIES if c in names]


def ad_ids():
    """광고 가게 번호. 저장소를 읽지 못하면 없는 것으로 본다 (추천은 계속)"""
    try:
        return ads.load()["ads"]
    except Exception:
        return []


def recommend(body, now=None, keep=None):
    now = now or datetime.now()
    area_only = body.get("area_only") is True   # 위치를 쓰지 않음: 보낸 위치가 있어도 보지 않는다
    place = None if area_only else user_location.parse(body.get("location"))
    if place is None and not area_only:
        return {"ok": False, "need_location": True, "text": "위치 정보가 없어서 추천을 시작하지 않았어요."}
    stores = real_stores.agent_stores(place) if place else []
    origin, moved = place, False
    if not any(s["dist_m"] <= coordinator.RADIUS_M for s in stores):  # 동성로에서 멀면 동성로 가운데 기준
        origin = {"lat": real_stores.AREA["lat"], "lng": real_stores.AREA["lng"], "accuracy_m": None,
                  "source": "area", "area": real_stores.AREA["name"]}
        stores, moved = real_stores.agent_stores(origin), True
    diary = app_data.diary({"posts": clean_posts(body.get("posts")),
                            "restaurants": [{"id": s["id"], "name": s["name"]} for s in stores]})
    menus, menus_day = real_stores.menus()
    # 취향 설문과 같은 15가지. 메뉴 에이전트가 후보에 붙이는 대표 메뉴(첫 1인분 메뉴)로 정해야 일기와 후보의 종류가 같다 (12-03)
    kinds = {key: taste_agent.main_kind(s) or "기타" for s in menu_agent.as_shared(stores, menus) for key in (s["name"], s["id"])}
    profile = {**taste.build_profile(diary, kinds, now.date()), "설문분류": True, "번호로": True}
    picked = clean_categories(body.get("category"))
    wanted = "·".join(picked) or None   # 화면·에이전트 말에 쓰는 이름
    if wanted:  # 고른 음식 종류의 가게만 후보로 (일기를 읽은 뒤에 거른다)
        stores = [s for s in stores if s["category"] in picked]
    agents = [
        {"name": "혼밥", "weight": 35, "module": solo_agent},
        {"name": "거리", "weight": 20, "module": distance_agent},
        {"name": "가격", "weight": 20, "module": price_agent},
        {"name": "취향", "weight": 15, "module": wrap(taste_agent, profile)},
        {"name": "날씨", "weight": 10, "module": rough_weather},
        {"name": "메뉴", "weight": 0, "module": menu_agent},
    ]
    ctx = {"now": now, "order": rank.parse_order(body.get("order", body.get("mbti_order"))),
           "choice": str(body.get("choice") or "")[:90] or None,   # pick:가게 / keep:가게
           "pref": taste_agent.clean_pref(body.get("pref")),
           "shared_seats": diaries.seat_stores(),
           "origin": origin, "diary": diary, "category": wanted, "budget": clean_budget(body.get("budget")), "budget_any": body.get("budget_any") is True,
           "menus": menus, "menus_updated": f"혼밥DB {menus_day}"}
    result = coordinator.run(ctx, stores, agents, [], assumed=[])   # 광고는 여기에 넘기지 않는다
    if keep is not None:
        keep.update(result=result, ctx=ctx, category=wanted)
    names = ("혼밥", "거리", "가격", "취향", "날씨")
    answer = {
        "ok": result["ok"], "text": result["text"], "log": result["log"], "final": result.get("final", []),
        "notes": result.get("notes", []), "table": result.get("table", []), "lacking": result.get("lacking", []),
        "weights": result.get("weights", {}), "failed": result.get("failed", []),
        "ranking": [{"id": r["store"].get("id"), "name": r["store"]["name"], "total": r["total"],
                     "scores": {n: r["scores"][n]["score"] for n in names if n in r["scores"]}}
                    for r in result.get("ranking", [])],
        "choice": result.get("choice"), "chosen": result.get("chosen"), "verify": result.get("verify"),
        "location": {"lat": place["lat"], "lng": place["lng"], "accuracy_m": place["accuracy_m"],
                     "label": user_location.label(place)} if place else
                    {"lat": None, "lng": None, "accuracy_m": None, "label": "동성로 중심에서 잰 거리예요"},
        "location_denied": area_only,
        "sample_stores": False, "moved_to_area": moved, "area": real_stores.AREA["name"], "diary_count": len(diary),
    }
    return ad_slot.attach(answer, stores, {**ctx, "picked": picked}, ad_ids(), now)


def recommend_signed(body):
    """추천은 로그인한 사람만"""
    if not auth.email_of(body):
        return {"ok": False, "login": True, "text": "로그인한 뒤에 추천을 받을 수 있어요."}
    keep, note = {}, {}
    answer = recommend(body, keep=keep)
    try:
        said = explain(auth.email_of(body), answer, keep, note)
    except Exception as error:      # 설명이 실패해도 추천은 그대로
        print("crew failed:", type(error).__name__)
        said = None
        if note.get("taken"):
            quota.give_back_agents(auth.email_of(body))
            note["why"] = "busy"
    if said:
        return {**answer, "crew": said}
    if note.get("why"):             # 한마디가 없는 이유를 화면에 알려 준다 (12-02)
        return {**answer, "crew_note": note["why"]}
    return answer


def explain(email, answer, keep, note=None):
    """확정된 추천에 밥톨이 서브에이전트(LLM)의 의견을 붙인다. 사용자가 고르는 중이면 아직 부르지 않는다.
    보내는 것: 가게 정보·점수 이유·이번에 고른 조건. 위치 좌표, 일기 글, 이름·이메일은 보내지 않는다"""
    if not answer.get("ok") or not keep or (answer.get("choice") and not answer.get("chosen")):
        return None
    note = {} if note is None else note
    if not crew.enabled():
        return None
    if not quota.take_agents(email):
        note["why"] = "limit"          # 오늘 횟수를 다 씀
        return None
    note["taken"] = True
    result, ctx = keep["result"], keep["ctx"]
    pref = ctx.get("pref") or {}
    condition = (f"이번 조건 — 업종: {keep.get('category') or '상관없음'}, "
                 f"예산: {str(ctx['budget']) + '원 이하' if ctx.get('budget') else '상관없음'}, "
                 f"좋아하는 음식: {', '.join(pref.get('likes') or []) or '없음'}, "
                 f"별로인 음식: {', '.join(pref.get('dislikes') or []) or '없음'}")
    said = crew.run(result["ranking"], result["final"], result.get("failed", []), condition)
    if not said:                       # AI가 바쁘거나 한도를 넘음 → 이번 것은 세지 않는다
        quota.give_back_agents(email)
        note["why"] = "busy"
    return said


def features():
    return {"ok": True, "pref": [kind for kind, _ in taste_agent.PREF_WORDS], "pref_likes": 3, "categories": list(real_stores.CATEGORIES)}


def config_js():
    """브라우저가 읽는 카카오맵 JavaScript 키 (환경 변수 KAKAO_JS_KEY)"""
    return f"window.KAKAO_JS_KEY = {json.dumps(os.environ.get('KAKAO_JS_KEY', ''))};\n"


def clean_budget(value):
    """사용자가 말한 예산(원). 숫자가 아니거나 말이 안 되는 값이면 없는 것으로 본다."""
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and 1000 <= value <= 1_000_000
    return int(value) if ok else None


def clean_posts(posts):
    """핸드폰이 보낸 내 혼밥일기 (별점·후기·혼밥 포인트·가게·시각만, 사진은 받지 않음)"""
    out = []
    for p in posts if isinstance(posts, list) else []:
        if not isinstance(p, dict):
            continue
        try:
            out.append({"id": str(p.get("id", ""))[:40], "ts": float(p.get("ts") or 0), "rid": int(p.get("rid")),
                        "rate": max(1, min(5, int(p.get("rate") or 5))), "text": str(p.get("text") or "")[:500],
                        "points": [str(t)[:30] for t in (p.get("points") or [])[:10] if isinstance(t, str)]})
        except (TypeError, ValueError):
            continue
    return out[:300]


class Handler(BaseHTTPRequestHandler):
    def host_ok(self):
        return bool(HOST_OK.match(self.headers.get("Host", "").lower()))

    def is_local(self):
        """이 PC에서 직접 연 요청인지 (터널로 들어온 요청은 아님)"""
        if self.headers.get("Cf-Connecting-Ip") or self.headers.get("X-Forwarded-For"):
            return False
        return self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")

    def send(self, status, body, kind="application/json; charset=utf-8", origin=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.host_ok():
            self.send_error(403)
            return
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            with open(APP_HTML, "rb") as file:
                self.send(200, file.read(), "text/html; charset=utf-8")
        elif path == "/privacy.html" and os.path.exists(PRIVACY_HTML):
            with open(PRIVACY_HTML, "rb") as file:
                self.send(200, file.read(), "text/html; charset=utf-8")
        elif path == "/manifest.json":   # 앱으로 설치할 때 쓰는 이름·아이콘·색 (PWA)
            with open(os.path.join(os.path.dirname(APP_HTML), "manifest.json"), "rb") as file:
                self.send(200, file.read(), "application/manifest+json; charset=utf-8")
        elif path == "/sw.js":
            with open(os.path.join(os.path.dirname(APP_HTML), "sw.js"), "rb") as file:
                self.send(200, file.read(), "application/javascript; charset=utf-8")
        elif path.startswith("/icons/") and path[len("/icons/"):] in PWA_ICONS:
            with open(os.path.join(os.path.dirname(APP_HTML), "icons", path[len("/icons/"):]), "rb") as file:
                self.send(200, file.read(), "image/png")
        elif path in PROMO_FILES:   # 마이 탭 소개 영상 (배포에서는 Vercel이 public/ 파일을 바로 준다. 로컬 실행도 같게)
            with open(os.path.join(os.path.dirname(APP_HTML), path[1:]), "rb") as file:
                self.send(200, file.read(), PROMO_FILES[path])
        elif path.startswith("/api/pphoto/") and diaries.private_photo(path):
            self.send(200, *diaries.private_photo(path))
        elif path.startswith("/api/fbphoto/") and (fb_photo := feedback.photo(path)):   # 관리자에게 말하기 첨부 사진 (서명한 주소만)
            self.send(200, *fb_photo)
        elif path.startswith("/photos/") and diaries.photo(path):
            self.send(200, *diaries.photo(path))
        elif path == "/api/features":   # 화면이 이 서버가 무엇을 받는지 확인한다 (취향: 음식 종류 이름, 업종: 여러 개를 "한식·일식"처럼 보낼 수 있음)
            self.send(200, features())
        elif path == "/api/ads":
            self.send(200, ads.read())
        elif path == "/api/auth-config":
            self.send(200, auth.config(self.is_local()))
        elif path == "/config.js":  # 카카오맵 JavaScript 키 (브라우저에서 쓰는 키라 화면에 보내도 되는 값)
            self.send(200, config_js().encode("utf-8"), "application/javascript; charset=utf-8")
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        origin = self.headers.get("Origin")
        if origin not in DEV_ORIGINS:
            self.send_error(403)
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        origin = self.headers.get("Origin")
        same = origin in (None, f"http://{self.headers.get('Host')}", f"https://{self.headers.get('Host')}")
        routes = {"/api/recommend": recommend_signed, "/api/withdraw": diaries.withdraw, "/api/reset-request": lambda body: auth.request_reset(body, host=self.headers.get("Host")), "/api/reset-confirm": auth.confirm_reset, "/api/store-photos": store_photos.handle, "/api/chat": quota.chat, "/api/quota": quota.status, "/api/ads": ads.handle,
                  "/api/diary/load": diaries.load, "/api/diary/save": diaries.save,
                  "/api/diary/private": diaries.save_private, "/api/diary/photo": diaries.upload,
                  "/api/diary/remove": diaries.remove,
                  "/api/me": auth.me, "/api/logout": auth.logout, "/api/stats": auth.stats, "/api/members": diaries.members, "/api/admin/remove-account": diaries.remove_account, "/api/admin/orphan-photos": orphan_photos.handle, "/api/feedback": feedback.handle, "/api/banner-design": banner_design.handle,
                  "/api/login": lambda body: auth.login(body, local=self.is_local())}
        if self.path not in routes or not self.host_ok() or not (same or origin in DEV_ORIGINS):
            self.send_error(403)
            return
        length = int(self.headers.get("Content-Length") or 0)
        limit = diaries.MAX_BODY if self.path.startswith("/api/diary/") else feedback.MAX_BODY if self.path == "/api/feedback" else MAX_BODY
        if length > limit:
            self.send_error(413)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError("JSON 객체가 아니에요")
        except (ValueError, UnicodeDecodeError):
            self.send(400, {"ok": False, "text": "보낸 값을 읽지 못했어요."}, origin=origin if origin in DEV_ORIGINS else None)
            return
        try:
            answer = routes[self.path](body)
        except Exception as error:  # 에이전트 오류도 화면에 알린다
            reason = store.problem() or type(error).__name__
            answer = {"ok": False, "text": f"에이전트 실행 중 오류가 났어요: {reason}"}
        self.send(200, answer, origin=origin if origin in DEV_ORIGINS else None)

    def log_message(self, fmt, *args):  # 위치가 찍히지 않게 요청 줄만 짧게
        print(f"{datetime.now():%H:%M:%S} {self.command} {self.path.split('?')[0]}")


if __name__ == "__main__":
    print(f"http://localhost:{PORT} 에서 실행 중")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
