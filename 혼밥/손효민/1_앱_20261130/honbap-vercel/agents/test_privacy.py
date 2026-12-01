"""나만 보기·두 기기 저장·사진 삭제·로그아웃·탈퇴·추천 로그인 시험 (인터넷 없이): python test_privacy.py"""
import base64
import json
import os
import tempfile
import unittest
import urllib.parse
from unittest import mock

import auth
import diaries as d
import phone_app
import store

JPG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * 100).decode()


class Local(unittest.TestCase):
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
        self.a, self.b = d.uid_of("a@example.com"), d.uid_of("b@example.com")

    def upload(self, token="a", **more):
        return d.upload({"token": token, "data": JPG, **more}, self.dir)["url"]

    def post(self, pid, url, mod=1, **more):
        return {"id": pid, "rid": 7, "rate": 4, "ts": mod, "mod": mod, "text": "국물이 진해서 정말 맛있게 먹었어요",
                "imgs": [url], "points": ["🪑 1인석 있음"], **more}

    def save(self, posts, token="a", **body):
        return d.save({"token": token, "doc": {"nick": token, "posts": posts}, **body}, self.dir)

    def private(self, posts, token="a", **body):
        return d.save_private({"token": token, "posts": posts, **body}, self.dir)

    def load(self, token="a"):
        return d.load({"token": token}, self.dir, self.users)

    def ids(self, token="a"):
        got = self.load(token)
        mine = got["users"].get(got["me"], {})
        return [p["id"] for p in mine.get("posts", [])], [p["id"] for p in got["private"]]

    def public_file(self, name):
        return os.path.exists(os.path.join(self.dir, "photos", name))

    def test_two_devices_do_not_erase_each_other(self):
        url = self.upload()
        self.save([self.post("phone", url)])
        self.save([self.post("laptop", url, 2)])          # 다른 기기는 phone을 모른다
        self.assertEqual(self.ids()[0], ["phone", "laptop"])
        self.save([self.post("laptop", url, 2)], gone=["phone"])
        self.save([self.post("phone", url)])              # 옛 기기가 지운 일기를 다시 보내도
        self.assertEqual(self.ids()[0], ["laptop"])

    def test_old_device_cannot_republish_a_private_diary(self):
        url = self.upload()
        self.save([self.post("p1", url, 1)])
        self.private([self.post("p1", url, 5)])
        self.save([self.post("p1", url, 1)])              # 옛 기기의 공개판
        self.assertEqual(self.ids(), ([], ["p1"]))
        self.assertEqual(self.ids("b")[0], [])

    def test_private_photo_is_only_reachable_through_the_signed_address(self):
        url = self.upload(private=True)
        self.assertTrue(url.startswith("/api/pphoto/"))
        name = url.split("/")[3]
        self.assertFalse(self.public_file(name))
        self.assertIsNone(d.photo("/photos/" + name, self.dir))
        self.private([self.post("s", url, use=True)])
        shown = self.load()["private"][0]["imgs"][0]
        self.assertEqual(d.private_photo(shown, self.dir)[1], "image/jpeg")
        self.assertIsNone(d.private_photo(shown[:-1] + ("0" if shown[-1] != "0" else "1"), self.dir))
        self.assertIsNone(d.private_photo(f"/api/pphoto/{name}/1/{'0' * 32}", self.dir))
        other = str(self.load("b"))
        self.assertNotIn(name, other)
        self.assertNotIn("국물이", other)

    def test_changing_visibility_moves_the_photo(self):
        url = self.upload()
        name = url.rsplit("/", 1)[-1]
        self.save([self.post("p1", url, 1)])
        self.private([self.post("p1", url, 2)])
        self.assertFalse(self.public_file(name))
        shown = self.load()["private"][0]["imgs"][0]
        self.assertTrue(d.private_photo(shown, self.dir))
        self.save([self.post("p1", shown, 3)])
        self.assertTrue(self.public_file(name))
        self.assertIsNone(d.private_photo(shown, self.dir))
        self.assertEqual(self.load("b")["users"][d.public_id(self.a)]["posts"][0]["imgs"], [url])

    def test_only_rating_and_tags_of_private_diaries_are_pooled_after_the_notice(self):
        self.private([self.post("new", self.upload(private=True), use=True),
                      {**self.post("old", self.upload(private=True), 2), "rid": 9}])
        pooled = self.load("b")["anon"]
        self.assertEqual(pooled, {"7": {"n": 1, "sum": 4, "tags": {"🪑 1인석 있음": 1}}})
        self.assertEqual(d.seat_stores(self.dir), {7})

    def test_deleting_a_diary_deletes_its_photos(self):
        url, hidden = self.upload(), self.upload(private=True)
        self.save([self.post("p1", url)])
        self.private([self.post("s1", hidden)])
        self.save([], gone=["p1"])
        self.assertFalse(self.public_file(url.rsplit("/", 1)[-1]))
        self.private([], gone=["s1"])
        self.assertIsNone(d.private_photo(hidden, self.dir))

    def test_someone_else_cannot_hide_or_delete_my_photo(self):
        url = self.upload()
        self.save([self.post("p1", url)])
        self.private([self.post("x", url)], token="b")
        self.private([], token="b", gone=["x"])
        self.assertTrue(self.public_file(url.rsplit("/", 1)[-1]))

    def test_admin_removal_stays_removed(self):
        url = self.upload()
        self.save([self.post("p1", url)])
        d.remove({"token": "boss", "uid": d.public_id(self.a), "id": "p1"}, self.dir)
        self.save([self.post("p1", url)])
        self.assertEqual(self.ids()[0], [])

    def test_account_numbers_shown_to_others_are_not_made_from_email_alone(self):
        self.save([self.post("p1", self.upload())])
        d.save({"token": "b", "doc": {"friends": [d.public_id(self.a)], "likes": [d.public_id(self.a) + ":p1"]}},
               self.dir)
        seen = self.load("b")
        self.assertNotIn(self.a, json.dumps(seen["users"]))
        mine = seen["users"][seen["me"]]
        self.assertEqual((mine["friends"], mine["likes"]), ([d.public_id(self.a)], [d.public_id(self.a) + ":p1"]))
        with open(os.path.join(self.dir, "diaries.json"), encoding="utf-8") as file:
            self.assertEqual(json.load(file)[self.b]["friends"], [self.a])

    def test_withdraw_removes_everything_and_ends_the_login(self):
        url = self.upload()
        self.save([self.post("p1", url)])
        self.assertFalse(d.withdraw({"token": "a"}, self.dir, self.users)["ok"])
        self.assertTrue(d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)["ok"])
        self.assertIsNone(auth.email_of({"token": "a"}))
        self.assertFalse(self.public_file(url.rsplit("/", 1)[-1]))
        self.assertNotIn(self.a, d._read(self.dir))

    def test_recommend_needs_a_login(self):
        with mock.patch.object(phone_app, "recommend", return_value={"ok": True}):
            self.assertFalse(phone_app.recommend_signed({})["ok"])
            self.assertTrue(phone_app.recommend_signed({"token": "a"})["ok"])


