"""사용자 한 사람당 하루 제미나이 횟수 (로그인한 계정별로 센다).

모든 요청은 앱의 제미나이 키 하나로 나간다. 구글 로그인은 '누구인지'만 알려 주고,
그 사람의 제미나이 사용량을 앱이 대신 쓰거나 조회하게 해 주지는 않는다.
그래서 여기서 말하는 '남은 횟수'는 앱이 사용자마다 나눠 준 몫이다. 관리자는 제한하지 않는다.

환경 변수 GEMINI_USER_LIMIT  한 사람의 하루 횟수 (기본 20)
data/usage.json 에는 이메일 대신 해시와 횟수만 남긴다.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import auth
import gemini_chat
import store

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "usage.json")
DEFAULT_LIMIT = 20
AGENT_DEFAULT = 5     # 한 사람이 하루에 받는 "밥톨이들의 한마디" 수 (2026-12-01 10 → 5)


def user_limit():
    value = os.environ.get("GEMINI_USER_LIMIT", "").strip()
    return int(value) if value.isdigit() else DEFAULT_LIMIT


def reset_in(now=None):
    """횟수가 다시 채워질 때까지 남은 초. gemini_chat.quota_day와 같은 기준 (UTC-8 자정, 한국 오후 5시)"""
    pacific = (now or datetime.now(timezone.utc)) - timedelta(hours=8)
    midnight = (pacific + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((midnight - pacific).total_seconds())


def _load(path):
    """오늘 것만. 날이 바뀌면 처음부터"""
    day = gemini_chat.quota_day().isoformat()
    if store.cloud() and path == PATH:
        return {"day": day, "used": store.items(f"usage:{day}:")}
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        if data.get("day") == day and isinstance(data.get("used"), dict):
            return data
    except (OSError, ValueError, AttributeError):
        pass
    return {"day": day, "used": {}}


def _key(email):
    """손님은 새로 들어올 때마다 새 사람이 되지 않게, 모두 한 묶음으로 센다"""
    return "guests" if email.endswith(auth.GUEST) else auth._hash(email)


def _limit(email):
    if not email.endswith(auth.GUEST):
        return user_limit()
    value = os.environ.get("GEMINI_GUEST_LIMIT", "").strip()
    return int(value) if value.isdigit() else 20


def _info(email, data):
    if auth.is_admin_email(email):
        return {"limit": None, "left": None}
    limit = _limit(email)
    return {"limit": limit, "left": max(0, limit - data["used"].get(_key(email), 0)), "reset_in": reset_in()}


def forget(email, path=PATH):
    """탈퇴: 오늘 그 사람의 사용 기록(채팅·추천 설명 둘 다)을 지운다"""
    day = gemini_chat.quota_day().isoformat()
    for key in (_key(email), "agents-" + _key(email)):
        if store.cloud() and path == PATH:
            store.delete(f"usage:{day}:{key}")
        else:
            data = _load(path)
            if data["used"].pop(key, None) is not None:
                with open(path, "w", encoding="utf-8") as file:
                    json.dump(data, file)


def take_agents(email, path=PATH):
    """추천 이유를 쓰는 서브에이전트를 이번에 돌려도 되는지. 되면 한 번 센다 (AGENT_USER_LIMIT, 기본 5 · 관리자는 제한 없음)"""
    if auth.is_admin_email(email):
        return True
    value = os.environ.get("AGENT_USER_LIMIT", "").strip()
    limit = int(value) if value.isdigit() else AGENT_DEFAULT
    data = _load(path)
    key = "agents-" + _key(email)
    used = data["used"].get(key, 0)
    if used >= limit:
        return False
    data["used"][key] = used + 1
    if store.cloud() and path == PATH:
        store.put(f"usage:{data['day']}:{key}", used + 1)
    else:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file)
    return True


def give_back_agents(email, path=PATH):
    """밥톨이 한마디를 못 받았으면 센 것을 하나 돌려준다 (AI가 바빠서 실패한 때)"""
    if not email or auth.is_admin_email(email):
        return
    data = _load(path)
    key = "agents-" + _key(email)
    used = max(0, data["used"].get(key, 0) - 1)
    data["used"][key] = used
    if store.cloud() and path == PATH:
        store.put(f"usage:{data['day']}:{key}", used)
    else:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file)


def status(body, path=PATH):
    email = auth.email_of(body)
    if not email:
        return {"ok": False, "text": "다시 로그인해 주세요."}
    return {"ok": True, **_info(email, _load(path))}


def chat(body, path=PATH, ask=gemini_chat.ask):
    email = auth.email_of(body)
    if not email:
        return {"ok": False, "text": "다시 로그인해 주세요."}
    info = _info(email, _load(path))
    if info["left"] == 0:
        return {"ok": False, "text": "오늘 쓸 수 있는 AI 횟수를 다 썼어요.", "mine": info}
    before = gemini_chat.usage()["used"]
    result = ask(body)
    if gemini_chat.usage()["used"] > before:  # 구글에 실제로 보낸 때만 센다
        data = _load(path)
        key = _key(email)
        data["used"][key] = data["used"].get(key, 0) + 1
        if store.cloud() and path == PATH:
            store.put(f"usage:{data['day']}:{key}", data["used"][key])
        else:
            with open(path, "w", encoding="utf-8") as file:
                json.dump(data, file)
    return {**result, "mine": _info(email, _load(path))}
