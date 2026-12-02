"""가게 사진: 혼밥일기 사진 가운데 글쓴이가 동의하고 관리자가 확인한 것만 가게 화면에 보인다.

게시 여부는 저장한 사진 목록이 아니라 '지금의 일기'에서 매번 다시 계산한다. 그래서
동의를 풀기, 일기 삭제, 나만 보기로 바꾸기, 탈퇴, 관리자가 글 내리기를 하면 따로 지우지 않아도 바로 내려간다.
저장하는 것은 관리자의 결정({"가게번호:사진이름": "ok" | "no"})뿐이고, 누가 올렸는지는 내보내지 않는다.
"""
import json
import os

import auth
import diaries
import store

KEY = "storephotos"
ACTIONS = {"approve": "ok", "reject": "no", "reset": None}


def _file(folder):
    return os.path.join(folder, "storephotos.json")


def decisions(folder=diaries.DATA):
    if diaries._cloud(folder):
        return store.get(KEY) or {}
    try:
        with open(_file(folder), encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return {}


def _save(folder, value):
    if diaries._cloud(folder):
        store.put(KEY, value)
        return
    with open(_file(folder), "w", encoding="utf-8") as file:
        json.dump(value, file)


def candidates(data):
    """모두 공개 일기 가운데 동의한 것의 사진: {"가게번호:사진이름": {"rid", "url", "ts"}}"""
    out = {}
    for doc in data.values():
        for p in doc.get("posts", []):
            if not p.get("storeOk") or p.get("vis") != "all":
                continue
            for url in p.get("imgs", []):
                if url.startswith("private:"):
                    continue
                out[f"{p['rid']}:{diaries._name(url)}"] = {"rid": p["rid"], "url": url, "ts": p.get("ts", 0)}
    return out


def published(data, folder=diaries.DATA):
    """{가게번호(글): [사진 주소]} — 새 것부터, 가게마다 5장까지"""
    try:
        chosen = decisions(folder)
    except (OSError, ValueError):
        return {}
    out = {}
    for key, c in sorted(candidates(data).items(), key=lambda item: -item[1]["ts"]):
        if chosen.get(key) == "ok" and len(out.get(str(c["rid"]), [])) < 5:
            out.setdefault(str(c["rid"]), []).append(c["url"])
    return out


def handle(body, folder=diaries.DATA):
    """관리자만. {"token", "key"?, "action"?: approve|reject|reset} -> 동의한 사진 목록과 상태"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 할 수 있어요."}
    with diaries._lock:
        data = diaries._read(folder)
        found = candidates(data)
        chosen = {k: v for k, v in decisions(folder).items() if k in found}   # 사라진 사진의 결정은 버린다
        key, action = str(body.get("key") or ""), body.get("action")
        if action is not None:
            if action not in ACTIONS or key not in found:
                return {"ok": False, "text": "이미 없는 사진이에요."}
            if ACTIONS[action]:
                chosen[key] = ACTIONS[action]
            else:
                chosen.pop(key, None)
            _save(folder, chosen)
    items = [{"key": k, "rid": c["rid"], "url": c["url"], "status": chosen.get(k, "wait")}
             for k, c in sorted(found.items(), key=lambda item: -item[1]["ts"])]
    return {"ok": True, "items": items}
