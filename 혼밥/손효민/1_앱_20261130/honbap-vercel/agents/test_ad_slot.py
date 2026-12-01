"""광고 칸과 검증 R9 시험 (인터넷 없이): python test_ad_slot.py
기준 16 (2026-11-30): 광고는 점수와 순서를 바꾸지 않고, 따로 둔 칸에 한 번에 1곳만 [광고]로 보인다"""
import copy
import os
import re
import unittest
from datetime import datetime
from unittest import mock

import ad_slot
import ads
import phone_app
import real_stores

NOW = datetime(2026, 11, 30, 12, 0)
HERE = {"lat": 35.869317, "lng": 128.597574}
STORES = [{"id": i, "name": f"가게{i}", "menu": "국밥", "price": p, "category": c}
          for i, (p, c) in enumerate(((7000, "한식"), (9000, "한식"), (12000, "일식"), (20000, "한식"), (None, "한식")), 1)]
RESULT = {"ok": True, "final": [{"id": 1, "name": "가게1"}], "ranking": [{"name": "가게1", "total": 8}], "table": [], "log": [], "notes": []}
SCREEN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "honbap-live", "index.html")


def ids(**ctx):
    """조건에 맞는 광고 가게"""
    return [s["id"] for s in ad_slot.fitting([1, 2, 3, 4, 5, 99], STORES, {1}, ctx)]


class Slot(unittest.TestCase):
    def test_only_stores_that_fit(self):
        self.assertEqual(ids(budget=10000), [2])                                # 추천된 1, 예산 초과 3·4, 모름 5는 빠진다
        self.assertEqual(ids(budget=20000, picked=["일식"]), [3])
        self.assertEqual(ids(budget=8000), [])
        self.assertEqual(ids(), [2, 3])                                         # 말하지 않으면 추천과 같은 13,000원
        self.assertEqual(ids(budget_any=True), [2, 3, 4, 5])                    # 상관없음이면 모름도

    def test_one_at_a_time_and_everyone_gets_a_turn(self):
        seen = [ad_slot.turn([7, 3, 5], NOW.replace(minute=m)) for m in range(6)]
        self.assertEqual(sorted(seen[:3]), [3, 5, 7])
        self.assertEqual(seen[:3], seen[3:])
        self.assertIsNone(ad_slot.turn([], NOW))

    def test_attach_adds_one_labelled_ad_and_touches_nothing_else(self):
        got = ad_slot.attach(copy.deepcopy(RESULT), STORES, {"budget": 10000}, [2], NOW)
        self.assertEqual(got["ad"], {"id": 2, "name": "가게2", "menu": "국밥", "price": 9000, "label": "광고"})
        self.assertEqual(got["ad_check"], {"code": "R9", "label": "광고 분리", "ok": True, "problems": []})
        self.assertEqual({k: got[k] for k in RESULT}, RESULT)

    def test_no_fit_no_slot(self):
        for ids_ in ([], [1], [4], [99]):
            got = ad_slot.attach(copy.deepcopy(RESULT), STORES, {"budget": 10000}, ids_, NOW)
            self.assertIsNone(got["ad"], ids_)
            self.assertTrue(got["ad_check"]["ok"])

    def test_failed_recommendation_has_no_ad(self):
        self.assertIsNone(ad_slot.attach({"ok": False, "text": "x"}, STORES, {}, [2], NOW).get("ad"))
        self.assertIsNone(ad_slot.attach({"ok": True, "final": []}, STORES, {}, [2], NOW).get("ad"))


