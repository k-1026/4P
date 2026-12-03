"""혼밥일기 서버 저장: 모든 사용자의 일기를 함께 보여 준다 (표준 라이브러리만 사용).

저장 위치  data/diaries.json (계정마다 문서 하나), data/photos/ (사진)
배포(Supabase)  diary:<계정>  = 닉네임·이웃·공감·댓글 같은 계정 정보 (일기 본문은 없음)
               dpost:<계정>:<일기> = 일기 한 편 {"k": "posts"|"private", "p": 일기}  (2026-12-01부터 한 편씩 따로)
               예전처럼 diary:<계정> 안에 일기가 들어 있어도 읽히고, 그 계정이 한 번 저장하면 한 편씩으로 옮겨진다.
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
import copy
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import urllib.error

import auth
import quota
import store

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
MAX_BODY = 2_300_000          # 사진 한 장까지
MAX_PHOTO = 1_500_000
MIN_TEXT = 15
LIMITS = {"posts": 300, "visits": 400, "friends": 500, "likes": 2000, "shares": 2000, "comments": 1000, "saved": 200}
OWN_ONLY = ("gone", "tallied", "tallied_seat")   # 서버가 쓰는 표시. 화면으로 보내지 않는다
PHOTO_NAME = re.compile(r"^[0-9a-f]{32}\.(jpg|png)$")
PHOTO_URL = re.compile(r"^/photos/[0-9a-f]{32}\.(jpg|png)$")
PRIVATE_PHOTO = re.compile(r"^private:([0-9a-f]{32}\.(?:jpg|png))$")
SIGNED = re.compile(r"^/api/pphoto/([0-9a-f]{32}\.(?:jpg|png))/(\d{1,12})/([0-9a-f]{32})$")
SIGN_SPAN = 6 * 3600          # 나만 보기 사진 주소는 6~12시간만 열린다
SHORT = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
KEY = re.compile(r"^[A-Za-z0-9_-]{1,30}:[A-Za-z0-9_-]{1,24}$")
AVATAR = re.compile(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$")
_lock = threading.Lock()


def uid_of(email):
    return "u" + hashlib.sha256(email.encode("utf-8")).hexdigest()[:20]


def _mac(text):
    return hmac.new(auth._secret() or b"local", text.encode("utf-8"), hashlib.sha256).hexdigest()


def public_id(uid):
    """화면에 보내는 계정 번호. 서버 비밀값을 모르면 계산할 수 없어, 이메일을 짐작해도 맞혀 볼 수 없다"""
    return "p" + _mac("id:" + uid)[:20]


def signed(name, now=None):
    until = (int(now or time.time()) // SIGN_SPAN + 2) * SIGN_SPAN
    return f"/api/pphoto/{name}/{until}/{_mac(f'photo:{name}:{until}')[:32]}"


def _signed_name(url):
    found = SIGNED.match(url)
    if not found or int(found[2]) < time.time():
        return None
    return found[1] if hmac.compare_digest(found[3], _mac(f"photo:{found[1]}:{found[2]}")[:32]) else None


def _private_file(folder, name):
    return os.path.join(folder, "private_photos", name + ".json")


def _private_get(folder, name):
    """{"uid", "data"(base64), "mime"} 또는 None"""
    if _cloud(folder):
        return store.get("pphoto:" + name)
    try:
        with open(_private_file(folder, name), encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return None


def _private_put(folder, name, uid, raw):
    row = {"uid": uid, "data": base64.b64encode(raw).decode("ascii"),
           "mime": "image/jpeg" if name.endswith(".jpg") else "image/png", "ts": time.time()}
    if _cloud(folder):
        store.put("pphoto:" + name, row)
        return
    os.makedirs(os.path.join(folder, "private_photos"), exist_ok=True)
    with open(_private_file(folder, name), "w", encoding="utf-8") as file:
        json.dump(row, file)


def _public_url(folder, name):
    return store.photo_base() + name if _cloud(folder) else f"/photos/{name}"


def _public_get(folder, name):
    if _cloud(folder):
        return store.read_photo(name)
    with open(os.path.join(folder, "photos", name), "rb") as file:
        return file.read()


def _public_put(folder, name, raw):
    if _cloud(folder):
        store.save_photo(name, raw, "image/jpeg" if name.endswith(".jpg") else "image/png")
        return
    os.makedirs(os.path.join(folder, "photos"), exist_ok=True)
    with open(os.path.join(folder, "photos", name), "wb") as file:
        file.write(raw)


def _drop_public(folder, name):
    try:
        if _cloud(folder):
            store.delete_photo(name)
        else:
            os.remove(os.path.join(folder, "photos", name))
    except OSError:
        pass                  # 이미 없거나 지우지 못해도 일기 저장은 계속


def _already_gone(error):
    """저장함이 '그런 사진 없음'이라고 답했는지. Supabase는 404 또는 400 + not_found 로 알려 준다"""
    if not isinstance(error, urllib.error.HTTPError):
        return False
    if error.code == 404:
        return True
    try:
        text = error.read().decode("utf-8", "replace").lower()
    except Exception:
        return False
    return error.code == 400 and ("not_found" in text or "not found" in text)


def _drop_public_strict(folder, name):
    """탈퇴 전용: 못 지우면(이미 없는 경우 말고) 그대로 올려서 탈퇴를 멈추게 한다.
    일기에는 있는데 저장함에서 이미 사라진 사진 때문에 탈퇴가 영영 막히지 않게, '없음' 답은 지운 것으로 친다"""
    try:
        if _cloud(folder):
            store.delete_photo(name)
        else:
            os.remove(os.path.join(folder, "photos", name))
    except FileNotFoundError:
        pass
    except urllib.error.HTTPError as error:
        if not _already_gone(error):
            raise


def _drop_private_strict(folder, name):
    try:
        if _cloud(folder):
            store.delete("pphoto:" + name)
        else:
            os.remove(_private_file(folder, name))
    except FileNotFoundError:
        pass


def _drop_private(folder, name):
    try:
        if _cloud(folder):
            store.delete("pphoto:" + name)
        else:
            os.remove(_private_file(folder, name))
    except OSError:
        pass


def _name(url):
    return str(url).rsplit(":", 1)[-1].rsplit("/", 1)[-1]


def _photo_names(*docs):
    return {_name(u) for doc in docs if doc
            for p in doc.get("posts", []) + doc.get("private", [])
            for u in p.get("imgs", []) + [p.get("img")] if u}


def _drop_unused(folder, data, before):
    """before에 있었는데 이제 어느 일기에도 없는 사진 파일을 지운다"""
    for name in before - _photo_names(*data.values()):
        if PHOTO_NAME.match(name):
            _drop_public(folder, name)
            _drop_private(folder, name)


def _settle(folder, data, me):
    """내 사진을 공개 범위에 맞는 곳으로 옮긴다. 나만 보기 -> 서버만 읽는 곳, 모두 공개 -> 사진 저장함"""
    others = _photo_names(*(doc for uid, doc in data.items() if uid != me))

    def hide(url):
        name = _name(url)
        if url.startswith("private:") or name in others:
            return url
        row = _private_get(folder, name)
        if row and row.get("uid") != me:
            return url
        if not row:
            try:
                _private_put(folder, name, me, _public_get(folder, name))
            except OSError:
                return url
        _drop_public(folder, name)
        return "private:" + name

    def show(url):
        if not url.startswith("private:"):
            return url
        name = _name(url)
        row = _private_get(folder, name)
        if row:
            if row.get("uid") != me:
                return url
            _public_put(folder, name, base64.b64decode(row["data"]))
            _drop_private(folder, name)
        return _public_url(folder, name)

    for key, move in (("private", hide), ("posts", show)):
        for post in data[me].get(key, []):
            post["imgs"] = [move(u) for u in post.get("imgs", [])]
            post["img"] = post["imgs"][0] if post["imgs"] else None


def _merge(old, incoming, target, gone):
    """두 기기에서 저장해도 서로 지우지 않게 합친다. 일기마다 나중에 고친 쪽(mod)을 남기고, 지운 것만 지운다.
    돌려주는 값: (공개 일기, 나만 보기 일기)"""
    where = {}
    for key in ("posts", "private"):
        for p in old.get(key, []):
            where[p["id"]] = (key, p)
    for p in incoming:
        current = where.get(p["id"])
        if not current or current[1].get("mod", 0) <= p.get("mod", 0):
            where[p["id"]] = (target, p)

    def keep(key):
        found = [p for k, p in where.values() if k == key and p["id"] not in gone]
        return sorted(found, key=lambda p: p.get("ts", 0))[-LIMITS["posts"]:]
    return keep("posts"), keep("private")


def _gone(old, body):
    sent = [i for i in _list(body.get("gone"), 1000) if isinstance(i, str) and SHORT.match(i)]
    return list(dict.fromkeys(old.get("gone", []) + sent))[-1000:]


def _who(body):
    """(계정 번호, 쓸 수 있는가) 또는 (None, False)"""
    email = auth.email_of(body)
    if not email:
        return None, False
    return uid_of(email), not email.endswith(auth.GUEST)


def _cloud(folder):
    return store.cloud() and folder == DATA


POST_KEYS = ("posts", "private")


def _post_key(uid, pid):
    return f"dpost:{uid}:{pid}"


def _read_cloud():
    """계정 정보와 한 편씩 저장한 일기를 합쳐 예전과 같은 계정 문서 모양으로 돌려준다"""
    data = store.items("diary:")
    for key, row in store.items("dpost:").items():
        uid, _, pid = key.partition(":")
        if not isinstance(row, dict) or row.get("k") not in POST_KEYS or not isinstance(row.get("p"), dict):
            continue
        doc = data.setdefault(uid, {})
        for name in POST_KEYS:       # 예전 묶음 안에 같은 일기가 있으면 한 편 저장본이 이긴다
            doc[name] = [x for x in doc.get(name, []) if x.get("id") != pid]
        doc[row["k"]] = doc.get(row["k"], []) + [row["p"]]
    for doc in data.values():
        for name in POST_KEYS:
            doc[name] = sorted(doc.get(name, []), key=lambda x: x.get("ts", 0))
    return data


def _put_cloud(uid, doc):
    """바뀐 일기만 한 편씩 쓰고, 지운 일기(gone)·개수 한도로 밀려난 일기·옮겨 간 일기는 그 칸을 지운다.
    순서: 일기 → 계정 정보(예전 묶음 비움) → 지울 칸. 중간에 멈춰도 일기가 사라지지 않게"""
    stored = store.items(f"dpost:{uid}:")
    now = {p["id"]: {"k": name, "p": p} for name in POST_KEYS for p in doc.get(name, []) if p.get("id")}
    changed = {_post_key(uid, pid): row for pid, row in now.items() if stored.get(pid) != row}
    for start in range(0, len(changed), 100):          # 처음 옮길 때도 몇 번의 요청으로 끝나게
        store.put_many(dict(list(changed.items())[start:start + 100]))
    store.put("diary:" + uid, {k: v for k, v in doc.items() if k not in POST_KEYS})
    gone = set(doc.get("gone", []))
    oldest = {name: min((p.get("ts", 0) for p in doc.get(name, [])), default=0) for name in POST_KEYS}
    for pid, row in stored.items():
        if pid in now:
            continue
        p = row.get("p") if isinstance(row, dict) else None
        name = row.get("k") if isinstance(row, dict) else None
        full = name in POST_KEYS and len(doc.get(name, [])) >= LIMITS["posts"]
        if pid in gone or not isinstance(p, dict) or (full and p.get("ts", 0) <= oldest[name]):
            store.delete(_post_key(uid, pid))
    # 그 밖의 칸(다른 기기가 방금 쓴 일기일 수 있음)은 남긴다


def _drop_cloud(uid):
    for pid in store.items(f"dpost:{uid}:"):
        store.delete(_post_key(uid, pid))
    store.delete("diary:" + uid)


def _read(folder):
    if _cloud(folder):
        return _read_cloud()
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


def _save_all(folder, data, touched):
    """여러 계정의 문서를 한 번에 저장한다 (touched: 바뀐 계정 번호. data에 없으면 지운다). 탈퇴처럼 한 번에 여럿이 바뀔 때 쓴다"""
    if _cloud(folder):
        for uid in touched:
            if uid in data:
                _put_cloud(uid, data[uid])
            else:
                _drop_cloud(uid)
    else:
        _write(folder, data)


def _put(folder, data, uid, extra=None):
    """바뀐 계정의 문서만 저장 (PC는 파일 전체). extra: 같이 바뀐 다른 문서(가게별 합계)의 번호.
    합계는 내 문서를 쓴 다음에 써서, 중간에 멈추면 합계가 모자랄 뿐 두 번 더해지지는 않게 한다"""
    if _cloud(folder):
        _put_cloud(uid, data[uid])
        if extra:
            _put_cloud(extra, data[extra])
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


def _canonical(url):
    """저장하는 모양으로. 이 서버가 만든 사진이 아니면 None"""
    if not isinstance(url, str):
        return None
    if PRIVATE_PHOTO.match(url):
        return url
    if url.startswith("/api/pphoto/"):
        found = SIGNED.match(url)   # 기한이 지난 주소도 서명까지 맞는지는 확인한다
        if not found or not hmac.compare_digest(found[3], _mac(f"photo:{found[1]}:{found[2]}")[:32]):
            return None
        return "private:" + found[1]
    return url if _our_photo(url) else None


def clean_post(p):
    """일기 하나. 모양이 틀리면 None (후기 15자 이상, 사진 1장 이상)"""
    if not isinstance(p, dict) or not SHORT.match(str(p.get("id") or "")):
        return None
    text = str(p.get("text") or "").strip()[:500]
    imgs = [c for c in map(_canonical, _list(p.get("imgs"), 5)) if c]
    rid = p.get("rid")
    if len(text) < MIN_TEXT or not imgs or not isinstance(rid, int) or isinstance(rid, bool):
        return None
    return {"id": str(p["id"]), "rid": rid, "rate": min(5, max(1, int(_num(p.get("rate")) or 5))),
            "ts": _num(p.get("ts")), "text": text, "img": imgs[0], "imgs": imgs,
            "points": [str(t)[:20] for t in _list(p.get("points"), 8)],
            "vis": "friends" if p.get("vis") == "friends" else "all",
            "mod": _num(p.get("mod")),           # 마지막으로 고친 시각 (두 기기 합치기)
            "storeOk": p.get("storeOk") is True,  # 이 사진을 가게 사진으로 써도 된다는 동의 (기본 꺼짐)
            "use": p.get("use") is True}         # 나만 보기: 별점·태그를 이름 없이 모아 쓴다고 안내한 뒤 쓴 글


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
    saved = [r for r in _list(d.get("saved"), LIMITS["saved"]) if isinstance(r, int) and not isinstance(r, bool) and r >= 0]
    return {"nick": str(d.get("nick") or "혼밥러")[:12], "av": str(d.get("av") or "")[:8],
            "photo": photo if len(photo) <= 60_000 and AVATAR.match(photo) else None,
            "saved": list(dict.fromkeys(saved)),   # 찜한 가게 번호 (12-03). 본인에게만 보이고 남에게는 보내지 않는다
            "visits": [{"rid": v["rid"], "ts": _num(v.get("ts"))} for v in _list(d.get("visits"), LIMITS["visits"])
                       if isinstance(v, dict) and isinstance(v.get("rid"), int)],
            "friends": [f for f in _list(d.get("friends"), LIMITS["friends"]) if isinstance(f, str) and SHORT.match(f)],
            "posts": [x for x in map(clean_post, _list(d.get("posts"), LIMITS["posts"])) if x],
            "likes": keys("likes"), "shares": keys("shares"), "comments": comments}


def meal_count(doc):
    """레벨에 쓰는 횟수: 남아 있는 일기(나만 보기 포함) 수. 같은 가게는 하루(한국 시각)에 한 번만 센다 (2026-11-30)"""
    return len({(p.get("rid"), int((_num(p.get("ts")) + 9 * 3600_000) // 86_400_000))
                for p in doc.get("posts", []) + doc.get("private", [])})


TOTALS_UID = "gtotals"   # 탈퇴한 사람들의 가게별 합계를 모은 문서 하나 (B′+, 12-01). 날짜·번호·글 없음


def _is_ghost(doc):
    """탈퇴한 사람의 기록: 가게별 합계 문서(totals), 또는 예전 방식(B)의 이름 없는 일기(글마다 ghost 표시)"""
    return isinstance(doc.get("totals"), dict) or any(isinstance(p, dict) and p.get("ghost") for p in doc.get("posts", []))


def _counted(doc):
    """합계에 넣을 일기: 모두·이웃 공개, 그리고 '이름 없이 모아 쓰기'(use)를 켠 나만 보기. 예전 방식 ghost 일기도"""
    return [p for p in doc.get("posts", []) if isinstance(p, dict)] + \
           [p for p in doc.get("private", []) if isinstance(p, dict) and p.get("use")]


def _add_totals(totals, posts, done=None):
    """posts의 별점·태그를 가게별 합계에 더한다. 한 가게에서 한 사람은 사람 수(writers)·1인석(seat)을 한 번만.
    done: {"w": 사람 수를 이미 더한 가게 번호들, "s": 1인석을 이미 더한 가게 번호들}. 그 사람이 일기를 하나씩 지우거나
    탈퇴할 때 여러 번 불려도 한 번만 세게 하려고 그 사람 문서에 남겨 두는 값이고, 더하면 여기에 채워 돌려준다"""
    done = done if done is not None else {"w": set(), "s": set()}
    for p in posts:
        try:
            rid = str(int(p["rid"]))
        except (KeyError, TypeError, ValueError):
            continue
        row = totals.setdefault(rid, {"n": 0, "sum": 0, "tags": {}, "writers": 0, "seat": 0})
        rate = p.get("rate")
        if isinstance(rate, (int, float)) and not isinstance(rate, bool) and 1 <= rate <= 5:
            row["n"] += 1
            row["sum"] += rate
        for tag in set(t for t in p.get("points", []) if isinstance(t, str)):
            row["tags"][tag] = row["tags"].get(tag, 0) + 1
        if rid not in done["w"]:
            done["w"].add(rid)
            row["writers"] += 1
        if any("1인석 있음" in t for t in p.get("points", []) if isinstance(t, str)) and rid not in done["s"]:
            done["s"].add(rid)
            row["seat"] += 1


def _tally_deleted(data, old, doc, fresh):
    """본인이 지운 일기(fresh: 이번에 지웠다고 온 번호)의 별점·태그를 가게별 합계에 더한다 (12-03 팀 결정).
    글·사진은 지우고 숫자만 이름 없이 남긴다. 탈퇴(B′+)와 같은 합계 문서를 쓴다.
    더하는 일기: 모두·이웃 공개, 모아 쓰기(use)를 켠 나만 보기. 고치기만 한 일기(번호가 남아 있음)와 관리자가 내린 일기는 더하지 않는다.
    더했으면 True (그때는 합계 문서도 저장해야 한다)"""
    if not fresh:
        return False
    dead = {"posts": [p for p in old.get("posts", []) if isinstance(p, dict) and p.get("id") in fresh],
            "private": [p for p in old.get("private", []) if isinstance(p, dict) and p.get("id") in fresh]}
    counted = _counted(dead)
    if not counted:
        return False
    totals = data.get(TOTALS_UID, {}).get("totals")
    totals = copy.deepcopy(totals) if isinstance(totals, dict) else {}
    done = {"w": set(doc.get("tallied", [])), "s": set(doc.get("tallied_seat", []))}
    _add_totals(totals, counted, done)
    doc["tallied"], doc["tallied_seat"] = sorted(done["w"]), sorted(done["s"])
    data[TOTALS_UID] = {"totals": totals}
    return True


def _sent_gone(body):
    return {i for i in _list(body.get("gone"), 1000) if isinstance(i, str) and SHORT.match(i)}


def view(data, me):
    """me가 볼 수 있는 것만 담은 {계정 번호: 문서}.
    탈퇴한 사람의 기록은 누구에게도 보내지 않는다 (12-01: 이웃 공개였던 글이 이웃이 아닌 사람에게 가던 문제).
    그 별점·태그는 anonymous()의 가게별 합계 숫자로만 쓰고, 1인석은 seat_stores()가 서버에서 센다(서로 다른 2명 이상)"""
    data = {uid: doc for uid, doc in data.items() if not _is_ghost(doc)}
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
        out[uid] = {"nick": doc.get("nick"), "av": doc.get("av"), "photo": doc.get("photo"),
                    "visits": [{}] * meal_count(doc),   # 레벨 계산용 횟수만, 언제 어디 갔는지는 안 보냄
                    "friends": [me] if me in doc.get("friends", []) else [],
                    "posts": shown[uid],
                    "likes": [k for k in doc.get("likes", []) if k in keys],
                    "shares": [k for k in doc.get("shares", []) if k in keys],
                    "comments": [c for c in doc.get("comments", []) if c.get("post") in keys]}
    return out


def anonymous(data):
    """나만 보기 일기와 탈퇴한 사람의 기록에서 이름·글·사진·시각 없이 별점과 태그 수만 모은다: {가게 번호: {"n", "sum", "tags"}}
    (탈퇴한 사람의 기록은 글 한 편씩 보내지 않고 여기 합계로만 쓴다 — 가게 평균 별점과 태그 수가 그대로 유지된다)"""
    out = {}
    for doc in data.values():
        if isinstance(doc.get("totals"), dict):          # 탈퇴한 사람들의 가게별 합계 (B′+)
            for rid, t in doc["totals"].items():
                row = out.setdefault(str(rid), {"n": 0, "sum": 0, "tags": {}})
                row["n"] += int(t.get("n", 0))
                row["sum"] += int(t.get("sum", 0))
                for tag, k in (t.get("tags") or {}).items():
                    row["tags"][tag] = row["tags"].get(tag, 0) + int(k)
            continue
        ghost = [p for p in doc.get("posts", []) if isinstance(p, dict) and p.get("ghost")]
        for p in doc.get("private", []) + ghost:
            if not (p.get("use") or p.get("ghost")):
                continue
            row = out.setdefault(str(p["rid"]), {"n": 0, "sum": 0, "tags": {}})
            row["n"] += 1
            row["sum"] += p["rate"]
            for tag in set(p.get("points", [])):
                row["tags"][tag] = row["tags"].get(tag, 0) + 1
    return out


def _rename(doc, ids):
    """문서 안의 계정 번호(이웃, 좋아요·공유·댓글의 글 번호)를 ids에 따라 바꾼다"""
    def key(k):
        uid, colon, rest = str(k).partition(":")
        return ids.get(uid, uid) + colon + rest
    out = dict(doc)
    if isinstance(out.get("friends"), list):
        out["friends"] = [ids.get(f, f) if isinstance(f, str) else f for f in out["friends"]]
    for name in ("likes", "shares"):
        if isinstance(out.get(name), list):
            out[name] = [key(k) if isinstance(k, str) else k for k in out[name]]
    if isinstance(out.get("comments"), list):
        out["comments"] = [{**c, "post": key(c.get("post", ""))} if isinstance(c, dict) else c for c in out["comments"]]
    return out


def _signed_posts(posts):
    out = []
    for p in posts:
        imgs = [signed(_name(u)) if u.startswith("private:") else u for u in p.get("imgs", [])]
        out.append({**p, "imgs": imgs, "img": imgs[0] if imgs else p.get("img")})
    return out


def total_users(path=auth.USERS):
    """앱에 로그인한 사람 수 (숫자만. 관리자 '사용자 수'와 같이 관리자 계정은 뺀다)"""
    staff = {auth._hash(e) for e in auth.admins()} | {auth._hash(e + auth.PW) for e in auth.admins()}
    return sum(key not in staff for key in auth.profiles(path))


def load(body, folder=DATA, path=auth.USERS):
    me, write = _who(body)
    if not me:
        return {"ok": False, "text": "다시 로그인해 주세요."}
    with _lock:
        data = _read(folder)
    ids = {uid: public_id(uid) for uid in {me, *data}}
    users = {ids[uid]: _rename({k: v for k, v in doc.items() if k not in OWN_ONLY}, ids)
             for uid, doc in view(data, me).items()}
    import store_photos            # 서로 불러 쓰는 모듈이라 여기서 불러온다
    return {"ok": True, "storePhotos": store_photos.published(data, folder), "me": ids[me], "old": me, "write": write, "owner": auth.is_admin(body),
            "total": total_users(path), "users": users, "anon": anonymous(data),
            "private": _signed_posts(data.get(me, {}).get("private", []))}


def save(body, folder=DATA):
    me, write = _who(body)
    if not write:
        return {"ok": False, "code": "invalid_argument", "text": "손님은 일기를 쓸 수 없어요."}
    with _lock:
        data = _read(folder)
        old = data.get(me) or {}
        before = _photo_names(old)
        sent = body.get("doc") if isinstance(body.get("doc"), dict) else {}
        doc = clean_doc(_rename(sent, {public_id(uid): uid for uid in {me, *data}}))
        doc["gone"] = _gone(old, body)
        doc["tallied"], doc["tallied_seat"] = list(old.get("tallied", [])), list(old.get("tallied_seat", []))
        doc["posts"], doc["private"] = _merge(old, doc["posts"], "posts", set(doc["gone"]))
        # 댓글도 다른 기기에서 쓴 것을 남긴다. 지운 내 일기에 달았던 것은 뺀다
        comments = {(c["id"], c["post"]): c for c in old.get("comments", []) + doc["comments"]}
        dead = {f"{me}:{i}" for i in doc["gone"]}
        doc["comments"] = [c for c in comments.values() if c["post"] not in dead][-LIMITS["comments"]:]
        counted = _tally_deleted(data, old, doc, _sent_gone(body))   # 지운 일기의 별점·태그는 가게 합계 숫자로 남긴다
        data[me] = doc
        _settle(folder, data, me)
        _put(folder, data, me, TOTALS_UID if counted else None)
        _drop_unused(folder, data, before)
    return {"ok": True}


def save_private(body, folder=DATA):
    me, write = _who(body)
    if not write:
        return {"ok": False, "code": "invalid_argument", "text": "손님은 일기를 쓸 수 없어요."}
    with _lock:
        data = _read(folder)
        doc = data.get(me) or clean_doc({})
        before = _photo_names(doc)
        old = copy.deepcopy(doc)       # 지우기 전 모습 (지운 일기를 합계에 더하려고)
        sent = [x for x in map(clean_post, _list(body.get("posts"), LIMITS["posts"])) if x]
        doc["gone"] = _gone(doc, body)
        doc["posts"], doc["private"] = _merge(doc, sent, "private", set(doc["gone"]))
        counted = _tally_deleted(data, old, doc, _sent_gone(body))
        data[me] = doc
        _settle(folder, data, me)
        _put(folder, data, me, TOTALS_UID if counted else None)
        _drop_unused(folder, data, before)
    return {"ok": True}


def remove(body, folder=DATA):
    """관리자만: 남의 공개 일기를 내린다"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 할 수 있어요."}
    uid, post = str(body.get("uid") or ""), str(body.get("id") or "")
    with _lock:
        data = _read(folder)
        uid = next((u for u in data if public_id(u) == uid), uid)
        if uid not in data:
            return {"ok": False, "text": "이미 없는 일기예요."}
        before = _photo_names(data[uid])
        data[uid]["posts"] = [p for p in data[uid].get("posts", []) if p.get("id") != post]
        data[uid]["gone"] = _gone(data[uid], {"gone": [post]})   # 글쓴이 앱이 다시 올리지 못하게
        _put(folder, data, uid)
        _drop_unused(folder, data, before)
    return {"ok": True}


