"""AI 추천 채팅의 질문을 LLM(llm.py에서 고른 회사)에게 묻고, 가게 추천에 참고할 말이 있으면 함께 뽑는다 (표준 라이브러리만 사용).

환경 변수
  GEMINI_API_KEY       필수. 화면(HTML)에는 절대 넣지 않는다
  GEMINI_MODEL         기본 gemini-3.5-flash-lite (무료 등급이 있는 모델)
  GEMINI_DAILY_LIMIT   AI Studio에 보이는 하루 한도를 적으면 화면에 "n / 한도"로 보여 준다
보내는 것은 사용자가 입력한 말 한 줄뿐이다 (위치·일기·저장한 취향은 보내지 않는다).
돌려주는 hints는 화면이 이번 접속 동안의 추천에만 참고한다. 모델의 답은 그대로 믿지 않고 아는 값만 남긴다.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import llm
import real_stores
import taste_agent

MAX_QUESTION = 300
KINDS = [kind for kind, _ in taste_agent.PREF_WORDS]
CATEGORIES = list(real_stores.CATEGORIES)
SYSTEM = ("너는 혼밥 식당 추천 앱 '혼밥친구' 채팅의 도우미야. 사용자의 말에 한국어로 다섯 문장 안에서 쉽게 답해. "
          "앱과 상관없는 질문에도 아는 대로 바로 답하고, 답 끝에 점심 권유를 덧붙이지 마. 모르면 모른다고 말해. 식당 이름·가격·영업시간처럼 확인할 수 없는 정보는 지어내지 마. "
          "가게 추천은 앱의 밥톨이들이 하니까 네가 식당을 고르지 마. "
          "너는 이미 혼밥친구 앱 안에 있어. '앱에서 찾아보세요'·'검색해 보세요'라고 하지 마. "
          "want_recommend가 true일 때만 '밥톨이들이 바로 골라 드릴게요'라고 한 번 말하고(앱이 곧바로 추천을 시작해), 아닐 때는 추천 이야기를 하지 마. "
          "앱이 추천에 반영하는 것은 아래 음식 종류·업종·예산뿐이야. 사용자가 맵기·양·분위기처럼 그 밖의 바람을 직접 말했을 때만, "
          "'골라 드릴게요'라고 약속하지 말고 아직 추천에 반영하지 못한다고 짧게 말해. 사용자가 말하지 않았으면 그런 이야기는 꺼내지 마. "
          "반드시 JSON 객체 하나로만 답해: "
          '{"answer": "답", "want_recommend": 가게나 점심 추천을 원하면 true, '
          '"likes": [지금 먹고 싶거나 좋아한다고 말한 음식 종류], '
          '"dislikes": [싫거나 피하고 싶거나 최근에 먹어서 또 먹기 싫다고 한 음식 종류], '
          '"category": 업종을 말했으면 하나 아니면 null, "budget": 예산을 말했으면 원 단위 정수 아니면 null}. '
          f"음식 종류는 이 목록에서만: {', '.join(KINDS)}. 업종은 이 목록에서만: {', '.join(CATEGORIES)}. "
          "말하지 않은 것은 추측해서 넣지 마.")

# 12-03: 추천을 원하는 말에 메뉴 이름이 있으면(텐동 -> 덮밥) 그 종류를 좋아함에 넣는다.
# AI가 놓쳐도 가게 메뉴를 나누는 같은 표(taste_agent.PREF_WORDS)로 찾는다. 싫다·말고 같은 말이 있으면 AI 판단에만 맡긴다
NOT_WANT = re.compile(r"싫|말고|말구|빼고|빼 ?줘|제외|피하|피해|안 ?먹|못 ?먹|별로|질려|질렸|먹었|알레르기|알러지")
NOT_MENU = ("횟수", "커리어")   # 메뉴 낱말(횟·커리)이 들어 있지만 음식이 아닌 말
MENU_WORDS = sorted(((word, kind) for kind, words in taste_agent.PREF_WORDS for word in words), key=lambda p: -len(p[0]))


def menu_kinds(question):
    """말 속 메뉴 이름 -> 취향 종류 (말한 순서). 긴 낱말 먼저 본다: '탕수육'은 중식, '회덮밥'은 초밥·회"""
    if NOT_WANT.search(str(question or "")):
        return []
    text = str(question or "").replace(" ", "").lower()
    for word in NOT_MENU:
        text = text.replace(word, " " * len(word))
    taken = []
    for word, kind in MENU_WORDS:
        start = text.find(word)
        while start != -1:
            end = start + len(word)
            if not any(s < end and start < e for s, e, _ in taken):
                taken.append((start, end, kind))
            start = text.find(word, start + 1)
    return list(dict.fromkeys(kind for _, _, kind in sorted(taken)))


_used = {"day": None, "count": 0}   # 이 서버가 오늘 보낸 횟수 (서버를 다시 켜면 0부터)


def quota_day(now=None):
    """구글 하루 한도는 미국 태평양 시간 자정에 초기화된다 (겨울 기준 UTC-8)"""
    return ((now or datetime.now(timezone.utc)) - timedelta(hours=8)).date()


def usage():
    if _used["day"] != quota_day():
        _used.update(day=quota_day(), count=0)
    limit = (os.environ.get("LLM_DAILY_LIMIT") or os.environ.get("GEMINI_DAILY_LIMIT", "")).strip()
    return {"used": _used["count"], "limit": int(limit) if limit.isdigit() else None,
            "model": llm.model(), "provider": llm.name()}


def _fail(text):
    return {"ok": False, "text": text, **usage()}


_send = llm.send

# 12-03: 날씨를 물으면 기상청 실황(대구 관측소 격자)을 가져와 AI에게 같이 준다. 내 위치는 보내지 않는다
WEATHER_WORDS = re.compile(r"날씨|기온|온도|체감|더워|덥|추워|춥|쌀쌀|선선|비\s?(와|오|올|내)|눈\s?(와|오|올|내)|우산|소나기")


def _weather_now():
    import weather_agent        # 날씨 API를 부르는 모듈이라 쓸 때만 불러온다
    return weather_agent.prepare({"now": datetime.now()})


def weather_facts(question, fetch=None):
    """날씨 질문이면 (지금 날씨 한 줄, 기상청 결과). 날씨 질문이 아니면 None. 못 가져오면 ("", None)"""
    if not WEATHER_WORDS.search(question):
        return None
    try:
        r = (fetch or _weather_now)()
    except Exception:
        r = None
    if not r:
        return "", None
    bits = [f"{r.get('observed', '')} 관측" if r.get("observed") else "", f"기온 {r['temp']}도" if r.get("temp") is not None else "",
            f"체감 {r['feels_like']}도" if r.get("feels_like") is not None else "",
            f"습도 {round(r['humidity'])}%" if r.get("humidity") is not None else "",
            f"지금 {r['rain']}" + (f"(1시간 {r['rain_mm']}mm)" if r.get("rain_mm") else "") if r.get("rain") else "비·눈 없음",
            r.get("comparison") or ""]
    return ", ".join(b.rstrip(".") for b in bits if b), r


def weather_note(question, fetch=None, found=False):
    """날씨 질문이면 AI에게 줄 '지금 날씨' 한 단락. 날씨 질문이 아니면 빈 글. found: 이미 가져온 weather_facts 결과"""
    w = found if found is not False else weather_facts(question, fetch)
    if w is None:
        return ""
    facts, r = w
    if not r:
        return " [지금 날씨] 기상청에서 지금 날씨를 가져오지 못했어요. 날씨를 지어내지 말고, 잠시 뒤 다시 물어 달라고 해."
    return (" [지금 날씨 · 기상청 실황 · 대구(동성로) 기준] " + facts + f". 음식 방향: {r.get('message', '')} "
            "날씨를 물으면 이 값을 그대로 써서 짧게 답하고, 대구 기준이라고 밝혀. 내일·주간 예보는 모른다고 해.")


BUSY = (500, 502, 503, 504)   # AI 회사가 잠깐 붐빌 때 나는 오류: 한 번 더 보내 본다 (12-03)


def _chat_once_more(system, question, send, wait=time.sleep):
    for attempt in (1, 2):
        try:
            return llm.chat(system, [{"role": "user", "text": question}], as_json=True, send=send)["text"]
        except urllib.error.HTTPError as error:
            if error.code not in BUSY or attempt == 2:
                raise
            wait(0.8)


def read_answer(text, question=""):
    """모델이 준 글 -> (답, hints). JSON이 아니면 글 전체를 답으로 보고 hints는 비운다"""
    try:
        data = json.loads(text.strip().removeprefix("```json").removesuffix("```").strip())
        answer = str(data["answer"]).strip()
    except (ValueError, KeyError, TypeError):
        return text, {}
    hints = {key: value for key, value in taste_agent.clean_pref(data).items() if value}
    # 업종은 사용자가 그 낱말을 직접 말했을 때만 (국밥 -> 한식처럼 추측하면 후보가 좁아진다)
    if data.get("category") in CATEGORIES and data["category"] in question:
        hints["category"] = data["category"]
    budget = data.get("budget")
    if isinstance(budget, int) and not isinstance(budget, bool) and 1000 <= budget <= 1_000_000:
        hints["budget"] = budget
    if data.get("want_recommend") is True:
        hints["want_recommend"] = True
        likes = list(dict.fromkeys(hints.get("likes", []) + [k for k in menu_kinds(question) if k not in hints.get("dislikes", [])]))
        if likes:
            hints["likes"] = likes[:3]
    return answer, hints


def ask(body, send=_send):
    question = str(body.get("question") or "").strip()[:MAX_QUESTION]
    if not question:
        return _fail("질문이 비어 있어요.")
    if not llm.ready():
        return _fail(f"{llm.name()} 키(또는 모델 이름)가 아직 설정되지 않았어요.")
    info = usage()
    if info["limit"] is not None and info["used"] >= info["limit"]:
        return _fail("오늘 AI 사용 한도를 다 썼어요.")
    _used["count"] += 1
    weather = weather_facts(question)

    def weather_only(why):
        """AI가 답하지 못해도 날씨 질문에는 기상청 실황으로 답한다"""
        if weather and weather[1]:
            return {"ok": True, "text": f"지금 대구(동성로) 기준 {weather[0]}이에요. ({why} 기상청 실황만 알려 드려요)",
                    "hints": {}, **usage()}
        return None

    try:
        text = _chat_once_more(SYSTEM + weather_note(question, found=weather), question, send)
    except urllib.error.HTTPError as error:
        if error.code == 429:
            return weather_only("AI 사용 한도를 넘어서") or _fail("AI 사용 한도를 넘었어요. 잠시 뒤나 내일 다시 물어봐 주세요.")
        if error.code in BUSY:
            return weather_only("AI가 잠깐 붐벼서") or _fail("AI가 잠깐 붐벼요. 조금 뒤에 다시 물어봐 주세요.")
        return weather_only("AI가 답하지 못해서") or _fail(f"AI가 요청을 받지 않았어요 (오류 {error.code}).")
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return weather_only("AI가 답하지 못해서") or _fail("AI에게서 답을 받지 못했어요.")
    if not text:
        return _fail("AI가 답을 만들지 못했어요.")
    answer, hints = read_answer(text, question)
    if not answer:
        return _fail("AI가 답을 만들지 못했어요.")
    return {"ok": True, "text": answer[:2000], "hints": hints, **usage()}
