"""관리자에게 말하기: 사용자가 쓰다가 불편한 점을 보내고, 관리자가 마이 > 📮 불편사항에서 읽고 답장한다.

POST /api/feedback {"token", "action", ...}
  send   (로그인한 사용자) {"text", "photos"}  요청 하나 보내기. 하루 5개까지. 사진은 골랐을 때만 3장까지 (12-03)
  mine   (로그인한 사용자)                     내가 보낸 요청과 답장. 볼 때 새 답장을 읽은 것으로 표시
  count  (로그인한 사용자)                     새 답장 수 (관리자는 아직 답하지 않은 요청 수도)
  list   (관리자)                              모든 요청, 새것부터
  reply  (관리자) {"id", "text"}               답장 달기
  done   (관리자) {"id", "done": true|false}   처리 끝 표시

저장  배포: Supabase kv 의 fb:<번호> 한 줄씩  ·  PC: data/feedback.json
탈퇴하면 그 사람의 요청과 답장, 첨부 사진은 모두 지운다 (diaries._erase 가 forget 을 부른다).
요청에는 계정 번호와 이메일을 함께 둔다. 이메일은 관리자 목록에만 보낸다.

첨부 사진 (12-03): 공개 사진 저장함에 두지 않는다. 배포는 kv 의 fbphoto:<이름>, PC는 data/feedback_photos/.
화면에는 서명한 주소(/api/fbphoto/<이름>/<기한>/<서명>)만 보내고, 그 주소는 보낸 사람(mine)과 관리자(list)만 받는다.
일기 사진 정리(orphan_photos)는 pphoto: 만 보므로 이 사진을 건드리지 않는다.
"""
import base64
import binascii
import hmac
import json
import os
import re
import secrets
import threading
import time

import auth
import diaries
import store

MIN_TEXT, MAX_TEXT = 5, 1000
DAILY = 5
NAME = re.compile(r"^[0-9a-z]{6,24}$")
MAX_PHOTOS = 3
PHOTO_POLICY = "2026-12-04"   # 사진을 적은 개인정보처리방침 판. Supabase 판이 이 날짜가 되어야 사진을 받는다 (판은 팀이 바꾼다)
MAX_BODY = 4_000_000          # 사진 3장까지 (Vercel 요청 한도 4.5MB 안)
PHOTO_NAME = re.compile(r"^[0-9a-f]{32}\.(?:jpg|png)$")
SIGNED = re.compile(r"^/api/fbphoto/([0-9a-f]{32}\.(?:jpg|png))/(\d{1,12})/([0-9a-f]{32})$")
_lock = threading.Lock()


def _file(folder):
    return os.path.join(folder, "feedback.json")


