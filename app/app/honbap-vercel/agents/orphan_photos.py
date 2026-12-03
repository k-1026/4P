"""어느 일기에도 연결되지 않은 사진 찾기 (관리자용, 배포 저장소 Supabase).

  python orphan_photos.py            목록만 보여 준다 (아무것도 지우지 않음)
  python orphan_photos.py --delete   목록을 보여 준 뒤 그 사진들을 지운다

볼 곳: 사진 저장함(모두 공개 사진)과 pphoto:<이름>(나만 보기 사진). 일기(공개·나만 보기·탈퇴 기록)에 이름이
있는 사진은 남긴다. 방금 올려 아직 일기 저장 전일 수 있는 1시간 안의 사진도 남긴다.
"""
import os
import sys
from datetime import datetime, timedelta, timezone

import auth
import diaries
import store

FRESH = timedelta(hours=1)


def _env():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"'))


def _when(text):
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def find(now=None):
    """(안 쓰는 공개 사진 이름들, 안 쓰는 나만 보기 사진 이름들, 쓰는 사진 수)"""
    now = now or datetime.now(timezone.utc)
    used = diaries._photo_names(*diaries._read(diaries.DATA).values())
    public = []
    for row in store.list_photos():
        when = _when(row["created_at"])
        if diaries.PHOTO_NAME.match(row["name"]) and row["name"] not in used and when and now - when > FRESH:
            public.append(row["name"])
    private = []
    for name in store.keys("pphoto:"):
        if diaries.PHOTO_NAME.match(name) and name not in used:
            row = store.get("pphoto:" + name) or {}       # 방금 올린 나만 보기 사진은 아직 일기 저장 전일 수 있다
            if now.timestamp() - (row.get("ts") or 0) > FRESH.total_seconds():
                private.append(name)
    return sorted(public), sorted(private), len(used)


def handle(body):
    """관리자만: POST /api/admin/orphan-photos {"delete": false} -> 목록. {"delete": true, "names": [...]} -> 그중
    지금도 안 쓰는 것만 지운다 (목록을 본 뒤 그사이 일기에 쓰인 사진은 남긴다)"""
    if not auth.is_admin(body):
        return {"ok": False, "text": "관리자만 할 수 있어요."}
    if not store.cloud():
        return {"ok": False, "text": "배포 저장소에서만 써요."}
    public, private, used = find()
    if body.get("delete") is not True:
        return {"ok": True, "used": used, "public": public, "private": private,
                "public_urls": [store.photo_base() + n for n in public]}   # 공개 사진만 미리보기 (나만 보기 사진은 보내지 않음)
    wanted = {str(n) for n in body.get("names") or []}
    gone = []
    for name in public:
        if name in wanted:
            store.delete_photo(name)
            gone.append(name)
    for name in private:
        if name in wanted:
            store.delete("pphoto:" + name)
            gone.append(name)
    return {"ok": True, "deleted": gone}


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    _env()
    if not store.cloud():
        print("SUPABASE 설정이 없어요 (.env).")
        return 1
    public, private, used = find()
    print(f"일기에 쓰이는 사진: {used}장")
    print(f"안 쓰는 공개 사진: {len(public)}장")
    for name in public:
        print("  ", name)
    print(f"안 쓰는 나만 보기 사진: {len(private)}장")
    for name in private:
        print("  ", name)
    if "--delete" not in argv:
        print("목록만 봤어요. 지우려면 --delete 를 붙여 다시 실행하세요.")
        return 0
    for name in public:
        store.delete_photo(name)
    for name in private:
        store.delete("pphoto:" + name)
    print(f"{len(public) + len(private)}장을 지웠어요.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
