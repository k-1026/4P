"""웹과 모바일이 함께 쓰는 추천 기준 (앱 통합에서 하나씩 정한 것). 값을 바꾸려면 팀이 먼저 정한다."""
import json
import os
import re
import tempfile
import unittest
from unittest import mock

import app_data
import coordinator
import diaries
import distance_rules
import menu_agent
import phone_app
import price_agent
import real_stores
import solo_agent
import taste_agent


def visited(stars, count):
    state = {"가게별": {"가": {"평균별점": stars, "횟수": count}}, "종류별": {}, "최근": [], "설문분류": True, "기록수": count}
    return taste_agent.score(state, {"name": "가", "menu": "국밥"}, {"pref": {}})


class VisitedStoreTest(unittest.TestCase):
    """기준 2 (2026-11-30): 한 번만 간 가게의 별점은 절반만 반영한다"""

    def test_once_counts_half(self):
        self.assertEqual([visited(s, 1)["score"] for s in (1, 2, 3, 4, 5)], [4, 5, 6, 7, 8])

    def test_twice_or_more_counts_fully(self):
        for count in (2, 3, 10):
            self.assertEqual([visited(s, count)["score"] for s in (1, 2, 3, 4, 5)], [2, 4, 6, 8, 10], count)

    def test_once_is_less_certain(self):
        self.assertEqual((visited(5, 1)["확실도"], visited(5, 2)["확실도"]), ("중간", "높음"))


def unvisited(menu, likes=(), dislikes=(), **state):
    state = {"가게별": {}, "종류별": {}, "최근": [], "설문분류": True, "기록수": 0, **state}
    return taste_agent.score(state, {"name": "새 가게", "menu": menu}, {"pref": {"likes": list(likes), "dislikes": list(dislikes)}})["score"]


class UnvisitedStoreTest(unittest.TestCase):
    """기준 3 (2026-11-30): 안 가 본 가게는 직접 고른 음식 취향으로만 점수를 준다"""

    def test_only_the_picked_taste_counts(self):
        self.assertEqual(unvisited("돼지국밥", likes=["국밥·탕"]), 9)
        self.assertEqual(unvisited("돼지국밥", dislikes=["국밥·탕"]), 3)
        self.assertEqual(unvisited("돼지국밥", likes=["중식"], dislikes=["돈까스"]), 6)

    def test_stars_of_other_stores_do_not_count(self):
        for stars in (1, 5):
            other = {"가게별": {"다른 국밥집": {"평균별점": stars, "횟수": 5}},
                     "종류별": {"국밥·탕": {"평균별점": stars, "횟수": 5}}, "기록수": 5}
            self.assertEqual(unvisited("돼지국밥", **other), 6, stars)

    def test_without_any_taste_the_share_is_given_to_the_others(self):
        none = {"likes": [], "dislikes": []}
        self.assertTrue(taste_agent.weightless({"기록수": 0}, {"pref": none}))
        self.assertFalse(taste_agent.weightless({"기록수": 1}, {"pref": none}))
        self.assertFalse(taste_agent.weightless({"기록수": 0}, {"pref": {"likes": [], "dislikes": ["중식"]}}))


class PriceScoreTest(unittest.TestCase):
    """기준 4 (2026-11-30): 가장 싼 후보 10점, 2,000원 비쌀 때마다 1점 감점, 최소 2점"""

    def points(self, prices, **ctx):
        stores = [{"id": i, "name": str(i), "price": p} for i, p in enumerate(prices)]
        state, _ = price_agent.candidates(price_agent.prepare(ctx), stores, ctx)
        return [price_agent.points(state, s, ctx) for s in stores]

    def test_minus_one_per_2000_won(self):
        prices = [4000, 5999, 6000, 7999, 8000, 10000, 19999, 20000, 22000, 50000]
        self.assertEqual(self.points(prices, budget=60000), [10, 10, 9, 9, 8, 7, 3, 2, 2, 2])

    def test_other_stores_in_between_change_nothing(self):   # 순위로 매기지 않는다
        self.assertEqual(self.points([4000, 9000], budget=10000), [10, 8])
        self.assertEqual(self.points([4000, 4100, 4200, 4300, 4400, 9000], budget=10000)[-1], 8)

    def test_small_gap_costs_at_most_one_point(self):
        for gap in (100, 500, 1000, 1999):
            for price in range(4000, 20000, 500):
                a, b = self.points([4000, price, price + gap], budget=60000)[1:]
                self.assertLessEqual(a - b, 1, (price, gap))


