"""앱 데이터 읽기와 조율자 흐름 시험 (가짜 에이전트와 가짜 가게로)."""
import json
import os
import tempfile
import types
import unittest
import unittest.mock
from datetime import datetime

import app
import app_data
import coordinator
import rank
import taste

NOW = datetime(2026, 11, 26, 12, 0)


def ts(text):
    return int(datetime.strptime(text, "%Y-%m-%d %H:%M").timestamp() * 1000)


EXPORT = {
    "version": 1, "nick": "혼밥러", "areas": ["역삼"],
    "restaurants": [
        {"id": 1, "area": 0, "name": "A 국밥집", "cat": "국밥", "rate": 4.5, "dist": 530, "price": 9000,
         "menu": "순대국 정식", "soup": True, "seat": True},
        {"id": 2, "area": 0, "name": "B 라멘집", "cat": "라멘", "rate": 4.6, "dist": 200, "price": 9500,
         "menu": "돈코츠 라멘", "soup": True, "seat": True},
        {"id": 3, "area": 0, "name": "C 찌개집", "cat": "한식", "rate": 4.4, "dist": 400, "price": 9000,
         "menu": "김치찌개", "soup": True, "seat": False},
        {"id": 4, "area": 0, "name": "D 돈까스집", "cat": "돈까스", "rate": 4.3, "dist": 330, "price": 8000,
         "menu": "로스카츠", "soup": False},
        {"id": 5, "area": 0, "name": "먼 냉면집", "cat": "국수", "rate": 4.9, "dist": 1500, "price": 9000,
         "menu": "물냉면", "soup": False},
        {"id": 6, "area": 1, "name": "다른 동네", "cat": "국밥", "rate": 5.0, "dist": 100, "menu": "곰탕"}],
    "posts": [
        {"id": "a", "ts": ts("2026-10-02 12:30"), "rid": 1, "rate": 5, "text": "국물이 진하고 좋았어요",
         "points": ["🍚 양 넉넉"]},
        {"id": "b", "ts": ts("2026-11-25 12:20"), "rid": 2, "rate": 4, "text": "면이 쫄깃해요",
         "points": ["⚡ 빨리 나옴"]},
        {"id": "c", "ts": ts("2026-11-20 12:00"), "rid": 999, "rate": 3, "text": "없어진 가게"}]}


class AppDataTest(unittest.TestCase):
    def test_kinds(self):
        stores = {s["name"]: s for s in app_data.stores(app_data.validate(EXPORT))}
        self.assertEqual(stores["A 국밥집"]["kind"], "국밥·탕")
        self.assertEqual(stores["C 찌개집"]["kind"], "찌개")      # 분류는 한식이지만 메뉴가 찌개
        self.assertEqual(stores["D 돈까스집"]["kind"], "튀김·까스")
        self.assertEqual(stores["먼 냉면집"]["weather_type"], "차가운 요리")
        self.assertEqual(stores["A 국밥집"]["weather_type"], "따뜻한 국물")
        self.assertEqual(stores["A 국밥집"]["walk_min"], 10)         # 530m x 1.3(돌아가는 길) / 분당 70m

    def test_diary(self):
        entries = app_data.diary(app_data.validate(EXPORT))
        self.assertEqual(entries[0], {"날짜": "2026-10-02 12:30", "가게": "A 국밥집", "번호": 1, "별점": 5,
                                      "혼밥포인트": ["양 넉넉"], "후기": "국물이 진하고 좋았어요"})
        self.assertEqual(entries[2]["가게"], "")  # 가게를 못 찾으면 이름이 비어서 '읽지 못한 일기'

    def test_bad_shape(self):
        for bad in (None, [], {"posts": []}, {"posts": "x", "restaurants": []}):
            with self.assertRaises(ValueError):
                app_data.validate(bad)

    def test_taste_reads_app_data(self):
        with tempfile.TemporaryDirectory() as folder:
            app_data.save(EXPORT, folder)
            profile = taste.load_profile(folder, NOW.date())
            self.assertEqual(profile["출처"], "앱 혼밥일기")
            self.assertEqual((profile["기록수"], profile["읽지못한일기"]), (2, 1))
            self.assertIn("어제 B 라멘집에서 면을 드셨어요", taste.opinion(profile))

    def test_origin(self):
        for origin in (None, "null", "http://localhost:8010", "http://127.0.0.1:5500"):
            self.assertTrue(app.app_origin_ok(origin), origin)
        for origin in ("https://evil.example", "http://localhost.evil.com", "http://localhost:80/x"):
            self.assertFalse(app.app_origin_ok(origin), origin)


