"""앱에 들어올 때의 로그인과 관리자 확인 (표준 라이브러리만 사용).

환경 변수
  GOOGLE_CLIENT_ID  구글 로그인 클라이언트 ID. 있으면 구글이 확인한 계정만 들어온다
  ADMIN_EMAILS      관리자 이메일 (쉼표로 여러 개). 화면 코드에는 넣지 않는다
  AUTH_SUPABASE_URL 가입·로그인을 맡을 Supabase 주소 (팀 공용 honbap-dongseongro)
  AUTH_SUPABASE_KEY 그 Supabase의 공개 키(publishable). 비밀 키(secret)는 넣지 않는다
                    둘 다 있으면 가입·로그인은 Supabase 구글 로그인 계정으로만 한다. 웹 관리자 화면도 같은 계정을 쓴다
클라이언트 ID가 없으면 '시험 모드': 이 PC(localhost)에서만 이메일을 적고 들어온다 (본인 확인 없음).
사용자 수는 해시(data/users.json)로 센다. 관리자가 누구인지 볼 수 있게 이메일·구글 이름·마지막 로그인 시각도
따로 남긴다 (data/members.json, 배포에서는 Supabase). 관리자에게만 보낸다.
"""
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import smtplib
from email.mime.text import MIMEText

import store

USERS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "users.json")
GUEST = "@guest.local"   # 손님 표시. 관리자도 사용자 수도 되지 않는다
EMAIL = re.compile(r"^[^@\s<>\"']{1,64}@[^@\s<>\"']{1,190}\.[A-Za-z]{2,}$")
_sessions = {}   # 로그인 표 -> 이메일 (PC 서버. 다시 켜면 모두 다시 로그인)
SESSION_DAYS = 7
# 지메일 주소 + 이 앱만의 비밀번호로 가입·로그인. 구글 비밀번호 자체는 받지도 저장하지도 않는다.
# 이 앱은 그 이메일의 진짜 주인인지 확인하는 메일을 보내지 못하므로, 구글 로그인 계정과는 다른 사람으로 본다
# (계정 번호 뒤에 PW를 붙여 구분 — 같은 이메일로 가입해도 그 사람의 구글 일기·권한에는 닿지 못한다).
PW = "@pw.local"
PW_DOMAIN = "@gmail.com"
PW_MIN, PW_MAX = 8, 128
PW_ROUNDS = 600_000
PW_TRIES, PW_LOCK = 5, 15 * 60     # 5번 틀리면 15분 잠금
PW_DAILY = 50                      # 하루에 새로 가입할 수 있는 수 (자동 가입 남용 방지)
RESET_MIN = 30                     # 비밀번호 재설정 링크가 유효한 분
RESET_COOLDOWN = 120                # 같은 계정이 다시 요청할 수 있을 때까지(초)
RESET_DAILY = 5                     # 계정당 하루 재설정 요청 수
OFF_TEXT = "지금은 구글 로그인으로만 들어올 수 있어요."


def shown(email):
    """화면에 보여 줄 이메일"""
    return (email or "").removesuffix(PW)


def password_on():
    """지메일+비밀번호 가입·로그인을 켤지. PASSWORD_LOGIN=1일 때만 켜진다 (기본 꺼짐).
    12-01 팀 결정: 가입·로그인은 구글 로그인 하나로 하고, 통합(Supabase) 때 비밀번호 가입은 뺀다.
    꺼져 있으면 새 가입·로그인·비밀번호 재설정을 막고, 이미 받은 비밀번호 계정의 로그인 표도 쓰지 못한다."""
    return os.environ.get("PASSWORD_LOGIN", "").strip() == "1"


def is_admin_email(email):
    """관리자는 구글 로그인 계정만. 비밀번호 계정(…@pw.local)은 이메일이 같아도 관리자가 아니다
    (비밀번호 가입은 그 이메일의 주인인지 확인하지 못하므로, 관리자 이메일을 적기만 해도 관리자가 될 수 있었다)"""
    email = email or ""
    return not email.endswith(PW) and email in admins()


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
    """탈퇴: 사용자 기록(이메일·이름·방문)과 비밀번호를 지운다"""
    key = _hash(email)
    if email.endswith(PW):
        _pw_put(key, None, path)
        _pw_put("reset:" + key, None, path)
        _pw_put("resetreq:" + key, None, path)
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