def _all(folder):
    if diaries._cloud(folder):
        return {k: v for k, v in store.items("fb:").items() if isinstance(v, dict)}
    try:
        with open(_file(folder), encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _put(folder, item, every=None):
    if diaries._cloud(folder):
        store.put("fb:" + item["id"], item)
        return
    every = _all(folder) if every is None else every
    every[item["id"]] = item
    _write(folder, every)


def _write(folder, every):
    os.makedirs(folder, exist_ok=True)
    with open(_file(folder) + ".tmp", "w", encoding="utf-8") as file:
        json.dump(every, file, ensure_ascii=False)
    os.replace(_file(folder) + ".tmp", _file(folder))


def _text(value):
    text = str(value or "").strip()
    return text[:MAX_TEXT] if len(text) >= MIN_TEXT else ""


def _who(body):
    email = auth.email_of(body)
    if not email or email.endswith(auth.GUEST):
        return None, None
    return email, diaries.uid_of(email)


def _new_replies(item):
    return sum(r.get("ts", 0) > item.get("seen", 0) for r in item.get("replies", []))


def _for_user(item, now=None):
    return {"id": item["id"], "text": item["text"], "ts": item["ts"], "done": bool(item.get("done")),
            "photos": [_signed(name, now) for name in item.get("photos", []) if PHOTO_NAME.match(name)],
            "replies": [{"text": r["text"], "ts": r["ts"]} for r in item.get("replies", [])]}


# ---------- 첨부 사진 ----------
def photos_open():
    """사진을 받아도 되는지: 지금 방침 판이 사진을 적은 판 이상일 때. Supabase 로그인이 없는 PC 시험에서는 연다"""
    if not auth.supabase_auth():
        return True
    return (auth.policy_version() or "") >= PHOTO_POLICY


def _signed(name, now=None):
    until = (int(now or time.time()) // diaries.SIGN_SPAN + 2) * diaries.SIGN_SPAN
    return f"/api/fbphoto/{name}/{until}/{diaries._mac(f'fbphoto:{name}:{until}')[:32]}"


def _photo_file(folder, name):
    return os.path.join(folder, "feedback_photos", name + ".json")


def _read_photos(value):
    """화면이 보낸 사진들(data:image/...;base64,...) -> [(이름, 내용)]. 하나라도 틀리면 None"""
    if value in (None, []):
        return []
    if not isinstance(value, list) or len(value) > MAX_PHOTOS:
        return None
    out = []
    for item in value:
        head, _, text = str(item or "").partition(",")
        try:
            raw = base64.b64decode(text, validate=True)
        except (binascii.Error, ValueError):
            return None
        ext = "jpg" if raw.startswith(b"\xff\xd8\xff") else "png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else None
        if not head.startswith("data:image/") or not ext or len(raw) > diaries.MAX_PHOTO:
            return None
        out.append((f"{secrets.token_hex(16)}.{ext}", raw))
    return out


def _put_photo(folder, name, uid, raw, now):
    row = {"uid": uid, "data": base64.b64encode(raw).decode("ascii"),
           "mime": "image/jpeg" if name.endswith(".jpg") else "image/png", "ts": now}
    if diaries._cloud(folder):
        store.put("fbphoto:" + name, row)
        return
    os.makedirs(os.path.join(folder, "feedback_photos"), exist_ok=True)
    with open(_photo_file(folder, name), "w", encoding="utf-8") as file:
        json.dump(row, file)


def _drop_photo(folder, name):
    if not PHOTO_NAME.match(name):
        return
    if diaries._cloud(folder):
        store.delete("fbphoto:" + name)
        return
    try:
        os.remove(_photo_file(folder, name))
    except FileNotFoundError:
        pass


def photo(path, folder=diaries.DATA, now=None):
    """GET /api/fbphoto/<이름>/<기한>/<서명> -> (내용, 종류) 또는 None"""
    found = SIGNED.match(path)
    if not found or int(found[2]) < (time.time() if now is None else now):
        return None
    if not hmac.compare_digest(found[3], diaries._mac(f"fbphoto:{found[1]}:{found[2]}")[:32]):
        return None
    if diaries._cloud(folder):
        row = store.get("fbphoto:" + found[1])
    else:
        try:
            with open(_photo_file(folder, found[1]), encoding="utf-8") as file:
                row = json.load(file)
        except (OSError, ValueError):
            row = None
    return (base64.b64decode(row["data"]), row["mime"]) if isinstance(row, dict) and row.get("data") else None


def forget(uid, folder=diaries.DATA):
    """탈퇴: 이 계정이 보낸 요청과 답장을 모두 지운다"""
    with _lock:
        every = _all(folder)
        gone = [k for k, v in every.items() if v.get("uid") == uid]
        for k in gone:
            for name in every[k].get("photos", []):
                _drop_photo(folder, name)
        if diaries._cloud(folder):
            for k in gone:
                store.delete("fb:" + k)
        elif gone:
            _write(folder, {k: v for k, v in every.items() if k not in gone})


def handle(body, folder=diaries.DATA, now=None):
    now = time.time() if now is None else now
    action = str(body.get("action") or "")
    email, uid = _who(body)
    admin = auth.is_admin(body)
    if not uid:
        return {"ok": False, "text": "로그인하면 관리자에게 말할 수 있어요."}
    with _lock:
        every = _all(folder)
        if action == "send":
            text = _text(body.get("text"))
            if not text:
                return {"ok": False, "text": f"{MIN_TEXT}자 이상 적어 주세요."}
            today = [v for v in every.values() if v.get("uid") == uid and now - v.get("ts", 0) < 86400]
            if len(today) >= DAILY:
                return {"ok": False, "text": f"하루에 {DAILY}개까지 보낼 수 있어요. 내일 다시 보내 주세요."}
            photos = _read_photos(body.get("photos"))
            if photos and not photos_open():
                return {"ok": False, "text": "사진은 개인정보처리방침이 바뀐 뒤에 보낼 수 있어요. 글만 보내 주세요."}
            if photos is None:
                return {"ok": False, "text": f"사진은 JPG·PNG로 {MAX_PHOTOS}장까지(한 장 1.5MB 이하) 보낼 수 있어요."}
            for name, raw in photos:
                _put_photo(folder, name, uid, raw, now)
            item = {"id": secrets.token_hex(8), "uid": uid, "email": email, "text": text, "ts": now,
                    "replies": [], "seen": now, "done": False, "photos": [name for name, _ in photos]}
            _put(folder, item, every)
            return {"ok": True, "id": item["id"]}
        if action == "mine":
            mine = sorted((v for v in every.values() if v.get("uid") == uid), key=lambda v: -v.get("ts", 0))
            for item in mine:
                if _new_replies(item):
                    item["seen"] = now
                    _put(folder, item, every)
            return {"ok": True, "items": [_for_user(v, now) for v in mine]}
        if action == "count":
            out = {"ok": True, "new_replies": sum(_new_replies(v) for v in every.values() if v.get("uid") == uid)}
            if admin:
                out["open"] = sum(not v.get("replies") and not v.get("done") for v in every.values())
            return out
        if not admin:
            return {"ok": False, "text": "관리자만 할 수 있어요."}
        if action == "list":
            items = sorted(every.values(), key=lambda v: -v.get("ts", 0))
            return {"ok": True, "items": [{**_for_user(v, now), "email": auth.shown(v.get("email", ""))} for v in items]}
        item = every.get(str(body.get("id") or "")) if NAME.match(str(body.get("id") or "")) else None
        if not item:
            return {"ok": False, "text": "없는 요청이에요."}
        if action == "reply":
            text = _text(body.get("text"))
            if not text:
                return {"ok": False, "text": f"{MIN_TEXT}자 이상 적어 주세요."}
            item["replies"] = (item.get("replies") or [])[-19:] + [{"text": text, "ts": now}]
            item["done"] = True
            _put(folder, item, every)
            return {"ok": True}
        if action == "done":
            item["done"] = body.get("done") is True
            _put(folder, item, every)
            return {"ok": True}
        return {"ok": False, "text": "알 수 없는 요청이에요."}
