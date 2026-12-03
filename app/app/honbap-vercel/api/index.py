"""Vercel 서버 함수 하나로 모든 /api/* 와 /config.js 를 받는다. 처리는 PC 서버(phone_app)와 같다.

vercel.json이 /api/무엇 을 /api/index?route=무엇 으로 넘긴다.
"""
import os
import sys
import time
from urllib.parse import parse_qs, urlsplit

os.environ["TZ"] = "KST-9"        # 서버는 UTC라서 한국 시간으로 (날씨 조회·일기 날짜)
if hasattr(time, "tzset"):
    time.tzset()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents"))

import phone_app  # noqa: E402


def real_path(path):
    """넘겨받은 주소를 원래 주소로. 넘겨받은 값이 아니면 그대로"""
    route = parse_qs(urlsplit(path).query).get("route")
    if not route:
        return urlsplit(path).path
    return "/config.js" if route[0] == "config.js" else "/api/" + route[0].strip("/")


class handler(phone_app.Handler):
    def host_ok(self):
        return True                # 주소 확인은 Vercel이 한다

    def is_local(self):
        return False               # 이메일만 적는 시험 로그인은 배포에서 열지 않는다

    def do_GET(self):
        self.path = real_path(self.path)
        if self.path in ("/", "/index.html"):
            return self.send_error(404)   # 화면은 public 폴더가 보낸다
        super().do_GET()

    def do_POST(self):
        self.path = real_path(self.path)
        super().do_POST()