def fake(name, scores, check=None, fail=False, stance="동의"):
    module = types.SimpleNamespace(
        prepare=lambda ctx: None if fail else {},
        opinion=lambda state, ctx: f"{name} 의견",
        score=lambda state, store, ctx: {"score": scores.get(store["name"], 5), "확실도": "높음",
                                         "why": f"{name} 이유"},
        rebut=lambda state, sender, proposed, current, ctx: {"stance": stance, "확실도": "높음",
                                                             "message": f"{proposed['name']} 생각"})
    if check:
        module.check = check
    return module


class CoordinatorTest(unittest.TestCase):
    def setUp(self):
        self.stores = app_data.stores(app_data.validate(EXPORT))

    def test_missing_agents(self):
        def importer(name):
            if name in ("taste_agent", "weather_agent", "distance_agent"):
                return types.SimpleNamespace()
            raise ModuleNotFoundError(name=name)
        agents, missing = coordinator.load_agents(importer=importer)
        self.assertEqual([a["name"] for a in agents], ["거리", "취향", "날씨"])
        self.assertEqual(missing, ["혼밥", "가격", "메뉴"])

    def test_weights(self):
        module = fake("x", {})
        agents = [{"name": "거리", "weight": 20, "module": module}, {"name": "취향", "weight": 15, "module": module},
                  {"name": "날씨", "weight": 10, "module": module},
                  {"name": "메뉴", "weight": 0, "module": types.SimpleNamespace()}]  # 메뉴는 점수 없음
        w = coordinator.weights_for(agents)
        self.assertAlmostEqual(sum(w.values()), 100)
        self.assertNotIn("메뉴", w)
        self.assertAlmostEqual(w["거리"], 20)   # 총합 10 중 2
        self.assertAlmostEqual(w["취향"], 40)   # 퍼센트가 없으면 나머지는 똑같이

    def test_candidates(self):
        names = [s["name"] for s in coordinator.pick_candidates(self.stores)]
        self.assertNotIn("먼 냉면집", names)   # 1km 밖
        self.assertNotIn("다른 동네", names)   # 다른 동네
        near = [s["dist_m"] for s in coordinator.pick_candidates(self.stores)]
        self.assertEqual(near, sorted(near))   # 가까운 순

    def test_candidates_expand_only_below_three(self):
        """기준 8 (2026-11-30): 1km 안에서 추천 3곳을 못 채울 때만 넓힌다"""
        near = lambda i, d: {"id": i, "area": 0, "name": f"가게{i}", "dist_m": d}
        far = [near(10 + i, 1100 + i * 10) for i in range(30)]
        many = [near(i, 50 + i * 30) for i in range(30)]
        self.assertEqual([len(many), *coordinator.pick_with_expansion(many)[1:]], [30, 1000, 20])
        # 1km 안에 3곳이면 밖에 많아도 넓히지 않는다
        three = [near(i, 300 + i * 100) for i in range(3)]
        got, radius, first = coordinator.pick_with_expansion(three + far)
        self.assertEqual(([s["id"] for s in got], radius, first), ([0, 1, 2], 1000, 3))
        # 2곳이면 1.5km까지 넓히고, 넓힌 범위에서 가까운 20곳을 본다
        got, radius, first = coordinator.pick_with_expansion(three[:2] + far)
        self.assertEqual((len(got), radius, first), (20, 1500, 2))
        self.assertEqual([s["dist_m"] for s in got], sorted(s["dist_m"] for s in got))
        self.assertEqual(coordinator.pick_with_expansion([near(i, 1800 + i) for i in range(25)])[1], 2000)
        # 3km까지 넓혀도 모자라면 있는 만큼, 3km 밖은 넣지 않는다
        few = [near(1, 500), near(2, 2500), near(3, 3500)]
        got, radius, first = coordinator.pick_with_expansion(few)
        self.assertEqual(([s["id"] for s in got], radius, first), ([1, 2], 3000, 1))
        # 탈락할 가게는 세지 않는다: 3곳이 있어도 하나가 탈락하면 넓힌다
        got, radius, first = coordinator.pick_with_expansion(three + far, alive=lambda got: sum(s["id"] != 1 for s in got))
        self.assertEqual((radius, first), (1500, 2))
        # 가까운 20곳을 이미 채웠으면 넓혀도 같은 20곳이라 그대로 둔다
        self.assertEqual(coordinator.pick_with_expansion(many + far, alive=lambda got: 0)[1], 1000)
        self.assertEqual(coordinator.km(1500), "1.5km")
        self.assertEqual(coordinator.km(3000), "3km")

    def test_full_flow(self):
        seat = lambda state, store, ctx: (bool(store.get("seat")), "1인석 확인 안 됨")
        agents = [
            {"name": "혼밥", "weight": 35, "module": fake("혼밥", {}, check=seat)},
            {"name": "거리", "weight": 20, "module": fake("거리", {"B 라멘집": 10, "A 국밥집": 5})},
            {"name": "취향", "weight": 15, "module": fake("취향", {"A 국밥집": 10, "B 라멘집": 2}, stance="반대")},
            {"name": "날씨", "weight": 10, "module": fake("날씨", {}, fail=True)}]
        with unittest.mock.patch.object(coordinator, "PROPOSE_GAP", 10):   # 상의 흐름을 보는 시험
            result = coordinator.run({"now": NOW}, self.stores, agents, ["가격"])
        self.assertTrue(result["ok"])
        # 1km 안 4곳 중 탈락하지 않을 곳이 2곳뿐이라 넓혀서 1.5km의 먼 냉면집도 후보가 되고, 1인석이 없어 혼밥 확인에서 빠진다
        self.assertEqual({s["name"] for s, _ in result["dropped"]}, {"C 찌개집", "D 돈까스집", "먼 냉면집"})
        said = [e["text"] for e in result["log"] if e["agent"] == "거리"]
        self.assertIn("1km 안에는 추천할 가게가 2곳뿐이라 3km까지 넓혀서 찾았어요.", said)
        self.assertIn("3km까지 봐도 추천할 가게가 2곳뿐이라 있는 곳만 볼게요.", said)
        self.assertEqual(result["failed"], ["날씨"])
        self.assertNotIn("날씨", result["weights"])
        self.assertEqual(result["ranking"][0]["store"]["name"], "A 국밥집")
        self.assertEqual(result["debate"][0]["agent"], "거리")  # 거리가 B를 제안
        found = [e["agent"] for e in result["log"] if "찾아봤어요" in e["text"]]
        self.assertEqual(found, ["거리"])   # 후보를 찾았다고 말하는 건 거리 에이전트
        self.assertEqual([d["agent"] for d in result["debate"][1:]], ["혼밥", "취향"])
        steps = [entry["step"] for entry in result["log"] if entry["agent"] == "조율자"]
        self.assertEqual(len(set(steps)), 7)  # 조율자가 ①~⑦ 모든 단계에서 말한다
        for part in ("① 에이전트 의견", "② 후보 선정", "③ 혼밥 확인", "④ 1차 점수", "⑤ 상의", "⑥ 최종 추천",
                     "중요 순위가 없어요", "아직 없는 에이전트: 가격", "준비하지 못한 에이전트: 날씨",
                     "1순위: A 국밥집 (도보 10분, 9,000원)", "🧭 조율자: 오늘은 A 국밥집을 추천해요."):
            self.assertIn(part, result["text"])

    def test_someone_objects_even_when_own_rules_are_quiet(self):
        """에이전트마다의 제안 조건에 안 걸려도, 어느 항목이 1순위보다 나은 가게가 있으면 반론한다"""
        quiet = lambda state, rows, ctx: None
        agents = [{"name": "거리", "weight": 20, "module": fake("거리", {"A 국밥집": 10, "B 라멘집": 2})},
                  {"name": "취향", "weight": 15,
                   "module": fake("취향", {"A 국밥집": 5, "B 라멘집": 6}, stance="반대")}]
        for a in agents:
            a["module"].propose = quiet
        with unittest.mock.patch.object(coordinator, "PROPOSE_GAP", 10):
            result = coordinator.run({"now": NOW}, self.stores, agents, [])
        first = result["debate"][0]
        self.assertEqual((first["agent"], first["stance"]), ("취향", "제안"))
        for word in ("반론", "B 라멘집", "6점", "5점"):
            self.assertIn(word, first["message"])

    def test_no_objection_when_top_wins_everything(self):
        agents = [{"name": "거리", "weight": 20, "module": fake("거리", {"A 국밥집": 10, "B 라멘집": 6})}]
        self.assertEqual(coordinator.run({"now": NOW}, self.stores, agents, [])["debate"], [])

    def test_no_app_data(self):
        agents = [{"name": "취향", "weight": 15, "module": fake("취향", {})}]
        original = app_data.load
        app_data.load = lambda folder=app_data.FOLDER: None
        try:
            result = coordinator.run({"now": NOW}, None, agents, [])
        finally:
            app_data.load = original
        self.assertFalse(result["ok"])
        self.assertIn("지금 보내기", result["text"])

    def test_assumed_agents_fill_missing(self):
        """없는 혼밥·가격·메뉴를 가정 에이전트로 채우고, 실제 취향 + 날씨값과 대화가 되는지"""
        with tempfile.TemporaryDirectory() as folder:
            app_data.save(EXPORT, folder)
            profile = taste.load_profile(folder, NOW.date())
        import taste_agent
        import weather_agent
        report = {"direction": "따뜻한 국물", "feels_like": 4.0, "comparison": None,
                  "message": "따뜻한 국물요리 추천해요!", "time": "2026-11-26 12:00"}
        parts = ("opinion", "score", "rebut", "propose")
        taste_module = types.SimpleNamespace(**{k: getattr(taste_agent, k) for k in parts}, prepare=lambda ctx: profile)
        weather_module = types.SimpleNamespace(**{k: getattr(weather_agent, k) for k in ("opinion", "score", "rebut")},
                                               prepare=lambda ctx: report)
        agents = [{"name": "취향", "weight": 15, "module": taste_module},
                  {"name": "날씨", "weight": 10, "module": weather_module}]
        result = coordinator.run({"now": NOW}, self.stores, agents, ["혼밥", "거리", "가격", "메뉴"],
                                 assume_missing=True)
        self.assertEqual(result["assumed"], ["혼밥", "거리", "가격", "메뉴"])
        self.assertNotIn("메뉴", result["weights"])
        self.assertAlmostEqual(sum(result["weights"].values()), 100)
        self.assertIn("📋 메뉴(가정)", result["text"])

    @unittest.skipIf(__import__("shutil").which("node") is None, "node가 없어요")
    def test_example_scenario(self):
        """처음 예시 A~E: 실제 날씨·취향·거리 에이전트 + 가정 혼밥·메뉴·가격"""
        import scenario_demo
        result = scenario_demo.run_example()
        names = [row["store"]["name"] for row in result["ranking"]]
        # 날씨 추천 메뉴 가산점: 국물 날씨의 '국밥'은 +2점이라 A 국밥집이 1순위가 된다
        self.assertEqual(names, ["A 국밥집", "B 라멘집", "D 돈까스집"])
        self.assertEqual({s["name"] for s, _ in result["dropped"]}, {"C 찌개집", "E 덮밥집"})
        self.assertEqual(result["debate"][0]["agent"], "거리")  # 1순위보다 가까운 B를 제안
        stance = {d["agent"]: d["stance"] for d in result["debate"][1:]}
        self.assertEqual(stance, {"혼밥": "판단 안 함", "가격": "판단 안 함", "취향": "반대", "날씨": "반대"})
        self.assertEqual(next(r for r in result["ranking"] if r["store"]["name"] == "B 라멘집")["scores"]["취향"]["score"], 3)  # 별점 기준 점수 - 어제 면 3
        self.assertIn("E 덮밥집, C 찌개집은 점수와 상관없이 탈락 조건으로 빠졌어요.", result["text"])

    @unittest.skipIf(__import__("shutil").which("node") is None, "node가 없어요")
    def test_ranking_changes_the_answer(self):
        """같은 가게·같은 날이어도 중요 순위에 따라 가중치와 순서가 달라진다"""
        import scenario_demo
        seat = scenario_demo.run_person(scenario_demo.PEOPLE["자리 먼저"])
        cheap = scenario_demo.run_person(scenario_demo.PEOPLE["가격 먼저"])
        self.assertGreater(seat["weights"]["혼밥"], cheap["weights"]["혼밥"])
        self.assertGreater(cheap["weights"]["가격"], seat["weights"]["가격"])
        order = lambda result: [row["store"]["name"] for row in result["ranking"]]
        self.assertEqual(set(order(seat)), set(order(cheap)))
        self.assertNotEqual(order(seat), order(cheap))
        # 1km 안에서 추천 3곳을 채울 수 있어, 1km 밖(도보 20분)인 H 파스타집은 후보가 아니다
        self.assertNotIn("H 파스타집", [t["store"] for t in seat["table"]])
        self.assertGreaterEqual(len(seat["ranking"]), 3)
        self.assertIn('"2인분부터"', next(t for t in seat["table"] if t["store"] == "C 찌개집")["dropped"][0])

    def test_real_agents_with_app_data(self):
        """실제 취향 에이전트 + 가짜 날씨로 끝까지 돌려 본다."""
        with tempfile.TemporaryDirectory() as folder:
            app_data.save(EXPORT, folder)
            profile = taste.load_profile(folder, NOW.date())
        import taste_agent
        import weather_agent
        report = {"direction": "따뜻한 국물", "feels_like": 4.0, "comparison": None,
                  "message": "따뜻한 국물요리 추천해요!", "time": "2026-11-26 12:00"}
        taste_module = types.SimpleNamespace(**{k: getattr(taste_agent, k) for k in ("opinion", "score", "rebut")},
                                             prepare=lambda ctx: profile)
        weather_module = types.SimpleNamespace(**{k: getattr(weather_agent, k) for k in ("opinion", "score", "rebut")},
                                               prepare=lambda ctx: report)
        agents = [{"name": "취향", "weight": 15, "module": taste_module},
                  {"name": "날씨", "weight": 10, "module": weather_module}]
        result = coordinator.run({"now": NOW}, self.stores, agents, ["혼밥", "거리", "가격"])
        self.assertEqual(result["ranking"][0]["store"]["name"], "A 국밥집")
        self.assertIn("어제 드신 면 종류라 낮췄어요", result["text"])



