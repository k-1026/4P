"""혼밥 에이전트 시험: python -m unittest test_solo
기준: 혼밥 점수 = 후기 점수 8점(12-03부터 '혼밥하기 좋아요' 수 고정 척도) + 1인석 2점"""
import json
import os
import tempfile
import unittest
import unittest.mock
from datetime import datetime

import coordinator
import diaries
import solo_agent as s

NOW = datetime(2026, 11, 26, 12, 10)


def store(i, cnt, **more):
    return {"id": i, "name": f"가게{i}", "cnt": cnt, **more}


def prepared(counts, diary=None, **ctx):
    ctx = {"now": NOW, "diary": diary or [], **ctx}
    stores = [store(i, c) for i, c in enumerate(counts, 1)]
    state, _ = s.candidates(s.prepare(ctx), stores, ctx)
    return state, stores, ctx


class Score(unittest.TestCase):
    def test_twenty_stores_make_eight_steps(self):  # 12-03 고정 척도 표
        table = {10: 1, 20: 2, 40: 3, 75: 4, 140: 5, 270: 6, 520: 7, 1000: 8, 4521: 8, 5: 0, None: 0}
        for count, want in table.items():
            self.assertEqual(s.review_points(count), want, count)
        state, stores, ctx = prepared(table.keys())
        self.assertEqual([s.score(state, x, ctx)["score"] for x in stores], list(table.values()))

    def test_ties_and_single_store(self):
        state, stores, ctx = prepared([50, 50, 10, 5])
        self.assertEqual([s.score(state, x, ctx)["score"] for x in stores], [3, 3, 1, 0])
        state, stores, ctx = prepared([7])
        self.assertEqual(s.score(state, stores[0], ctx)["score"], 1)

    def test_same_store_same_score_in_any_group(self):  # 12-03: 옆 가게에 따라 점수가 바뀌지 않는다
        a = prepared([300, 10, 5000])
        b = prepared([300, 290, 310, 20])
        self.assertEqual(s.score(a[0], a[1][0], a[2])["score"], s.score(b[0], b[1][0], b[2])["score"])
        self.assertEqual(s.score(a[0], a[1][0], a[2])["score"], 6)

    def test_seat_adds_two_from_data_or_diary(self):
        state, stores, ctx = prepared([1000, 20, 10], diary=[{"가게": "가게3", "혼밥포인트": ["1인석 있음"]}])
        self.assertEqual(s.score(state, {**stores[0], "solo_seat": "있음"}, ctx)["score"], 10)
        self.assertEqual(s.score(state, {**stores[0], "solo_seat": "없음"}, ctx)["score"], 8)
        got = s.score(state, stores[2], ctx)
        self.assertEqual(got["score"], 1 + 2)
        self.assertIn("1인석", got["why"])
        self.assertIn("후기 점수 1점", got["why"])

    def test_unknown_count_and_two_person_only(self):
        state, stores, ctx = prepared([30, None])
        self.assertEqual((s.score(state, stores[1], ctx)["score"], s.score(state, stores[1], ctx)["확실도"]), (0, "낮음"))
        self.assertFalse(s.check(state, {**stores[0], "single_ok": False}, ctx)[0])
        self.assertTrue(s.check(state, stores[0], ctx)[0])