class UnknownPriceTest(unittest.TestCase):
    """기준 5 (2026-11-30): 1인 가격을 모르면, 예산을 말했을 때는 빼고 말하지 않았으면 후보 평균 점수로 남긴다"""

    def judge(self, **ctx):
        unknown = {"id": 9, "name": "모름", "price": None}
        stores = [{"id": i, "name": str(i), "price": p} for i, p in enumerate((4000, 8000, 12000))] + [unknown]
        state, _ = price_agent.candidates(price_agent.prepare(ctx), stores, ctx)
        return price_agent.check(state, unknown, ctx), price_agent.score(state, unknown, ctx)

    def test_dropped_when_a_budget_was_said(self):
        for budget in (8000, 10000, 20000):
            (ok, why), _ = self.judge(budget=budget)
            self.assertFalse(ok, budget)
            self.assertIn("가격을 몰라", why)

    def test_kept_with_the_average_when_no_budget_was_said(self):
        (ok, _), got = self.judge()
        self.assertTrue(ok)
        self.assertEqual((got["score"], got["확실도"]), (8, "낮음"))   # (10 + 8 + 6) ÷ 3

    def test_any_budget_drops_nothing(self):
        self.assertTrue(self.judge(budget_any=True)[0][0])


class AnyBudgetTest(unittest.TestCase):
    """기준 6 (2026-11-26 결정): 예산 '상관없음'이면 가격을 따지지 않고 모든 가게 5점"""
    STORES = [{"id": i, "name": f"가게{i}", "price": p} for i, p in enumerate((4000, 9000, 30000, None))]

    def setUp(self):
        self.ctx = {"budget_any": True, "budget": None}
        self.state, _ = price_agent.candidates(price_agent.prepare(self.ctx), self.STORES, self.ctx)

    def test_everyone_gets_five(self):
        self.assertEqual([price_agent.score(self.state, s, self.ctx)["score"] for s in self.STORES], [5] * 4)
        self.assertTrue(all(price_agent.check(self.state, s, self.ctx)[0] for s in self.STORES))

    def test_price_stays_out_of_the_talk(self):
        cheap, dear = self.STORES[0], self.STORES[2]
        self.assertIsNone(price_agent.propose(self.state, [{"store": dear}, {"store": cheap}], self.ctx))
        for a, b in ((cheap, dear), (dear, cheap), (self.STORES[3], cheap)):
            self.assertEqual(price_agent.rebut(self.state, "거리", a, b, self.ctx)["stance"], "판단 안 함")
        self.assertIn("따지지 않", price_agent.opinion(self.state, self.ctx))

    def test_a_said_budget_is_ignored_when_any_is_chosen(self):
        ctx = {"budget_any": True, "budget": 5000}
        self.assertTrue(price_agent.check(self.state, self.STORES[2], ctx)[0])
        self.assertEqual(price_agent.score(self.state, self.STORES[2], ctx)["score"], 5)


