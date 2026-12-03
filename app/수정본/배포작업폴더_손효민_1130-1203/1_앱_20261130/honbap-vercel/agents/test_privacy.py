"""나만 보기·두 기기 저장·사진 삭제·로그아웃·탈퇴·추천 로그인 시험 (인터넷 없이): python test_privacy.py"""
import base64
import json
import io
import os
import tempfile
import time
import unittest
import urllib.error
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
        self.assertEqual(d.seat_stores(self.dir), set())                  # 12-03: 1명만으로는 1인석을 인정하지 않는다
        self.save([self.post("b1", self.upload("b"), 1)], token="b")       # 다른 사람이 같은 가게에 1인석
        self.assertEqual(d.seat_stores(self.dir), {7})                    # 모아 쓰는 나만 보기 1명 + 공개 1명 = 2명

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

    def test_admin_can_remove_a_test_account_but_not_an_admin(self):
        url = self.upload()
        self.save([self.post("p1", url)])
        self.assertFalse(d.remove_account({"token": "a", "email": "b@example.com", "confirm": True}, self.dir, self.users)["ok"])
        self.assertFalse(d.remove_account({"token": "boss", "email": "boss@example.com", "confirm": True}, self.dir, self.users)["ok"])
        self.assertFalse(d.remove_account({"token": "boss", "email": "a@example.com"}, self.dir, self.users)["ok"])
        self.assertFalse(d.remove_account({"token": "boss", "email": "nobody@example.com", "confirm": True}, self.dir, self.users)["ok"])
        got = d.remove_account({"token": "boss", "email": "a@example.com", "confirm": True}, self.dir, self.users)
        self.assertTrue(got["ok"])
        self.assertIsNone(auth.email_of({"token": "a"}))
        self.assertNotIn(self.a, d._read(self.dir))
        self.assertFalse(self.public_file(url.rsplit("/", 1)[-1]))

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


class WithdrawMissingPhotoTest(Cloud):
    def save_with_photo(self, email="a@example.com"):
        token = auth._issue(email)
        url = d.upload({"token": token, "data": JPG})["url"]
        d.save({"token": token, "doc": {"posts": [{"id": "p1", "rid": 1, "rate": 5, "ts": 1, "mod": 1,
                                                   "text": "국물이 진해서 정말 맛있게 먹었어요", "imgs": [url]}]}})
        return token

    def fail(self, code, text):
        def delete_photo(name, send=None):
            raise urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(text.encode()))
        return mock.patch.object(store, "delete_photo", delete_photo)

    def test_photo_already_missing_in_the_store_does_not_block_withdraw(self):
        cases = (("a@example.com", 404, ""),
                 ("b@example.com", 400, '{"statusCode":"404","error":"not_found","message":"Object not found"}'))
        for email, code, text in cases:
            token = self.save_with_photo(email)
            with self.fail(code, text):
                self.assertTrue(d.withdraw({"token": token, "confirm": True})["ok"], code)
            self.assertNotIn("diary:" + d.uid_of(email), self.rows)

    def test_real_store_failure_still_stops_withdraw(self):
        token = self.save_with_photo()
        with self.fail(500, "server error"):
            got = d.withdraw({"token": token, "confirm": True})
        self.assertFalse(got["ok"])
        self.assertIn("사진을 지우지 못했어요", got["text"])
        self.assertIn(f"dpost:{d.uid_of('a@example.com')}:p1", self.rows)


