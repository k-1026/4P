"""가격 에이전트 시험: python -m unittest test_price
기준: 1126proto (prompts/budget.md, criteria.json의 budget)"""
import unittest
from datetime import datetime

import coordinator
import price_agent as p

NOW = datetime(2026, 11, 26, 12, 10)
EXAMPLE = (("A 국밥", 9000), ("B 라멘", 9500), ("C 찌개", 9000), ("D 돈까스", 8000), ("E 덮밥", 12000))


def store(i, name, price, **more):
    return {"id": i, "name": name, "price": price, **more}


def prepared(prices=EXAMPLE, **ctx):
    ctx = {"now": NOW, "mbti": "WBNV", "budget": None, **ctx}
    stores = [store(i, n, v) for i, (n, v) in enumerate(prices, 1)]
    state, _ = p.candidates(p.prepare(ctx), stores, ctx)
    return state, {s["name"]: s for s in stores}, ctx


class Score(unittest.TestCase):
    def test_design_example(self):  # 설계 문서 3.6 표 (상한 1만 원)
        state, s, ctx = prepared()
        got = {n: p.score(state, s[n], ctx)["score"] for n in ("A 국밥", "B 라멘", "C 찌개", "D 돈까스")}
        self.assertEqual(got, {"A 국밥": 5, "B 라멘": 3, "C 찌개": 5, "D 돈까스": 10})
        self.assertFalse(p.check(state, s["E 덮밥"], ctx)[0])

    def test_caps(self):
        for code, budget, ok in (("WBNV", None, False), (None, None, True), ("WBNP", None, True),
                                 (None, 11000, False), ("WBNP", 11000, False)):
            state, s, ctx = prepared(mbti=code, budget=budget)
            self.assertEqual(p.check(state, s["E 덮밥"], ctx)[0], ok, (code, budget))

    def test_any_budget_drops_nothing(self):
        """예산 상관없음: 탈락 없음, 가격은 따지지 않고 모든 가게 5점, 가중치는 남긴다 (플렉스파도 같음)"""
        for code in (None, "WBNV", "WBNP"):
            state, s, ctx = prepared(budget_any=True, mbti=code)
            s["Z 모름"] = {"id": 999, "name": "Z 모름", "price": None, "menu": "모름"}   # 가격 모름도 5점
            self.assertTrue(p.check(state, s["E 덮밥"], ctx)[0])
            self.assertEqual({p.score(state, x, ctx)["score"] for x in s.values()}, {5})   # 사용자가 정한 값
            self.assertFalse(p.weightless(state, ctx))
            self.assertIn("상관없", p.opinion(state, ctx))
            self.assertEqual(p.rebut(state, "거리", s["B 라멘"], s["A 국밥"], ctx)["stance"], "판단 안 함")
            self.assertIsNone(p.propose(state, [{"store": x} for x in s.values()], ctx))
            self.assertEqual(p.before_candidates(state, list(s.values()), ctx)[0], list(s.values()))

    def test_budget_filters_before_candidates(self):
        """상한을 넘는 가게는 후보를 고르기 전에 빠진다. 가격 모름은 남는다."""
        state, s, ctx = prepared(budget=9000)
        unknown = {"id": 999, "name": "Z 모름", "price": None, "menu": "모름"}
        kept, said = p.before_candidates(state, list(s.values()) + [unknown], ctx)
        self.assertIn(unknown, kept)
        for x in s.values():
            price = p.person_price(x)
            self.assertEqual(x in kept, price is None or price <= 9000, x["name"])
        self.assertIn("9,000원", said)

    def test_prefilter_matches_check(self):
        """후보 전 거르기와 ③ check가 같은 가격을 쓴다 (메뉴 에이전트가 대표 메뉴 이름을 바꿔도)."""
        import menu_agent
        cases = [({"id": 1, "name": "가", "price": 3000, "menu": "식사"}, [{"name": "꼬치", "price": 1500}]),
                 ({"id": 2, "name": "나", "price": 3000, "menu": "꼬치"}, [{"name": "식사", "price": None}])]
        for shop, items in cases:
            ctx = {"now": NOW, "budget": 2000, "mbti": None, "menus": {shop["id"]: items}}
            kept, _ = p.before_candidates({}, [shop], ctx)
            shared, _ = menu_agent.share(menu_agent.prepare(ctx), [shop], ctx)
            self.assertEqual(bool(kept), p.check({}, shared[0], ctx)[0], shop["name"])

    def test_median_of_menus(self):
        state, _ = p.candidates({}, [], {"now": NOW})
        menus = [{"name": "a", "price": 5000}, {"name": "b", "price": 9000}, {"name": "c", "price": 20000}]
        self.assertEqual(p.person_price(store(1, "x", 1000, menus=menus)), 9000)
        self.assertEqual(p.person_price(store(1, "x", 7000, menus=[])), 7000)
        self.assertIsNone(p.person_price(store(1, "x", None)))

    def test_piece_prices_are_not_a_meal(self):
        for name in ("항정살 꼬치", "삼겹살 3ea", "노란 접시", "초밥류", "롤 & 군함류"):
            self.assertIsNone(p.person_price(store(1, "x", 2000, menu=name, menus=[{"name": name, "price": 2000}])), name)
        for name, price in (("신천궁전떡볶이", 2500), ("마실김밥", 3000), ("양꼬치 10개", 15000), ("모둠초밥", 3900)):
            self.assertEqual(p.person_price(store(1, "x", price, menu=name)), price, name)
        mixed = [{"name": "항정살 꼬치", "price": 1300}, {"name": "마라탕", "price": 9000}]
        self.assertEqual(p.person_price(store(1, "x", 1300, menu="항정살 꼬치", menus=mixed)), 9000)

    def test_piece_price_store_is_unknown_everywhere(self):
        state, s, ctx = prepared()
        skewer = store(9, "꼬치집", 1300, menu="항정살 꼬치", walk_min=2)
        self.assertEqual(p.score(state, skewer, ctx)["score"], 0)
        self.assertIn("낱개", p.score(state, skewer, ctx)["why"])
        self.assertEqual(coordinator.label(skewer, price=p.describe(state, skewer, ctx)), "꼬치집 (도보 2분)")

    def test_few_priced_uses_absolute_rule(self):
        state, s, ctx = prepared((("싼", 8000), ("중", 9500), ("모름", None)))
        self.assertEqual(p.score(state, s["싼"], ctx)["score"], 10)
        self.assertEqual(p.score(state, s["중"], ctx)["score"], 5)

    def test_unknown_price_is_zero_not_drop(self):
        state, s, ctx = prepared(EXAMPLE + (("F", None),))
        result = p.score(state, s["F"], ctx)
        self.assertEqual((result["score"], result["확실도"]), (0, "낮음"))
        self.assertTrue(p.check(state, s["F"], ctx)[0])
        self.assertEqual(p.describe(state, s["F"], ctx), "가격 모름")

    def test_confidence_by_date(self):
        state, _, ctx = prepared()
        for seen, sure in (("2026-11-20", "높음"), ("2025-01-02", "중간"), (None, "중간")):
            self.assertEqual(p.score(state, store(1, "A 국밥", 9000, seen=seen), ctx)["확실도"], sure, seen)


