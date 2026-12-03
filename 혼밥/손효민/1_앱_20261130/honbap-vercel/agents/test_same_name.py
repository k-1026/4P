"""이름이 같은 다른 가게를 번호로 구별하는지 시험 (인터넷 없이): python test_same_name.py
391곳 중 개정(1045·1129), 상주식당(1050·1325), 중화반점(1070·1078)이 이름이 같은 다른 가게다."""
import unittest
from datetime import datetime
from unittest import mock

import ad_slot
import ads
import coordinator
import phone_app
import real_stores
import verify_agent
from test_persuade import NOW

PAIRS = ((1045, 1129), (1050, 1325), (1070, 1078))
CENTER = {"lat": 35.8685, "lng": 128.5955}


class Whole(unittest.TestCase):
    def setUp(self):
        for target, name, value in ((phone_app.rough_weather, "prepare", staticmethod(lambda ctx: None)),
                                    (phone_app.diaries, "seat_stores", lambda *a: set()),
                                    (real_stores, "agent_stores", self.only_pairs)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    real = staticmethod(real_stores.agent_stores)

    def only_pairs(self, place, path=real_stores.DB):
        """이름이 같은 가게들만 가까이 둔 목록 (모두 100m)"""
        return [{**s, "dist_m": 100 + i, "walk_min": 2} for i, s in enumerate(self.real(place, path)) if s["id"] in sum(PAIRS, ())]

    def run_with(self, ad_ids=(), **body):
        with mock.patch.object(ads, "load", return_value={"ads": list(ad_ids), "banners": []}):
            return phone_app.recommend({"location": CENTER, "budget": None, "budget_any": True, "order": list("NBVDW"), **body},
                                       datetime(2026, 12, 1, 12))

    def post(self, rid, rate, day=1, points=()):
        return {"id": f"p{rid}{day}", "ts": datetime(2026, 10, day, 12).timestamp() * 1000, "rid": rid, "rate": rate,
                "text": "혼자 먹기에 어떤지 적은 글이에요", "points": list(points)}

    def scores(self, result, agent):
        return {r["id"]: r["scores"][agent] for r in result["ranking"]}

    def test_every_answer_carries_the_number(self):
        got = self.run_with()
        self.assertEqual({r["id"] for r in got["ranking"]}, set(sum(PAIRS, ())))
        for f in got["final"] + got["table"]:
            self.assertIn(f["id"], sum(PAIRS, ()))
        for f in got["final"]:
            store = next(s for s in real_stores.app_stores()[0] if s["id"] == f["id"])
            self.assertEqual((f["name"], f["price"]), (store["name"], f"{store['price']:,}원"))

    def test_my_stars_stay_with_the_store_i_visited(self):
        for a, b in PAIRS:
            for mine, other in ((a, b), (b, a)):
                got = self.scores(self.run_with(posts=[self.post(mine, 5, 1), self.post(mine, 5, 2)]), "취향")
                self.assertEqual((got[mine], got[other]), (10, 6), (mine, other))

    def test_stars_of_the_two_stores_are_not_mixed(self):
        for a, b in PAIRS:
            got = self.scores(self.run_with(posts=[self.post(a, 5, 1), self.post(b, 1, 2)]), "취향")
            self.assertGreater(got[a], 6, (a, b))
            self.assertLess(got[b], 6, (a, b))

    def test_my_seat_note_stays_with_the_store(self):
        plain = self.scores(self.run_with(), "혼밥")
        for a, b in PAIRS:
            for mine, other in ((a, b), (b, a)):
                got = self.scores(self.run_with(posts=[self.post(mine, 3, 1, ["🪑 1인석 있음"])]), "혼밥")
                self.assertEqual((got[mine] - plain[mine], got[other] - plain[other]), (2, 0), (mine, other))

    def test_food_kind_of_a_recent_meal_comes_from_the_store_i_visited(self):
        """상주식당 1050은 추어탕(국밥·탕), 1325는 칼국수(라멘·우동). 어제 먹은 종류의 감점은 간 가게의 종류로"""
        for rid, same, other in ((1050, 1050, 1325), (1325, 1325, 1050)):
            post = {**self.post(rid, 3), "ts": datetime(2026, 11, 30, 12).timestamp() * 1000}
            got = self.scores(self.run_with(posts=[post]), "취향")
            self.assertLess(got[same], got[other], rid)

    def test_verified(self):
        posts = [self.post(1050, 5, 1), self.post(1325, 1, 2), self.post(1070, 4, 3)]
        got = self.run_with(posts=posts)
        self.assertEqual(got["verify"]["violations"], [])
        for option in (got["choice"] or {}).get("options", []):
            done = self.run_with(posts=posts, choice=option["value"])
            self.assertEqual(done["verify"]["violations"], [], option)

    def test_an_ad_of_the_other_branch_is_still_allowed(self):
        got = self.run_with()
        taken = {f["id"] for f in got["final"]}
        for a, b in PAIRS:
            for mine, other in ((a, b), (b, a)):
                if mine in taken and other not in taken:
                    ad = self.run_with(ad_ids=[mine, other])["ad"]
                    self.assertEqual(ad["id"], other)


class Agent:
    """점수를 정해 준 가짜 에이전트"""
    def __init__(self, points, proposed=None):
        self.points, self.proposed = points, proposed

    def prepare(self, ctx):
        return {}

    def opinion(self, state, ctx):
        return ""

    def score(self, state, store, ctx):
        return {"score": self.points[store["id"]], "확실도": "높음", "why": ""}

    def rebut(self, state, sender, proposed, current, ctx):
        return {"stance": "판단 안 함", "확실도": "높음", "message": ""}


def stores(*names):
    return [{"id": i, "name": n, "area": 0, "dist_m": 100 + i, "walk_min": 2, "single_ok": True, "menu": "식사", "price": 8000, "cnt": 10}
            for i, n in enumerate(names, 1)]


def run(points, names, choice=None, **agent):
    module = Agent(dict(enumerate(points, 1)))
    if agent.get("propose"):
        pick = agent["propose"]
        module.propose = lambda state, rows, ctx: {"proposed": next(r["store"] for r in rows if r["store"]["id"] == pick),
                                                   "current": rows[0]["store"], "message": "이쪽"}
    return coordinator.run({"now": NOW, "choice": choice}, stores(*names), [{"name": "혼밥", "weight": 35, "module": module}], [])


class Pick(unittest.TestCase):
    def test_tied_twins_are_picked_by_number(self):
        for mine in (1, 2):
            first = run([9, 9, 8], ["중화반점", "중화반점", "다른집"])
            self.assertEqual(len({o["value"] for o in first["choice"]["options"]}), 2)
            option = next(o for o in first["choice"]["options"] if o["id"] == mine)
            done = run([9, 9, 8], ["중화반점", "중화반점", "다른집"], option["value"])
            self.assertEqual((done["chosen"], done["final"][0]["id"], done["choice"]["store_id"]), ("pick", mine, mine))
            self.assertEqual(done["verify"]["violations"], [])

    def test_objection_between_twins(self):
        names = ["개정", "개정", "다른집"]
        first = run([9, 8, 7], names, propose=2)
        self.assertEqual((first["choice"]["store_id"], first["choice"]["current_id"]), (2, 1))
        done = run([9, 8, 7], names, first["choice"]["options"][0]["value"], propose=2)
        self.assertEqual([f["id"] for f in done["final"]], [2, 1, 3])
        self.assertEqual(done["verify"]["violations"], [])

    def test_a_shared_name_alone_is_not_an_answer(self):
        self.assertIsNone(run([9, 9, 8], ["중화반점", "중화반점", "다른집"], "pick:중화반점")["chosen"])
        self.assertIsNone(run([9, 8, 7], ["개정", "개정", "다른집"], "pick:개정", propose=2)["chosen"])   # 반론에서도

    def test_a_unique_name_still_works(self):
        """예전 화면이 이름으로 보낸 답도, 그 이름이 하나뿐이면 받는다"""
        self.assertEqual(run([9, 9, 8], ["가", "나", "다"], "pick:나")["final"][0]["id"], 2)

    def test_a_number_not_asked_about_is_ignored(self):
        for choice in ("pick:3", "pick:99", "keep:3"):
            self.assertIsNone(run([9, 9, 8], ["가", "나", "다"], choice)["chosen"], choice)


class Check(unittest.TestCase):
    def rows(self):
        return [{"store": s, "total": t, "scores": {"혼밥": {"score": t, "확실도": "높음"}}} for s, t in zip(stores("개정", "개정", "다"), (8, 9, 7))]

    def final(self, rows):
        return [{"id": r["store"]["id"], "name": r["store"]["name"], "walk": "약 2분", "price": "8,000원", "notes": [],
                 "head": f"{r['store']['name']} (도보 약 2분, 8,000원) - {r['total']}점"} for r in rows]

    def codes(self, rows, final=None, dropped=(), **kw):
        got = verify_agent.check(rows, list(dropped), final or self.final(rows), {"혼밥": 100}, {}, **kw)
        return {x["code"] for x in got["violations"]}

    def test_the_picked_twin_is_known_by_number(self):
        rows = self.rows()
        self.assertEqual(self.codes(rows, choice={"store": "개정", "store_id": 1}, chosen="pick"), set())
        self.assertEqual(self.codes(rows, choice={"store": "개정", "store_id": 2}, chosen="pick"), {"R5"})

    def test_the_answer_must_carry_the_right_number(self):
        rows = sorted(self.rows(), key=lambda r: -r["total"])
        final = self.final(rows)
        final[0]["id"] = 1
        self.assertEqual(self.codes(rows, final), {"R5"})

    def test_a_dropped_twin_does_not_drop_the_other(self):
        rows = sorted(self.rows(), key=lambda r: -r["total"])[:1] + self.rows()[2:]
        gone = [({"id": 1, "name": "개정"}, ["탈락"])]
        self.assertNotIn("R3", self.codes(rows, dropped=gone, notes=["2곳뿐"]))

    def test_r9_by_number(self):
        S = [{**s, "category": "한식"} for s in stores("개정", "개정")]
        result = {"ok": True, "final": [{"id": 1, "name": "개정"}]}
        self.assertEqual([s["id"] for s in ad_slot.fitting([1, 2], S, {1}, {})], [2])
        self.assertEqual(ad_slot.attach(result, S, {}, [1, 2], NOW)["ad"]["id"], 2)


if __name__ == "__main__":
    unittest.main()
