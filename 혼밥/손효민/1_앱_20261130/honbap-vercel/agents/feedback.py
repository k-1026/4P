"""꼬밥이에게 말하기: 사용자가 쓰다가 불편한 점을 보내고, 관리자가 마이 > 📮 불편사항에서 읽고 답장한다.

POST /api/feedback {"token", "action", ...}
  send   (로그인한 사용자) {"text"}            요청 하나 보내기. 하루 5개까지
  mine   (로그인한 사용자)                     내가 보낸 요청과 답장. 볼 때 새 답장을 읽은 것으로 표시
  count  (로그인한 사용자)                     새 답장 수 (관리자는 아직 답하지 않은 요청 수도)
  list   (관리자)                              모든 요청, 새것부터
  reply  (관리자) {"id", "text"}               답장 달기
  done   (관리자) {"id", "done": true|false}   처리 끝 표시

저장  배포: Supabase kv 의 fb:<번호> 한 줄씩  ·  PC: data/feedback.json
탈퇴하면 그 사람의 요청과 답장은 모두 지운다 (diaries._erase 가 forget 을 부른다).
요청에는 계정 번호와 이메일을 함께 둔다. 이메일은 관리자 목록에만 보낸다.
"""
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


def _for_user(item):
    return {"id": item["id"], "text": item["text"], "ts": item["ts"], "done": bool(item.get("done")),
            "replies": [{"text": r["text"], "ts": r["ts"]} for r in item.get("replies", [])]}


def forget(uid, folder=diaries.DATA):
    """탈퇴: 이 계정이 보낸 요청과 답장을 모두 지운다"""
    with _lock:
        every = _all(folder)
        gone = [k for k, v in every.items() if v.get("uid") == uid]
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
        return {"ok": False, "text": "로그인하면 꼬밥이에게 말할 수 있어요."}
    with _lock:
        every = _all(folder)
        if action == "send":
            text = _text(body.get("text"))
            if not text:
                return {"ok": False, "text": f"{MIN_TEXT}자 이상 적어 주세요."}
            today = [v for v in every.values() if v.get("uid") == uid and now - v.get("ts", 0) < 86400]
            if len(today) >= DAILY:
                return {"ok": False, "text": f"하루에 {DAILY}개까지 보낼 수 있어요. 내일 다시 보내 주세요."}
            item = {"id": secrets.token_hex(8), "uid": uid, "email": email, "text": text, "ts": now,
                    "replies": [], "seen": now, "done": False}
            _put(folder, item, every)
            return {"ok": True, "id": item["id"]}
        if action == "mine":
            mine = sorted((v for v in every.values() if v.get("uid") == uid), key=lambda v: -v.get("ts", 0))
            for item in mine:
                if _new_replies(item):
                    item["seen"] = now
                    _put(folder, item, every)
            return {"ok": True, "items": [_for_user(v) for v in mine]}
        if action == "count":
            out = {"ok": True, "new_replies": sum(_new_replies(v) for v in every.values() if v.get("uid") == uid)}
            if admin:
                out["open"] = sum(not v.get("replies") and not v.get("done") for v in every.values())
            return out
        if not admin:
            return {"ok": False, "text": "관리자만 할 수 있어요."}
        if action == "list":
            items = sorted(every.values(), key=lambda v: -v.get("ts", 0))
            return {"ok": True, "items": [{**_for_user(v), "email": auth.shown(v.get("email", ""))} for v in items]}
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
