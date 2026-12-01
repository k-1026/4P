"""배포 서버(Vercel)의 저장소: Supabase (표준 라이브러리만 사용).

Vercel은 파일을 저장할 수 없어서, SUPABASE_URL과 SUPABASE_SERVICE_KEY가 있으면 일기·광고·사용자·횟수를
Supabase의 kv 표(키 -> JSON)에, 사진을 photos 저장함에 둔다. 둘 중 하나라도 없으면 PC의 파일을 쓴다.
서비스 키는 서버에서만 쓰고 화면에 보내지 않는다. 표는 supabase_setup.sql 로 만든다.
"""
import json
import os
import urllib.parse
import urllib.request

BUCKET = "photos"


def _url():
    return os.environ.get("SUPABASE_URL", "").strip().rstrip("/")


def _key():
    # 붙여 넣을 때 섞인 공백·줄바꿈은 지운다 (Supabase 키에는 원래 없다)
    return "".join(os.environ.get("SUPABASE_SERVICE_KEY", "").split())


def cloud():
    return bool(_url() and _key())


def problem():
    """저장 설정의 모양이 잘못됐으면 무엇이 문제인지 (값은 절대 담지 않는다). 괜찮으면 빈 문자열"""
    if not cloud():
        return ""
    if not _url().startswith("https://") or not _url().isascii():
        return "SUPABASE_URL이 https:// 로 시작하는 주소가 아니에요"
    key = _key()
    if not key.isascii():
        return "SUPABASE_SERVICE_KEY에 가림 점(•)이나 한글 같은 글자가 섞였어요"
    if not key.isprintable():
        return "SUPABASE_SERVICE_KEY 안에 보이지 않는 글자가 섞였어요"
    if key.startswith("sb_publishable_"):
        return "SUPABASE_SERVICE_KEY에 공개용(publishable) 키가 들어 있어요"
    if not key.startswith(("sb_secret_", "eyJ")):
        return f"SUPABASE_SERVICE_KEY가 sb_secret_ 로 시작하지 않아요 (길이 {len(key)}자)"
    return ""


def _send(request):
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read()


def _call(method, path, body=None, headers=None, send=None):
    key = _key()
    head = {"apikey": key, **(headers or {})}
    if key.startswith("eyJ"):  # 예전 모양의 키는 Authorization 헤더도 필요
        head["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(_url() + path, data=body, headers=head, method=method)
    return (send or _send)(request)


def _filter(key):
    return "key=eq." + urllib.parse.quote(key, safe="")


def get(key, send=None):
    rows = json.loads(_call("GET", f"/rest/v1/kv?{_filter(key)}&select=value", send=send))
    return rows[0]["value"] if rows else None


def put(key, value, send=None):
    put_many({key: value}, send=send)


def put_many(values, send=None):
    """여러 키를 한 번의 요청으로 쓴다 {키: 값}"""
    if not values:
        return
    body = json.dumps([{"key": k, "value": v} for k, v in values.items()], ensure_ascii=False).encode("utf-8")
    _call("POST", "/rest/v1/kv", body, {"Content-Type": "application/json",
                                        "Prefer": "resolution=merge-duplicates,return=minimal"}, send=send)


def items(prefix, send=None):
    """prefix로 시작하는 모든 {키에서 prefix를 뗀 이름: 값} (1000개씩 나눠 읽음)"""
    out, start = {}, 0
    while True:
        like = urllib.parse.quote(prefix, safe="") + "*"
        rows = json.loads(_call("GET", f"/rest/v1/kv?key=like.{like}&select=key,value&order=key"
                                       f"&offset={start}&limit=1000", send=send))
        out.update({r["key"][len(prefix):]: r["value"] for r in rows})
        if len(rows) < 1000:
            return out
        start += 1000


def keys(prefix, send=None):
    """prefix로 시작하는 키 이름만 (값은 받지 않음)"""
    out, start = [], 0
    like = urllib.parse.quote(prefix, safe="") + "*"
    while True:
        rows = json.loads(_call("GET", f"/rest/v1/kv?key=like.{like}&select=key&order=key"
                                       f"&offset={start}&limit=1000", send=send))
        out += [r["key"][len(prefix):] for r in rows]
        if len(rows) < 1000:
            return out
        start += 1000


def list_photos(send=None):
    """사진 저장함의 [{"name", "created_at"}] (1000개씩 나눠 읽음)"""
    out, start = [], 0
    while True:
        body = json.dumps({"prefix": "", "limit": 1000, "offset": start}).encode("utf-8")
        rows = json.loads(_call("POST", f"/storage/v1/object/list/{BUCKET}", body,
                                {"Content-Type": "application/json"}, send=send))
        out += [{"name": r["name"], "created_at": r.get("created_at") or ""} for r in rows if r.get("id")]
        if len(rows) < 1000:
            return out
        start += 1000


def delete(key, send=None):
    _call("DELETE", f"/rest/v1/kv?{_filter(key)}", headers={"Prefer": "return=minimal"}, send=send)


def delete_photo(name, send=None):
    _call("DELETE", f"/storage/v1/object/{BUCKET}/{name}", send=send)


def read_photo(name, send=None):
    return _call("GET", f"/storage/v1/object/{BUCKET}/{name}", send=send)


def photo_base():
    return f"{_url()}/storage/v1/object/public/{BUCKET}/"


def save_photo(name, raw, mime, send=None):
    _call("POST", f"/storage/v1/object/{BUCKET}/{name}", raw, {"Content-Type": mime}, send=send)
    return photo_base() + name
