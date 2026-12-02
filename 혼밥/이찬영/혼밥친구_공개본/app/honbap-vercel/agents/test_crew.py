"""에이전트 루프 직접 구현 시험 (인터넷 없이): python test_crew.py"""
import json
import os
import threading
import unittest
from unittest import mock

import agent_loop
import crew
import llm

ENV = {"LLM_PROVIDER": "gemini", "LLM_MODEL": "m", "GEMINI_API_KEY": "k", "OPENAI_API_KEY": "k",
       "ANTHROPIC_API_KEY": "k", "AGENT_LLM": "", "AGENT_MODE": "loop"}


def reply(provider, text="", call=None):
    """회사별 응답 모양. call = (도구 이름, 인자)"""
    if provider == "gemini":
        parts = [{"functionCall": {"name": call[0], "args": call[1]}, "thoughtSignature": "sig"}] if call else [{"text": text}]
        return {"candidates": [{"content": {"role": "model", "parts": parts}}]}
    if provider == "openai":
        message = {"role": "assistant", "content": text or None}
        if call:
            message["tool_calls"] = [{"id": "c1", "type": "function",
                                      "function": {"name": call[0], "arguments": json.dumps(call[1])}}]
        return {"choices": [{"message": message}]}
    blocks = [{"type": "tool_use", "id": "c1", "name": call[0], "input": call[1]}] if call else [{"type": "text", "text": text}]
    return {"content": blocks, "stop_reason": "tool_use" if call else "end_turn"}


def row(i, name, total):
    scores = {a: {"score": 8, "why": f"{a} 이유"} for a, _ in crew.AGENTS}
    return {"store": {"id": i, "name": name, "price": 8000}, "total": total, "scores": scores}


ROWS = [row(1, "가나식당", 9.0), row(2, "다라분식", 8.0), row(3, "마바국밥", 7.0), row(4, "사아면옥", 6.0)]
FINAL = [{"place": i, "id": i, "name": ROWS[i - 1]["store"]["name"]} for i in (1, 2, 3)]


class Fake:
    """첫 호출에는 도구를 부르고, 도구 결과를 받으면 답한다"""
    def __init__(self, provider, summary="가나식당을 먼저 권해요."):
        self.provider, self.summary, self.bodies, self.lock = provider, summary, [], threading.Lock()

    def __call__(self, request):
        body = json.loads(request.data)
        with self.lock:
            self.bodies.append(body)
        text = json.dumps(body, ensure_ascii=False)
        coordinator = "조율자 밥톨이" in text
        done = any(k in text for k in ('"functionResponse"', '"tool_result"', '"role": "tool"'))
        if not done:
            return reply(self.provider, call=("ranking" if coordinator else "my_scores", {}))
        answer = {"summary": self.summary} if coordinator else {"pick_id": 2, "comment": "여기가 좋아요."}
        return reply(self.provider, json.dumps(answer, ensure_ascii=False))


class CrewTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, ENV)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_crew(self, fake, **more):
        return crew.run(ROWS, FINAL, [], "이번 조건 — 예산: 상관없음", send=fake, **more)

    def test_panel_asks_everyone_in_one_call_for_every_provider(self):
        os.environ["AGENT_MODE"] = ""
        answer = {"opinions": [{"agent": a, "pick_id": 2, "comment": f"{a}는 여기요."} for a, _ in reversed(crew.AGENTS)]
                  + [{"agent": "모름", "pick_id": 2, "comment": "x"}, {"agent": "혼밥", "pick_id": 1, "comment": "두 번째"}],
                  "summary": "가나식당을 먼저 권해요."}
        for provider in ("gemini", "openai", "claude"):
            os.environ["LLM_PROVIDER"] = provider
            bodies = []

            def fake(request):
                bodies.append(json.loads(request.data))
                return reply(provider, json.dumps(answer, ensure_ascii=False))

            got = self.run_crew(fake)
            self.assertEqual(len(bodies), 1, provider)                 # 추천 한 번에 LLM 한 번
            self.assertEqual([o["agent"] for o in got["opinions"]], [a for a, _ in crew.AGENTS], provider)
            self.assertEqual(got["opinions"][0]["comment"], "혼밥는 여기요.", provider)   # 같은 밥톨이 두 번째 답은 버림
            self.assertEqual(got["opinions"][0]["pick"], "다라분식", provider)
            self.assertEqual(got["summary"], "가나식당을 먼저 권해요.", provider)
            sent = json.dumps(bodies[0], ensure_ascii=False)
            self.assertIn("조율자 밥톨이", sent)                          # 각 밥톨이 지침이 함께 들어감
            self.assertIn("다라분식", sent)

    def test_panel_drops_bad_picks_and_wrong_summary(self):
        os.environ["AGENT_MODE"] = ""
        answer = {"opinions": [{"agent": "혼밥", "pick_id": 99, "comment": "없는 가게"},
                               {"agent": "거리", "pick_id": 3, "comment": "가까워요."}],
                  "summary": "사아면옥이 최고예요."}
        got = self.run_crew(lambda r: reply("gemini", json.dumps(answer, ensure_ascii=False)))
        self.assertEqual([o["agent"] for o in got["opinions"]], ["거리"])
        self.assertEqual(got["summary"], "")
        self.assertIsNone(self.run_crew(lambda r: reply("gemini", "엉뚱한 글")))
        def broken(request):
            raise OSError("down")
        self.assertIsNone(self.run_crew(broken))

    def test_loop_calls_tool_and_feeds_result_back_for_every_provider(self):
        for provider in ("gemini", "openai", "claude"):
            os.environ["LLM_PROVIDER"] = provider
            fake = Fake(provider)
            got = self.run_crew(fake)
            self.assertEqual([o["agent"] for o in got["opinions"]], [a for a, _ in crew.AGENTS], provider)
            self.assertEqual(got["opinions"][0]["pick"], "다라분식", provider)
            self.assertEqual(got["summary"], "가나식당을 먼저 권해요.", provider)
            self.assertEqual(len(fake.bodies), 12, provider)          # 에이전트 6 × (도구 요청 + 답)
            self.assertIn("가나식당", json.dumps(fake.bodies[-1], ensure_ascii=False))   # 도구 결과가 다시 들어감
            self.assertTrue(any(t["type"] == "tool" and t["ok"] for t in got["trace"]), provider)

    def test_each_agent_has_its_own_instructions_and_conversation(self):
        fake = Fake("gemini")
        self.run_crew(fake)
        first = [b for b in fake.bodies if len(b["contents"]) == 1]
        self.assertEqual(len(first), 6)
        self.assertEqual(len({b["systemInstruction"]["parts"][0]["text"] for b in first}), 6)
        later = next(b for b in fake.bodies if len(b["contents"]) == 3)
        self.assertEqual(later["contents"][1]["parts"][0]["thoughtSignature"], "sig")   # 받은 그대로 돌려보냄

    def test_same_stage_agents_run_at_the_same_time(self):
        gate = threading.Barrier(5, timeout=5)
        fake = Fake("gemini")

        def send(request):
            body = json.loads(request.data)
            if len(body["contents"]) == 1 and "조율자 밥톨이" not in body["systemInstruction"]["parts"][0]["text"]:
                gate.wait()                     # 다섯이 동시에 오지 않으면 시간 초과
            return fake(request)

        self.assertEqual(len(self.run_crew(send)["opinions"]), 5)

    def test_unknown_tool_is_not_run_and_loop_ends(self):
        trace = []
        with self.assertRaises(ValueError):
            agent_loop.run("x", "solo", "일", [], trace, max_steps=2,
                           send=lambda r: reply("gemini", call=("delete_all", {})))
        self.assertEqual([t["ok"] for t in trace if t["type"] == "tool"], [False, False])

    def test_summary_naming_a_store_outside_the_ranking_is_dropped(self):
        self.assertEqual(self.run_crew(Fake("gemini", "사아면옥에 가세요."))["summary"], "")

    def test_failures_and_missing_key_leave_the_recommendation_alone(self):
        def broken(request):
            raise OSError("끊김")
        self.assertIsNone(self.run_crew(broken))
        os.environ["GEMINI_API_KEY"] = ""
        self.assertIsNone(self.run_crew(lambda r: self.fail("보내면 안 됨")))

    def test_claude_default_model_request_shape(self):
        os.environ.update(LLM_PROVIDER="claude", LLM_MODEL="")
        seen = []

        def send(request):
            seen.append(request)
            return reply("claude", "{}")

        llm.chat("s", [{"role": "user", "text": "q"}], send=send)
        body = json.loads(seen[0].data)
        self.assertEqual((body["model"], body["fallbacks"], body["output_config"]),
                         ("claude-opus-5-5", "default", {"effort": "low"}))
        self.assertEqual(seen[0].get_header("X-api-key"), "k")


if __name__ == "__main__":
    unittest.main()