class FlatScoreTest(unittest.TestCase):
    """12-03 점수 2단계: 이번 후보 모두에게 같은 점수를 준 에이전트는 몫이 0이고, 그 몫은 나머지에 비율대로 나눈다
    (예: 예산 '상관없음'이면 가격이 모두 5점). 순위는 그 에이전트가 없을 때와 같다"""
    ORDER = ["V", "D", "N", "B", "W"]   # 가격 5 · 거리 4 · 취향 3 · 혼밥 2 · 날씨 1

    def setUp(self):
        self.stores = app_data.stores(app_data.validate(EXPORT))

    def agents(self, price=None):
        agents = [{"name": "거리", "weight": 20, "module": fake("거리", {"A 국밥집": 10, "B 라멘집": 6})},
                  {"name": "취향", "weight": 15, "module": fake("취향", {"A 국밥집": 4, "B 라멘집": 8})}]
        if price is not None:
            agents.append({"name": "가격", "weight": 20, "module": fake("가격", price)})
        return agents

    def run_with(self, agents):
        return coordinator.run({"now": NOW, "order": self.ORDER}, self.stores, agents, [])

    def test_same_score_for_everyone_gives_its_share_away(self):
        result = self.run_with(self.agents(price={}))           # 가격: 모두 5점
        self.assertEqual(set(result["weights"]), {"거리", "취향"})
        self.assertAlmostEqual(result["weights"]["거리"] / result["weights"]["취향"], 4 / 3)   # 순위 비율 그대로
        self.assertTrue(all(set(r["scores"]) == {"거리", "취향"} for r in result["ranking"]))
        self.assertIn("같은 점수를 준 에이전트가 있어요: 가격(모두 5점)", result["text"])
        self.assertEqual(result["verify"]["violations"], [])

    def test_ranking_is_the_same_as_without_that_agent(self):
        flat, without = self.run_with(self.agents(price={})), self.run_with(self.agents())
        self.assertEqual(flat["weights"], without["weights"])
        self.assertEqual([(r["store"]["name"], r["total"]) for r in flat["ranking"]],
                         [(r["store"]["name"], r["total"]) for r in without["ranking"]])

    def test_an_agent_that_tells_stores_apart_keeps_its_share(self):
        result = self.run_with(self.agents(price={"A 국밥집": 9}))
        self.assertIn("가격", result["weights"])
        self.assertNotIn("같은 점수를 준 에이전트", result["text"])

    def test_nothing_is_removed_when_every_agent_is_flat(self):
        agents = [{"name": n, "weight": 20, "module": fake(n, {})} for n in ("거리", "취향")]
        self.assertEqual(set(self.run_with(agents)["weights"]), {"거리", "취향"})