def withdraw(body, folder=DATA, path=auth.USERS):
    """탈퇴 (2026-12-01 팀 결정 B′+). 일기는 나만 보기까지 모두 지운다. 모두·이웃 공개 일기와 '이름 없이 모아 쓰기'를
    켠 나만 보기 일기의 별점·태그는 지우기 전에 가게별 합계(TOTALS_UID, 날짜·번호·글 없음)에만 더해 평균 별점·태그 수·
    1인석에 쓰고, 혼밥일기 순위에는 쓰지 않는다. 글·사진·댓글·공감·남의 이웃 목록에 있는 내 번호·오늘의 AI 사용 기록은
    모두 지운다. 사진을 먼저 지우고, 못 지우면 탈퇴를 끝내지 않아 다시 시도할 수 있게 한다. 되돌릴 수 없다"""
    me, write = _who(body)
    email = auth.email_of(body)
    if not write:
        return {"ok": False, "text": "다시 로그인해 주세요."}
    if body.get("confirm") is not True:
        return {"ok": False, "text": "탈퇴 확인이 필요해요."}
    if auth.is_admin_email(email):   # 관리자는 탈퇴하지 못한다 (실수 방지, Supabase app.delete_my_account와 같은 규칙)
        return {"ok": False, "code": "admin", "text": "관리자 계정은 탈퇴할 수 없어요. 팀에 알려 관리자 명단에서 먼저 빼 주세요."}
    return _erase(email, folder, path)


