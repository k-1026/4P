"""배포용 저장소·로그인 표 시험 (인터넷 없이, 가짜 Supabase): python test_store.py"""
import base64
import json
import os
import unittest
import urllib.parse
from unittest import mock

import ads
import auth
import diaries
import quota
import store

ENV = {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "sb_secret_test", "SESSION_SECRET": "s" * 32,
       "ADMIN_EMAILS": "boss@example.com", "GOOGLE_CLIENT_ID": "cid", "GEMINI_USER_LIMIT": "5"}


class Fake:
    """kv 표와 사진 저장함을 흉내"""
    def __init__(self):
        self.rows, self.photos, self.requests = {}, {}, []

    def __call__(self, request):
        self.requests.append(request)
        parts = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        if parts.path.startswith("/storage/"):
            self.photos[parts.path.rsplit("/", 1)[-1]] = request.data
            return b"{}"
        if request.get_method() == "POST":
            for row in json.loads(request.data):
                self.rows[row["key"]] = json.loads(json.dumps(row["value"]))
            return b""
        want = query["key"]
        if want.startswith("eq."):
            found = [k for k in self.rows if k == want[3:]]
        else:
            found = [k for k in self.rows if k.startswith(want[5:].rstrip("*"))]
        return json.dumps([{"key": k, "value": self.rows[k]} for k in sorted(found)]).encode()


def google(email):
    return lambda c: {"aud": "cid", "iss": "accounts.google.com", "email_verified": "true", "email": email}


class CloudTest(unittest.TestCase):
    def setUp(self):
        self.fake = Fake()
        for patcher in (mock.patch.dict(os.environ, ENV), mock.patch.object(store, "_send", self.fake)):
            patcher.start()
            self.addCleanup(patcher.stop)
        auth._sessions.clear()

    def token(self, email):
        return auth.login({"credential": "c"}, fetch=google(email))["token"]

    def test_signed_login_survives_without_server_memory(self):
        token = self.token("a@example.com")
        self.assertEqual(auth._sessions, {})
        self.assertEqual(auth.me({"token": token})["email"], "a@example.com")
        text, sign = token.split(".")
        forged = base64.urlsafe_b64encode(json.dumps({"e": "boss@example.com", "x": 9e12}).encode()).decode()
        for bad in (forged + "." + sign, text + ".0", "x", "", text):
            self.assertIsNone(auth.email_of({"token": bad}), bad[:20])
        with mock.patch("time.time", return_value=9e12):
            self.assertIsNone(auth.email_of({"token": token}))

    def test_diaries_ads_users_and_quota_go_to_the_store(self):
        a, boss = self.token("a@example.com"), self.token("boss@example.com")
        raw = base64.b64encode(b"\xff\xd8\xff" + b"0" * 50).decode()
        url = diaries.upload({"token": a, "data": "data:image/jpeg;base64," + raw})["url"]
        self.assertTrue(url.startswith("https://x.supabase.co/storage/v1/object/public/photos/"))
        post = {"id": "p1", "rid": 1, "rate": 5, "ts": 1, "text": "국물이 진해서 정말 맛있게 먹었어요", "imgs": [url]}
        other = {**post, "id": "p2", "imgs": ["https://evil.example/storage/v1/object/public/photos/" + "a" * 32 + ".jpg"]}
        self.assertTrue(diaries.save({"token": a, "doc": {"nick": "가", "posts": [post, other]}})["ok"])
        seen = diaries.load({"token": boss})["users"]
        self.assertEqual([p["id"] for d in seen.values() for p in d["posts"]], ["p1"])
        ads.handle({"token": boss, "id": 7, "on": True})
        self.assertEqual(ads.read()["ads"], [7])
        self.assertEqual(auth.stats({"token": boss})["users"], 1)
        result = quota.chat({"token": a, "question": "q"}, ask=self.sent)
        self.assertEqual(result["mine"]["left"], 4)
        self.assertEqual(quota.status({"token": a})["left"], 4)
        # 이메일은 관리자용 사용자 기록(user:)에만 남는다
        self.assertNotIn("example.com", json.dumps({k: v for k, v in self.fake.rows.items() if not k.startswith("user:")}))
        self.assertTrue(all(r.get_header("Apikey") == "sb_secret_test" for r in self.fake.requests))

    @staticmethod
    def sent(body):
        import gemini_chat
        gemini_chat._used["count"] += 1
        return {"ok": True}


if __name__ == "__main__":
    unittest.main()
