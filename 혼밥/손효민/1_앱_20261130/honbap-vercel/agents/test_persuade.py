"""반론이 나오면 사용자가 그 가게로 갈지 정하는지 시험 (점수는 안 바뀜): python -m unittest test_persuade
반론 에이전트가 사용자에게 장점을 말하고, 다른 에이전트는 그대로 두자고 설득한 뒤, 사용자가 고른다."""
import types
import unittest
from datetime import datetime
from unittest import mock

import coordinator

NOW = datetime(2026, 11, 26, 12, 10)
NAMES = ("일등집", "제안집")


def agent(name, scores, stance=None):
    table = dict(zip(NAMES, scores))
    parts = {"prepare": lambda ctx: {}, "opinion": lambda s, c: "",
             "score": lambda s, store, c: {"score": table[store["name"]], "확실도": "높음", "why": f"{name} 이유."}}
    if stance:
        parts["propose"] = lambda s, rows, c: None
        parts["rebut"] = lambda s, sender, proposed, current, c: {"stance": stance, "확실도": "높음",
                                                                  "message": f"{stance}예요."}
    return {"name": name, "weight": 20, "module": types.SimpleNamespace(**parts)}


def proposer(scores):
    made = agent("거리", scores)
    made["module"].propose = lambda s, rows, c: {"proposed": next(r["store"] for r in rows if r["store"]["id"] == 2),
                                                 "current": rows[0]["store"], "message": "제안집 어때요?"}
    return made


def run(choice=None):
    stores = [{"id": i, "area": 0, "name": NAMES[i - 1], "dist_m": 100 * i} for i in (1, 2)]
    return coordinator.run({"now": NOW, "choice": choice}, stores,
                           [proposer((5, 9)), agent("취향", (10, 5), "반대")], [])


class AskUser(unittest.TestCase):
    def setUp(self):   # 여기서는 점수 차이 제한 말고 묻고 답하는 흐름을 본다
        patcher = mock.patch.object(coordinator, "PROPOSE_GAP", 10)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_both_sides_talk_to_the_user_then_ask(self):
        result = run()
        said = [(e["agent"], e["stance"], e["text"]) for e in result["log"] if e["text"].startswith("사용자님")]
        self.assertEqual([(a, s) for a, s, _ in said], [("거리", "반론"), ("취향", "설득")])
        self.assertIn("거리 점수가 제안집 9점, 일등집 5점이라 이 부분에서 더 나아요.", said[0][2])
        self.assertIn("그대로 가는 게 좋다고 생각해요", said[1][2])
        self.assertIn("취향 점수가 제안집 5점, 일등집 10점", said[1][2])
        self.assertEqual(result["choice"]["question"], "제안집에 갈까요?")
        self.assertEqual([o["value"] for o in result["choice"]["options"]], ["pick:2", "keep:2"])
        self.assertIsNone(result["chosen"])
        self.assertEqual(result["ranking"][0]["store"]["name"], "일등집")   # 고르기 전에는 점수 그대로
        self.assertEqual(result["ranking"][1]["scores"]["취향"]["score"], 5)

    def test_pick_changes_order_only(self):
        before, after = run(), run("pick:제안집")
        self.assertEqual(after["chosen"], "pick")
        self.assertEqual(after["ranking"][0]["store"]["name"], "제안집")
        scores = lambda r: {x["store"]["name"]: (x["total"], {n: s["score"] for n, s in x["scores"].items()}) for x in r["ranking"]}
        self.assertEqual(scores(after), scores(before))     # 점수는 누구도 바꾸지 않는다
        self.assertIn("1순위: 제안집", after["text"])
        self.assertIn("직접 고르신 곳이에요. 점수는 바꾸지 않았어요.", after["text"])

    def test_keep_changes_nothing(self):
        before, after = run(), run("keep:제안집")
        self.assertEqual(after["chosen"], "keep")
        self.assertEqual(after["ranking"][0]["store"]["name"], "일등집")
        self.assertEqual([r["total"] for r in after["ranking"]], [r["total"] for r in before["ranking"]])
        self.assertIn("점수는 그대로 둘게요", after["text"])

    def test_answer_for_another_store_is_ignored(self):
        for choice in ("pick:없는집", "pick", "제안집", "raise:제안집"):
            result = run(choice)
            self.assertIsNone(result["chosen"], choice)
            self.assertEqual(result["ranking"][0]["store"]["name"], "일등집")

    def test_no_question_without_a_proposal(self):
        result = coordinator.run({"now": NOW}, [{"id": 1, "area": 0, "name": "일등집", "dist_m": 100}],
                                 [agent("취향", (10, 5))], [])
        self.assertIsNone(result["choice"])


