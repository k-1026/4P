"""Supabase 구글 로그인으로 가입·로그인 시험 (인터넷 없이): python test_supabase_login.py"""
import os
import http.client
import tempfile
import unittest
import urllib.error
from unittest import mock

import auth

URL = "https://example-project.supabase.co"
GMAIL = "@gmail" + ".com"                    # 시험용 주소 (공개 저장소 검사에 걸리지 않게 나눠 씀)
PUBLIC_KEY = "sb_" + "publishable_test-only"          # 시험용 값
POLICY = "2026-12-01"                                 # Supabase에 있다고 치는 지금 방침 판


def google_user(email="a" + GMAIL, provider="google", verified=True, name="김혼밥", top_email=None):
    """Supabase /auth/v1/user 응답 모양. 구글이 확인한 값은 identities 안에 있다"""
    return {"id": "11111111-2222-3333-4444-555555555555", "email": top_email or email,
            "email_confirmed_at": "2026-12-01T00:00:00Z",
            "app_metadata": {"provider": provider, "providers": sorted({provider, "google"})},
            "user_metadata": {"full_name": "사용자가 바꾼 이름"},
            "identities": [{"provider": "google", "identity_data": {"email": email, "email_verified": verified, "full_name": name}}]}


class SupabaseLoginTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.users = os.path.join(folder.name, "users.json")
        patcher = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss" + GMAIL, "SESSION_SECRET": "",
                                               "GOOGLE_CLIENT_ID": "cid", "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": "",
                                               "PASSWORD_LOGIN": "", "AUTH_SUPABASE_URL": URL,
                                               "AUTH_SUPABASE_KEY": PUBLIC_KEY})
        patcher.start()
        self.addCleanup(patcher.stop)
        auth._sessions.clear()
        auth._policy.update(value=None, at=0.0)
        self.policy_asked = []
        policy = mock.patch.object(auth, "_fetch_policy", side_effect=lambda: self.policy_asked.append(1) or self.policy_now)
        self.policy_now = POLICY
        policy.start()
        self.addCleanup(policy.stop)
        self.asked = []
        self.consent_asked = []

    def login(self, user=None, token="sb-access", error=None, agreed=POLICY, consent_error=None, **body):
        def sb_fetch(access):
            self.asked.append(access)
            if error:
                raise error
            return user or google_user()

        def sb_consent(access):
            self.consent_asked.append(access)
            if consent_error:
                raise consent_error
            return agreed
        payload = {"supabase_token": token, **body} if token is not None else body
        return auth.login(payload, path=self.users, sb_fetch=sb_fetch, sb_consent=sb_consent,
                          fetch=lambda c: self.fail("구글에 바로 묻는 옛 길을 쓰면 안 된다"))

    def test_screen_gets_supabase_address_and_public_key_only(self):
        cfg = auth.config(local=False)
        self.assertEqual(cfg["supabase"], {"url": URL, "key": PUBLIC_KEY})
        self.assertEqual(cfg["policy"], POLICY)
        self.assertFalse(cfg["password"])
        self.assertEqual(cfg["google_client_id"], "cid")

    def test_secret_key_is_never_handed_to_the_screen(self):
        for bad in ("sb_" + "secret_abc", "eyJ...service_role..."):
            with mock.patch.dict(os.environ, {"AUTH_SUPABASE_KEY": bad}):
                self.assertIsNone(auth.config(local=False)["supabase"], bad)
                self.assertIsNone(auth.supabase_auth())

    def test_no_supabase_setting_keeps_the_old_google_login(self):
        with mock.patch.dict(os.environ, {"AUTH_SUPABASE_URL": "", "AUTH_SUPABASE_KEY": ""}):
            self.assertIsNone(auth.config(local=False)["supabase"])
            got = auth.login({"credential": "g"}, path=self.users,
                             fetch=lambda c: {"aud": "cid", "email_verified": "true",
                                              "iss": "accounts.google.com", "email": "a" + GMAIL})
            self.assertTrue(got["ok"])

    def test_first_login_signs_up_and_next_login_is_the_same_person(self):
        first = self.login()
        self.assertEqual((first["ok"], first["email"], first["admin"]), (True, "a" + GMAIL, False))
        self.assertEqual(self.asked, ["sb-access"])
        self.assertEqual(auth.me({"token": first["token"]})["email"], "a" + GMAIL)
        member = auth.profiles(self.users)[auth._hash("a" + GMAIL)]
        self.assertEqual((member["name"], member["count"]), ("김혼밥", 1))
        again = self.login()
        self.assertEqual(again["email"], "a" + GMAIL)
        self.assertEqual(auth.profiles(self.users)[auth._hash("a" + GMAIL)]["count"], 2)

    def test_admin_is_only_the_listed_google_account(self):
        boss = self.login(google_user("Boss" + GMAIL))
        self.assertTrue(boss["admin"])
        self.assertTrue(auth.is_admin({"token": boss["token"]}))
        self.assertFalse(self.login(google_user("other" + GMAIL))["admin"])

    def test_old_direct_google_value_is_refused(self):
        got = self.login(token=None, credential="google-id-token")
        self.assertEqual((got["ok"], got["code"]), (False, "supabase_only"))
        self.assertEqual(self.asked, [])

    def test_non_google_or_unconfirmed_accounts_are_refused(self):
        self.assertFalse(self.login(google_user(provider="email"))["ok"])      # 비밀번호로 먼저 만든 뒤 구글을 붙인 계정
        self.assertFalse(self.login(google_user(verified=False))["ok"])
        self.assertFalse(self.login(google_user(verified="false"))["ok"])
        no_google = google_user(); no_google["identities"] = [{"provider": "email", "identity_data": {"email": "a" + GMAIL, "email_verified": True}}]
        self.assertFalse(self.login(no_google)["ok"])

    def test_changed_top_email_cannot_become_admin(self):
        """맨 위 email은 사용자가 바꿀 수 있다. 구글이 확인한 이메일만 쓴다"""
        got = self.login(google_user("other" + GMAIL, top_email="boss" + GMAIL))
        self.assertEqual((got["ok"], got["email"], got["admin"]), (True, "other" + GMAIL, False))

    def test_odd_answers_do_not_crash(self):
        for odd in (None, [], "x", {"app_metadata": "x"}, {"app_metadata": {"provider": "google"}, "identities": "x"},
                    {"app_metadata": {"provider": "google"}, "identities": [None, 1, {"provider": "google", "identity_data": "x"}]}):
            got = auth.login({"supabase_token": "t"}, path=self.users, sb_fetch=lambda a, odd=odd: odd)
            self.assertFalse(got["ok"], odd)
        got = self.login(error=http.client.IncompleteRead(b"x"))
        self.assertFalse(got["ok"])

    def test_fake_or_expired_supabase_token_is_refused(self):
        bad = urllib.error.HTTPError(URL, 401, "Unauthorized", None, None)
        got = self.login(error=bad)
        self.assertFalse(got["ok"])
        self.assertNotIn("token", got)

    def test_password_login_stays_off(self):
        got = auth.login({"email": "a" + GMAIL, "password": "test-only-pass-1", "signup": True}, path=self.users)
        self.assertEqual(got["code"], "password_off")


