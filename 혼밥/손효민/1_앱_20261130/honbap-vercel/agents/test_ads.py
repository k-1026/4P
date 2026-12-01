"""로그인·관리자·광고 시험 (인터넷 없이): python test_ads.py"""
import os
import tempfile
import unittest
from unittest import mock

import ads
import auth
import diaries

ENV = {"ADMIN_EMAILS": "boss@example.com", "GOOGLE_CLIENT_ID": ""}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.users = os.path.join(folder.name, "users.json")
        self.ads = os.path.join(folder.name, "ads.json")
        patcher = mock.patch.dict(os.environ, ENV)
        patcher.start()
        self.addCleanup(patcher.stop)
        auth._sessions.clear()

    def login(self, email, **kw):
        return auth.login({"email": email}, local=True, path=self.users, **kw)


class LoginTest(Base):
    def test_admin_by_email_and_user_count(self):
        boss, a = self.login("Boss@example.com"), self.login("a@example.com")
        self.login("a@example.com")
        self.login("b@example.com")
        self.assertEqual((boss["admin"], a["admin"]), (True, False))
        self.assertEqual(auth.stats({"token": boss["token"]}, path=self.users), {"ok": True, "users": 2})
        self.assertFalse(auth.stats({"token": a["token"]}, path=self.users)["ok"])
        with open(self.users, encoding="utf-8") as file:
            self.assertNotIn("example.com", file.read())

    def test_member_list_is_for_admin_only(self):
        boss, a = self.login("boss@example.com"), self.login("a@example.com")
        folder = os.path.dirname(self.users)
        got = diaries.members({"token": boss["token"]}, folder=folder, path=self.users)
        self.assertEqual([m["email"] for m in got["members"]], ["a@example.com"])
        self.assertFalse(diaries.members({"token": a["token"]}, folder=folder, path=self.users)["ok"])

    def test_records_stay_and_add_up(self):
        boss = self.login("boss@example.com")
        with open(self.users, "w", encoding="utf-8") as file:     # 예전에 해시만 남긴 계정
            file.write('["%s"]' % auth._hash("old@example.com"))
        folder = os.path.dirname(self.users)
        ask = lambda: diaries.members({"token": boss["token"]}, folder=folder, path=self.users)["members"]
        self.assertEqual([(m["email"], m["count"]) for m in ask()], [("", 0)])
        self.login("a@example.com")
        self.login("a@example.com")
        self.login("b@example.com")
        got = {m["email"]: m["count"] for m in ask()}
        self.assertEqual(got, {"a@example.com": 2, "b@example.com": 1, "": 0})

    def test_total_users_in_diary_load(self):
        boss = self.login("boss@example.com")
        self.login("a@example.com")
        self.login("b@example.com")
        got = diaries.load({"token": boss["token"]}, folder=os.path.dirname(self.users), path=self.users)
        self.assertEqual(got["total"], 2)

    def test_typed_email_only_on_this_pc(self):
        self.assertFalse(auth.login({"email": "boss@example.com"}, local=False, path=self.users)["ok"])
        self.assertFalse(self.login("not-an-email")["ok"])

    def test_google_mode_ignores_typed_email(self):
        good = {"aud": "cid", "iss": "accounts.google.com", "email_verified": "true", "email": "boss@example.com"}
        with mock.patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "cid"}):
            self.assertFalse(auth.login({"email": "boss@example.com"}, local=True, path=self.users,
                                        fetch=lambda c: {})["ok"])
            self.assertTrue(auth.login({"credential": "x"}, path=self.users, fetch=lambda c: good)["admin"])
            self.assertFalse(auth.login({"credential": "x"}, path=self.users,
                                        fetch=lambda c: {**good, "aud": "other"})["ok"])

    def test_guest_only_when_allowed_and_never_admin(self):
        self.assertFalse(auth.login({"guest": True}, path=self.users)["ok"])
        with mock.patch.dict(os.environ, {"ALLOW_GUEST": "1", "ADMIN_EMAILS": "boss@example.com"}):
            self.assertTrue(auth.config(False)["guest"])
            self.assertFalse(auth.config(True)["guest"])
            guest = auth.login({"guest": True}, path=self.users)
            self.assertEqual((guest["ok"], guest["admin"]), (True, False))
            self.assertFalse(auth.is_admin({"token": guest["token"]}))
            self.assertFalse(auth.login({"email": "boss@example.com"}, local=False, path=self.users)["ok"])
        self.assertFalse(os.path.exists(self.users))

    def test_logout(self):
        token = self.login("boss@example.com")["token"]
        auth.logout({"token": token})
        self.assertFalse(auth.me({"token": token})["ok"])


class AdsTest(Base):
    def test_only_admin_changes_ads_and_banners(self):
        user = self.login("a@example.com")["token"]
        boss = self.login("boss@example.com")["token"]
        self.assertFalse(ads.handle({"token": user, "id": 1, "on": True}, self.ads)["ok"])
        self.assertFalse(ads.handle({"id": 1, "on": True}, self.ads)["ok"])
        ads.handle({"token": boss, "id": 3, "on": True}, self.ads)
        ads.handle({"token": boss, "banners": [{"text": "행사", "link": "https://a.example"},
                                               {"text": "나쁜 링크", "link": "javascript:alert(1)"},
                                               {"text": " "}]}, self.ads)
        web = {"app": True, "web": "", "webAfter": 4, "webSize": "wide"}
        self.assertEqual(ads.load(self.ads), {"ads": [3], "banners": [
            {"text": "행사", "link": "https://a.example", "sub": "", "emoji": "", "bg": "", "fg": "", "img": "", **web},
            {"text": "나쁜 링크", "link": "", "sub": "", "emoji": "", "bg": "", "fg": "", "img": "", **web}]})
        self.assertEqual(ads.handle({"token": boss, "id": 3, "on": False}, self.ads)["ads"], [])


if __name__ == "__main__":
    unittest.main()
