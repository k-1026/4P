"""검증 에이전트 시험: python test_verify.py
기준: 팀 설계 verifier.md의 R1~R8. 승인·반려만 내고 점수는 고치지 않는다.
웹(1_앱)의 시험을 옮기고, 앱 통합 기준에 맞춘 것(S13)을 더했다."""
import copy
import unittest
from datetime import datetime
from unittest import mock

import ads
import coordinator
import phone_app
import price_agent
import scenario_demo
import verify_agent as v


def rows(*specs):
    """(이름, 후기 수, 거리 m, 도보 분, 가격, 점수들) -> 점수 낸 후보"""
    out = []
    for i, (name, cnt, dist, walk, price, scores) in enumerate(specs, 1):
        store = {"id": i, "name": name, "cnt": cnt, "dist_m": dist, "walk_min": walk, "price": price, "menu": "식사",
                 "menus": [{"name": "식사", "price": price, "soup": False}]}
        out.append({"store": store, "scores": {a: {"score": s, "확실도": "높음", "why": ""} for a, s in scores.items()},
                    "total": round(sum(s * W[a] / 100 for a, s in scores.items()), 2)})
    return out


W = {"혼밥": 40, "거리": 30, "가격": 30}
CTX = {"budget": 10000}
GOOD = (("가", 100, 140, 3, 8000, {"혼밥": 8, "거리": 10, "가격": 7}),
        ("나", 50, 280, 6, 9000, {"혼밥": 6, "거리": 7, "가격": 5}),
        ("다", 20, 420, 8, 10000, {"혼밥": 4, "거리": 5, "가격": 3}))


def final_of(rs):
    return [{"place": i, "head": f"{i}순위: {r['store']['name']} (도보 약 {r['store']['walk_min']}분, {r['store']['price']:,}원) - {r['total']:g}점",
             "notes": [f"'혼밥하기 좋아요' {r['store']['cnt']:,}명으로 후보 3곳 중 {i}위예요."], "name": r["store"]["name"],
             "walk": f"도보 약 {r['store']['walk_min']}분", "price": f"{r['store']['price']:,}원"} for i, r in enumerate(rs[:3], 1)]


def run(rs, dropped=(), final=None, weights=W, ctx=CTX, notes=()):
    source = [copy.deepcopy(r["store"]) for r in rs] + [copy.deepcopy(s) for s, _ in dropped]
    return v.check(rs, list(dropped), final if final is not None else final_of(rs), weights, ctx, source=source, notes=notes)


def codes(result):
    return sorted({x["code"] for x in result["violations"]})


