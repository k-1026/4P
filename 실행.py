"""혼밥친구 앱을 이 컴퓨터에서 바로 실행한다: python 실행.py  (Mac·Linux는 python3 실행.py)

- 브라우저에서 http://localhost:8770 이 열린다. 포트를 바꾸려면 python 실행.py 8780
- 키가 없어도 추천(에이전트 상의 · 검증)과 혼밥일기는 된다.
  구글 로그인 대신 '지메일 주소 + 비밀번호' 가입을 켠다(이 컴퓨터에만 저장).
- 지도 · 날씨 · AI 설명 · 구글 로그인은 app/honbap-vercel/.env 에 키를 넣으면 켜진다 (.env.example 참고).
"""
import os
import runpy
import sys
import threading
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("파이썬 3.9 이상이 필요해요. 지금: " + sys.version.split()[0])

HERE = os.path.dirname(os.path.abspath(__file__))
port = sys.argv[1] if len(sys.argv) > 1 else "8770"

# 키 없이 들어갈 수 있게 지메일+비밀번호 가입을 켠다 (.env에 값이 있으면 그 값을 쓴다)
os.environ.setdefault("PASSWORD_LOGIN", "1")

if not os.environ.get("HONBAP_NO_BROWSER"):
    threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()

server = os.path.join(HERE, "app", "honbap-live", "run_local_live.py")
sys.argv = [server, port]
runpy.run_path(server, run_name="__main__")