class BudgetBeforeCandidatesTest(unittest.TestCase):
    """기준 7 (2026-11-30): 예산을 넘는 가게(예산을 말했으면 가격을 모르는 가게도)는 후보 20곳을 고르기 전에 뺀다"""
    HERE = {"lat": 35.869317, "lng": 128.597574}

    def setUp(self):
        for module, name in ((phone_app.rough_weather, "prepare"), (phone_app.diaries, "seat_stores")):
            self.addCleanup(setattr, module, name, module.__dict__[name])
        phone_app.rough_weather.prepare = staticmethod(lambda ctx: None)
        phone_app.diaries.seat_stores = lambda *a: set()

    def kept(self, stores, **ctx):
        return [s["name"] for s in price_agent.before_candidates(price_agent.prepare(ctx), stores, ctx)[0]]

    def test_only_what_fits_is_left(self):
        stores = [{"id": i, "name": n, "price": p} for i, (n, p) in enumerate((("싼", 7000), ("딱", 10000), ("비싼", 10001), ("모름", None)))]
        self.assertEqual(self.kept(stores, budget=10000), ["싼", "딱"])
        self.assertEqual(self.kept(stores), ["싼", "딱", "비싼", "모름"])               # 말하지 않으면 13,000원, 모름은 남긴다
        self.assertEqual(self.kept(stores, budget=5000, budget_any=True), ["싼", "딱", "비싼", "모름"])
        self.assertEqual([s["name"] for s in stores], ["싼", "딱", "비싼", "모름"])      # 받은 목록은 그대로

    def test_menu_prices_decide_like_the_later_check(self):
        """메뉴 에이전트가 나중에 붙일 값과 같은 가격으로 거른다: 거른 뒤 예산 때문에 다시 탈락하는 가게가 없다"""
        for budget in (8000, 10000, 15000):
            result = phone_app.recommend({"location": self.HERE, "budget": budget})
            why = [w for row in result["table"] for w in row["dropped"]]
            self.assertFalse([w for w in why if "상한" in w or "가격을 몰라" in w], budget)

    def test_a_small_budget_still_gets_three(self):
        for dx in (-0.003, 0, 0.003):
            result = phone_app.recommend({"location": {**self.HERE, "lng": self.HERE["lng"] + dx}, "budget": 8000})
            self.assertGreaterEqual(len(result["ranking"]), 3, dx)

    def test_the_twenty_are_the_nearest_that_fit(self):
        result = phone_app.recommend({"location": self.HERE, "budget": 10000})
        stores = real_stores.agent_stores(self.HERE)
        ctx = {"budget": 10000, "menus": real_stores.menus()[0]}
        fits, _ = price_agent.before_candidates(price_agent.prepare(ctx), stores, ctx)
        fits, _ = __import__("menu_agent").before_candidates(__import__("menu_agent").prepare(ctx), fits, ctx)
        want, _, _ = coordinator.pick_with_expansion(fits)
        self.assertEqual({row["store"] for row in result["table"]}, {s["name"] for s in want})


class PickChangesOrderOnlyTest(unittest.TestCase):
    """기준 9 (2026-11-30): 반론을 고르면 점수는 그대로 두고 순서만 바꾼다. 1순위와 1점 넘게 차이 나면 내세우지 않는다"""

    def setUp(self):
        for module, name in ((phone_app.rough_weather, "prepare"), (phone_app.diaries, "seat_stores")):
            self.addCleanup(setattr, module, name, module.__dict__[name])
        phone_app.rough_weather.prepare = staticmethod(lambda ctx: None)
        phone_app.diaries.seat_stores = lambda *a: set()

    def asked(self):
        """반론이 나온 요청들: (요청, 묻기 전 답)"""
        for i, order in enumerate(("VBDNW", "BVDWN", "DVBNW", "NBVDW", "WDBVN", "BDNVW")):
            for budget in (10000, 15000):
                body = {"location": {"lat": 35.8693, "lng": 128.594 + i * 0.0007}, "budget": budget, "order": list(order),
                        "pref": {"likes": ["국밥·탕"], "dislikes": []}}
                result = phone_app.recommend(body)
                if result["choice"] and not result["choice"].get("tie"):
                    yield body, result

    def test_scores_stay_and_only_the_order_moves(self):
        count = 0
        for body, before in self.asked():
            store, number = before["choice"]["store"], before["choice"]["store_id"]
            scores = lambda r: sorted((x["name"], x["total"], sorted(x["scores"].items())) for x in r["ranking"])
            picked = phone_app.recommend({**body, "choice": f"pick:{number}"})
            kept = phone_app.recommend({**body, "choice": f"keep:{number}"})
            self.assertEqual(scores(picked), scores(before))
            self.assertEqual(kept["ranking"], before["ranking"])
            names = [x["name"] for x in before["ranking"]]
            place = next(i for i, x in enumerate(before["ranking"]) if x["name"] == store and i)
            self.assertEqual([x["name"] for x in picked["ranking"]], [store] + names[:place] + names[place + 1:])
            self.assertIn("점수는 바꾸지 않았어요", " ".join(picked["final"][0]["notes"]))
            count += 1
        self.assertGreater(count, 3)   # 정말 반론을 시험했다

    def test_only_close_stores_are_offered(self):
        for _, r in self.asked():
            gap = r["ranking"][0]["total"] - max(x["total"] for x in r["ranking"][1:] if x["name"] == r["choice"]["store"])
            self.assertLessEqual(round(gap, 2), 1.0)

    def test_old_raise_answer_does_nothing(self):   # 예전 웹이 보내던 답
        for body, before in self.asked():
            again = phone_app.recommend({**body, "choice": f"raise:{before['choice']['store']}"})
            self.assertEqual((again["ranking"], again["chosen"]), (before["ranking"], None))


