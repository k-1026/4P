"""혼밥일기 서버 저장: 모든 사용자의 일기를 함께 보여 준다 (표준 라이브러리만 사용).

저장 위치  data/diaries.json (계정마다 문서 하나), data/photos/ (사진)
일기 문서에는 이메일 대신 해시만 쓴다. 화면이 보낸 값은 믿지 않고 모양을 확인해 저장한다.
보이는 범위는 서버가 정한다
  모두 공유   로그인한 누구나
  이웃 공유   글쓴이가 이웃으로 추가한 사람만
  나만 보기   글쓴이만
손님은 읽기만 하고, 관리자는 남의 글을 내릴 수만 있다 (고치지 못함).
PC 서버용이다. Vercel은 파일을 저장할 수 없어 배포하려면 저장소(DB)를 따로 연결해야 한다.
"""
import base64
import binascii
import hashlib
import json
import os
import re
import secrets
import threading
import time

import auth
import store

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
MAX_BODY = 2_300_000          # 사진 한 장까지
MAX_PHOTO = 1_500_000
MIN_TEXT = 15
LIMITS = {"posts": 300, "visits": 400, "friends": 500, "likes": 2000, "shares": 2000, "comments": 1000}
PHOTO_NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|png)$")
PHOTO_URL = re.compile(r"^/photos/[0-9a-f]{32}\.(jpg|png)$")
SHORT = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
KEY = re.compile(r"^[A-Za-z0-9_-]{1,30}:[A-Za-z0-9_-]{1,24}$")
AVATAR = re.compile(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$")
_lock = threading.Lock()


def uid_of(email):
    return "u" + hashlib.sha256(email.encode("utf-8")).hexdigest()[:20]


def _who(body):
    """(계정 번호, 쓸 수 있는가) 또는 (None, False)"""
    email = auth.email_of(body)
    if not email:
        return None, False
    return uid_of(email), not email.endswith(auth.GUEST)


def _cloud(folder):
    return store.cloud() and folder == DATA


def _read(folder):
    if _cloud(folder):
        return store.items("diary:")
    try:
        with open(os.path.join(folder, "diaries.json"), encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}


def _write(folder, data):
    """쓰다가 멈춰도 파일이 깨지지 않게 새 파일에 쓴 뒤 바꾼다"""
    path = os.path.join(folder, "diaries.json")
    with open(path + ".tmp", "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def _put(folder, data, uid):
    """바뀐 계정의 문서만 저장 (PC는 파일 전체)"""
    if _cloud(folder):
        store.put("diary:" + uid, data[uid])
    else:
        _write(folder, data)
        _sweep(folder, data)


def _list(value, limit):
    return value[-limit:] if isinstance(value, list) else []


def _num(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _our_photo(url):
    """이 서버가 만든 사진 주소만"""
    if store.cloud() and url.startswith(store.photo_base()):
        return bool(PHOTO_NAME.match(url[len(store.photo_base()):]))
    return bool(PHOTO_URL.match(url))


def clean_post(p):
    """일기 하나. 모양이 틀리면 None (후기 15자 이상, 사진 1장 이상)"""
    if not isinstance(p, dict) or not SHORT.match(str(p.get("id") or "")):
        return None
    text = str(p.get("text") or "").strip()[:500]
    imgs = [u for u in _list(p.get("imgs"), 5) if isinstance(u, str) and _our_photo(u)]
    rid = p.get("rid")
    if len(text) < MIN_TEXT or not imgs or not isinstance(rid, int) or isinstance(rid, bool):
        return None
    return {"id": str(p["id"]), "rid": rid, "rate": min(5, max(1, int(_num(p.get("rate")) or 5))),
            "ts": _num(p.get("ts")), "text": text, "img": imgs[0], "imgs": imgs,
            "points": [str(t)[:20] for t in _list(p.get("points"), 8)],
            "vis": "friends" if p.get("vis") == "friends" else "all"}


def clean_doc(d):
    d = d if isinstance(d, dict) else {}
    photo = str(d.get("photo") or "")
    comments = []
    for c in _list(d.get("comments"), LIMITS["comments"]):
        if isinstance(c, dict) and KEY.match(str(c.get("post") or "")) and str(c.get("text") or "").strip():
            comments.append({"id": str(c.get("id") or "")[:24], "post": str(c["post"]),
                             "text": str(c["text"]).strip()[:200], "ts": _num(c.get("ts"))})
    keys = lambda name: list(dict.fromkeys(k for k in _list(d.get(name), LIMITS[name])
                                           if isinstance(k, str) and KEY.match(k)))
    return {"nick": str(d.get("nick") or "혼밥러")[:12], "av": str(d.get("av") or "")[:8],
            "photo": photo if len(photo) <= 60_000 and AVATAR.match(photo) else None,
            "mbti": str(d.get("mbti") or "")[:4] or None,
            "visits": [{"rid": v["rid"], "ts": _num(v.get("ts"))} for v in _list(d.get("visits"), LIMITS["visits"])
                       if isinstance(v, dict) and isinstance(v.get("rid"), int)],
            "friends": [f for f in _list(d.get("friends"), LIMITS["friends"]) if isinstance(f, str) and SHORT.match(f)],
            "posts": [x for x in map(clean_post, _list(d.get("posts"), LIMITS["posts"])) if x],
            "likes": keys("likes"), "shares": keys("shares"), "comments": comments}


def view(data, me):
    """me가 볼 수 있는 것만 담은 {계정 번호: 문서}"""
    shown = {}
    for uid, doc in data.items():
        mine = uid == me
        shown[uid] = [p for p in doc.get("posts", [])
                      if mine or p.get("vis") == "all" or me in doc.get("friends", [])]
    keys = {f"{uid}:{p['id']}" for uid, posts in shown.items() for p in posts}
    out = {}
    for uid, doc in data.items():
        public = doc
        if uid == me:
            out[uid] = {k: v for k, v in public.items() if k != "private"}
            continue
        out[uid] = {"nick": doc.get("nick"), "av": doc.get("av"), "photo": doc.get("photo"), "mbti": doc.get("mbti"),
                    "visits": [{} for _ in doc.get("visits", [])],   # 레벨 계산용 횟수만, 언제 어디 갔는지는 안 보냄
                    "friends": [me] if me in doc.get("friends", []) else [],
                    "posts": shown[uid],
                    "likes": [k for k in doc.get("likes", []) if k in keys],
                    "shares": [k for k in doc.get("shares", []) if k in keys],
                    "comments": [c for c in doc.get("comments", []) if c.get("post") in keys]}
    return out


def total_users(path=auth.USERS):
    """앱에 로그인한 사람 수 (숫자만. 관리자 '사용자 수'와 같이 관리자 계정은 뺀다)"""
    staff = {auth._hash(e) for e in auth.admins()}
    return sum(key not in staff for key in auth.profiles(path))


def load(body, folder=DATA, path=auth.USERS):
    me, write = _who(body)
    if not me:
        return {"ok": False, "text": "다시 로그인해 주세요."}
    with _lock:
        data = _read(folder)
    return {"ok": True, "me": me, "write": write, "owner": auth.is_admin(body), "total": total_users(path),
            "users": view(data, me), "private": data.get(me, {}).get("private", [])}


def save(body, folder=DATA):
    me, write = _who(body)
    if not write:
        return {"ok": False, "code": "invalid_argument", "text": "손님은 일기를 쓸 수 없어요."}
    with _lock:
        data = _read(folder)
        doc = clean_doc(body.get("doc"))
        doc["private"] = data.get(me, {}).get("private", [])
        data[me] = doc
        _put(folder, data, me)
    return {"ok": True}


def save_private(body, folder=DATA):
    me, write = _who(body)
    if not write:
        return {"ok": False, "code": "invalid_argument", "text": "손님은 일기를 쓸 수 없어요."}
    with _lock:
        data = _read(folder)
        doc = data.get(me) or clean_doc({})
        doc["private"] = [x for x in map(clean_post, _list(body.get("posts"), LIMITS["posts"])) if x]
        data[me] = doc
        _put(folder, data, me)
    return {"ok": True}


def remove(body, folder=DATA):
    """관리자만: 남의 공개 일기를 내린다"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 할 수 있어요."}
    uid, post = str(body.get("uid") or ""), str(body.get("id") or "")
    with _lock:
        data = _read(folder)
        if uid not in data:
            return {"ok": False, "text": "이미 없는 일기예요."}
        data[uid]["posts"] = [p for p in data[uid].get("posts", []) if p.get("id") != post]
        _put(folder, data, uid)
    return {"ok": True}


def members(body, folder=DATA, path=auth.USERS):
    """관리자만: 누가 들어왔는지 (이메일, 구글 이름, 닉네임, 공유한 일기 수, 마지막 로그인). 관리자 계정은 뺀다"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 볼 수 있어요."}
    with _lock:
        data = _read(folder)
    out = []
    staff = {auth._hash(e) for e in auth.admins()}
    for key, p in auth.profiles(path).items():
        if key in staff:
            continue
        p = p if isinstance(p, dict) else {}   # 예전 기록은 이메일 없이 남아 있다 (닉네임·일기로만 보임)
        doc = data.get("u" + key[:20], {})
        out.append({"email": p.get("email") or "", "name": p.get("name") or "", "seen": p.get("seen") or 0,
                    "first": p.get("first") or 0, "count": p.get("count") or 0,
                    "nick": doc.get("nick") or "", "posts": len(doc.get("posts", []))})
    out.sort(key=lambda m: -m["seen"])
    return {"ok": True, "members": out}


def seat_stores(folder=DATA):
    """누구든 공유한 일기(모두·이웃)에 '1인석 있음'을 남긴 가게 번호. 나만 보기 일기는 보지 않는다.
    누가 썼는지는 담지 않는다. 저장소를 읽지 못하면 빈 값 (추천은 계속)"""
    try:
        with _lock:
            data = _read(folder)
    except (OSError, ValueError):
        return set()
    return {p["rid"] for doc in data.values() for p in doc.get("posts", [])
            if any("1인석 있음" in str(t) for t in p.get("points", []))}


def upload(body, folder=DATA):
    me, write = _who(body)
    if not write:
        return {"ok": False, "code": "invalid_argument", "text": "손님은 사진을 올릴 수 없어요."}
    head, _, text = str(body.get("data") or "").partition(",")
    try:
        raw = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        raw = b""
    ext = "jpg" if raw.startswith(b"\xff\xd8\xff") else "png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else None
    if not head.startswith("data:image/") or not ext or len(raw) > MAX_PHOTO:
        return {"ok": False, "text": "JPG나 PNG 사진(1.5MB 이하)만 올릴 수 있어요."}
    name = f"{secrets.token_hex(16)}.{ext}"
    if _cloud(folder):
        return {"ok": True, "url": store.save_photo(name, raw, "image/jpeg" if ext == "jpg" else "image/png")}
    os.makedirs(os.path.join(folder, "photos"), exist_ok=True)
    with open(os.path.join(folder, "photos", name), "wb") as file:
        file.write(raw)
    return {"ok": True, "url": f"/photos/{name}"}


def _sweep(folder, data, age=3600):
    """어느 일기에도 없는 사진은 지운다 (방금 올린 것은 아직 저장 전일 수 있어 남김)"""
    photos = os.path.join(folder, "photos")
    if not os.path.isdir(photos):
        return
    used = {u.rsplit("/", 1)[-1] for doc in data.values()
            for p in doc.get("posts", []) + doc.get("private", []) for u in p.get("imgs", [])}
    for name in os.listdir(photos):
        path = os.path.join(photos, name)
        if PHOTO_NAME.match(name) and name not in used and time.time() - os.path.getmtime(path) > age:
            os.remove(path)


def photo(path, folder=DATA):
    """GET /photos/<이름> -> (내용, 종류) 또는 None. 이름 모양이 맞는 파일만 읽는다"""
    name = path[len("/photos/"):]
    if not PHOTO_NAME.match(name):
        return None
    try:
        with open(os.path.join(folder, "photos", name), "rb") as file:
            return file.read(), "image/jpeg" if name.endswith(".jpg") else "image/png"
    except OSError:
        return None
