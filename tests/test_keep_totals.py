"""직접 지운 일기의 별점·태그를 가게 합계에 남기기, 찜을 계정에 저장하기 (12-03). 인터넷 없이: python test_keep_totals.py"""
import base64
import os
import tempfile
import unittest
from unittest import mock

import auth
import diaries as d

JPG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * 100).decode()
SEAT = ["1인석 있음", "조용해요"]
STORE = 1333


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.users = os.path.join(self.dir, "users.json")
        patcher = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss@example.com"})
        patcher.start()
        self.addCleanup(patcher.stop)
        auth._sessions.clear()
        auth._sessions.update(a="a@example.com", b="b@example.com", boss="boss@example.com")
        self.uid = {t: d.uid_of(auth._sessions[t]) for t in auth._sessions}
        self.url = d.upload({"token": "a", "data": JPG}, self.dir)["url"]

    def post(self, pid, rid=STORE, rate=4, points=None, vis="all", **more):
        return {"id": pid, "rid": rid, "rate": rate, "ts": 1, "text": "국물이 진해서 정말 맛있게 먹었어요",
                "imgs": [self.url], "vis": vis, "points": SEAT if points is None else points, **more}

    def save(self, token, posts, gone=(), **doc):
        return d.save({"token": token, "doc": {"nick": token, "posts": posts, **doc}, "gone": list(gone)}, self.dir)

    def totals(self, rid=STORE):
        row = d._read(self.dir).get(d.TOTALS_UID, {}).get("totals", {})
        return row.get(str(rid))

    def doc(self, token):
        return d._read(self.dir).get(self.uid[token]) or {}


class DeletedDiaryTotalsTest(Base):
    def test_deleting_a_public_diary_keeps_stars_and_tags_as_numbers(self):
        self.save("a", [self.post("p1")])
        self.assertIsNone(self.totals())
        self.save("a", [], gone=["p1"])
        row = self.totals()
        self.assertEqual((row["n"], row["sum"], row["writers"], row["seat"]), (1, 4, 1, 1))
        self.assertEqual(row["tags"], {"1인석 있음": 1, "조용해요": 1})
        self.assertEqual(self.doc("a")["posts"], [])                     # 글은 지워졌다
        self.assertNotIn("p1", str(d.load({"token": "a"}, self.dir)["users"]))
        self.assertNotIn("p1", str(d._read(self.dir)[d.TOTALS_UID]))     # 합계에는 일기 번호도 글도 없다

    def test_same_person_same_store_counts_one_writer_and_one_seat(self):
        self.save("a", [self.post("p1"), self.post("p2", rate=2)])
        self.save("a", [self.post("p2", rate=2)], gone=["p1"])
        self.save("a", [], gone=["p2"])
        row = self.totals()
        self.assertEqual((row["n"], row["sum"], row["writers"], row["seat"]), (2, 6, 1, 1))
        self.assertEqual(row["tags"]["1인석 있음"], 2)

    def test_deleting_both_at_once_also_counts_one_writer(self):
        self.save("a", [self.post("p1"), self.post("p2")])
        self.save("a", [], gone=["p1", "p2"])
        row = self.totals()
        self.assertEqual((row["n"], row["writers"], row["seat"]), (2, 1, 1))

    def test_withdraw_after_delete_does_not_count_the_person_twice(self):
        self.save("a", [self.post("p1")])
        self.save("a", [self.post("p2", rate=2)], gone=["p1"])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        row = self.totals()
        self.assertEqual((row["n"], row["sum"], row["writers"], row["seat"]), (2, 6, 1, 1))
        self.assertEqual(self.doc("a"), {})

    def test_withdraw_without_any_delete_still_counts_as_before(self):
        self.save("a", [self.post("p1")])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        row = self.totals()
        self.assertEqual((row["n"], row["writers"], row["seat"]), (1, 1, 1))

    def test_private_diary_without_opt_in_is_not_counted_but_opt_in_is(self):
        mine = d.save_private({"token": "a", "posts": [self.post("q1"), self.post("q2", use=True)]}, self.dir)
        self.assertTrue(mine["ok"])
        d.save_private({"token": "a", "posts": [], "gone": ["q1"]}, self.dir)
        self.assertIsNone(self.totals())                                 # use를 끈 나만 보기는 합계 그대로
        d.save_private({"token": "a", "posts": [], "gone": ["q2"]}, self.dir)
        row = self.totals()
        self.assertEqual((row["n"], row["writers"], row["seat"]), (1, 1, 1))

    def test_admin_taking_down_a_diary_adds_nothing(self):
        self.save("a", [self.post("p1")])
        gone = d.remove({"token": "boss", "uid": d.public_id(self.uid["a"]), "id": "p1"}, self.dir)
        self.assertTrue(gone["ok"])
        self.assertIsNone(self.totals())
        self.save("a", [], gone=["p1"])                                  # 글쓴이 앱이 같은 번호를 또 지웠다고 보내도
        self.assertIsNone(self.totals())

    def test_editing_only_changes_nothing(self):
        self.save("a", [self.post("p1")])
        self.save("a", [self.post("p1", rate=1, mod=5)])
        self.assertIsNone(self.totals())

    def test_resending_the_same_gone_does_not_add_twice(self):
        self.save("a", [self.post("p1")])
        self.save("a", [], gone=["p1"])
        self.save("a", [], gone=["p1"])
        self.assertEqual(self.totals()["n"], 1)

    def test_two_people_deleting_seat_diaries_make_the_store_a_seat_store(self):
        self.save("a", [self.post("p1")])
        self.save("b", [self.post("p2")])
        self.assertEqual(d.seat_stores(self.dir), {STORE})
        self.save("a", [], gone=["p1"])
        self.assertEqual(d.seat_stores(self.dir), {STORE})               # a가 지워도 b와 합쳐 2명
        self.save("b", [], gone=["p2"])
        self.assertEqual(d.seat_stores(self.dir), {STORE})
        self.assertEqual(self.totals()["seat"], 2)

    def test_one_person_is_still_one_after_deleting_and_writing_again(self):
        self.save("a", [self.post("p1")])
        self.save("a", [self.post("p2")], gone=["p1"])
        self.assertEqual(d.seat_stores(self.dir), set())                 # 지운 것 1 + 남은 것 1이 한 사람이라 1명
        self.save("b", [self.post("p3")])
        self.assertEqual(d.seat_stores(self.dir), {STORE})

    def test_totals_are_not_sent_to_the_screen_with_markers(self):
        self.save("a", [self.post("p1")])
        self.save("a", [], gone=["p1"])
        shown = d.load({"token": "a"}, self.dir)
        self.assertNotIn("tallied", str(shown))
        self.assertNotIn("tallied", str(d.load({"token": "b"}, self.dir)))
        self.assertEqual(shown["anon"].get(str(STORE), {}).get("n"), 1)  # 가게 별점에는 쓰인다