class SharedSeatTest(unittest.TestCase):
    """기준 11 (2026-12-03 바뀜): 서로 다른 2명 이상이 공유한 일기에 '1인석 있음'을 남겨야 모두에게 2점 (전에는 1명)"""

    def seats(self, data):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "diaries.json"), "w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False)
            return diaries.seat_stores(folder)

    def post(self, rid, vis="all", tag="🪑 1인석 있음", pid="p"):
        return {"id": pid, "rid": rid, "vis": vis, "points": [tag]}

    def test_one_person_is_not_enough(self):
        self.assertEqual(self.seats({"u1": {"posts": [self.post(1001)]}}), set())

    def test_same_person_twice_is_still_one(self):
        self.assertEqual(self.seats({"u1": {"posts": [self.post(1001, pid="p1"), self.post(1001, pid="p2")],
                                            "private": [{**self.post(1001, pid="s1"), "use": True}]}}), set())

    def test_two_different_people_count(self):
        self.assertEqual(self.seats({"u1": {"posts": [self.post(1001)]}, "u2": {"posts": [self.post(1001, "friends")]}}),
                         {1001})                                                                   # 이웃 공유도 센다
        self.assertEqual(self.seats({"u1": {"posts": [self.post(1001)]}, "u2": {"posts": [self.post(1002)]}}), set())
        self.assertEqual(self.seats({"u1": {"posts": [self.post(1001)]},
                                     "u2": {"posts": [self.post(1001, tag="🤫 조용함")]}}), set())

    def test_one_living_person_plus_one_withdrawn(self):
        totals = {"gtotals": {"totals": {"1001": {"n": 1, "sum": 4, "tags": {"🪑 1인석 있음": 1}, "writers": 1, "seat": 1},
                                         "1002": {"n": 1, "sum": 4, "tags": {}, "writers": 1, "seat": 0}}}}
        self.assertEqual(self.seats({**totals, "u1": {"posts": [self.post(1001), self.post(1002, pid="q")]}}), {1001})
        self.assertEqual(self.seats(totals), set())                                               # 탈퇴자 1명만으로는 안 됨

    def test_opted_in_private_counts_as_a_person(self):
        self.assertEqual(self.seats({"u1": {"posts": [self.post(1001)]},
                                     "u2": {"posts": [], "private": [{**self.post(1001), "use": True}]}}), {1001})

    def test_private_diaries_are_never_read(self):
        self.assertEqual(self.seats({"u1": {"posts": [], "private": [{"rid": 1001, "points": ["🪑 1인석 있음"]}]}}), set())

    def test_it_gives_two_points_to_everyone(self):
        store = {"id": 1001, "name": "가", "cnt": 10}
        score = lambda **ctx: solo_agent.score(solo_agent.candidates(solo_agent.prepare(ctx), [store], ctx)[0], store, ctx)["score"]
        self.assertEqual(score(shared_seats={1001}) - score(), 2)
        self.assertEqual(score(shared_seats={1002}) - score(), 0)    # 다른 가게는 그대로