def remove_account(body, folder=DATA, path=auth.USERS):
    """관리자만: 다른 계정을 탈퇴와 똑같이 지운다 {"email", "confirm": true}. 관리자 계정은 지우지 못한다.
    비밀번호 가입 계정(이메일+@pw.local)과 구글 계정 가운데 있는 쪽을 지운다"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 할 수 있어요."}
    email = str(body.get("email") or "").strip().lower()
    if not auth.EMAIL.match(email) or email in auth.admins():
        return {"ok": False, "text": "지울 수 없는 이메일이에요."}
    if body.get("confirm") is not True:
        return {"ok": False, "text": "삭제 확인이 필요해요."}
    known = auth.profiles(path)
    with _lock:
        data = _read(folder)
    found = [who for who in (email + auth.PW, email)
             if auth._hash(who) in known or uid_of(who) in data or auth._pw_get(auth._hash(who), path)]
    if not found:
        return {"ok": False, "text": "그런 계정이 없어요."}
    for who in found:
        done = _erase(who, folder, path)
        if not done.get("ok"):
            return done
    return {"ok": True, "removed": len(found)}


def _forget_feedback(me, folder):
    """관리자에게 보낸 요청·답장도 지운다 (서로 불러 쓰는 모듈이라 여기서 불러온다)"""
    try:
        import feedback
        feedback.forget(me, folder)
    except OSError:
        pass


def _erase(email, folder, path):
    me = uid_of(email)
    with _lock:
        data = _read(folder)
        mine = data.get(me)
        if mine is None:
            _forget_feedback(me, folder)
            auth.revoke_all(email)
            auth.forget(email, path)
            quota.forget(email)
            return {"ok": True}
        before = _photo_names(mine)
        counted = _counted(mine)   # 모두·이웃 공개 + 모아 쓰기를 켠 나만 보기
        try:
            for name in before:
                if PHOTO_NAME.match(name):
                    _drop_public_strict(folder, name)
                    _drop_private_strict(folder, name)
        except OSError:
            return {"ok": False, "text": "사진을 지우지 못했어요. 잠시 후 다시 시도해 주세요."}
        touched = {me}
        del data[me]
        for uid, doc in data.items():
            changed = False
            if me in doc.get("friends", []):
                doc["friends"] = [f for f in doc["friends"] if f != me]
                changed = True
            for field in ("likes", "shares"):
                left = [k for k in doc.get(field, []) if not str(k).startswith(me + ":")]
                if len(left) != len(doc.get(field, [])):
                    doc[field] = left
                    changed = True
            left_c = [c for c in doc.get("comments", []) if not str(c.get("post", "")).startswith(me + ":")]
            if len(left_c) != len(doc.get("comments", [])):
                doc["comments"] = left_c
                changed = True
            if changed:
                touched.add(uid)
        # 가게별 합계 한 문서에 더한다. 예전 방식(B)으로 남은 이름 없는 일기도 이때 합계로 옮기고 지운다 (날짜가 남지 않게)
        totals = data.get(TOTALS_UID, {}).get("totals")
        totals = dict(totals) if isinstance(totals, dict) else {}
        # 이미 지운 일기로 사람 수·1인석을 더한 가게는 다시 더하지 않는다 (12-03)
        _add_totals(totals, counted, {"w": set(mine.get("tallied", [])), "s": set(mine.get("tallied_seat", []))})
        for uid in [u for u, doc in data.items()
                    if u != TOTALS_UID and any(isinstance(p, dict) and p.get("ghost") for p in doc.get("posts", []))]:
            for p in data[uid]["posts"]:
                _add_totals(totals, [p])          # 예전 ghost 일기는 한 편이 한 사람으로 들어가 있어 한 편씩 더한다
            del data[uid]
            touched.add(uid)
        if totals:
            data[TOTALS_UID] = {"totals": totals}
            touched.add(TOTALS_UID)
        _save_all(folder, data, touched)
    _forget_feedback(me, folder)
    auth.revoke_all(email)
    auth.forget(email, path)
    quota.forget(email)
    return {"ok": True}


def members(body, folder=DATA, path=auth.USERS):
    """관리자만: 누가 들어왔는지 (이메일, 구글 이름, 닉네임, 공유한 일기 수, 마지막 로그인, 오늘 남은 AI 사용량). 관리자 계정은 뺀다"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 볼 수 있어요."}
    with _lock:
        data = _read(folder)
    usage = quota._load(quota.PATH)
    agent_limit = int(os.environ.get("AGENT_USER_LIMIT", "").strip() or str(quota.AGENT_DEFAULT))
    out = []
    staff = {auth._hash(e) for e in auth.admins()} | {auth._hash(e + auth.PW) for e in auth.admins()}
    for key, p in auth.profiles(path).items():
        if key in staff:
            continue
        p = p if isinstance(p, dict) else {}   # 예전 기록은 이메일 없이 남아 있다 (닉네임·일기로만 보임)
        doc = data.get("u" + key[:20], {})
        email = p.get("email") or ""
        ai = quota._info(email, usage) if email else {"limit": None, "left": None}
        out.append({"email": auth.shown(email), "name": p.get("name") or ("이메일 가입" if email.endswith(auth.PW) else ""), "seen": p.get("seen") or 0,
                    "first": p.get("first") or 0, "count": p.get("count") or 0,
                    "nick": doc.get("nick") or "", "posts": len(doc.get("posts", [])),
                    "ai_limit": ai.get("limit"), "ai_left": ai.get("left"),
                    "agent_limit": agent_limit, "agent_left": max(0, agent_limit - usage["used"].get("agents-" + key, 0))})
    out.sort(key=lambda m: -m["seen"])
    return {"ok": True, "members": out}