class Rules(unittest.TestCase):
    def test_all_pass(self):
        got = run(rows(*GOOD))
        self.assertEqual((got["decision"], got["passed"], got["total"]), ("approve", 8, 8))
        self.assertEqual([c["code"] for c in got["checks"]], [f"R{i}" for i in range(1, 9)])
        self.assertIn("모두 통과", v.summary(got))

    def test_r1_score_range(self):
        rs = rows(*GOOD)
        rs[0]["scores"]["혼밥"]["score"] = 11
        self.assertIn("R1", codes(run(rs)))
        rs = rows(*GOOD)
        rs[1]["scores"]["거리"]["score"] = 6.5
        self.assertIn("R1", codes(run(rs)))
        rs = rows(*GOOD)                                 # 점수 없음(null)은 허용하고 0으로 계산한다
        rs[2]["scores"]["가격"]["score"] = None
        rs[2]["total"] = round(4 * 0.4 + 5 * 0.3, 2)
        self.assertEqual(run(rs)["decision"], "approve")

    def test_r2_missing_score(self):
        rs = rows(*GOOD)
        del rs[2]["scores"]["가격"]
        self.assertIn("R2", codes(run(rs)))

    def test_r3_dropped_store_in_final(self):
        rs = rows(*GOOD)
        got = run(rs, dropped=[(rs[1]["store"], ["가격: 넘어요"])])
        self.assertEqual(codes(got), ["R3"])
        gone = {"id": 9, "name": "빠진 집", "cnt": 1, "dist_m": 100, "walk_min": 2}
        final = final_of(rs)
        final[2]["name"] = "빠진 집"                      # 답에 탈락 가게 이름이 적힘
        self.assertIn("R3", codes(run(rs, dropped=[(gone, ["혼밥: 2인분부터"])], final=final)))

    def test_r4_over_budget(self):
        rs = rows(*GOOD)
        rs[0]["store"]["menus"][0]["price"] = 12000
        rs[0]["store"]["price"] = 12000                  # 답에도 12,000원으로 적힘
        got = v.check(rs, [], final_of(rs), W, CTX, source=None)
        self.assertEqual(codes(got), ["R4"])
        self.assertIn("12,000원", got["violations"][0]["detail"])
        # 예산 상관없음이면 건너뛴다
        self.assertEqual(v.check(rs, [], final_of(rs), W, {**CTX, "budget_any": True}, source=None)["decision"], "approve")

    def test_r5_numbers_differ_from_source(self):
        rs = rows(*GOOD)
        source = [copy.deepcopy(r["store"]) for r in rs]
        rs[0]["store"]["cnt"] = 999                      # 후기 수가 원본과 다름
        self.assertEqual(codes(v.check(rs, [], final_of(rs), W, CTX, source=source)), ["R5"])
        rs = rows(*GOOD)
        final = final_of(rs)
        final[1]["walk"] = "도보 약 40분"                 # 280m인데 답에 도보 40분
        self.assertEqual(codes(run(rs, final=final)), ["R5"])
        final = final_of(rs)
        final[0]["price"] = "7,000원"                    # 메뉴 자료는 8,000원
        self.assertEqual(codes(run(rs, final=final)), ["R5"])
        final = final_of(rs)
        final[0]["name"] = "라"                           # 답의 1순위가 점수표와 다름
        self.assertEqual(codes(run(rs, final=final)), ["R5"])
        rs = rows(*GOOD)
        self.assertEqual(codes(v.check(rs, [], final_of(rs), W, CTX, source=[])), ["R5"])   # 원본에 없는 가게
        rs = rows(*GOOD)                                 # 화면에 나가는 제목·설명의 숫자가 틀리면 반려
        final = final_of(rs)
        final[0]["head"] = "1순위: 탈락 가게 (도보 99분, 99,000원) - 10점"
        self.assertEqual(codes(run(rs, final=final)), ["R5"])
        final = final_of(rs)
        final[0]["notes"] = ["'혼밥하기 좋아요' 999,999명으로 후보 3곳 중 1위예요."]
        self.assertEqual(codes(run(rs, final=final)), ["R5"])
        rs = rows(*GOOD)                                 # 가격을 모르는 가게는 제목에 가격이 없어도 된다
        rs[0]["store"]["menus"][0]["price"] = rs[0]["store"]["price"] = None
        final = final_of(rows(*GOOD))
        final[0].update(price="가격 모름", head=f"1순위: 가 (도보 약 3분) - {rs[0]['total']:g}점")
        self.assertEqual(v.check(rs, [], final, W, {}, source=None)["decision"], "approve")
        rs = rows(*GOOD)                                 # 1인 가격이 처음 받은 자료와 다르면 반려 (답과 가게를 같이 바꿔도)
        source = [copy.deepcopy(r["store"]) for r in rs]
        rs[0]["store"]["price"] = 7000
        got = v.check(rs, [], final_of(rs), W, CTX, source=source)
        self.assertEqual(codes(got), ["R5"])
        rs = rows(*GOOD)                                 # 원본에만 번호가 없어도 이름으로 찾는다
        source = [copy.deepcopy(r["store"]) for r in rs]
        for s in source:
            del s["id"]
        self.assertEqual(v.check(rs, [], final_of(rs), W, CTX, source=source)["decision"], "approve")
        rs = rows(*GOOD)                                 # 번호(id)가 없는 가게도 이름으로 원본을 찾는다
        for r in rs:
            del r["store"]["id"]
        self.assertEqual(run(rs)["decision"], "approve")

    def test_r6_total_and_weights(self):
        rs = rows(*GOOD)
        rs[0]["total"] = 9.9
        self.assertEqual(codes(run(rs, final=final_of(rows(*GOOD)))), ["R5", "R6"])   # 제목의 총점과도 어긋난다
        rs = rows(*GOOD)
        rs[0]["total"] = round(rs[0]["total"] + 0.01, 2)   # 0.01 차이도 걸린다
        self.assertIn("R6", codes(run(rs)))
        self.assertIn("R6", codes(run(rows(*GOOD), weights={"혼밥": 40, "거리": 30, "가격": 20})))

    def test_r7_low_confidence_must_be_told(self):
        rs = rows(*GOOD)
        rs[0]["scores"]["가격"]["확실도"] = "낮음"
        self.assertEqual(codes(run(rs)), ["R7"])
        final = final_of(rs)
        final[0]["notes"] = ["확실도 낮음: 가격 정보가 부족해요."]
        self.assertEqual(run(rs, final=final)["decision"], "approve")

    def test_r8_fewer_than_three_needs_reason(self):
        rs = rows(*GOOD[:2])
        self.assertEqual(codes(run(rs)), ["R8"])
        self.assertEqual(run(rs, notes=["추천할 수 있는 곳이 2곳뿐이에요 (후보 2곳 중 0곳 탈락)."])["decision"], "approve")

    def test_does_not_change_scores(self):
        rs = rows(*GOOD)
        rs[0]["total"] = 9.9
        before = copy.deepcopy(rs)
        got = run(rs)
        self.assertEqual(rs, before)
        self.assertEqual(got["decision"], "reject")
        self.assertIn("반려", v.summary(got))


