"""지메일 주소 + 이 앱 비밀번호 가입·로그인 시험 (인터넷 없이): python test_password.py"""
import json
import os
import tempfile
import unittest
from unittest import mock

import auth
import diaries as d

GOOD = "test-only-pass-1"          # 시험용 값


class PasswordTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.users = os.path.join(self.dir, "users.json")
        for patcher in (mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss" + auth.PW_DOMAIN, "SESSION_SECRET": "",
                                                     "GOOGLE_CLIENT_ID": "cid", "SUPABASE_URL": "",
                                                     "SUPABASE_SERVICE_KEY": ""}),
                        mock.patch.object(auth, "PW_ROUNDS", 1000)):
            patcher.start()
            self.addCleanup(patcher.stop)
        auth._sessions.clear()

    def login(self, name="a", password=GOOD, **more):
        email = name if "@" in name else name + auth.PW_DOMAIN
        return auth.login({"email": email, "password": password, **more}, path=self.users)

    def test_signup_then_login_and_password_is_not_stored(self):
        self.assertFalse(self.login()["ok"])                       # 가입 전
        first = self.login(signup=True)
        self.assertEqual((first["ok"], first["email"], first["admin"]), (True, "a" + auth.PW_DOMAIN, False))
        self.assertTrue(self.login()["ok"])
        self.assertFalse(self.login(password="wrong-pass-123")["ok"])
        self.assertFalse(self.login(signup=True)["ok"])            # 두 번 가입 안 됨
        for name in os.listdir(self.dir):
            with open(os.path.join(self.dir, name), encoding="utf-8") as file:
                self.assertNotIn(GOOD, file.read(), name)

    def test_only_gmail_addresses(self):
        for other in ("a@example.com", "a@naver.example", "a@gmail.co", "a@gmail" + ".com.evil.example"):
            self.assertFalse(self.login(other, signup=True)["ok"], other)

    def test_short_or_easy_passwords_are_refused(self):
        for bad in ("short", "aaaaaaaaaa", "a" + auth.PW_DOMAIN, None, "x" * 200):
            self.assertFalse(self.login(password=bad, signup=True)["ok"], bad)

    def test_same_email_as_admin_or_google_user_gets_no_access(self):
        got = self.login("boss", signup=True)
        self.assertEqual((got["ok"], got["admin"]), (True, False))
        self.assertFalse(auth.is_admin({"token": got["token"]}))
        who = auth.email_of({"token": got["token"]})
        self.assertNotEqual(d.uid_of(who), d.uid_of("boss" + auth.PW_DOMAIN))
        self.assertEqual(auth.me({"token": got["token"]})["email"], "boss" + auth.PW_DOMAIN)

    def test_five_wrong_tries_lock_the_account_for_a_while(self):
        self.login(signup=True)
        for _ in range(5):
            self.login(password="wrong-pass-123")
        self.assertFalse(self.login()["ok"])                       # 맞아도 잠김
        with mock.patch("time.time", return_value=9e10):
            self.assertTrue(self.login()["ok"])

    def test_daily_signup_limit(self):
        with mock.patch.object(auth, "PW_DAILY", 2):
            got = [self.login(f"u{i}", signup=True)["ok"] for i in range(3)]
        self.assertEqual(got, [True, True, False])

    def test_google_path_cannot_claim_a_password_account(self):
        fetch = lambda c: {"aud": "cid", "email_verified": "true", "iss": "accounts.google.com",
                           "email": "a" + auth.PW_DOMAIN + auth.PW}
        self.assertFalse(auth.login({"credential": "x"}, fetch=fetch, path=self.users)["ok"])

    def test_withdraw_removes_the_password(self):
        token = self.login(signup=True)["token"]
        self.assertTrue(d.withdraw({"token": token, "confirm": True}, self.dir, self.users)["ok"])
        self.assertFalse(self.login()["ok"])
        with open(os.path.join(self.dir, "passwords.json"), encoding="utf-8") as file:
            self.assertEqual(list(json.load(file)), ["_signups"])


if __name__ == "__main__":
    unittest.main()