class Debate(unittest.TestCase):
    def test_rebut_by_points(self):
        state, stores, ctx = prepared([1200, 20, 80, 30])  # 8, 2, 4, 3점
        against = s.rebut(state, "거리", stores[1], stores[0], ctx)
        self.assertEqual(against["stance"], "반대")
        for word in ("거리", "20명", "1,200명"):
            self.assertIn(word, against["message"])
        self.assertEqual(s.rebut(state, "거리", stores[0], stores[1], ctx)["stance"], "동의")
        self.assertEqual(s.rebut(state, "거리", stores[3], stores[2], ctx)["stance"], "판단 안 함")

    def test_seat_difference_is_enough_to_take_a_side(self):
        state, stores, ctx = prepared([80, 70, 60, 50, 40, 30, 20, 10])
        seated = {**stores[1], "solo_seat": "있음"}          # 70명 4 + 2 = 6점 vs 80명 4점
        got = s.rebut(state, "거리", seated, stores[0], ctx)
        self.assertEqual(got["stance"], "동의")
        self.assertIn("1인석 있음", got["message"])

    def test_join_with_my_own_store_or_agree(self):
        state, stores, ctx = prepared([80, 70, 60, 50, 40, 30, 20, 10])
        rows = [{"store": stores[i]} for i in (3, 5, 0)]     # 1순위 50명 3점, 상대 제안 30명 3점, 내가 보는 곳 80명 4점
        own = s.join(state, rows, {"proposed": stores[5], "current": stores[3]}, ctx)
        self.assertIs(own["proposed"], stores[0])
        self.assertEqual(own["stance"], "제안")
        self.assertIn("저도", own["message"])
        same = s.join(state, rows, {"proposed": stores[0], "current": stores[3]}, ctx)
        self.assertEqual(same["stance"], "동의")
        best_first = [{"store": stores[0]}, {"store": stores[3]}]
        self.assertIsNone(s.join(state, best_first, {"proposed": stores[3], "current": stores[0]}, ctx))

    def test_propose_only_on_clear_gap(self):
        state, stores, ctx = prepared([1200, 20, 80, 30])  # 8, 2, 4, 3점
        rows = [{"store": stores[i]} for i in (1, 3, 0)]
        offer = s.propose(state, rows, ctx)
        self.assertIs(offer["proposed"], stores[0])
        self.assertIsNone(s.propose(state, [{"store": stores[3]}, {"store": stores[2]}], ctx))


class WithCoordinator(unittest.TestCase):
    def test_only_one_store_is_proposed(self):
        import types
        stores = [store(i, c, area=0, dist_m=100 * i) for i, c in enumerate((50, 10, 300), 1)]
        other = types.SimpleNamespace(
            prepare=lambda ctx: {}, opinion=lambda a, c: "",
            score=lambda a, x, c: {"score": {1: 10, 2: 9, 3: 0}[x["id"]], "확실도": "높음", "why": ""},
            propose=lambda a, rows, c: {"proposed": next(r["store"] for r in rows if r["store"]["id"] == 2),
                                      "current": rows[0]["store"], "message": "거리 반론"})
        agents = [{"name": "혼밥", "weight": 10, "module": s}, {"name": "거리", "weight": 90, "module": other}]
        with unittest.mock.patch.object(coordinator, "PROPOSE_GAP", 10):
            result = coordinator.run({"now": NOW, "order": None}, stores, agents, [])
        said = [(d["agent"], d["stance"]) for d in result["debate"]]
        self.assertEqual(said[0], ("거리", "제안"))
        self.assertNotIn("제안", [stance for _, stance in said[1:]])   # 다른 가게는 꺼내지 않는다

    def test_loaded_by_file_name_and_scores_differ(self):
        agents, _ = coordinator.load_agents((("혼밥", "solo_agent", 35),))
        self.assertIs(agents[0]["module"], s)
        stores = [store(i, c, area=0, dist_m=100 * i) for i, c in enumerate((10, 300, 40), 1)]
        result = coordinator.run({"now": NOW}, stores, agents, [])
        self.assertEqual([r["store"]["name"] for r in result["ranking"]], ["가게2", "가게3", "가게1"])


class SharedSeatTest(unittest.TestCase):
    def test_shared_diary_seat_adds_two_points(self):
        store = {"id": 7, "name": "가게", "cnt": 10}
        plain = s.prepare({})
        shared = s.prepare({"shared_seats": {7}})
        self.assertEqual(s.points(shared, store) - s.points(plain, store), 2)

    def test_only_shared_posts_count(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        data = {"u1": {"posts": [{"rid": 1, "points": ["🪑 1인석 있음"]}, {"rid": 2, "points": ["🤫 조용함"]}],
                       "private": [{"rid": 3, "points": ["🪑 1인석 있음"]}]},
                "u2": {"posts": [{"rid": 1, "points": ["🪑 1인석 있음"]}],
                       "private": [{"rid": 3, "points": ["🪑 1인석 있음"]}]}}      # 12-03: 서로 다른 2명이어야 인정
        with open(os.path.join(folder.name, "diaries.json"), "w", encoding="utf-8") as file:
            json.dump(data, file)
        self.assertEqual(diaries.seat_stores(folder.name), {1})


if __name__ == "__main__":
    unittest.main()