def supabase_auth():
    """가입·로그인을 맡을 Supabase (주소, 공개 키). 설정이 없거나 비밀 키가 들어 있으면 None"""
    url = os.environ.get("AUTH_SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("AUTH_SUPABASE_KEY", "").strip()
    if not url.startswith("https://") or not key or key.startswith("sb_secret_") or "service_role" in key:
        return None
    return url, key


def _supabase_user(access_token):
    """Supabase에게 이 로그인 표의 주인이 누구인지 묻는다 (표가 가짜거나 끝났으면 오류)"""
    url, key = supabase_auth()
    request = urllib.request.Request(url + "/auth/v1/user",
                                     headers={"apikey": key, "Authorization": "Bearer " + access_token})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _supabase_consent(access_token):
    """이 사람이 동의한 방침 판 (app.consents, 본인 것만 보임). 없으면 None"""
    url, key = supabase_auth()
    request = urllib.request.Request(url + "/rest/v1/consents?select=policy_version",
                                     headers={"apikey": key, "Authorization": "Bearer " + access_token,
                                              "Accept-Profile": "app"})
    with urllib.request.urlopen(request, timeout=10) as response:
        rows = json.loads(response.read().decode("utf-8"))
    return rows[0].get("policy_version") if isinstance(rows, list) and rows and isinstance(rows[0], dict) else None


# 개인정보처리방침 판은 Supabase 한 곳(honbap.settings policy_version)에만 있다. 웹도 같은 값을 읽는다.
# 판을 바꿀 때는 앱·웹 privacy.html을 먼저 배포하고 Supabase 값 하나만 바꾼다 (db/supabase/011). 여기서는 바꾸지 않는다
_policy = {"value": None, "at": 0.0}
POLICY_TTL = 60   # 초. 판을 바꾸면 늦어도 1분 뒤부터 모두에게 다시 동의를 받는다


def _fetch_policy():
    """Supabase에게 지금 방침 판을 묻는다 (app.policy_version(), 공개 키로 읽힘)"""
    url, key = supabase_auth()
    request = urllib.request.Request(url + "/rest/v1/rpc/policy_version", data=b"{}", method="POST",
                                     headers={"apikey": key, "Content-Type": "application/json",
                                              "Content-Profile": "app"})
    with urllib.request.urlopen(request, timeout=10) as response:
        value = json.loads(response.read().decode("utf-8"))
    return value if isinstance(value, str) and value else None


def policy_version(now=None):
    """지금 개인정보처리방침 판. 1분 동안 기억한다. Supabase 설정이 없거나 읽지 못하면 None"""
    if not supabase_auth():
        return None
    now = time.time() if now is None else now
    if _policy["value"] and now - _policy["at"] < POLICY_TTL:
        return _policy["value"]
    try:
        value = _fetch_policy()
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
        value = None
    if value:
        _policy.update(value=value, at=now)
    return value


def google_identity(user):
    """Supabase 계정에서 '구글이 확인한' 정보. 구글로 처음 만든 계정이 아니면 None.
    맨 위 email·user_metadata는 사용자가 바꿀 수 있어서 쓰지 않는다 (identities 안의 구글 값만 믿는다)"""
    if not isinstance(user, dict):
        return None
    meta = user.get("app_metadata")
    if not isinstance(meta, dict) or meta.get("provider") != "google":   # 비밀번호 등으로 먼저 만든 계정은 받지 않는다
        return None
    for identity in user.get("identities") or []:
        data = identity.get("identity_data") if isinstance(identity, dict) and identity.get("provider") == "google" else None
        if isinstance(data, dict) and data.get("email_verified") in (True, "true") and isinstance(data.get("email"), str):
            return data
    return None


def config(local):
    sb = supabase_auth()
    return {"ok": True, "password": password_on() and (bool(_secret()) or not store.cloud()),
            "reset": password_on() and reset_ready(),
            "google_client_id": client_id(), "test_mode": not client_id() and bool(local),
            "guest": guest_allowed() and not local,
            "supabase": {"url": sb[0], "key": sb[1]} if sb and client_id() else None,
            "policy": policy_version() if sb and client_id() else None}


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


def _pw_file(path):
    return os.path.join(os.path.dirname(path), "passwords.json")


def _pw_get(key, path):
    if store.cloud():
        return store.get("pw:" + key)
    try:
        with open(_pw_file(path), encoding="utf-8") as file:
            return json.load(file).get(key)
    except (OSError, ValueError, AttributeError):
        return None


def _pw_put(key, value, path):
    """value가 None이면 지운다"""
    if store.cloud():
        if value is None:
            store.delete("pw:" + key)
        else:
            store.put("pw:" + key, value)
        return
    try:
        with open(_pw_file(path), encoding="utf-8") as file:
            every = json.load(file)
    except (OSError, ValueError):
        every = {}
    if value is None:
        every.pop(key, None)
    else:
        every[key] = value
    with open(_pw_file(path), "w", encoding="utf-8") as file:
        json.dump(every, file)


def _digest(password, salt):
    """비밀번호 자체는 저장하지 않고, 계정마다 다른 소금을 넣어 여러 번 섞은 값만 저장한다"""
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PW_ROUNDS).hex()