KST_MIDNIGHT = 1764514800000   # 2025-12-01 00:00 (한국 시각, 밀리초)
SCREEN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "index.html")


class LevelTest(unittest.TestCase):
    """기준 14 (2026-11-30): 남아 있는 일기 수로 레벨 10단계. 같은 가게는 하루 한 번"""

    def post(self, rid, ts):
        return {"rid": rid, "ts": ts}

    def test_same_store_counts_once_a_day(self):
        hour = 3600_000
        meals = [self.post(1, KST_MIDNIGHT), self.post(1, KST_MIDNIGHT + 23 * hour),   # 같은 날 같은 가게
                 self.post(1, KST_MIDNIGHT - 1), self.post(1, KST_MIDNIGHT + 24 * hour),   # 전날 · 다음 날
                 self.post(2, KST_MIDNIGHT)]                                           # 같은 날 다른 가게
        self.assertEqual(diaries.meal_count({"posts": meals}), 4)

    def test_private_diaries_count_and_old_visits_do_not(self):
        doc = {"posts": [self.post(1, KST_MIDNIGHT)], "private": [self.post(2, KST_MIDNIGHT), self.post(1, KST_MIDNIGHT)],
               "visits": [{"rid": 9, "ts": 1}] * 50}
        self.assertEqual(diaries.meal_count(doc), 2)
        self.assertEqual(diaries.meal_count({}), 0)

    def test_others_see_only_the_number(self):
        doc = {"nick": "a", "posts": [], "private": [self.post(1, KST_MIDNIGHT), self.post(2, KST_MIDNIGHT)]}
        seen = diaries.view({"ua": doc, "ub": {}}, "ub")["ua"]
        self.assertEqual(seen["visits"], [{}, {}])
        self.assertNotIn("private", seen)

    def test_deleting_a_diary_lowers_the_count(self):
        doc = {"posts": [self.post(1, KST_MIDNIGHT), self.post(2, KST_MIDNIGHT)], "visits": [{"rid": 1, "ts": 1}] * 9}
        doc["posts"].pop()
        self.assertEqual(diaries.meal_count(doc), 1)

    def test_screen_steps(self):
        if not os.path.exists(SCREEN):
            self.skipTest("화면 파일이 없는 곳 (배포 묶음)")
        with open(SCREEN, encoding="utf-8") as file:
            self.assertIn("const LV_AT=[0,1,3,6,10,15,25,45,70,100];", file.read())


class OnePersonPriceTest(unittest.TestCase):
    """기준 15-1 (2026-11-30): 1인 가격은 1인분 근거 메뉴(DB 일인메뉴) 하나의 값. 메뉴 목록의 중앙값을 쓰지 않는다"""

    def test_other_menus_do_not_change_the_price(self):
        menus = [{"name": "한정식", "price": 23000}, {"name": "보리굴비", "price": 35000}, {"name": "미역국정식", "price": 10000}]
        self.assertEqual(price_agent.person_price({"menu": "미역국정식", "price": 10000, "menus": menus}), 10000)
        self.assertIsNone(price_agent.person_price({"menu": "미역국정식", "price": None, "menus": menus}))

    def test_screen_and_server_show_the_same_price(self):
        screen = {s["id"]: s["price"] for s in real_stores.app_stores()[0]}
        menus = real_stores.menus()[0]
        server = {s["id"]: price_agent.person_price({**s, "menus": menus.get(s["id"], [])})
                  for s in real_stores.agent_stores({"lat": 35.869, "lng": 128.5955})}
        self.assertEqual(screen, server)

    def test_the_budget_holds_for_the_one_person_menu(self):
        price = {s["name"]: s["price"] for s in real_stores.app_stores()[0]}
        for budget in (8000, 10000, 15000):
            result = phone_app.recommend({"location": {"lat": 35.869317, "lng": 128.597574}, "budget": budget})
            self.assertTrue(result["final"])
            for f in result["final"]:
                self.assertEqual(f["price"], f"{price[f['name']]:,}원")
                self.assertLessEqual(price[f["name"]], budget, f["name"])