class Unified(unittest.TestCase):
    """앱 통합 기준과 맞춘 것 (S13)"""

    def test_r1_one_decimal_only_where_the_rules_make_it(self):
        for agent, score, ok in (("취향", 6.5, True), ("가격", 7.4, True), ("취향", 6.55, False), ("가격", 10.1, False), ("혼밥", 6.5, False), ("거리", 6.5, False)):
            w = {"혼밥": 30, "거리": 30, "가격": 20, "취향": 20}
            rs = rows(*GOOD)
            for x in rs:
                x["scores"]["취향"] = {"score": 5, "확실도": "높음", "why": ""}
            rs[0]["scores"][agent]["score"] = score
            for r in rs:
                r["total"] = round(sum(x["score"] * w[a] / 100 for a, x in r["scores"].items()), 2)
            rs.sort(key=lambda r: -r["total"])
            got = run(rs, weights=w)
            self.assertEqual("R1" not in codes(got), ok, (agent, score, got["violations"]))

    def test_r4_unknown_price_with_a_budget(self):
        rs = rows(*GOOD)
        rs[0]["store"]["price"] = None
        final = final_of(rows(*GOOD))
        final[0].update(price="가격 모름", head=f"1순위: 가 (도보 약 3분) - {rs[0]['total']:g}점")
        self.assertEqual(codes(v.check(rs, [], final, W, CTX, source=None)), ["R4"])
        for ctx in ({}, {"budget": 10000, "budget_any": True}):
            self.assertEqual(v.check(rs, [], final, W, ctx, source=None)["decision"], "approve", ctx)

    def order(self, rs, choice=None, chosen=None):
        return codes(v.check(rs, [], final_of(rs), W, CTX, source=None, choice=choice, chosen=chosen))

    def test_r5_order_follows_the_scores(self):
        rs = rows(*GOOD)
        self.assertEqual(self.order(rs), [])
        rs[0], rs[1] = rs[1], rs[0]
        self.assertEqual(self.order(rs), ["R5"])

    def test_r5_a_store_the_user_picked_may_come_first(self):
        close = (GOOD[0], ("나", 50, 280, 6, 9000, {"혼밥": 8, "거리": 9, "가격": 6}), GOOD[2])
        pick = {"store": "나", "options": []}
        rs = rows(*close)
        rs[0], rs[1] = rs[1], rs[0]
        self.assertEqual(self.order(rs, pick, "pick"), [])
        self.assertEqual(self.order(rs, pick, "keep"), ["R5"])              # 고르지 않았으면 안 된다
        self.assertEqual(self.order(rs, {"store": "다"}, "pick"), ["R5"])    # 다른 가게를 골랐다
        rs = rows(*GOOD)                                                     # 1점 넘게 차이 나는 곳은 내세울 수 없다
        rs[0], rs[1] = rs[1], rs[0]
        self.assertEqual(self.order(rs, pick, "pick"), ["R5"])
        rs = rows(*close)                                                    # 고른 곳 말고는 점수순이어야 한다
        rs = [rs[1], rs[2], rs[0]]
        self.assertEqual(self.order(rs, pick, "pick"), ["R5"])

    def test_r5_tie_pick_must_really_be_tied(self):
        same = {"혼밥": 8, "거리": 10, "가격": 7}
        rs = rows(GOOD[0], ("나", 50, 280, 6, 9000, same), GOOD[2])
        rs[0], rs[1] = rs[1], rs[0]
        self.assertEqual(self.order(rs, {"tie": True, "store": "나"}, "pick"), [])
        rs = rows(GOOD[0], ("나", 50, 280, 6, 9000, {"혼밥": 8, "거리": 9, "가격": 7}), GOOD[2])
        rs[0], rs[1] = rs[1], rs[0]
        self.assertEqual(self.order(rs, {"tie": True, "store": "나"}, "pick"), ["R5"])

    def test_r8_hiding_a_scored_store_is_caught_even_with_a_reason(self):
        rs = rows(*GOOD)
        self.assertEqual(codes(v.check(rs, [], final_of(rs)[:2], W, CTX, source=None, notes=["2곳뿐이에요"])), ["R8"])

    def test_r8_all_tied_stores_are_shown(self):
        same = {"혼밥": 8, "거리": 10, "가격": 7}
        rs = rows(*[(n, 100, 140, 3, 8000, same) for n in "가나다라"])
        choice = {"tie": True, "options": [{"value": f"pick:{n}"} for n in "가나다라"]}
        self.assertEqual(codes(v.check(rs, [], final_of(rs), W, CTX, source=None, choice=choice)), ["R8"])