def _signup_room(path):
    key, day = "_signups", time.strftime("%Y-%m-%d")
    row = _pw_get(key, path) or {}
    used = row.get("count", 0) if row.get("day") == day else 0
    if used >= PW_DAILY:
        return False
    _pw_put(key, {"day": day, "count": used + 1}, path)
    return True


def _password_login(body, path):
    """{"email", "password", "signup"?}. 이메일은 지메일 주소만 받는다 (실제 주인 확인은 하지 못한다)"""
    def no(text):
        return {"ok": False, "text": text}

    email, password = str(body.get("email") or "").strip().lower(), body.get("password")
    if not EMAIL.match(email) or email.endswith((GUEST, PW)):
        return no("이메일 주소를 확인해 주세요.")
    if not email.endswith(PW_DOMAIN):
        return no("지메일(@gmail.com) 주소만 쓸 수 있어요.")
    if not isinstance(password, str) or not PW_MIN <= len(password) <= PW_MAX:
        return no(f"비밀번호는 {PW_MIN}자 이상 {PW_MAX}자 이하로 적어 주세요.")
    who = email + PW
    key = _hash(who)
    saved = _pw_get(key, path)
    if body.get("signup") is True:
        if saved:
            return {"ok": False, "code": "already_signed_up", "text": "이미 가입한 이메일이에요. 로그인해 주세요."}
        if password.lower() == email or len(set(password)) < 4:
            return no("너무 쉬운 비밀번호예요. 다른 것을 써 주세요.")
        if email in admins():   # 관리자 이메일은 비밀번호 계정을 만들지 않는다 (관리자는 구글 로그인만)
            return no("관리자 이메일은 구글 로그인으로 들어와 주세요.")
        if not _signup_room(path):
            return no("오늘 가입할 수 있는 수를 넘었어요. 내일 다시 해 주세요.")
        salt = secrets.token_hex(16)
        _pw_put(key, {"salt": salt, "hash": _digest(password, salt), "fails": 0, "until": 0}, path)
    else:
        wrong = "이메일이나 비밀번호가 맞지 않아요."
        if not saved:
            _digest(password, "00" * 16)       # 가입 여부를 시간으로 알 수 없게
            return no(wrong)
        if saved.get("until", 0) > time.time():
            return no("여러 번 틀려서 잠시 잠겼어요. 15분 뒤에 다시 해 주세요.")
        if not hmac.compare_digest(_digest(password, saved["salt"]), saved["hash"]):
            fails = saved.get("fails", 0) + 1
            locked = fails >= PW_TRIES
            _pw_put(key, {**saved, "fails": 0 if locked else fails, "until": time.time() + PW_LOCK if locked else 0}, path)
            return no(wrong)
        if saved.get("fails") or saved.get("until"):
            _pw_put(key, {**saved, "fails": 0, "until": 0}, path)
    _remember(who, path)
    return {"ok": True, "token": _issue(who), "email": email, "admin": False}   # 비밀번호 계정은 관리자가 아니다