class HurryIsGoneTest(unittest.TestCase):
    """S12 (2026-12-01): '시간이 없어요'(hurry)는 뺀 기능이다. 예전 화면이 보내도 아무것도 바뀌지 않는다"""

    def test_sending_it_changes_nothing(self):
        for body in ({"budget": 10000}, {"budget": 15000, "order": list("DWBNV")}, {"budget": None, "budget_any": True}):
            body = {"location": {"lat": 35.869317, "lng": 128.597574}, **body}
            plain = phone_app.recommend(body)
            self.assertTrue(plain["final"])
            for value in (True, 1, "1"):
                got = phone_app.recommend({**body, "hurry": value, "urgent": value})
                self.assertEqual((got["final"], got["ranking"], got["weights"], got["notes"]),
                                 (plain["final"], plain["ranking"], plain["weights"], plain["notes"]))
            self.assertFalse([n for n in plain["notes"] if "시간이 없" in n])

    def test_nothing_in_the_code_reads_it(self):
        import glob
        here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents")
        for path in [p for p in glob.glob(os.path.join(here, "*.py")) if not os.path.basename(p).startswith("test_")] + \
                [os.path.join(here, "distance_agent.js")]:
            if os.path.exists(path):
                with open(path, encoding="utf-8") as file:
                    code = file.read()
                for word in ("hurry", "urgent", "Urgent", "시간이 없", "급하시면"):
                    self.assertFalse(word in code, (os.path.basename(path), word))


class PriceChipTest(unittest.TestCase):
    """기준 15 (2026-11-30): 지도 가격 단추는 추천 예산 선택지와 같은 '이하'. 단추를 고르면 가격을 모르는 가게는 뺀다"""

    def test_chips_are_the_budget_choices(self):
        if not os.path.exists(SCREEN):
            self.skipTest("화면 파일이 없는 곳 (배포 묶음)")
        with open(SCREEN, encoding="utf-8") as file:
            html = file.read()
        pick = lambda name: re.search(r"const %s=(\[\[.*?\]\]);" % name, html).group(1)
        choices = re.findall(r"\['([^']+)',(\d+)\]", pick("BUDGET_CHOICES"))
        self.assertEqual([int(v) for _, v in choices], [8000, 10000, 15000, 20000])
        self.assertEqual(re.findall(r"\['([^']+)',(\d+)\]", pick("PRICE_CHIPS")), [("전체", "0")] + choices)
        self.assertIn("(!pickBand||(r.price!=null&&r.price<=max))", html)


class WalkMinutesTest(unittest.TestCase):
    """기준 (2026-12-03): 도보 시간은 식 하나. 직선거리 x 1.3(돌아가는 길) ÷ 분당 70m, 올림, 최소 1분.
    전에는 지도 탭·가게 목록이 ÷ 67m(돌아가는 길 없음)이라 추천과 분이 달랐다 (300m: 5분 vs 6분)"""
    PLACE = {"lat": 35.869, "lng": 128.5955}

    def test_minutes(self):
        self.assertEqual([distance_rules.walk_min(m) for m in (0, 50, 300, 530, None)], [1, 1, 6, 10, None])

    def test_store_lists_use_the_distance_agent_rule(self):
        stores = real_stores.agent_stores(self.PLACE)
        self.assertTrue(stores)
        self.assertEqual([s["walk_min"] for s in stores], [distance_rules.walk_min(s["dist_m"]) for s in stores])
        rows = app_data.stores({"location": self.PLACE, "restaurants": [{"id": 1, "name": "가", "lat": 35.872, "lng": 128.598},
                                                                        {"id": 2, "name": "나", "dist": 300},
                                                                        {"id": 3, "name": "다"}]})
        self.assertEqual([r["walk_min"] for r in rows], [distance_rules.walk_min(rows[0]["dist_m"]), 6, None])

    def test_distance_agent_report_says_the_same(self):
        places = [{"id": str(i), "place_name": f"가게{i}", "distance": d, "x": "128.5", "y": "35.8"}
                  for i, d in enumerate((0, 120, 300, 530, 999))]
        report = distance_rules.build_report(places, {"lat": 35.8, "lng": 128.5, "accuracy_m": 10, "source": "gps"},
                                             {"radius_m": 1000, "truncated": False})
        walks = {c["name"]: c["walk_min"] for c in report["candidates"]}
        self.assertEqual(walks, {p["place_name"]: distance_rules.walk_min(p["distance"]) for p in places})

    def test_screen_uses_the_same_rule(self):
        if not os.path.exists(SCREEN):
            self.skipTest("화면 파일이 없는 곳 (배포 묶음)")
        with open(SCREEN, encoding="utf-8") as file:
            self.assertIn("const walk = d=>Math.max(1,Math.ceil(Math.round(d*1.3)/70));", file.read())


