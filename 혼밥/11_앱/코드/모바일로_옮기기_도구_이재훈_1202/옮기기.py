"""혼밥친구 앱 서버 저장(kv 표 + photos 사진)을 손효민 Supabase(시드니)에서 팀 Supabase(서울)로 옮긴다. 2026-12-02

  python 옮기기.py          확인만: 옮길 줄 수·크기, 받는 쪽이 비었는지 (아무것도 바꾸지 않음)
  python 옮기기.py 복사     사진 → kv 순서로 복사. 일기 안의 사진 주소를 새 주소로 바꿔 씀
  python 옮기기.py 비교     복사 뒤 양쪽 줄 수·사진 수가 같은지

- 키는 화면에 보이지 않게 묻고, 어디에도 저장하지 않는다.
- 보내는 쪽(손효민 Supabase)은 읽기만 한다. 지우지 않는다.
- 같은 키·같은 사진 이름은 덮어쓴다. 그래서 여러 번 돌려도 된다.
"""
import getpass
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

DEST_URL = "https://<프로젝트ID>.supabase.co"   # 팀 Supabase (honbap-dongseongro, 서울)
BUCKET = "photos"
DB_LIMIT, FILE_LIMIT = 500 * 1024 * 1024, 1024 * 1024 * 1024   # 무료 플랜 한도


class Side:
    def __init__(self, name, url, key):
        self.name, self.url, self.key = name, url.rstrip("/"), "".join(key.split())

    def call(self, method, path, body=None, headers=None, raw=False):
        head = {"apikey": self.key, **(headers or {})}
        if self.key.startswith("eyJ"):
            head["Authorization"] = "Bearer " + self.key
        req = urllib.request.Request(self.url + path, data=body, headers=head, method=method)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:200]
            raise SystemExit(f"[{self.name}] {method} {path.split('?')[0]} 실패: {e.code} {msg}")
        return data if raw else (json.loads(data) if data else None)

    def kv_rows(self):
        out, start = [], 0
        while True:
            rows = self.call("GET", f"/rest/v1/kv?select=key,value&order=key&offset={start}&limit=500")
            out += rows
            if len(rows) < 500:
                return out
            start += 500

    def photos(self):
        out, start = [], 0
        while True:
            body = json.dumps({"prefix": "", "limit": 1000, "offset": start}).encode()
            rows = self.call("POST", f"/storage/v1/object/list/{BUCKET}", body, {"Content-Type": "application/json"})
            out += [{"name": r["name"], "size": (r.get("metadata") or {}).get("size") or 0,
                     "mime": (r.get("metadata") or {}).get("mimetype") or ("image/png" if r["name"].endswith(".png") else "image/jpeg")}
                    for r in rows if r.get("id")]
            if len(rows) < 1000:
                return out
            start += 1000

    def base(self):
        return f"{self.url}/storage/v1/object/public/{BUCKET}/"


def ask():
    print("보내는 쪽: 손효민 Supabase (지금 앱 서버가 쓰는 곳)")
    src_url = input("  주소 (https://….supabase.co, Vercel의 SUPABASE_URL과 같은 값): ").strip()
    if not (src_url.startswith("https://") and src_url.rstrip("/").endswith(".supabase.co")):
        raise SystemExit("주소 모양이 달라요. https:// 로 시작해 .supabase.co 로 끝나야 해요.")
    if src_url.rstrip("/") == DEST_URL:
        raise SystemExit("보내는 쪽이 이미 팀 Supabase예요. 옮길 필요가 없어요.")
    src_key = getpass.getpass("  비밀 키 (지금 Vercel SUPABASE_SERVICE_KEY 값, 화면에 안 보여요): ")
    print("받는 쪽: 팀 Supabase (서울)", DEST_URL)
    dst_key = getpass.getpass("  비밀 키 (이재훈이 개인 메시지로 보낸 sb_secret_ 키, 화면에 안 보여요): ")
    for k in (src_key, dst_key):
        if not k.strip() or "publishable" in k:
            raise SystemExit("비밀 키가 비었거나 공개 키(publishable)예요. sb_secret_ 로 시작하는 키를 넣어 주세요.")
    return Side("손효민", src_url, src_key), Side("팀", DEST_URL, dst_key)


def size_of(rows):
    return sum(len(json.dumps(r["value"], ensure_ascii=False).encode()) + len(r["key"]) for r in rows)