class RankTest(unittest.TestCase):
    """사용자가 정한 중요 순위로 비율이 정해지는지"""
    AGENTS = [{"name": n, "weight": w, "module": types.SimpleNamespace(score=None)}
              for n, w in (("혼밥", 35), ("거리", 20), ("가격", 20), ("취향", 15), ("날씨", 10))]

    def test_weights_without_ranking(self):
        """총합 10: 거리 2, 나머지 8을 똑같이 (아래는 % = 점 x 10)"""
        base = coordinator.weights_for(self.AGENTS)
        self.assertEqual({n: round(v) for n, v in base.items()}, {n: 20 for n in base})
        self.assertEqual(coordinator.points_label({"거리": 20.0}), "거리 2.0")

    def test_five_ranks_share_everything(self):
        got = coordinator.weights_for(self.AGENTS, ["V", "B", "D", "N", "W"])
        for name, n in (("가격", 5), ("혼밥", 4), ("거리", 3), ("취향", 2), ("날씨", 1)):
            self.assertAlmostEqual(got[name], n * 100 / 15, msg=name)

    def test_weights_follow_user_ranking(self):
        """거리 2는 그대로, 나머지 8을 1~4위에 40·30·20·10%로 나눈다 (아래는 % = 점 x 10)"""
        got = coordinator.weights_for(self.AGENTS, ["V", "B", "N", "W"])
        for name, points in (("거리", 20), ("가격", 32), ("혼밥", 24), ("취향", 16), ("날씨", 8)):
            self.assertAlmostEqual(got[name], points, msg=name)
        self.assertEqual(rank.parse_order(["v", "b", "n", "w"]), ["V", "B", "N", "W"])
        for bad in (None, "WBNV", ["W", "B", "N"], ["W", "W", "N", "V"], ["W", "B", "N", "X"], [1, 2, 3, 4]):
            self.assertIsNone(rank.parse_order(bad), bad)

    def test_ranking_is_told_in_the_talk(self):
        agents = [{"name": "혼밥", "weight": 35, "module": fake("혼밥", {})}]
        text = coordinator.run({"now": NOW, "order": ["V", "B", "N", "W"]},
                               [{"id": 1, "area": 0, "name": "가게", "dist_m": 100}], agents, [])["text"]
        self.assertIn("1위 가격(40%)", text)
        self.assertNotIn("중요 순위가 없어요", text)

    def test_precheck_says_what_is_missing(self):
        lacking = coordinator.precheck({}, missing=["가격"])
        self.assertEqual(len(lacking), 2)
        self.assertIn("중요 순위가 없어요", lacking[0]["what"])
        self.assertIn("가격", lacking[1]["what"])
        self.assertEqual(coordinator.precheck({"order": ["V", "B", "D", "N", "W"]}), [])


if __name__ == "__main__":
    unittest.main()
