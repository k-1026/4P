"""PC에서 새 화면(honbap-live)과 추천 서버(honbap-vercel/agents)를 함께 실행: http://localhost:8770
(카카오 JavaScript SDK 도메인에 등록된 주소라 지도가 뜬다)

키는 honbap-vercel/.env 에서 읽는다. 날씨·지도 키가 없으면 PC에 이미 있는 파일을 쓴다.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SERVER = os.path.join(ROOT, "honbap-vercel")
sys.path.insert(0, os.path.join(SERVER, "agents"))


def load_env(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as file:
            for line in file:
                key, sep, value = line.strip().partition("=")
                if sep and key and value.strip() and not key.startswith("#"):
                    os.environ.setdefault(key.strip(), value.strip())


load_env(os.path.join(SERVER, ".env"))

key_file = os.path.join(ROOT, "weather-agent", "api_key.txt")
if not os.environ.get("KMA_API_KEY") and os.path.exists(key_file):
    with open(key_file, encoding="utf-8-sig") as file:
        os.environ["KMA_API_KEY"] = file.read().strip()
map_config = os.path.join(ROOT, "config.js")
if not os.environ.get("KAKAO_JS_KEY") and os.path.exists(map_config):
    with open(map_config, encoding="utf-8-sig") as file:
        found = re.search(r"KAKAO_JS_KEY\s*=\s*['\"]([0-9A-Za-z]+)['\"]", file.read())
    if found:
        os.environ["KAKAO_JS_KEY"] = found.group(1)

import phone_app  # noqa: E402

phone_app.APP_HTML = os.path.join(HERE, "index.html")
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8770
print(f"http://localhost:{port} 에서 실행 중", flush=True)
phone_app.ThreadingHTTPServer(("127.0.0.1", port), phone_app.Handler).serve_forever()