class PerPostStorageTest(Cloud):
    """2026-12-01: 일기를 계정마다 한 묶음이 아니라 한 편씩 따로 저장한다"""
    def post(self, pid, ts, **more):
        url = d.upload({"token": auth._issue("a@example.com"), "data": JPG})["url"]
        return {"id": pid, "rid": 1, "rate": 5, "ts": ts, "mod": ts, "text": "국물이 진해서 정말 맛있게 먹었어요",
                "imgs": [url], **more}

    def keys(self, uid):
        return sorted(k.rsplit(":", 1)[-1] for k in self.rows if k.startswith(f"dpost:{uid}:"))

    def test_each_post_is_its_own_row_and_profile_has_no_posts(self):
        token, uid = auth._issue("a@example.com"), d.uid_of("a@example.com")
        d.save({"token": token, "doc": {"nick": "밥", "posts": [self.post("p1", 1), self.post("p2", 2)]}})
        self.assertEqual(self.keys(uid), ["p1", "p2"])
        self.assertNotIn("posts", self.rows["diary:" + uid])
        self.assertEqual(self.rows["diary:" + uid]["nick"], "밥")
        got = d.load({"token": token})
        mine = got["users"][got["me"]]
        self.assertEqual([p["id"] for p in mine["posts"]], ["p1", "p2"])

    def test_old_bundle_is_read_and_moved_on_next_save(self):
        token, uid = auth._issue("a@example.com"), d.uid_of("a@example.com")
        self.rows["diary:" + uid] = {"nick": "밥", "posts": [self.post("old", 1, vis="all")], "private": [],
                                     "friends": [], "likes": [], "shares": [], "comments": [], "gone": []}
        got = d.load({"token": token})
        self.assertEqual([p["id"] for p in got["users"][got["me"]]["posts"]], ["old"])
        d.save({"token": token, "doc": {"nick": "밥", "posts": [self.post("new", 2)]}})
        self.assertEqual(self.keys(uid), ["new", "old"])
        self.assertNotIn("posts", self.rows["diary:" + uid])

    def test_delete_and_make_private_change_only_that_row(self):
        token, uid = auth._issue("a@example.com"), d.uid_of("a@example.com")
        d.save({"token": token, "doc": {"posts": [self.post("p1", 1), self.post("p2", 2)]}})
        d.save_private({"token": token, "posts": [self.post("p2", 3)]})
        self.assertEqual(self.rows[f"dpost:{uid}:p2"]["k"], "private")
        d.save({"token": token, "doc": {"posts": []}, "gone": ["p1"]})
        self.assertEqual(self.keys(uid), ["p2"])

    def test_post_written_by_another_device_is_not_erased(self):
        token, uid = auth._issue("a@example.com"), d.uid_of("a@example.com")
        d.save({"token": token, "doc": {"posts": [self.post("p1", 1)]}})
        real_items = store.items

        def stale(prefix, send=None):          # 이 기기가 읽은 뒤 다른 기기가 p9를 썼다
            out = real_items(prefix, send)
            if prefix == "dpost:":
                out.pop(f"{uid}:p9", None)
            return out
        self.rows[f"dpost:{uid}:p9"] = {"k": "posts", "p": self.post("p9", 9)}
        with mock.patch.object(store, "items", stale):
            d.save({"token": token, "doc": {"posts": [self.post("p1", 1)]}})
        self.assertEqual(self.keys(uid), ["p1", "p9"])

    def test_withdraw_removes_every_row_and_keeps_only_store_totals(self):
        """B′+: 한 편씩 남기지 않고, 가게별 합계 한 줄만 (나만 보기는 모아 쓰기를 켠 것만 셈)"""
        token, uid = auth._issue("a@example.com"), d.uid_of("a@example.com")
        d.save({"token": token, "doc": {"posts": [self.post("p1", 1, vis="all")]}})
        d.save_private({"token": token, "posts": [self.post("s1", 2)]})
        self.assertTrue(d.withdraw({"token": token, "confirm": True})["ok"])
        self.assertEqual(self.keys(uid), [])
        self.assertNotIn("diary:" + uid, self.rows)
        self.assertEqual([k for k in self.rows if k.startswith("dpost:g")], [])          # 날짜가 붙은 일기는 하나도 안 남음
        self.assertEqual(self.rows["diary:" + d.TOTALS_UID]["totals"],
                         {"1": {"n": 1, "sum": 5, "tags": {}, "writers": 1, "seat": 0}})


class OrphanPhotoTest(Cloud):
    def test_lists_only_unused_old_photos_and_deletes_only_what_was_asked(self):
        import orphan_photos
        token = auth._issue("a@example.com")
        os.environ["ADMIN_EMAILS"] = "a@example.com"
        used = d.upload({"token": token, "data": JPG})["url"].rsplit("/", 1)[-1]
        d.save({"token": token, "doc": {"posts": [{"id": "p1", "rid": 1, "rate": 5, "ts": 1, "mod": 1,
                                                   "text": "국물이 진해서 정말 맛있게 먹었어요",
                                                   "imgs": [store.photo_base() + used]}]}})
        old, new = "a" * 32 + ".jpg", "b" * 32 + ".jpg"
        self.photos[old] = self.photos[new] = b"x"
        self.rows["pphoto:" + "c" * 32 + ".png"] = {"uid": "u", "data": "", "mime": "image/png"}
        self.rows["pphoto:" + "d" * 32 + ".png"] = {"uid": "u", "data": "", "mime": "image/png", "ts": time.time()}
        listing = [{"name": used, "id": 1, "created_at": "2026-01-01T00:00:00Z"},
                   {"name": old, "id": 2, "created_at": "2026-01-01T00:00:00Z"},
                   {"name": new, "id": 3, "created_at": "2999-01-01T00:00:00Z"}]   # 방금 올린 것
        with mock.patch.object(store, "list_photos", return_value=listing):
            self.assertFalse(orphan_photos.handle({"token": auth._issue("x@example.com")})["ok"])
            got = orphan_photos.handle({"token": token})
            self.assertEqual((got["public"], got["private"]), ([old], ["c" * 32 + ".png"]))
            self.assertEqual(got["public_urls"], [store.photo_base() + old])   # 나만 보기 사진 주소는 보내지 않음
            done = orphan_photos.handle({"token": token, "delete": True, "names": [old, used]})
        self.assertEqual(done["deleted"], [old])
        self.assertEqual((old in self.photos, used in self.photos, new in self.photos), (False, True, True))


