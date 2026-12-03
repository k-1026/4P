"""웹(혼밥의 발견)이 보내는 요청을 모바일 서버가 그대로 받는지"""
import unittest

import phone_app
import real_stores

HERE = {"lat": 35.869317, "lng": 128.597574}
ORDER = ["V", "B", "D", "N", "W"]


class WebCompatTest(unittest.TestCase):
    def setUp(self):
        for module, name in ((phone_app.rough_weather, "prepare"), (phone_app.diaries, "seat_stores")):
            original = module.__dict__[name]
            self.addCleanup(setattr, module, name, original)
        phone_app.rough_weather.prepare = staticmethod(lambda ctx: None)   # 날씨 API는 부르지 않는다
        phone_app.diaries.seat_stores = lambda *a: set()

    def ask(self, **body):
        return phone_app.recommend({"location": HERE, "budget_any": True, **body})

    def test_order_is_the_same_as_mbti_order(self):
        web, mobile = self.ask(order=ORDER), self.ask(mbti_order=ORDER)
        self.assertEqual(web["weights"], mobile["weights"])
        self.assertEqual(web["ranking"], mobile["ranking"])
        self.assertNotEqual(web["weights"], self.ask()["weights"])   # 순위가 정말 반영됐다

    def test_order_wins_when_both_are_sent(self):
        self.assertEqual(self.ask(order=ORDER, mbti_order=ORDER[::-1])["weights"], self.ask(order=ORDER)["weights"])

    def test_bad_order_is_ignored(self):
        for bad in (["V", "B"], "VBDNW", [1, 2, 3, 4, 5], ["X"] * 5, {}):
            self.assertEqual(self.ask(order=bad)["weights"], self.ask()["weights"], bad)

    def test_area_only_measures_from_the_middle(self):
        result = phone_app.recommend({"area_only": True, "budget_any": True, "order": ORDER})
        self.assertTrue(result["ok"], result["text"])
        self.assertTrue(result["location_denied"])
        middle = {k: real_stores.AREA[k] for k in ("lat", "lng")}
        self.assertEqual(result["ranking"], self.ask(location=middle, order=ORDER)["ranking"])
        self.assertIsNone(result["location"]["lat"])

    def test_area_only_ignores_the_sent_location(self):
        far = {"lat": 37.5665, "lng": 126.978}
        sent = phone_app.recommend({"area_only": True, "location": far, "budget_any": True})
        none = phone_app.recommend({"area_only": True, "budget_any": True})
        self.assertEqual((sent["ranking"], sent["location"]), (none["ranking"], none["location"]))

    def test_old_mbti_values_change_nothing(self):   # 혼밥 MBTI는 2026-11-30에 지웠다
        plain = self.ask(order=ORDER, budget_any=False)
        for code in ("WBNV", "AORP", "WBNP"):
            old = self.ask(order=ORDER, budget_any=False, mbti=code, mbti_pct=[75, 80, 60, 70])
            self.assertEqual((old["ranking"], old["text"]), (plain["ranking"], plain["text"]), code)

    def test_final_names_the_store(self):   # 웹 화면은 이름으로 가게를 찾는다
        result = self.ask(order=ORDER)
        names = {s["name"] for s in real_stores.agent_stores(HERE)}
        self.assertTrue(result["final"])
        for f in result["final"]:
            self.assertIn(f["name"], names)
            self.assertIn(f["name"], f["head"])
            self.assertTrue({"walk", "price"} <= set(f))

    def test_features_lists_every_kind(self):
        info = phone_app.features()
        self.assertEqual(len(info["pref"]), 15)
        self.assertEqual(phone_app.taste_agent.clean_pref({"likes": info["pref"][:3], "dislikes": info["pref"][3:]}),
                         {"likes": info["pref"][:3], "dislikes": info["pref"][3:]})

    def test_several_categories(self):   # 기준 12: 웹도 업종을 여러 개 고른다
        self.assertEqual(phone_app.features()["categories"], list(real_stores.CATEGORIES))
        kind = {s["name"]: s["category"] for s in real_stores.agent_stores(HERE)}
        got = {kind[row["store"]] for row in self.ask(category="한식·일식", order=ORDER)["table"]}
        self.assertEqual(got, {"한식", "일식"})
        self.assertEqual(self.ask(category="일식·한식", order=ORDER)["ranking"], self.ask(category="한식·일식", order=ORDER)["ranking"])

    def test_without_location_it_still_asks(self):   # 모바일 화면의 동작은 그대로
        for body in ({}, {"area_only": False}, {"area_only": "true"}, {"area_only": 1}):
            result = phone_app.recommend(body)
            self.assertFalse(result["ok"])
            self.assertTrue(result["need_location"])

    def test_with_location_it_is_not_denied(self):
        self.assertFalse(self.ask()["location_denied"])


if __name__ == "__main__":
    unittest.main()
