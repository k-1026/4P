"""혼밥일기 서버 저장 시험 (인터넷 없이): python test_diaries.py"""
import base64
import os
import tempfile
import unittest
from unittest import mock

import auth
import diaries as d

JPG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * 100).decode()


class DiaryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        patcher = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss@example.com"})
        patcher.start()
        self.addCleanup(patcher.stop)
        auth._sessions.clear()
        auth._sessions.update(a="a@example.com", b="b@example.com", boss="boss@example.com",
                              g="x" + auth.GUEST)
        self.uid = {t: d.uid_of(auth._sessions[t]) for t in auth._sessions}
        self.url = d.upload({"token": "a", "data": JPG}, self.dir)["url"]

    def post(self, pid, vis="all", **more):
        return {"id": pid, "rid": 1333, "rate": 5, "ts": 1, "text": "국물이 진해서 정말 맛있게 먹었어요",
                "imgs": [self.url], "vis": vis, **more}

    def save(self, token, **doc):
        return d.save({"token": token, "doc": {"nick": token, **doc}}, self.dir)

    def posts_seen(self, token, author="a"):
        users = d.load({"token": token}, self.dir)["users"]
        return [p["id"] for p in users.get(d.public_id(self.uid[author]), {}).get("posts", [])]

    def test_everyone_sees_public_only_friends_see_friend_posts(self):
        self.save("a", posts=[self.post("p1"), self.post("p2", "friends")])
        d.save_private({"token": "a", "posts": [self.post("p3")]}, self.dir)
        self.assertEqual(self.posts_seen("b"), ["p1"])
        self.assertEqual(self.posts_seen("g"), ["p1"])
        self.save("a", posts=[self.post("p1"), self.post("p2", "friends")], friends=[self.uid["b"]])
        self.assertEqual(self.posts_seen("b"), ["p1", "p2"])
        mine = d.load({"token": "a"}, self.dir)
        self.assertEqual([p["id"] for p in mine["private"]], ["p3"])
        self.assertNotIn("'p3'", str(d.load({"token": "boss"}, self.dir)))
        with open(os.path.join(self.dir, "diaries.json"), encoding="utf-8") as file:
            self.assertNotIn("example.com", file.read())

    def test_comments_on_hidden_posts_stay_hidden(self):
        self.save("a", posts=[self.post("p2", "friends")], comments=[
            {"id": "c", "post": f"{self.uid['a']}:p2", "text": "비밀 댓글", "ts": 1}])
        self.assertNotIn("비밀 댓글", str(d.load({"token": "b"}, self.dir)))

    def test_bad_posts_are_dropped_and_guests_cannot_write(self):
        self.save("a", posts=[self.post("short", text="짧음"), self.post("nophoto", imgs=[]),
                              self.post("outside", imgs=["https://evil.example/x.jpg"]), self.post("ok")])
        self.assertEqual(self.posts_seen("a"), ["ok"])
        self.assertFalse(self.save("g", posts=[self.post("g1")])["ok"])
        self.assertFalse(d.upload({"token": "g", "data": JPG}, self.dir)["ok"])
        self.assertFalse(d.load({"token": "nobody"}, self.dir)["ok"])

    def test_only_admin_removes_others(self):
        self.save("a", posts=[self.post("p1")])
        body = {"uid": self.uid["a"], "id": "p1"}
        self.assertFalse(d.remove({"token": "b", **body}, self.dir)["ok"])
        self.assertTrue(d.remove({"token": "boss", **body}, self.dir)["ok"])
        self.assertEqual(self.posts_seen("b"), [])

    def test_photos_only_images_and_safe_names(self):
        self.assertFalse(d.upload({"token": "a", "data": "data:image/jpeg;base64,PHN2Zz4="}, self.dir)["ok"])
        self.assertEqual(d.photo(self.url, self.dir)[1], "image/jpeg")
        for bad in ("/photos/../diaries.json", "/photos/..%2f.env", "/photos/x.jpg"):
            self.assertIsNone(d.photo(bad, self.dir), bad)


if __name__ == "__main__":
    unittest.main()