class AdminWithdrawTest(Local):
    """관리자는 탈퇴하지 못한다 (12-01 팀 결정). 아무것도 지우지 않고 알려 준다"""
    def test_admin_cannot_withdraw_and_nothing_is_erased(self):
        boss = d.uid_of("boss@example.com")
        d.save({"token": "boss", "doc": {"nick": "boss", "posts": [self.post("b1", self.upload("boss"), 1)]}}, self.dir)
        got = d.withdraw({"token": "boss", "confirm": True}, self.dir, self.users)
        self.assertEqual((got["ok"], got["code"]), (False, "admin"))
        self.assertEqual([p["id"] for p in d._read(self.dir)[boss]["posts"]], ["b1"])
        self.assertTrue(d.load({"token": "boss"}, self.dir, self.users)["ok"])   # 로그인도 그대로

    def test_ordinary_user_still_withdraws(self):
        self.save([self.post("pub", self.upload(), 1)])
        self.assertTrue(d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)["ok"])
        self.assertNotIn(self.a, d._read(self.dir))


class WithdrawRetentionTest(Local):
    """탈퇴 (2026-12-01 팀 결정 B′+): 일기는 모두 지우고, 별점·태그는 날짜 없이 가게별 합계에만 더한다"""
    def ghost_doc(self):
        data = d._read(self.dir)
        found = [doc for uid, doc in data.items() if uid not in (self.a, self.b, d.uid_of("boss@example.com"))]
        self.assertLessEqual(len(found), 1)
        return found[0] if found else None

    def test_withdraw_keeps_only_store_totals_with_opted_in_private(self):
        """B′+: 모든 일기를 지우고 가게별 숫자만. 공개 1편 + 모아 쓰기를 켠 나만 보기 1편 → 한 사람"""
        url, hidden = self.upload(), self.upload(private=True)
        self.save([self.post("pub", url, 1)])
        self.private([self.post("me-only", hidden, 2, use=True)])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        ghost = self.ghost_doc()
        self.assertEqual(ghost, {"totals": {"7": {"n": 2, "sum": 8, "tags": {"🪑 1인석 있음": 2}, "writers": 1, "seat": 1}}})
        self.assertNotIn(self.a, d._read(self.dir))
        self.assertFalse(self.public_file(url.rsplit("/", 1)[-1]))
        self.assertIsNone(d.private_photo(hidden, self.dir))

    def test_ghost_post_is_never_shown_to_anyone_but_still_counted(self):
        """서버 응답에 탈퇴한 사람의 기록이 아예 없어야 한다 (12-01 M1: 화면이 가려도 응답에 있으면 보임)"""
        self.save([self.post("pub", self.upload(), 1)])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        self.assertIn(d.TOTALS_UID, d._read(self.dir))                    # 합계 문서만 저장소에 남는다
        got = self.load("b")
        self.assertNotIn(d.TOTALS_UID, got["users"])
        self.assertNotIn("totals", json.dumps(got, ensure_ascii=False))  # 합계 문서 자체는 보내지 않는다
        self.assertEqual(got["anon"]["7"], {"n": 1, "sum": 4, "tags": {"🪑 1인석 있음": 1}})   # 합계 숫자로만 쓰인다
        self.assertEqual(d.seat_stores(self.dir), set())                 # 탈퇴자 1명뿐이면 아직 인정하지 않는다
        self.save([self.post("b1", self.upload("b"), 1)], token="b")
        self.assertEqual(d.seat_stores(self.dir), {7})                   # 탈퇴 합계 1명 + 산 사람 1명 = 2명

    def test_withdrawn_friends_only_post_reaches_no_one(self):
        """이웃 공개였던 글: 이웃이 아닌 사람, 이웃이던 사람, 관리자 모두 응답에서 받지 않는다"""
        d.save({"token": "a", "doc": {"nick": "a", "friends": [self.b],
                                      "posts": [self.post("nb", self.upload(), 1, vis="friends")]}}, self.dir)
        seen = self.load("b")
        before = [p for uid, doc in seen["users"].items() if uid != seen["me"] for p in doc.get("posts", [])]
        self.assertEqual(len(before), 1)                                 # 탈퇴 전: 이웃 b는 본다
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        for token in ("b", "boss"):                                      # 이웃이던 사람, 관리자
            got = self.load(token)
            self.assertTrue(got["ok"], token)
            self.assertNotIn(d.TOTALS_UID, got["users"], token)
            self.assertNotIn(self.a, got["users"], token)
            others = [doc for uid, doc in got["users"].items() if uid != got["me"]]
            self.assertEqual([p for doc in others for p in doc.get("posts", [])], [], token)

    def test_private_without_opt_in_leaves_nothing(self):
        """모아 쓰기를 켜지 않은 나만 보기만 있으면 숫자에도 넣지 않고 지운다"""
        self.private([self.post("me-only", self.upload(private=True))])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        self.assertIsNone(self.ghost_doc())

    def test_old_ghost_posts_are_folded_into_totals_and_removed(self):
        """예전 방식(B)으로 남은 날짜 붙은 일기는 다음 탈퇴 때 합계로 옮기고 지운다"""
        data = d._read(self.dir)
        data["g" + "1" * 40] = {"posts": [{"id": "x", "rid": 9, "rate": 2, "ts": 123, "points": ["🤫 조용함"],
                                          "text": "", "img": None, "imgs": [], "vis": "all", "ghost": True}]}
        d._write(self.dir, data)
        self.assertEqual(self.load("b")["anon"]["9"], {"n": 1, "sum": 2, "tags": {"🤫 조용함": 1}})   # 옮기기 전에도 숫자는 같음
        self.save([self.post("pub", self.upload(), 1)])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        left = d._read(self.dir)
        self.assertNotIn("g" + "1" * 40, left)
        self.assertNotIn('"ts": 123', json.dumps(left))
        self.assertEqual(left[d.TOTALS_UID]["totals"]["9"], {"n": 1, "sum": 2, "tags": {"🤫 조용함": 1}, "writers": 1, "seat": 0})
        self.assertEqual(self.load("b")["anon"]["9"], {"n": 1, "sum": 2, "tags": {"🤫 조용함": 1}})   # 옮긴 뒤에도 같음

    def test_second_withdrawal_adds_to_totals(self):
        self.save([self.post("pub", self.upload(), 1)])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        self.save([self.post("b-pub", self.upload("b"), 1)], token="b")
        d.withdraw({"token": "b", "confirm": True}, self.dir, self.users)
        self.assertEqual(d._read(self.dir)[d.TOTALS_UID]["totals"]["7"],
                         {"n": 2, "sum": 8, "tags": {"🪑 1인석 있음": 2}, "writers": 2, "seat": 2})
        self.assertEqual(d.seat_stores(self.dir), {7})

    def test_others_comments_likes_and_friendship_are_removed(self):
        self.save([self.post("pub", self.upload())])
        key = self.a + ":pub"
        d.save({"token": "b", "doc": {"friends": [self.a], "likes": [key], "shares": [key],
                                      "comments": [{"id": "c1", "post": key, "text": "좋아요", "ts": 1}]}}, self.dir)
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        bdoc = d._read(self.dir)[self.b]
        self.assertEqual((bdoc["friends"], bdoc["likes"], bdoc["shares"], bdoc["comments"]), ([], [], [], []))

    def test_ai_usage_is_cleared(self):
        import quota
        usage_path = os.path.join(self.dir, "usage.json")
        with open(usage_path, "w", encoding="utf-8") as file:
            json.dump({"day": quota.gemini_chat.quota_day().isoformat(),
                      "used": {auth._hash("a@example.com"): 3, "agents-" + auth._hash("a@example.com"): 2}}, file)
        self.save([self.post("pub", self.upload())])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        quota.forget("a@example.com", usage_path)
        with open(usage_path, encoding="utf-8") as file:
            self.assertEqual(json.load(file)["used"], {})

    def test_photo_deletion_failure_stops_the_withdraw(self):
        self.save([self.post("pub", self.upload())])
        with mock.patch("os.remove", side_effect=PermissionError):
            result = d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        self.assertFalse(result["ok"])
        self.assertIn(self.a, d._read(self.dir))                         # 끝까지 안 가서 그대로 남아 있다

    def test_rejoining_starts_blank_not_linked_to_the_old_ghost(self):
        self.save([self.post("pub", self.upload())])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        auth._sessions["a2"] = "a@example.com"             # 같은 이메일로 다시 로그인(여기선 토큰만 새로 발급한 걸로 흉내)
        self.assertEqual(self.load("a2")["users"].get(self.a, {}).get("posts", []), [])


if __name__ == "__main__":
    unittest.main()