class WithCoordinator(unittest.TestCase):
    def test_example_is_approved_and_reported(self):
        result = scenario_demo.run_example()
        self.assertEqual(result["verify"]["decision"], "approve", result["verify"]["violations"])
        self.assertEqual(result["verify"]["passed"], 8)
        last = result["log"][-1]
        self.assertEqual((last["step"][0], last["agent"], last["stance"]), ("⑦", "검증", "승인"))
        self.assertIn("⑦ 검증", result["text"])

    def recommend(self, **body):
        with mock.patch.object(phone_app.rough_weather, "prepare", staticmethod(lambda ctx: None)), \
                mock.patch.object(ads, "load", return_value={"ads": body.pop("ad_list", []), "banners": []}):
            return phone_app.recommend({"location": {"lat": 35.869317, "lng": 128.597574}, "budget": 10000, **body}, datetime(2026, 12, 1, 12))

    def test_every_answer_is_checked_with_nine_rules(self):
        got = self.recommend()
        self.assertEqual((got["verify"]["decision"], got["verify"]["passed"], got["verify"]["total"]), ("approve", 9, 9))
        self.assertEqual([c["code"] for c in got["verify"]["checks"]], [f"R{i}" for i in range(1, 10)])

    def test_a_failed_ad_is_hidden_and_does_not_reject_the_recommendation(self):
        with mock.patch.object(phone_app.ad_slot, "LABEL", ""):
            got = self.recommend(ad_list=list(range(1, 2000)))
        self.assertIsNone(got["ad"])
        self.assertEqual((got["verify"]["decision"], got["verify"]["passed"]), ("approve", 8))
        self.assertEqual([c["code"] for c in got["verify"]["checks"] if not c["ok"]], ["R9"])

    def test_diary_picks_unknown_prices_and_choices_all_pass(self):
        posts = [{"id": f"p{i}", "ts": 1764500000000 + i, "rid": rid, "rate": rate, "text": "혼자 먹기 좋았어요 정말로", "points": ["1인석 있음"]}
                 for i, (rid, rate) in enumerate(((1001, 5), (1002, 2), (1050, 4), (1070, 3), (1200, 1)))]
        for body in ({"posts": posts}, {"budget": None, "posts": posts}, {"budget": None, "budget_any": True, "posts": posts},
                     {"category": "기타", "budget": 8000}, {"area_only": True, "location": None}):
            got = self.recommend(**body)
            self.assertEqual(got["verify"]["violations"], [], body)
            for option in (got["choice"] or {}).get("options", []):
                self.assertEqual(self.recommend(**{**body, "choice": option["value"]})["verify"]["violations"], [], option)

    def test_an_agent_that_lies_is_caught(self):
        real = price_agent.describe
        with mock.patch.object(price_agent, "describe", lambda state, store, ctx: "1,000원"):
            got = self.recommend()
        self.assertEqual(got["verify"]["decision"], "reject")
        self.assertIn("R5", {x["code"] for x in got["verify"]["violations"]})
        self.assertEqual(got["log"][-1]["stance"], "반려")
        self.assertIs(price_agent.describe, real)

    def test_gap_is_the_coordinators_gap(self):
        self.assertEqual(v.PICK_GAP, coordinator.PROPOSE_GAP)
        self.assertEqual(v.WANT, coordinator.WANT)


if __name__ == "__main__":
    unittest.main()
