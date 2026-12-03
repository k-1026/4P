"""실제 가게 데이터(혼밥DB) 변환 시험: python -m unittest test_real_stores"""
import os
import unittest

import real_stores


@unittest.skipUnless(os.path.exists(real_stores.DB), "혼밥DB 파일이 없어요")
class RealStoresTest(unittest.TestCase):
    def test_usable_menu(self):
        self.assertTrue(real_stores.usable({"name": "순대국", "price": 9000, "unit": "단품", "side": False}))
        self.assertFalse(real_stores.usable({"name": "찜닭 반마리", "price": 31000, "unit": "크기·세트", "side": False}))
        self.assertFalse(real_stores.usable({"name": "삼겹살", "price": 15000, "unit": "무게", "side": False}))
        self.assertFalse(real_stores.usable({"name": "공기밥 별도", "price": 1000, "unit": "단품", "side": True}))
        self.assertFalse(real_stores.usable({"name": "가격 모름", "price": None, "unit": "단품", "side": False}))

    def test_price_menus_skip_sets_and_sides(self):
        stores, _ = real_stores.load()
        menus, _ = real_stores.menus()
        names = {m["name"] for items in menus.values() for m in items}
        for s in stores:
            for m in s["menus"]:
                if (m["side"] or m["unit"] not in (None, "단품")) and m["name"] != s["menu"]:
                    self.assertNotIn(m["name"], names, f"{s['name']}의 {m['name']}이 가격 계산에 들어갔어요")

    def test_no_made_up_values(self):
        stores, _ = real_stores.app_stores()
        self.assertEqual(len(stores), 391)
        self.assertTrue(all(s["rate"] is None and s["seat"] is None and s["wait"] is None for s in stores))
        self.assertEqual(sum(s["verified"] for s in stores), 98)
        self.assertEqual(len({s["id"] for s in stores}), len(stores))


class Category(unittest.TestCase):
    def test_every_store_has_one_of_six(self):
        stores = real_stores.agent_stores({"lat": 35.869, "lng": 128.5955})
        self.assertEqual({s["category"] for s in stores}, set(real_stores.CATEGORIES))
        for upjong, expected in (("백반/한정식", "한식"), ("중국집", "중식"), ("일식 회/초밥", "일식"),
                                 ("경양식", "양식"), ("김밥/만두/분식", "분식"), ("베트남식 전문", "기타"), ("파스타/스테이크", "양식"),
                                 ("버거", "기타"), ("토스트/샌드위치/샐러드", "기타"),
                                 ("처음 보는 업종", "기타")):
            self.assertEqual(real_stores.category(upjong), expected)

    def test_only_chosen_category_is_recommended(self):
        import phone_app
        original = phone_app.rough_weather.prepare
        phone_app.rough_weather.prepare = staticmethod(lambda ctx: None)  # 날씨 API는 부르지 않는다
        try:
            result = phone_app.recommend({"location": {"lat": 35.869317, "lng": 128.597574}, "category": "중식"})
        finally:
            phone_app.rough_weather.prepare = original
        names = {s["name"] for s in real_stores.agent_stores({"lat": 35.869317, "lng": 128.597574})
                 if s["category"] == "중식"}
        self.assertTrue(result["table"])
        self.assertTrue({row["store"] for row in result["table"]} <= names)
        self.assertIn("중식 가게 중에서", result["text"])

    def test_nearest_twenty_of_the_category(self):
        import coordinator
        stores = real_stores.agent_stores({"lat": 35.869317, "lng": 128.597574})
        for name in real_stores.CATEGORIES:
            mine = [s for s in stores if s["category"] == name]
            within = sorted(s["dist_m"] for s in mine if s["dist_m"] <= coordinator.RADIUS_M)
            got = [s["dist_m"] for s in coordinator.pick_candidates(mine)]
            self.assertEqual(got, within[:20], name)


class CategoryTest(unittest.TestCase):
    def test_several_categories(self):
        import phone_app
        self.assertEqual(phone_app.clean_categories("일식·한식"), ["한식", "일식"])
        self.assertEqual(phone_app.clean_categories("한식"), ["한식"])
        for bad in (None, "", "화성식", ["한식"]):
            self.assertEqual(phone_app.clean_categories(bad), [], bad)


class DatabaseEditionTest(unittest.TestCase):
    """기준 13 (2026-11-30): 가게 DB는 11-27판. 모바일이 고친 값(price_fix.json)과 함께 쓴다"""

    def test_three_prices_checked_by_a_person(self):
        price = {s["id"]: s["price"] for s in real_stores.agent_stores({"lat": 35.869, "lng": 128.5955})}
        self.assertEqual([price[i] for i in (1110, 1203, 1372)], [10000, 16000, 9400])
        self.assertEqual(real_stores.load()[1]["만든날"], "2026-11-27")

    def test_screen_list_matches_the_database(self):
        """화면 안 가게 목록은 DB로 다시 만든 것과 같아야 한다 (다르면 python real_stores.py 로 다시 만들기)"""
        import os
        path = os.path.join(os.path.dirname(real_stores.ROOT), "honbap-live", "index.html")
        if not os.path.exists(path):
            self.skipTest("화면 파일이 없는 곳 (배포 묶음)")
        with open(path, encoding="utf-8") as file:
            html = file.read()
        start, end = html.index(real_stores.START), html.index(real_stores.END) + len(real_stores.END)
        self.assertEqual(html[start:end], real_stores.data_block(real_stores.DB))


class PriceFixTest(unittest.TestCase):
    def test_person_checked_one_person_menu(self):
        """12-03 사람 확인(이찬영): DB 메뉴 3개에 없던 1인 메뉴를 넣고, 점심 앱이라 런치코스를 대표 메뉴로"""
        stores = {x["id"]: x for x in real_stores.load(real_stores.DB)[0]}
        self.assertEqual((stores[1146]["menu"], stores[1146]["price"]), ("모츠나베 1인", 17000))   # 모토이시 종로점
        self.assertEqual((stores[1030]["menu"], stores[1030]["price"]), ("런치코스", 54000))       # 셀리우
        self.assertEqual(real_stores.menus()[0][1146], [{"name": "모츠나베 1인", "price": 17000, "soup": False}])

    def test_fix_can_add_a_menu_and_pick_the_main_one(self):
        listed = [{"name": "세트 2~3인", "price": 88000, "unit": "무게", "side": False}]
        fix = {"add": [{"name": "1인 메뉴", "price": 9000}], "main": "1인 메뉴"}
        menu, price, menus = real_stores.fix_menus(fix, "세트 2~3인", None, listed)
        self.assertEqual((menu, price, [m["name"] for m in menus]), ("1인 메뉴", 9000, ["1인 메뉴", "세트 2~3인"]))
        self.assertEqual(real_stores.fix_menus({}, "가", 1000, listed), ("가", 1000, listed))   # 고칠 것이 없으면 그대로

    def test_checked_prices_override_the_database(self):
        stores = {x["id"]: x for x in real_stores.load(real_stores.DB)[0]}
        self.assertEqual(stores[1244]["price"], 7500)
        self.assertEqual([m["price"] for m in stores[1107]["menus"]][:2], [15000, 15000])
        self.assertNotIn("세가지맛", [m["name"] for m in stores[1357]["menus"]])
        self.assertIsNone(stores[1276]["price"])   # 100g 값은 한 끼 가격이 아니다


if __name__ == "__main__":
    unittest.main()
