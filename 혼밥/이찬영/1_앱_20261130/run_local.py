"""PC에서 실행: python run_local.py  ->  http://localhost:8771
.env 파일(.env.example 참고)의 값을 환경 변수로 읽는다.
포트는 python run_local.py 8772 처럼 주거나 .env의 HONBAP_PORT로 바꾼다."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "agents"))

env = os.path.join(HERE, ".env")
if os.path.exists(env):
    with open(env, encoding="utf-8-sig") as file:
        for line in file:
            key, sep, value = line.strip().partition("=")
            if sep and key and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip())

import phone_app  # noqa: E402

port = int(sys.argv[1]) if len(sys.argv) > 1 else phone_app.PORT
try:
    server = phone_app.ThreadingHTTPServer(("127.0.0.1", port), phone_app.Handler)
except OSError as e:
    if e.errno in (48, 98, 10048):  # 이미 쓰는 포트 (맥 48, 리눅스 98, 윈도우 10048)
        sys.exit(f"{port}번 포트를 다른 프로그램이 쓰고 있어요. python run_local.py {port + 1} 처럼 다른 포트로 실행하세요.")
    raise
print(f"http://localhost:{port} 에서 실행 중")
server.serve_forever()