class GapLimit(unittest.TestCase):
    def test_far_behind_store_is_not_proposed(self):
        self.assertIsNone(run()["choice"])   # 총점 차이가 1점보다 크면 묻지 않는다


class Tie(unittest.TestCase):
    def tied(self, choice=None):
        stores = [{"id": i, "area": 0, "name": f"집{i}", "dist_m": 100 * i} for i in range(1, 6)]
        same = {"name": "거리", "weight": 20, "module": types.SimpleNamespace(
            prepare=lambda ctx: {}, opinion=lambda s, c: "",
            score=lambda s, store, c: {"score": 9 if store["id"] <= 4 else 2, "확실도": "높음", "why": ""})}
        return coordinator.run({"now": NOW, "choice": choice}, stores, [same], [])

    def test_every_tied_store_is_offered_and_listed(self):
        result = self.tied()
        self.assertTrue(result["choice"]["tie"])
        self.assertEqual([o["label"] for o in result["choice"]["options"]], ["집1", "집2", "집3", "집4"])
        heads = [f["head"] for f in result["final"]]
        self.assertEqual(len(heads), 4)
        self.assertTrue(all(h.startswith("공동 1위") for h in heads))
        self.assertIn("4곳이 공동 1위예요", result["text"])

    def test_picking_one_moves_it_first_without_changing_scores(self):
        before, after = self.tied(), self.tied("pick:집3")
        self.assertEqual(after["chosen"], "pick")
        self.assertEqual(after["ranking"][0]["store"]["name"], "집3")
        self.assertEqual(sorted(r["total"] for r in after["ranking"]), sorted(r["total"] for r in before["ranking"]))
        self.assertTrue(after["final"][0]["head"].startswith("1순위: 집3"))
        self.assertRegex(after["text"], "오늘은 집3[^.]*정했어요\.")
        self.assertNotIn("2순위는", after["text"])

    def scored(self, points, choice=None):
        """집1, 집2, …의 점수가 points인 결과"""
        stores = [{"id": i, "area": 0, "name": f"집{i}", "dist_m": 100 * i} for i in range(1, len(points) + 1)]
        one = {"name": "거리", "weight": 20, "module": types.SimpleNamespace(
            prepare=lambda ctx: {}, opinion=lambda s, c: "",
            score=lambda s, store, c: {"score": points[store["id"] - 1], "확실도": "높음", "why": ""})}
        return coordinator.run({"now": NOW, "choice": choice}, stores, [one], [])

    def heads(self, result):
        return [f["head"].split(" - ")[0] for f in result["final"]]

    def test_tie_is_filled_up_to_three(self):
        """기준 10 (2026-11-30): 동점이면 사용자가 고르고, 추천은 3곳을 채운다"""
        self.assertEqual(self.heads(self.scored([9, 9, 8, 7])), ["공동 1위: 집1", "공동 1위: 집2", "3순위: 집3"])
        self.assertEqual(self.heads(self.scored([9, 9, 8, 8])), ["공동 1위: 집1", "공동 1위: 집2", "3순위: 집3"])
        self.assertEqual(self.heads(self.scored([9, 9, 9, 8])), ["공동 1위: 집1", "공동 1위: 집2", "공동 1위: 집3"])
        self.assertEqual(self.heads(self.scored([9, 9])), ["공동 1위: 집1", "공동 1위: 집2"])   # 더 없으면 있는 만큼
        self.assertEqual(len(self.tied()["final"]), 4)                                         # 4곳 이상 동점이면 모두

    def test_picked_one_first_then_the_other_tie_then_the_next(self):
        result = self.scored([9, 9, 8, 7], "pick:집2")
        self.assertEqual(self.heads(result), ["1순위: 집2", "2순위: 집1", "3순위: 집3"])
        self.assertIn("점수는 바꾸지 않았어요", " ".join(result["final"][0]["notes"]))

    def test_only_the_tied_stores_can_be_picked(self):
        result = self.scored([9, 9, 8, 7])
        self.assertEqual([o["label"] for o in result["choice"]["options"]], ["집1", "집2"])
        self.assertIsNone(self.scored([9, 9, 8, 7], "pick:집3")["chosen"])
        self.assertIn("2곳이 공동 1위예요", result["text"])

    def test_lower_store_is_not_listed_when_three_are_tied(self):
        for result in (self.tied(), self.tied("pick:집2")):
            names = [f["head"].split(": ", 1)[1].split(" ")[0] for f in result["final"]]
            self.assertEqual(sorted(names), ["집1", "집2", "집3", "집4"])     # 점수가 낮은 집5는 없다

    def test_choice_outside_the_tie_is_ignored(self):
        self.assertIsNone(self.tied("pick:집5")["chosen"])


if __name__ == "__main__":
    unittest.main()
