"""가게 사진 동의·확인·내리기 시험 (인터넷 없이): python test_store_photos.py"""
import base64
import os
import tempfile
import unittest
from unittest import mock

import auth
import diaries as d
import store_photos as s

JPG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * 100).decode()


class StorePhotoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.users = os.path.join(self.dir, "users.json")
        patcher = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss@example.com", "SESSION_SECRET": "",
                                               "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""})
        patcher.start()
        self.addCleanup(patcher.stop)
        auth._sessions.clear()
        auth._sessions.update(a="a@example.com", b="b@example.com", boss="boss@example.com")
        self.url = d.upload({"token": "a", "data": JPG}, self.dir)["url"]

    def post(self, mod=1, **more):
        return {"id": "p1", "rid": 7, "rate": 5, "ts": 1, "mod": mod, "text": "국물이 진해서 정말 맛있게 먹었어요",
                "imgs": [self.url], "storeOk": True, **more}

    def save(self, post, **body):
        d.save({"token": "a", "doc": {"posts": [post] if post else []}, **body}, self.dir)

    def admin(self, **body):
        return s.handle({"token": "boss", **body}, self.dir)

    def shown(self):
        return d.load({"token": "b"}, self.dir, self.users)["storePhotos"]

    def approve(self):
        self.save(self.post())
        key = self.admin()["items"][0]["key"]
        self.assertEqual(self.shown(), {})                       # 확인 전에는 보이지 않는다
        self.admin(key=key, action="approve")
        self.assertEqual(self.shown(), {"7": [self.url]})
        return key

    def test_nothing_without_consent(self):
        self.save(self.post(storeOk=False))
        self.assertEqual(self.admin()["items"], [])
        self.save(self.post(2, vis="friends"))
        self.assertEqual(self.admin()["items"], [])

    def test_only_admin_decides(self):
        self.save(self.post())
        self.assertFalse(s.handle({"token": "a"}, self.dir)["ok"])
        self.assertFalse(self.admin(key="7:none.jpg", action="approve")["ok"])

    def test_withdrawing_consent_takes_it_down(self):
        self.approve()
        self.save(self.post(2, storeOk=False))
        self.assertEqual(self.shown(), {})

    def test_deleting_the_diary_takes_it_down(self):
        self.approve()
        self.save(None, gone=["p1"])
        self.assertEqual(self.shown(), {})

    def test_making_it_private_takes_it_down(self):
        self.approve()
        d.save_private({"token": "a", "posts": [self.post(2)]}, self.dir)
        self.assertEqual((self.shown(), self.admin()["items"]), ({}, []))

    def test_leaving_takes_it_down(self):
        self.approve()
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        self.assertEqual(self.shown(), {})

    def test_reject_and_unpublish(self):
        key = self.approve()
        self.admin(key=key, action="reject")
        self.assertEqual(self.shown(), {})
        self.assertEqual(self.admin()["items"][0]["status"], "no")


if __name__ == "__main__":
    unittest.main()