def check(src, dst):
    s_rows, d_rows = src.kv_rows(), dst.kv_rows()
    s_ph, d_ph = src.photos(), dst.photos()
    kinds = {}
    for r in s_rows:
        k = r["key"].split(":", 1)[0] + ":" if ":" in r["key"] else r["key"]
        kinds[k] = kinds.get(k, 0) + 1
    kv_b, ph_b = size_of(s_rows), sum(p["size"] for p in s_ph)
    print(f"\n[보내는 쪽] kv {len(s_rows)}줄 ({kv_b / 1e6:.1f}MB), 사진 {len(s_ph)}장 ({ph_b / 1e6:.1f}MB)")
    print("  종류별:", ", ".join(f"{k} {n}" for k, n in sorted(kinds.items(), key=lambda x: -x[1])))
    print(f"[받는 쪽]   kv {len(d_rows)}줄, 사진 {len(d_ph)}장")
    if kv_b > DB_LIMIT * 0.6 or ph_b > FILE_LIMIT * 0.6:
        print("주의: 무료 한도의 60%를 넘어요. 이재훈에게 먼저 알려 주세요.")
    return s_rows, d_rows, s_ph, d_ph


def copy(src, dst):
    s_rows, d_rows, s_ph, d_ph = check(src, dst)
    if d_rows:
        print(f"\n받는 쪽 kv에 이미 {len(d_rows)}줄이 있어요. 같은 키는 덮어써요(다시 돌리는 중이면 괜찮아요).")
    if input("\n복사할까요? 이 동안 앱을 쓰지 말아 달라고 팀에 알렸나요? (예/아니오): ").strip() != "예":
        raise SystemExit("멈췄어요. 아무것도 바꾸지 않았어요.")
    have = {p["name"] for p in d_ph}
    for i, p in enumerate(s_ph, 1):
        raw = src.call("GET", f"/storage/v1/object/{BUCKET}/{urllib.parse.quote(p['name'])}", raw=True)
        dst.call("POST", f"/storage/v1/object/{BUCKET}/{urllib.parse.quote(p['name'])}", raw,
                 {"Content-Type": p["mime"], "x-upsert": "true"})
        if i % 20 == 0 or i == len(s_ph):
            print(f"  사진 {i}/{len(s_ph)}")
    old, new, moved, batch, size = src.base(), dst.base(), 0, [], 0

    def flush():
        nonlocal batch, size
        if batch:
            body = json.dumps(batch, ensure_ascii=False).encode()
            dst.call("POST", "/rest/v1/kv", body, {"Content-Type": "application/json",
                                                   "Prefer": "resolution=merge-duplicates,return=minimal"})
        batch, size = [], 0

    for i, r in enumerate(s_rows, 1):
        text = json.dumps(r["value"], ensure_ascii=False)
        if old in text:
            moved += text.count(old)
            text = text.replace(old, new)   # 일기의 사진 주소를 새 주소로
        batch.append({"key": r["key"], "value": json.loads(text)})
        size += len(text.encode())
        if len(batch) >= 200 or size > 3_000_000:
            flush()
        if i % 500 == 0:
            print(f"  kv {i}/{len(s_rows)}")
    flush()
    print(f"\n복사 끝: 사진 {len(s_ph)}장 (전에 있던 {len(have & {p['name'] for p in s_ph})}장 포함), kv {len(s_rows)}줄, 바꾼 사진 주소 {moved}곳")
    compare(src, dst)


def compare(src, dst):
    s_rows, d_rows = src.kv_rows(), dst.kv_rows()
    s_ph, d_ph = {p["name"] for p in src.photos()}, {p["name"] for p in dst.photos()}
    miss_kv = {r["key"] for r in s_rows} - {r["key"] for r in d_rows}
    left = sum(json.dumps(r["value"], ensure_ascii=False).count(src.url) for r in d_rows)
    ok = not miss_kv and s_ph <= d_ph and left == 0
    print(f"\n[비교] kv 보내는 쪽 {len(s_rows)} / 받는 쪽 {len(d_rows)}, 빠진 키 {len(miss_kv)}")
    print(f"       사진 보내는 쪽 {len(s_ph)} / 받는 쪽 {len(d_ph)}, 빠진 사진 {len(s_ph - d_ph)}")
    print(f"       받는 쪽에 남은 옛 주소 {left}곳")
    print("결과: 모두 같아요 ✅ 이제 Vercel 값 두 개를 바꾸고 배포하면 돼요." if ok else "결과: 다른 곳이 있어요 ❌ 이재훈에게 위 숫자를 알려 주세요.")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "확인"
    if mode not in ("확인", "복사", "비교"):
        raise SystemExit("쓸 수 있는 말: 확인 / 복사 / 비교")
    a, b = ask()
    {"확인": lambda: check(a, b), "복사": lambda: copy(a, b), "비교": lambda: compare(a, b)}[mode]()