class DiaryKindTest(unittest.TestCase):
    """기준 (2026-12-03): 혼밥일기 속 가게의 음식 종류는 후보와 같은 대표 메뉴(메뉴 에이전트가 고른 첫 1인분 메뉴)로 정한다.
    전에는 일기는 DB 대표 메뉴로 정해서, 같은 가게가 일기에선 '냉면·국수', 후보에선 '돈까스'가 되기도 했다"""

    def test_diary_and_candidate_get_the_same_kind(self):
        store = {"id": 1, "area": 0, "name": "가 식당", "cat": "음식점 > 한식", "category": "한식", "menu": "물냉면",
                 "price": 9000, "soup": False, "lat": 35.869, "lng": 128.5955, "rate": None, "cnt": 3,
                 "solo_seat": None, "dist_m": 50, "dist_from": "내 위치", "walk_min": 1, "real": True, "seen": None}
        menus = {1: [{"name": "돈까스 정식", "price": 9000, "soup": False}, {"name": "물냉면", "price": 8000, "soup": False}]}
        seen = {}

        class Stop(Exception):
            pass

        def grab(diary, kinds, today):
            seen.update(kinds)
            raise Stop

        with mock.patch.object(phone_app.real_stores, "agent_stores", return_value=[store]),                 mock.patch.object(phone_app.real_stores, "menus", return_value=(menus, "12/03")),                 mock.patch.object(phone_app.taste, "build_profile", side_effect=grab):
            with self.assertRaises(Stop):
                phone_app.recommend({"location": {"lat": 35.869, "lng": 128.5955, "accuracy_m": 20}})
        shared, _ = menu_agent.share(menu_agent.prepare({"menus": menus}), [store], {})
        self.assertEqual(taste_agent.main_kind(store), "냉면·국수")           # DB 대표 메뉴로 보면
        self.assertEqual(taste_agent.main_kind(shared[0]), "돈까스")          # 후보로 넘어갈 때
        self.assertEqual(seen[1], "돈까스")                                    # 일기도 후보와 같게
        self.assertEqual(seen["가 식당"], "돈까스")


class FlatShareTest(unittest.TestCase):
    """기준 (2026-12-03, 점수 2단계): 이번 후보 모두에게 같은 점수를 준 에이전트는 몫이 0.
    예산 '상관없음'이면 가격이 모두 5점이라, 가격을 1위로 골라도 그 몫은 나머지에 나눈다"""
    PLACE = {"lat": 35.869317, "lng": 128.597574, "accuracy_m": 20}

    def test_budget_any_leaves_price_out(self):
        result = phone_app.recommend({"location": self.PLACE, "budget_any": True, "order": list("VBDNW")})
        self.assertTrue(result["ranking"])
        self.assertNotIn("가격", result["weights"])
        self.assertTrue(all("가격" not in r["scores"] for r in result["ranking"]))
        self.assertAlmostEqual(sum(result["weights"].values()), 100)

    def test_a_budget_keeps_price_in(self):
        result = phone_app.recommend({"location": self.PLACE, "budget": 10000, "order": list("VBDNW")})
        self.assertIn("가격", result["weights"])


if __name__ == "__main__":
    unittest.main()