class SavedStoresTest(Base):
    def test_saved_stores_are_kept_on_the_account(self):
        self.save("a", [], saved=[3, 5, 8])
        self.assertEqual(d.load({"token": "a"}, self.dir)["users"][d.public_id(self.uid["a"])]["saved"], [3, 5, 8])

    def test_another_device_sees_the_same_saved_stores(self):
        self.save("a", [], saved=[3, 5])
        auth._sessions["a2"] = "a@example.com"                           # 같은 계정, 다른 기기의 로그인
        mine = d.load({"token": "a2"}, self.dir)["users"][d.public_id(self.uid["a"])]
        self.assertEqual(mine["saved"], [3, 5])

    def test_unsaving_removes_it_on_the_server(self):
        self.save("a", [], saved=[3, 5])
        self.save("a", [], saved=[5])
        self.assertEqual(self.doc("a")["saved"], [5])

    def test_saved_stores_are_not_sent_to_other_people(self):
        self.save("a", [], saved=[3, 5])
        seen = d.load({"token": "b"}, self.dir)["users"]
        self.assertNotIn("saved", seen[d.public_id(self.uid["a"])])
        self.assertNotIn("saved", str(seen))

    def test_withdraw_erases_saved_stores(self):
        self.save("a", [], saved=[3, 5])
        d.withdraw({"token": "a", "confirm": True}, self.dir, self.users)
        self.assertEqual(self.doc("a"), {})
        self.assertNotIn(str(self.uid["a"]), str(d._read(self.dir)))

    def test_only_whole_numbers_and_a_limit(self):
        self.save("a", [], saved=[1, "2", 3.5, True, None, -4, 1, {"x": 1}] + list(range(10, 400)))
        got = self.doc("a")["saved"]
        self.assertTrue(all(type(x) is int and x >= 0 for x in got))
        self.assertEqual(len(got), len(set(got)))
        self.assertLessEqual(len(got), d.LIMITS["saved"])

    def test_saving_a_diary_does_not_wipe_saved_stores_of_a_private_save(self):
        self.save("a", [], saved=[3])
        d.save_private({"token": "a", "posts": [self.post("q1")]}, self.dir)
        self.assertEqual(self.doc("a")["saved"], [3])


if __name__ == "__main__":
    unittest.main()
