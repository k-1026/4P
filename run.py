"""혼밥친구를 이 컴퓨터에서 실행한다: python run.py  ->  http://localhost:8770

- 화면은 public/index.html, 추천 서버는 agents/ (Vercel에서는 api/index.py가 같은 서버를 부른다)
- 키는 맨 위 .env 에서 읽는다 (.env.example 참고). 키가 없어도 추천 · 검증 · 혼밥일기는 된다.
- 구글 로그인 키가 없으면 '지메일 주소 + 비밀번호' 가입을 켠다 (계정은 data/ 에만 저장).
- 포트 바꾸기: python run.py 8780   브라우저를 열지 않기: HONBAP_NO_BROWSER=1
"""
import os
import sys
import threading
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("파이썬 3.9 이상이 필요해요. 지금: " + sys.version.split()[0])

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "agents"))


def load_env(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as file:
            for line in file:
                key, sep, value = line.strip().partition("=")
                if sep and key and value.strip() and not key.startswith("#"):
                    os.environ.setdefault(key.strip(), value.strip())


load_env(os.path.join(ROOT, ".env"))
if not os.environ.get("GOOGLE_CLIENT_ID"):
    os.environ.setdefault("PASSWORD_LOGIN", "1")   # 구글 키가 없을 때 들어가는 길 (구글 키를 넣으면 배포처럼 구글 로그인)

import phone_app  # noqa: E402

port = int(sys.argv[1]) if len(sys.argv) > 1 else phone_app.PORT
print(f"http://localhost:{port} 에서 실행 중 (끄려면 Ctrl+C)", flush=True)
if not os.environ.get("HONBAP_NO_BROWSER"):
    threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
phone_app.ThreadingHTTPServer(("127.0.0.1", port), phone_app.Handler).serve_forever()