class Debate(unittest.TestCase):
    def test_small_gap(self):
        state, s, ctx = prepared()
        answer = p.rebut(state, "거리", s["B 라멘"], s["A 국밥"], ctx)
        self.assertEqual(answer["stance"], "판단 안 함")
        self.assertIn("1만 원 이내", answer["message"])
        self.assertIn("차이는 작아요", answer["message"])

    def test_oppose_and_agree_with_numbers_and_sender(self):
        state, s, ctx = prepared()
        against = p.rebut(state, "거리", s["B 라멘"], s["D 돈까스"], ctx)
        self.assertEqual(against["stance"], "반대")
        for word in ("거리", "9,500원", "8,000원", "1,500원"):
            self.assertIn(word, against["message"])
        self.assertEqual(p.rebut(state, "취향", s["D 돈까스"], s["B 라멘"], ctx)["stance"], "동의")

    def test_unknown_price_no_judgement(self):
        state, s, ctx = prepared(EXAMPLE + (("F", None),))
        self.assertEqual(p.rebut(state, "거리", s["F"], s["A 국밥"], ctx)["stance"], "판단 안 함")

    def test_old_price_lowers_confidence_only_when_gap_matters(self):
        state, s, ctx = prepared()
        old = {**s["D 돈까스"], "seen": "2024-05-01"}
        answer = p.rebut(state, "거리", s["B 라멘"], old, ctx)
        self.assertEqual(answer["확실도_낮춤"]["가게"], "D 돈까스")
        self.assertNotIn("확실도_낮춤", p.rebut(state, "거리", s["B 라멘"], s["D 돈까스"], ctx))

    def test_propose_only_on_clear_gap(self):
        state, s, ctx = prepared()
        rows = [{"store": s[n], "total": t} for n, t in (("B 라멘", 8.0), ("A 국밥", 7.8), ("D 돈까스", 7.0))]
        offer = p.propose(state, rows, ctx)
        self.assertIs(offer["proposed"], s["D 돈까스"])
        self.assertIs(offer["current"], s["B 라멘"])
        self.assertIn("1,500원", offer["message"])
        self.assertIsNone(p.propose(state, [{"store": s["A 국밥"]}, {"store": s["B 라멘"]}], ctx))

    def test_premium_stays_out(self):
        state, s, ctx = prepared(mbti="WBNP")
        self.assertTrue(p.weightless(state, ctx))
        self.assertEqual(p.rebut(state, "거리", s["E 덮밥"], s["A 국밥"], ctx)["stance"], "판단 안 함")
        self.assertIsNone(p.propose(state, [{"store": s["E 덮밥"]}, {"store": s["D 돈까스"]}], ctx))