def _smtp_env():
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com").strip()
    port = int((os.environ.get("SMTP_PORT", "").strip() or "587"))
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASS", "").strip()
    return host, port, user, password, os.environ.get("SMTP_FROM", "").strip() or user


def reset_ready():
    """메일을 보낼 수 있게 설정됐는지 (SMTP_USER·SMTP_PASS 환경 변수)"""
    *_, user, password, _ = _smtp_env()
    return bool(user and password)


def _deliver(to_email, subject, body):
    """구글 계정의 '앱 비밀번호'로 보낸다 (gmail.com이 기본. 표준 라이브러리 smtplib만 쓴다)"""
    host, port, user, password, sender = _smtp_env()
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = subject, sender, to_email
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        server.login(user, password)
        server.sendmail(sender, [to_email], msg.as_string())


def _reset_room(acct, path):
    """너무 여러 번, 너무 자주 다시 요청하지 못하게"""
    key, day = "resetreq:" + acct, time.strftime("%Y-%m-%d")
    row = _pw_get(key, path) or {}
    used = row.get("count", 0) if row.get("day") == day else 0
    if row.get("until", 0) > time.time() or used >= RESET_DAILY:
        return False
    _pw_put(key, {"day": day, "count": used + 1, "until": time.time() + RESET_COOLDOWN}, path)
    return True


def request_reset(body, host, path=USERS, deliver=_deliver):
    """{"email"} -> 가입 여부와 상관없이 늘 같은 글을 돌려준다 (계정 존재를 알리지 않는다)"""
    if not password_on():
        return {"ok": False, "code": "password_off", "text": OFF_TEXT}
    email = str(body.get("email") or "").strip().lower()
    if not EMAIL.match(email) or not email.endswith(PW_DOMAIN):
        return {"ok": False, "text": "지메일(@gmail.com) 주소를 적어 주세요."}
    sent = {"ok": True, "text": "그 지메일로 가입된 계정이 있으면 재설정 메일을 보냈어요. 메일함(스팸함도) 확인해 주세요."}
    if not reset_ready() or not host:
        return sent
    who, acct = email + PW, _hash(email + PW)
    if not _pw_get(acct, path) or not _reset_room(acct, path):
        return sent
    token = secrets.token_urlsafe(32)
    _pw_put("reset:" + acct, {"hash": hashlib.sha256(token.encode()).hexdigest(),
                              "until": time.time() + RESET_MIN * 60}, path)
    link = f"https://{host}/?reset={token}&a={urllib.parse.quote(email)}"
    try:
        deliver(email, "혼밥친구 비밀번호 재설정",
                f"비밀번호를 재설정하려면 아래 주소를 눌러 주세요 ({RESET_MIN}분 안에만 쓸 수 있어요).\n\n{link}\n\n"
                "본인이 요청하지 않았다면 이 메일은 무시해 주세요.")
    except (smtplib.SMTPException, OSError):
        pass    # 못 보내도 같은 글을 돌려준다 (계정 존재 여부가 드러나지 않게)
    return sent


def confirm_reset(body, path=USERS):
    """{"email", "token", "password"} -> 성공하면 로그인과 같은 모양, 아니면 {"ok": False, "text"}"""
    if not password_on():
        return {"ok": False, "code": "password_off", "text": OFF_TEXT}
    email, token = str(body.get("email") or "").strip().lower(), str(body.get("token") or "")
    password = body.get("password")
    if not isinstance(password, str) or not PW_MIN <= len(password) <= PW_MAX:
        return {"ok": False, "text": f"비밀번호는 {PW_MIN}자 이상 {PW_MAX}자 이하로 적어 주세요."}
    who, acct = email + PW, _hash(email + PW)
    row = _pw_get("reset:" + acct, path)
    if (not row or row["until"] < time.time()
            or not hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(), row["hash"])):
        return {"ok": False, "text": "링크가 만료됐거나 올바르지 않아요. 다시 요청해 주세요."}
    salt = secrets.token_hex(16)
    _pw_put(acct, {"salt": salt, "hash": _digest(password, salt), "fails": 0, "until": 0}, path)
    _pw_put("reset:" + acct, None, path)
    revoke_all(who)     # 바뀌기 전 비밀번호로 열린 다른 로그인은 모두 끝낸다
    _remember(who, path)
    return {"ok": True, "token": _issue(who), "email": email, "admin": False}


