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
          "반드시 JSON 객체 하나로만 답해: "
          '{"answer": "답", "want_recommend": 가게나 점심 추천을 원하면 true, '
          '"likes": [지금 먹고 싶거나 좋아한다고 말한 음식 종류], '
          '"dislikes": [싫거나 피하고 싶거나 최근에 먹어서 또 먹기 싫다고 한 음식 종류], '
          '"category": 업종을 말했으면 하나 아니면 null, "budget": 예산을 말했으면 원 단위 정수 아니면 null}. '
          f"음식 종류는 이 목록에서만: {', '.join(KINDS)}. 업종은 이 목록에서만: {', '.join(CATEGORIES)}. "
          "말하지 않은 것은 추측해서 넣지 마.")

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
    try:
        text = llm.chat(SYSTEM, [{"role": "user", "text": question}], as_json=True, send=send)["text"]
    except urllib.error.HTTPError as error:
        if error.code == 429:
            return _fail("AI 사용 한도를 넘었어요. 잠시 뒤나 내일 다시 물어봐 주세요.")
        return _fail(f"AI가 요청을 받지 않았어요 (오류 {error.code}).")
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return _fail("AI에게서 답을 받지 못했어요.")
    if not text:
        return _fail("AI가 답을 만들지 못했어요.")
    answer, hints = read_answer(text, question)
    if not answer:
        return _fail("AI가 답을 만들지 못했어요.")
    return {"ok": True, "text": answer[:2000], "hints": hints, **usage()}