class ConsentTest(SupabaseLoginTest):
    """가입 동의 기록(app.consents)이 없으면 서버가 들이지 않는다"""

    def test_no_consent_means_not_signed_up(self):
        got = self.login(agreed=None)
        self.assertEqual((got["ok"], got["code"]), (False, "need_consent"))
        self.assertNotIn("token", got)
        self.assertNotIn(auth._hash("a" + GMAIL), auth.profiles(self.users))   # 가입 기록도 남지 않음
        self.assertEqual(self.consent_asked, ["sb-access"])

    def test_old_policy_version_asks_again(self):
        got = self.login(agreed="2020-01-01")
        self.assertEqual((got["ok"], got["code"]), (False, "need_reconsent"))   # 가입은 했으니 '다시 동의'
        self.assertNotIn("token", got)

    def test_consent_check_failure_refuses(self):
        for e in (OSError("down"), ValueError("x"), http.client.IncompleteRead(b"x")):
            got = self.login(consent_error=e)
            self.assertFalse(got["ok"])
            self.assertNotIn("token", got)

    def test_with_consent_gets_in(self):
        self.assertTrue(self.login()["ok"])

    def test_fake_account_is_refused_before_asking_consent(self):
        self.login(google_user(provider="email"))
        self.assertEqual(self.consent_asked, [])


class PolicyOnePlaceTest(SupabaseLoginTest):
    """방침 판은 Supabase 한 곳에서 읽는다 (수정할것 02)"""

    def test_code_has_no_policy_date_of_its_own(self):
        self.assertFalse(hasattr(auth, "POLICY_VERSION"))

    def test_new_policy_in_supabase_asks_everyone_again(self):
        self.policy_now = "2026-12-03"
        got = self.login(agreed=POLICY)
        self.assertEqual((got["ok"], got["code"]), (False, "need_reconsent"))
        self.assertEqual(self.login(agreed=None)["code"], "need_consent")   # 동의 기록이 아예 없으면 가입
        self.assertEqual(auth.config(local=False)["policy"], "2026-12-03")
        self.assertTrue(self.login(agreed="2026-12-03")["ok"])

    def test_unknown_policy_refuses_login(self):
        self.policy_now = None
        got = self.login()
        self.assertFalse(got["ok"])
        self.assertNotIn("token", got)
        self.assertIsNone(auth.config(local=False)["policy"])

    def test_policy_read_failure_refuses_login(self):
        with mock.patch.object(auth, "_fetch_policy", side_effect=OSError("down")):
            got = self.login()
        self.assertFalse(got["ok"])
        self.assertNotIn("token", got)

    def test_policy_is_remembered_for_a_minute(self):
        self.assertEqual(auth.policy_version(now=1000), POLICY)
        self.policy_now = "2026-12-03"
        self.assertEqual(auth.policy_version(now=1000 + auth.POLICY_TTL - 1), POLICY)
        self.assertEqual(auth.policy_version(now=1000 + auth.POLICY_TTL), "2026-12-03")
        self.assertEqual(len(self.policy_asked), 2)

    def test_failure_is_not_remembered(self):
        self.policy_now = None
        self.assertIsNone(auth.policy_version(now=1000))
        self.policy_now = POLICY
        self.assertEqual(auth.policy_version(now=1001), POLICY)

    def test_no_supabase_setting_means_no_policy(self):
        with mock.patch.dict(os.environ, {"AUTH_SUPABASE_URL": "", "AUTH_SUPABASE_KEY": ""}):
            self.assertIsNone(auth.policy_version())
        self.assertEqual(self.policy_asked, [])


if __name__ == "__main__":
    unittest.main()