SEAT_MIN = 2   # 남의 일기로 1인석을 인정하려면 서로 다른 글쓴이가 이만큼 있어야 한다 (12-03 팀 결정)


def seat_stores(folder=DATA):
    """서로 다른 글쓴이 2명 이상이 '1인석 있음'을 남긴 가게 번호 (12-03 팀 결정. 전에는 1명이면 바로 인정).
    한 사람이 같은 가게에 여러 번 써도 1명. 세는 일기: 모두·이웃 공개 + 모아 쓰기를 켠 나만 보기.
    탈퇴한 사람들의 가게별 합계(B′+)의 seat는 그 가게에서 1인석을 단 탈퇴자 수라 그대로 더한다.
    예전 방식(B)의 이름 없는 일기는 글 하나를 한 사람으로 센다.
    누가 썼는지는 담지 않는다. 저장소를 읽지 못하면 빈 값 (추천은 계속)"""
    try:
        with _lock:
            data = _read(folder)
    except (OSError, ValueError):
        return set()
    people = {}                                   # 가게 번호 -> 서로 다른 글쓴이 수
    writers = {}                                  # 가게 번호 -> 글쓴이들
    for uid, doc in data.items():
        # 지운 일기로 이미 합계(seat)에 들어간 가게는, 그 사람의 남은 일기를 또 세지 않는다 (한 사람 한 번)
        counted_seat = set(doc.get("tallied_seat", [])) if isinstance(doc.get("tallied_seat"), list) else set()
        for p in doc.get("posts", []) + [q for q in doc.get("private", []) if q.get("use")]:
            if not isinstance(p, dict) or not any("1인석 있음" in str(t) for t in p.get("points", [])):
                continue
            try:
                rid = int(p["rid"])
            except (KeyError, TypeError, ValueError):
                continue
            if str(rid) in counted_seat:
                continue
            writers.setdefault(rid, set()).add((uid, p.get("id")) if p.get("ghost") else uid)
    for rid, who in writers.items():
        people[rid] = len(who)
    for doc in data.values():                     # 탈퇴한 사람들의 합계 (B′+)
        for rid, t in (doc.get("totals") or {}).items() if isinstance(doc.get("totals"), dict) else ():
            try:
                people[int(rid)] = people.get(int(rid), 0) + max(0, int(t.get("seat", 0)))
            except (TypeError, ValueError, AttributeError):
                continue
    return {rid for rid, n in people.items() if n >= SEAT_MIN}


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
    if body.get("private") is True:   # 나만 보기: 사진 저장함(주소를 알면 열림)에 두지 않는다
        _private_put(folder, name, me, raw)
        return {"ok": True, "url": signed(name)}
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
    used = {_name(u) for doc in data.values()
            for p in doc.get("posts", []) + doc.get("private", []) for u in p.get("imgs", [])}
    for name in os.listdir(photos):
        path = os.path.join(photos, name)
        if PHOTO_NAME.match(name) and name not in used and time.time() - os.path.getmtime(path) > age:
            os.remove(path)


def private_photo(path, folder=DATA):
    """GET /api/pphoto/<이름>/<기한>/<서명> -> (내용, 종류) 또는 None. 서명한 주소는 글쓴이에게만 보낸다"""
    name = _signed_name(path)
    row = _private_get(folder, name) if name else None
    return (base64.b64decode(row["data"]), row["mime"]) if row else None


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
