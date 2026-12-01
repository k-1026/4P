"""지메일 주소 + 이 앱 비밀번호 가입·로그인 시험 (인터넷 없이): python test_password.py"""
import json
import os
import tempfile
import time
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
        for patcher in (mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss" + auth.PW_DOMAIN, "SESSION_SECRET": "", "PASSWORD_LOGIN": "1",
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

    def test_admin_email_cannot_just_sign_up_with_a_password(self):
        """메일을 보낼 수 없으면(이 시험 환경) 관리자 이메일은 비밀번호만으로 가입할 수 없다 — 아무나 관리자 행세 못 하게"""
        got = self.login("boss", signup=True)
        self.assertFalse(got["ok"])
        self.assertNotIn("admin", got)
        self.assertNotIn(auth._hash("boss" + auth.PW_DOMAIN + auth.PW), auth.profiles(self.users))

    def test_password_account_identity_differs_from_google_account(self):
        got = self.login("a", signup=True)
        who = auth.email_of({"token": got["token"]})
        self.assertNotEqual(d.uid_of(who), d.uid_of("a" + auth.PW_DOMAIN))
        self.assertEqual(auth.me({"token": got["token"]})["email"], "a" + auth.PW_DOMAIN)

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

    def test_trying_to_sign_up_twice_says_so_by_code(self):
        self.login(signup=True)
        got = self.login(signup=True)
        self.assertEqual((got["ok"], got.get("code")), (False, "already_signed_up"))

    def test_signed_tokens_work_too_not_just_local_sessions(self):
        """배포(서명한 표)에서 로그인 직후 다른 요청들이 또 로그인하라고 막혔던 적이 있다 (고쳤다)"""
        with mock.patch.dict(os.environ, {"SESSION_SECRET": "s" * 32}):
            got = self.login(signup=True)
            self.assertTrue(got["ok"])
            self.assertEqual(auth.email_of({"token": got["token"]}), "a" + auth.PW_DOMAIN + auth.PW)
            self.assertTrue(auth.me({"token": got["token"]})["ok"])
            self.assertFalse(auth.is_admin({"token": got["token"]}))


class ResetTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.users = os.path.join(self.dir, "users.json")
        for patcher in (mock.patch.dict(os.environ, {"SESSION_SECRET": "", "SMTP_USER": "bot", "SMTP_PASS": "k", "PASSWORD_LOGIN": "1",
                                                     "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""}),
                        mock.patch.object(auth, "PW_ROUNDS", 1000)):
            patcher.start()
            self.addCleanup(patcher.stop)
        auth._sessions.clear()
        self.sent = []
        self.login("a", signup=True)

    def login(self, name="a", password=GOOD, **more):
        email = name if "@" in name else name + auth.PW_DOMAIN
        return auth.login({"email": email, "password": password, **more}, path=self.users)

    def request(self, email="a" + auth.PW_DOMAIN, host="honbap.example"):
        def deliver(to, subject, body):
            self.sent.append((to, subject, body))
        return auth.request_reset({"email": email}, host, path=self.users, deliver=deliver)

    def test_not_configured_or_no_host_sends_nothing_but_still_ok(self):
        with mock.patch.dict(os.environ, {"SMTP_USER": "", "SMTP_PASS": ""}):
            self.assertTrue(self.request()["ok"])
        self.assertEqual(self.sent, [])
        self.assertTrue(self.request(host="")["ok"])
        self.assertEqual(self.sent, [])

    def test_same_reply_whether_or_not_the_account_exists(self):
        real = self.request()
        fake = self.request("nobody" + auth.PW_DOMAIN)
        self.assertEqual((real["ok"], real["text"]), (fake["ok"], fake["text"]))
        self.assertEqual(len(self.sent), 1)              # 메일은 실제 계정에만 간다
        self.assertEqual(self.sent[0][0], "a" + auth.PW_DOMAIN)
        self.assertIn("honbap.example", self.sent[0][2])

    def test_bad_email_shape_is_rejected(self):
        self.assertFalse(self.request("a@naver" + ".com")["ok"])
        self.assertEqual(self.sent, [])

    def test_cooldown_stops_repeated_requests(self):
        self.request()
        self.request()
        self.assertEqual(len(self.sent), 1)
        with mock.patch("time.time", return_value=time.time() + auth.RESET_COOLDOWN + 1):
            self.request()
        self.assertEqual(len(self.sent), 2)

    def test_confirm_sets_the_new_password_and_logs_in(self):
        self.request()
        token = self.sent[0][2].split("reset=")[1].split("&")[0].split()[0]
        got = auth.confirm_reset({"email": "a" + auth.PW_DOMAIN, "token": token, "password": "brand-new-pass-1"},
                                 path=self.users)
        self.assertTrue(got["ok"])
        self.assertFalse(self.login()["ok"])                         # 예전 비밀번호는 더 안 됨
        self.assertTrue(self.login(password="brand-new-pass-1")["ok"])

    def test_confirm_fails_on_wrong_or_reused_token(self):
        self.request()
        token = self.sent[0][2].split("reset=")[1].split("&")[0].split()[0]
        self.assertFalse(auth.confirm_reset({"email": "a" + auth.PW_DOMAIN, "token": "wrong", "password": GOOD + "9"},
                                            path=self.users)["ok"])
        good = auth.confirm_reset({"email": "a" + auth.PW_DOMAIN, "token": token, "password": "brand-new-pass-1"},
                                  path=self.users)
        self.assertTrue(good["ok"])
        reused = auth.confirm_reset({"email": "a" + auth.PW_DOMAIN, "token": token, "password": "another-pass-2"},
                                    path=self.users)
        self.assertFalse(reused["ok"])                                # 한 번 쓴 링크는 다시 못 쓴다

    def test_confirm_revokes_older_logins(self):
        with mock.patch.dict(os.environ, {"SESSION_SECRET": "s" * 32}):
            old = self.login()["token"]
            self.request()
            token = self.sent[0][2].split("reset=")[1].split("&")[0].split()[0]
            auth.confirm_reset({"email": "a" + auth.PW_DOMAIN, "token": token, "password": "brand-new-pass-1"},
                               path=self.users)
            self.assertIsNone(auth.email_of({"token": old}))


class AdminGoogleOnlyTest(unittest.TestCase):
    """관리자는 구글 로그인 계정만 (12-01). 비밀번호 가입은 이메일 주인인지 확인하지 못하므로 관리자 이메일로는 만들 수 없고,
    고치기 전에 이미 만들어진 비밀번호 계정이 있어도 관리자로 보지 않는다"""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.users = os.path.join(self.dir, "users.json")
        self.boss = "boss" + auth.PW_DOMAIN
        for patcher in (mock.patch.dict(os.environ, {"ADMIN_EMAILS": self.boss, "SESSION_SECRET": "s" * 32,
                                                     "SMTP_USER": "bot", "SMTP_PASS": "k", "PASSWORD_LOGIN": "1",
                                                     "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""}),
                        mock.patch.object(auth, "PW_ROUNDS", 1000)):
            patcher.start()
            self.addCleanup(patcher.stop)
        auth._sessions.clear()
        self.sent = []

    def login(self, email, password=GOOD, **more):
        def deliver(to, subject, body):
            self.sent.append((to, subject, body))
        with mock.patch.object(auth, "_deliver", deliver):
            return auth.login({"email": email, "password": password, **more}, path=self.users)

    def old_password_account(self, email):
        """고치기 전(코드 확인 없이) 관리자 이메일로 만들어진 비밀번호 계정을 흉내 낸다"""
        salt = "ab" * 16
        auth._pw_put(auth._hash(email + auth.PW), {"salt": salt, "hash": auth._digest(GOOD, salt), "fails": 0, "until": 0},
                     self.users)

    def test_ordinary_email_signs_up_without_any_code(self):
        got = self.login("a" + auth.PW_DOMAIN, signup=True)
        self.assertEqual((got["ok"], got["admin"]), (True, False))
        self.assertEqual(self.sent, [])

    def test_admin_email_cannot_sign_up_with_a_password_at_all(self):
        got = self.login(self.boss, signup=True)
        self.assertFalse(got["ok"])
        self.assertNotIn("admin", got)
        self.assertEqual(self.sent, [])                                   # 확인 메일도 보내지 않는다
        self.assertFalse(self.login(self.boss, signup=True, code="123456")["ok"])
        self.assertNotIn(auth._hash(self.boss + auth.PW), auth.profiles(self.users))

    def test_password_account_made_before_the_fix_is_not_admin(self):
        import quota
        self.old_password_account(self.boss)
        got = self.login(self.boss)                                     # 비밀번호 로그인 자체는 된다 (기능이 켜져 있을 때)
        self.assertEqual((got["ok"], got["admin"]), (True, False))
        token = {"token": got["token"]}
        self.assertFalse(auth.is_admin(token))
        self.assertEqual(auth.me(token)["admin"], False)
        self.assertIsNotNone(quota._info(auth.email_of(token), {"used": {}})["limit"])   # AI 횟수 무제한이 아님
        self.assertFalse(d.members(token)["ok"])                         # 사용자 목록(이메일)을 볼 수 없다
        self.assertFalse(auth.stats(token)["ok"])

    def test_google_admin_is_still_admin(self):
        import quota
        token = {"token": auth._issue(self.boss)}                        # 구글 로그인으로 받은 표
        self.assertTrue(auth.is_admin(token))
        self.assertEqual(auth.me(token), {"ok": True, "email": self.boss, "admin": True})
        self.assertEqual(quota._info(self.boss, {"used": {}}), {"limit": None, "left": None})
        self.assertTrue(d.members(token)["ok"])


class PasswordOffTest(unittest.TestCase):
    """기본(PASSWORD_LOGIN 없음)은 비밀번호 가입·로그인·재설정이 꺼져 있다 (12-01 팀 결정: 구글 로그인 하나로)"""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.users = os.path.join(folder.name, "users.json")
        env = {"ADMIN_EMAILS": "boss" + auth.PW_DOMAIN, "SESSION_SECRET": "s" * 32, "SMTP_USER": "bot", "SMTP_PASS": "k",
               "GOOGLE_CLIENT_ID": "cid", "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": "", "PASSWORD_LOGIN": ""}
        for patcher in (mock.patch.dict(os.environ, env), mock.patch.object(auth, "PW_ROUNDS", 1000)):
            patcher.start()
            self.addCleanup(patcher.stop)
        auth._sessions.clear()

    def pw(self, **body):
        return auth.login({"email": "a" + auth.PW_DOMAIN, "password": GOOD, **body}, path=self.users)

    def test_screen_does_not_offer_the_password_form(self):
        cfg = auth.config(local=False)
        self.assertEqual((cfg["password"], cfg["reset"]), (False, False))

    def test_signup_and_login_are_refused(self):
        for body in ({"signup": True}, {}):
            got = self.pw(**body)
            self.assertEqual((got["ok"], got.get("code")), (False, "password_off"), body)
        self.assertEqual(auth.profiles(self.users), {})

    def test_reset_is_refused(self):
        self.assertEqual(auth.request_reset({"email": "a" + auth.PW_DOMAIN}, "honbap.example", path=self.users)["code"],
                         "password_off")
        self.assertEqual(auth.confirm_reset({"email": "a" + auth.PW_DOMAIN, "token": "t", "password": GOOD},
                                            path=self.users)["code"], "password_off")

    def test_tokens_from_before_stop_working(self):
        with mock.patch.dict(os.environ, {"PASSWORD_LOGIN": "1"}):
            token = {"token": self.pw(signup=True)["token"]}
            self.assertIsNotNone(auth.email_of(token))
        self.assertIsNone(auth.email_of(token))                          # 끈 뒤에는 이미 받은 표도 못 씀
        self.assertFalse(auth.me(token)["ok"])

    def test_google_login_is_untouched(self):
        token = {"token": auth._issue("b@example.com")}
        self.assertEqual(auth.email_of(token), "b@example.com")
        self.assertTrue(auth.me(token)["ok"])


if __name__ == "__main__":
    unittest.main()
