"""앱에 들어올 때의 로그인과 관리자 확인 (표준 라이브러리만 사용).

환경 변수
  GOOGLE_CLIENT_ID  구글 로그인 클라이언트 ID. 있으면 구글이 확인한 계정만 들어온다
  ADMIN_EMAILS      관리자 이메일 (쉼표로 여러 개). 화면 코드에는 넣지 않는다
클라이언트 ID가 없으면 '시험 모드': 이 PC(localhost)에서만 이메일을 적고 들어온다 (본인 확인 없음).
사용자 수는 해시(data/users.json)로 센다. 관리자가 누구인지 볼 수 있게 이메일·구글 이름·마지막 로그인 시각도
따로 남긴다 (data/members.json, 배포에서는 Supabase). 관리자에게만 보낸다.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

import store

USERS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "users.json")
GUEST = "@guest.local"   # 손님 표시. 관리자도 사용자 수도 되지 않는다
EMAIL = re.compile(r"^[^@\s<>\"']{1,64}@[^@\s<>\"']{1,190}\.[A-Za-z]{2,}$")
_sessions = {}   # 로그인 표 -> 이메일 (PC 서버. 다시 켜면 모두 다시 로그인)
SESSION_DAYS = 7


def _secret():
    """SESSION_SECRET이 있으면 서명한 로그인 표를 쓴다 (Vercel처럼 요청마다 서버가 다른 곳)"""
    return os.environ.get("SESSION_SECRET", "").strip().encode("utf-8")


def _sign(text):
    return hmac.new(_secret(), text.encode("ascii"), hashlib.sha256).hexdigest()


def _issue(email):
    if _secret():
        now = time.time()   # i: 만든 시각, j: 표마다 다른 번호 (로그아웃·탈퇴 때 이 표를 못 쓰게 한다)
        data = json.dumps({"e": email, "x": int(now) + SESSION_DAYS * 86400, "i": now, "j": secrets.token_hex(8)})
        text = base64.urlsafe_b64encode(data.encode("utf-8")).decode("ascii")
        return f"{text}.{_sign(text)}"
    if store.cloud():
        raise RuntimeError("SESSION_SECRET이 필요해요")
    token = secrets.token_urlsafe(24)
    _sessions[token] = email
    return token


def _revoked_file():
    return os.path.join(os.path.dirname(USERS), "revoked.json")


def _revoked(email):
    """{"before": 이 시각까지 만든 표는 모두 무효, "tokens": {표 번호: 만료 시각}}"""
    if store.cloud():
        return store.get("revoked:" + _hash(email)) or {}
    try:
        with open(_revoked_file(), encoding="utf-8") as file:
            return json.load(file).get(_hash(email)) or {}
    except (OSError, ValueError, AttributeError):
        return {}


def _save_revoked(email, value):
    if store.cloud():
        store.put("revoked:" + _hash(email), value)
        return
    try:
        with open(_revoked_file(), encoding="utf-8") as file:
            every = json.load(file)
    except (OSError, ValueError):
        every = {}
    every[_hash(email)] = value
    with open(_revoked_file(), "w", encoding="utf-8") as file:
        json.dump(every, file)


def _payload(token):
    """서명이 맞고 기한이 남은 표의 내용. 아니면 None"""
    text, _, sign = token.partition(".")
    if not text.isascii() or not sign.isascii() or not hmac.compare_digest(sign, _sign(text) if text else "-"):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(text))
        return data if data["x"] > time.time() and data["e"] and data["j"] else None
    except (ValueError, KeyError, TypeError):
        return None


def revoke_all(email):
    """이 계정의 모든 로그인 표를 끝낸다 (탈퇴)"""
    for token in [t for t, e in _sessions.items() if e == email]:
        _sessions.pop(token, None)
    if _secret():
        _save_revoked(email, {**_revoked(email), "before": time.time()})


def forget(email, path=USERS):
    """탈퇴: 사용자 기록(이메일·이름·방문)을 지운다"""
    key = _hash(email)
    if store.cloud():
        store.delete("user:" + key)
        return
    members = {h: p for h, p in profiles(path).items() if isinstance(p, dict) and h != key}
    with open(_members_file(path), "w", encoding="utf-8") as file:
        json.dump(members, file, ensure_ascii=False)
    seen = [h for h in _seen(path) if h != key]
    with open(path, "w", encoding="utf-8") as file:
        json.dump(seen, file)


def client_id():
    return os.environ.get("GOOGLE_CLIENT_ID", "").strip()


def config(local):
    return {"ok": True, "google_client_id": client_id(), "test_mode": not client_id() and bool(local),
            "guest": guest_allowed() and not local}


def guest_allowed():
    """ALLOW_GUEST=1 일 때만 (터널로 잠깐 공개해 보여 줄 때)"""
    return os.environ.get("ALLOW_GUEST", "").strip() == "1"


def admins():
    return {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}


def _google(credential):
    """구글에게 로그인 값이 진짜인지 물어본다"""
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": credential})
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _hash(email):
    return hashlib.sha256(email.encode("utf-8")).hexdigest()


def _seen(path):
    try:
        with open(path, encoding="utf-8") as file:
            return [h for h in json.load(file) if isinstance(h, str)]
    except (OSError, ValueError, TypeError):
        return []


def _members_file(path):
    return os.path.join(os.path.dirname(path), "members.json")


def profiles(path=USERS):
    """{계정 해시: {"email", "name", "seen"}}. 예전에 해시만 남긴 계정은 값이 dict가 아니다"""
    if store.cloud():
        return store.items("user:")
    try:
        with open(_members_file(path), encoding="utf-8") as file:
            saved = json.load(file)
    except (OSError, ValueError):
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    return {**{h: 1 for h in _seen(path)}, **saved}


def _remember(email, path, name=""):
    """들어온 계정을 기록 (사용자 수 + 관리자용 목록). 기록은 지우지 않고, 처음 온 날과 횟수를 쌓는다"""
    now = int(time.time())
    old = store.get("user:" + _hash(email)) if store.cloud() else profiles(path).get(_hash(email))
    if isinstance(old, dict):
        first, count = old.get("first") or old.get("seen") or now, (old.get("count") or 1) + 1
    else:                       # 처음 왔거나, 예전에 누구인지 없이 남긴 계정(처음 온 날을 모름)
        first, count = (0, 2) if old else (now, 1)
    kept = old.get("name", "") if isinstance(old, dict) else ""
    profile = {"email": email, "name": name[:40] or kept, "seen": now, "first": first, "count": count}
    if store.cloud():
        store.put("user:" + _hash(email), profile)
        return
    members = {h: p for h, p in profiles(path).items() if isinstance(p, dict)}
    members[_hash(email)] = profile
    with open(_members_file(path), "w", encoding="utf-8") as file:
        json.dump(members, file, ensure_ascii=False)
    seen = _seen(path)
    if _hash(email) not in seen:
        with open(path, "w", encoding="utf-8") as file:
            json.dump(seen + [_hash(email)], file)


def login(body, local=False, fetch=_google, path=USERS):
    if body.get("guest") is True:
        if not guest_allowed():
            return {"ok": False, "text": "손님 입장은 지금 꺼져 있어요."}
        email = secrets.token_hex(6) + GUEST
        return {"ok": True, "token": _issue(email), "email": "손님", "admin": False}
    name = ""
    if client_id():
        try:
            info = fetch(str(body.get("credential") or ""))
        except (urllib.error.URLError, OSError, ValueError):
            return {"ok": False, "text": "구글 로그인을 확인하지 못했어요. 다시 시도해 주세요."}
        if (info.get("aud") != client_id() or str(info.get("email_verified")).lower() != "true"
                or info.get("iss") not in ("accounts.google.com", "https://accounts.google.com")):
            return {"ok": False, "text": "구글 로그인 정보가 맞지 않아요."}
        email = str(info.get("email") or "").lower()
        name = str(info.get("name") or "")
    elif local:
        email = str(body.get("email") or "").strip().lower()
    else:
        return {"ok": False, "text": "구글 로그인이 아직 설정되지 않았어요."}
    if not EMAIL.match(email) or email.endswith(GUEST):
        return {"ok": False, "text": "이메일 주소를 확인해 주세요."}
    _remember(email, path, name)
    return {"ok": True, "token": _issue(email), "email": email, "admin": email in admins()}


def email_of(body):
    token = str(body.get("token") or "")
    if not _secret():
        return _sessions.get(token)
    data = _payload(token)
    if not data or data["e"].endswith("@pw.local"):   # 없앤 이메일·비밀번호 로그인의 표
        return None
    gone = _revoked(data["e"])
    if data["j"] in gone.get("tokens", {}) or data.get("i", 0) <= gone.get("before", 0):
        return None
    return data["e"]


def is_admin(body):
    return (email_of(body) or "") in admins()


def me(body):
    email = email_of(body)
    return {"ok": True, "email": email, "admin": email in admins()} if email else {"ok": False, "text": "다시 로그인해 주세요."}


def logout(body):
    token = str(body.get("token") or "")
    _sessions.pop(token, None)
    data = _payload(token) if _secret() else None
    if data:   # 이 표만 끝낸다 (다른 기기의 로그인은 그대로)
        gone = _revoked(data["e"])
        tokens = {j: x for j, x in gone.get("tokens", {}).items() if x > time.time()}
        tokens[data["j"]] = data["x"]
        _save_revoked(data["e"], {**gone, "tokens": tokens})
    return {"ok": True}


def stats(body, path=USERS):
    """관리자만: 지금까지 들어온 사용자 수 (관리자 계정은 빼고 센다)"""
    if not is_admin(body):
        return {"ok": False, "text": "관리자만 볼 수 있어요."}
    staff = {_hash(e) for e in admins()}
    seen = store.items("user:") if store.cloud() else _seen(path)
    return {"ok": True, "users": sum(h not in staff for h in seen)}