class Cloud(unittest.TestCase):
    """배포처럼: 서명한 로그인 표 + 가짜 Supabase"""
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"SUPABASE_URL": "https://x.supabase.co",
                                               "SUPABASE_SERVICE_KEY": "sb_secret_test", "SESSION_SECRET": "s" * 32})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.rows, self.photos = {}, {}
        sender = mock.patch.object(store, "_send", self.send)
        sender.start()
        self.addCleanup(sender.stop)

    def send(self, request):
        parts = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        method = request.get_method()
        if parts.path.startswith("/storage/"):
            name = parts.path.rsplit("/", 1)[-1]
            if method == "POST":
                self.photos[name] = request.data
            elif method == "DELETE":
                self.photos.pop(name, None)
            else:
                return self.photos[name]
            return b"{}"
        if method == "POST":
            for row in json.loads(request.data):
                self.rows[row["key"]] = row["value"]
            return b""
        want = query["key"]
        found = [k for k in self.rows if (k == want[3:] if want.startswith("eq.") else
                                          k.startswith(want[5:].rstrip("*")))]
        if method == "DELETE":
            for k in found:
                del self.rows[k]
            return b""
        return json.dumps([{"key": k, "value": self.rows[k]} for k in sorted(found)]).encode()

    def test_logout_ends_only_that_login_and_withdraw_ends_all(self):
        one, two = auth._issue("a@example.com"), auth._issue("a@example.com")
        auth.logout({"token": one})
        self.assertIsNone(auth.email_of({"token": one}))
        self.assertEqual(auth.email_of({"token": two}), "a@example.com")
        self.assertTrue(d.withdraw({"token": two, "confirm": True})["ok"])
        self.assertIsNone(auth.email_of({"token": two}))

    def test_photos_move_and_vanish_in_the_store(self):
        token = auth._issue("a@example.com")
        url = d.upload({"token": token, "data": JPG})["url"]
        name = url.rsplit("/", 1)[-1]
        post = {"id": "p1", "rid": 1, "rate": 5, "ts": 1, "mod": 1, "text": "국물이 진해서 정말 맛있게 먹었어요", "imgs": [url]}
        d.save({"token": token, "doc": {"posts": [post]}})
        d.save_private({"token": token, "posts": [{**post, "mod": 2}]})
        self.assertEqual((name in self.photos, "pphoto:" + name in self.rows), (False, True))
        d.save_private({"token": token, "posts": [], "gone": ["p1"]})
        self.assertNotIn("pphoto:" + name, self.rows)


if __name__ == "__main__":
    unittest.main()