def login(body, local=False, fetch=_google, path=USERS, sb_fetch=_supabase_user, sb_consent=_supabase_consent, sb_policy=None):
    if "password" in body:
        if not password_on():
            return {"ok": False, "code": "password_off", "text": OFF_TEXT}
        return _password_login(body, path)
    if body.get("guest") is True:
        if not guest_allowed():
            return {"ok": False, "text": "손님 입장은 지금 꺼져 있어요."}
        email = secrets.token_hex(6) + GUEST
        return {"ok": True, "token": _issue(email), "email": "손님", "admin": False}
    name = ""
    if supabase_auth() and client_id():
        # 화면이 구글 버튼으로 Supabase에 먼저 로그인하고, 받은 Supabase 표를 보낸다.
        # 계정은 Supabase에 하나만 생긴다 (웹·모바일 같은 계정). 구글 값을 바로 보내는 옛 길은 받지 않는다
        access = str(body.get("supabase_token") or "")
        if not access:
            return {"ok": False, "code": "supabase_only", "text": "앱을 새로 고친 뒤 구글로 다시 로그인해 주세요."}
        try:
            google = google_identity(sb_fetch(access))
        except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
            return {"ok": False, "text": "로그인을 확인하지 못했어요. 다시 시도해 주세요."}
        if not google:
            return {"ok": False, "text": "구글 계정으로 로그인해 주세요."}
        try:
            agreed = sb_consent(access)
        except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException):
            return {"ok": False, "text": "로그인을 확인하지 못했어요. 다시 시도해 주세요."}
        current = (sb_policy or policy_version)()
        if not current:   # 지금 판을 모르면 동의했는지 알 수 없으니 들이지 않는다
            return {"ok": False, "text": "로그인을 확인하지 못했어요. 다시 시도해 주세요."}
        if agreed != current:   # 가입 동의를 안 했거나(need_consent) 방침이 바뀐 뒤 아직 다시 동의하지 않음(need_reconsent)
            if agreed:
                return {"ok": False, "code": "need_reconsent", "text": "개인정보처리방침이 바뀌었어요. 다시 동의해 주세요."}
            return {"ok": False, "code": "need_consent", "text": "가입 동의가 필요해요."}
        email = google["email"].strip().lower()
        name = str(google.get("full_name") or google.get("name") or "")
    elif client_id():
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
    if not EMAIL.match(email) or email.endswith((GUEST, PW)):
        return {"ok": False, "text": "이메일 주소를 확인해 주세요."}
    _remember(email, path, name)
    return {"ok": True, "token": _issue(email), "email": email, "admin": email in admins()}


def _token_email(token):
    if not _secret():
        return _sessions.get(token)
    data = _payload(token)
    if not data:
        return None
    gone = _revoked(data["e"])
    if data["j"] in gone.get("tokens", {}) or data.get("i", 0) <= gone.get("before", 0):
        return None
    return data["e"]


def email_of(body):
    email = _token_email(str(body.get("token") or ""))
    if email and email.endswith(PW) and not password_on():   # 비밀번호 로그인을 끈 뒤에는 이미 받은 표도 쓰지 못한다
        return None
    return email


def is_admin(body):
    return is_admin_email(email_of(body))


def me(body):
    email = email_of(body)
    return {"ok": True, "email": shown(email), "admin": is_admin_email(email)} if email else {"ok": False, "text": "다시 로그인해 주세요."}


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
    staff = {_hash(e) for e in admins()} | {_hash(e + PW) for e in admins()}
    seen = store.items("user:") if store.cloud() else _seen(path)
    return {"ok": True, "users": sum(h not in staff for h in seen)}