class R9(unittest.TestCase):
    AD = {"id": 2, "name": "가게2", "menu": "국밥", "price": 9000, "label": "광고"}

    def check(self, after=None, ad=None, ad_ids=(2,), **ctx):
        return ad_slot.check(RESULT, after or RESULT, ad or self.AD, STORES, {"budget": 10000, **ctx}, list(ad_ids))

    def test_clean(self):
        self.assertEqual(self.check(), [])

    def test_changed_order_or_score(self):
        for key, value in (("final", [{"name": "가게2"}]), ("ranking", [{"name": "가게1", "total": 9}])):
            self.assertTrue(self.check({**RESULT, key: value}), key)

    def test_missing_label(self):
        self.assertTrue(self.check(ad={**self.AD, "label": ""}))

    def test_ad_inside_the_recommendation(self):
        self.assertTrue(self.check(ad={**self.AD, "id": 1, "name": "가게1", "price": 7000}, ad_ids=(1,)))

    def test_not_a_registered_ad(self):
        self.assertTrue(self.check(ad_ids=()))

    def test_does_not_fit(self):
        self.assertTrue(self.check(budget=8000))
        self.assertTrue(self.check(picked=["일식"]))

    def test_said_price_differs_from_the_data(self):
        self.assertTrue(self.check(ad={**self.AD, "price": 5000}))

    def test_bad_ad_is_not_shown(self):
        with mock.patch.object(ad_slot, "LABEL", ""):
            got = ad_slot.attach(copy.deepcopy(RESULT), STORES, {"budget": 10000}, [2], NOW)
        self.assertIsNone(got["ad"])
        self.assertFalse(got["ad_check"]["ok"])


class Whole(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(phone_app.rough_weather, "prepare", staticmethod(lambda ctx: None))
        patch.start()
        self.addCleanup(patch.stop)

    def run_with(self, ad_ids, **body):
        with mock.patch.object(ads, "load", return_value={"ads": ad_ids, "banners": []}):
            return phone_app.recommend({"location": HERE, "budget": 10000, **body}, NOW)

    def test_every_store_as_an_ad_changes_nothing(self):
        every = [s["id"] for s in real_stores.agent_stores(HERE)]
        for body in ({}, {"category": "한식"}, {"budget": None, "budget_any": True}, {"budget": 8000}):
            a, b = self.run_with([], **body), self.run_with(every, **body)
            self.assertIsNone(a["ad"])
            self.assertEqual(b["ad"]["label"], "광고")
            self.assertTrue(b["ad_check"]["ok"])
            self.assertNotIn(b["ad"]["id"], [f["id"] for f in b["final"]])
            drop = lambda r: {k: v for k, v in r.items() if k not in ("ad", "ad_check")}
            self.assertEqual(drop(a), drop(b))

    def test_broken_ad_store_does_not_stop_the_recommendation(self):
        with mock.patch.object(ads, "load", side_effect=RuntimeError("저장소")):
            got = phone_app.recommend({"location": HERE, "budget": 10000}, NOW)
        self.assertTrue(got["ok"] and got["final"])
        self.assertIsNone(got["ad"])


class Banner(unittest.TestCase):
    def test_web_place_is_kept_only_when_known(self):
        b = ads._banners([{"text": "a", "web": "diary_top", "webAfter": 7, "webSize": "half", "app": False},
                          {"text": "b", "web": "<script>", "webAfter": 999, "webSize": "x"}, {"text": "c", "webAfter": True}])
        pick = lambda x: (x["web"], x["webAfter"], x["webSize"], x["app"])
        self.assertEqual(list(map(pick, b)), [("diary_top", 7, "half", False), ("", 4, "wide", True), ("", 4, "wide", True)])

    def test_screen_rules(self):
        if not os.path.exists(SCREEN):
            self.skipTest("화면 파일이 없는 곳 (배포 묶음)")
        with open(SCREEN, encoding="utf-8") as file:
            html = file.read()
        self.assertFalse("y.ad-x.ad" in html)                                        # 목록 순서를 광고로 바꾸지 않는다
        places = re.findall(r"\['(\w*)','[^']+'\]", re.search(r"const WEB_PLACES=(\[\[.*?\]\]);", html).group(1))
        self.assertEqual(places, [""] + list(ads.WEB_PLACES))


if __name__ == "__main__":
    unittest.main()