class WithCoordinator(unittest.TestCase):
    def run_one(self, code, budget=None):
        stores = [store(i, n, v, dist_m=100 * i, walk_min=i) for i, (n, v) in enumerate(EXAMPLE, 1)]
        agents = [{"name": "가격", "weight": 20, "module": p},
                  {"name": "날씨", "weight": 10, "module": _flat()}]
        return coordinator.run({"now": NOW, "mbti": code, "budget": budget}, stores, agents, [])

    def test_loaded_by_file_name(self):
        agents, _ = coordinator.load_agents((("가격", "price_agent", 20),))
        self.assertIs(agents[0]["module"], p)

    def test_over_budget_dropped(self):
        result = self.run_one("WBNV")  # 상한을 넘는 E 덮밥은 후보를 고르기 전에 빠진다 (탈락 목록에도 없음)
        self.assertEqual(result["dropped"], [])
        self.assertNotIn("E 덮밥", [r["store"]["name"] for r in result["ranking"]])
        self.assertIn("넘는 가게는 빼고 후보를 찾아", result["text"])
        self.assertEqual(result["ranking"][0]["store"]["name"], "D 돈까스")

    def test_premium_weight_goes_to_others(self):
        result = self.run_one("WBNP")
        self.assertEqual(result["weights"], {"날씨": 100})
        self.assertEqual(result["dropped"], [])
        self.assertIn("가격으로 가게를 가르지 않", result["text"])

    def test_premium_with_spoken_budget_still_scores(self):
        self.assertIn("가격", self.run_one("WBNP", 10000)["weights"])


def _flat():
    import types
    return types.SimpleNamespace(prepare=lambda ctx: {}, opinion=lambda s, c: "",
                                 score=lambda s, store, c: {"score": 5, "확실도": "높음", "why": ""})


if __name__ == "__main__":
    unittest.main()
