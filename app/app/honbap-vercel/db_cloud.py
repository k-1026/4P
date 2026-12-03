"""가게 DB(data/혼밥_동성로.db)를 Supabase 비공개 저장함에 올리고 받는다 (자동 배포용).

DB에는 지도 링크가 있어서 GitHub(공개 저장소)에 올리지 않는다. 대신 Supabase의 비공개 저장함에 두고,
GitHub의 자동 배포가 배포 직전에 서비스 키로 받아 간다.

  python db_cloud.py upload     PC의 data/혼밥_동성로.db 를 올린다 (처음 한 번, DB를 바꿀 때마다)
  python db_cloud.py download   저장함의 DB를 data/혼밥_동성로.db 로 받는다 (자동 배포가 쓴다)

필요한 환경 변수: SUPABASE_URL, SUPABASE_SERVICE_KEY (.env 또는 GitHub 비밀값). 값은 화면에 찍지 않는다.
"""
import os
import sqlite3
import sys
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "agents"))

import store  # noqa: E402

BUCKET = "honbap-private"            # 공개하지 않는 저장함 (사진 저장함 photos와 따로)
OBJECT = "honbap_dongseongro.db"     # 저장함 안의 이름 (주소에 한글을 쓰지 않으려고 영문)
DB = os.path.join(HERE, "data", "혼밥_동성로.db")


def load_env():
    """PC에서 실행할 때 .env 의 값을 읽는다 (이미 있는 환경 변수는 그대로)"""
    path = os.path.join(HERE, ".env")
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as file:
            for line in file:
                key, sep, value = line.strip().partition("=")
                if sep and key and value.strip() and not key.startswith("#"):
                    os.environ.setdefault(key.strip(), value.strip())


def check(path):
    """가게가 들어 있는 혼밥 DB인지. 가게 수를 돌려주고, 아니면 멈춘다 (빈 DB로 배포하지 않게)"""
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            count = con.execute("SELECT COUNT(*) FROM 혼밥가게").fetchone()[0]
        finally:
            con.close()
    except sqlite3.Error as error:
        sys.exit(f"혼밥 DB가 아니에요: {error}")
    if count < 100:
        sys.exit(f"가게가 {count}곳뿐이라 이상해요. 배포를 멈춰요.")
    return count


def ensure_bucket():
    body = b'{"id": "%s", "name": "%s", "public": false}' % (BUCKET.encode(), BUCKET.encode())
    try:
        store._call("POST", "/storage/v1/bucket", body, {"Content-Type": "application/json"})
    except urllib.error.HTTPError as error:
        if error.code not in (400, 409):   # 이미 있으면 400/409
            raise


def upload():
    count = check(DB)
    ensure_bucket()
    with open(DB, "rb") as file:
        store._call("POST", f"/storage/v1/object/{BUCKET}/{OBJECT}", file.read(),
                    {"Content-Type": "application/octet-stream", "x-upsert": "true"})
    print(f"올렸어요: 가게 {count}곳 (Supabase 비공개 저장함 {BUCKET})")


def download():
    raw = store._call("GET", f"/storage/v1/object/{BUCKET}/{OBJECT}")
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    tmp = DB + ".tmp"
    with open(tmp, "wb") as file:
        file.write(raw)
    count = check(tmp)
    os.replace(tmp, DB)
    print(f"받았어요: 가게 {count}곳")


def main(argv):
    load_env()
    if not store.cloud():
        sys.exit("SUPABASE_URL과 SUPABASE_SERVICE_KEY가 필요해요.")
    if store.problem():
        sys.exit(store.problem())
    command = argv[1] if len(argv) > 1 else ""
    if command == "upload":
        upload()
    elif command == "download":
        download()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv)
