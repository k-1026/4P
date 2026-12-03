"""제미나이 연결 시험 (인터넷 없이): python test_gemini.py"""
import io
import json
import os
import unittest
import urllib.error
from unittest import mock

import gemini_chat as g


def reply(text):
    return lambda request: {"candidates": [{"content": {"parts": [{"text": text}]}}]}


class GeminiTest(unittest.TestCase):
    def setUp(self):
        g._used.update(day=None, count=0)

    def test_without_key_nothing_is_sent(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            result = g.ask({"question": "안녕"}, send=lambda r: self.fail("보내면 안 됨"))
        self.assertFalse(result["ok"])
        self.assertEqual(result["used"], 0)

    def test_key_goes_in_header_and_use_is_counted(self):
        seen = []

        def send(request):
            seen.append(request)
            return reply("답")(request)

        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k", "GEMINI_DAILY_LIMIT": "2"}):
            first = g.ask({"question": "질문"}, send=send)
            second = g.ask({"question": "질문"}, send=send)
            third = g.ask({"question": "질문"}, send=send)
        self.assertEqual((first["ok"], first["text"], second["used"], second["limit"]), (True, "답", 2, 2))
        self.assertNotIn("k", seen[0].full_url.split("/models/")[1].split(":")[0])
        self.assertNotIn("key=", seen[0].full_url)
        self.assertEqual(seen[0].get_header("X-goog-api-key"), "k")
        self.assertFalse(third["ok"])
        self.assertEqual(len(seen), 2)

    def test_hints_keep_only_known_values(self):
        text = ('{"answer": "알겠어요", "want_recommend": true, "likes": ["국밥·탕", "우주식"], '
                '"dislikes": ["라멘·우동"], "category": "화성식", "budget": 9000}')
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            result = g.ask({"question": "q"}, send=reply(text))
        self.assertEqual(result["text"], "알겠어요")
        self.assertEqual(result["hints"], {"likes": ["국밥·탕"], "dislikes": ["라멘·우동"],
                                           "budget": 9000, "want_recommend": True})

    def test_category_only_when_user_said_it(self):
        text = '{"answer": "네", "category": "한식"}'
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            guessed = g.ask({"question": "국밥 먹고 싶어"}, send=reply(text))
            told = g.ask({"question": "한식 먹고 싶어"}, send=reply(text))
        self.assertEqual((guessed["hints"], told["hints"]), ({}, {"category": "한식"}))

    def test_menu_name_in_recommend_request_becomes_like(self):
        """12-03: '동성로 텐동집 추천해줘' -> AI가 음식 종류를 못 뽑아도 메뉴 표로 덮밥을 넣는다 (바로 추천에 씀)"""
        text = '{"answer": "밥톨이들이 바로 골라 드릴게요", "want_recommend": true, "likes": []}'
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            result = g.ask({"question": "동성로 텐동집 추천해줘"}, send=reply(text))
        self.assertEqual(result["hints"], {"likes": ["덮밥"], "want_recommend": True})

    def test_menu_name_only_when_asking_for_recommendation(self):
        """추천을 원하지 않는 말(텐동이 뭐야?)이나 싫다는 말에는 메뉴 표로 좋아함을 넣지 않는다"""
        asked = '{"answer": "튀김 덮밥이에요", "want_recommend": false}'
        not_this = '{"answer": "네", "want_recommend": true, "dislikes": ["덮밥"]}'
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            what = g.ask({"question": "텐동이 뭐야?"}, send=reply(asked))
            avoid = g.ask({"question": "텐동 말고 추천해줘"}, send=reply(not_this))
        self.assertEqual(what["hints"], {})
        self.assertEqual(avoid["hints"], {"dislikes": ["덮밥"], "want_recommend": True})

    def test_menu_kinds_reads_longest_word_first(self):
        self.assertEqual(g.menu_kinds("탕수육 맛집 추천"), ["중식"])
        self.assertEqual(g.menu_kinds("회덮밥이랑 라멘 추천해줘"), ["초밥·회", "라멘·우동"])
        self.assertEqual(g.menu_kinds("짬뽕 짜장 돈까스 규동"), ["중식", "돈까스", "덮밥"])
        for plain in ("점심 추천해줘", "오늘 횟수 남았어? 추천해줘", "따뜻한 국물 추천해줘", "국밥 먹었는데 추천"):
            self.assertEqual(g.menu_kinds(plain), [], plain)

    def test_ai_is_told_recommendation_starts_by_itself(self):
        self.assertIn("바로 골라 드릴게요", g.SYSTEM)
        self.assertNotIn("추천받기 버튼", g.SYSTEM)

    def test_plain_text_answer_still_works(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            result = g.ask({"question": "q"}, send=reply("그냥 글"))
        self.assertEqual((result["text"], result["hints"]), ("그냥 글", {}))

    def test_weather_question_gets_real_weather(self):
        """12-03: 날씨를 물으면 기상청 실황을 AI에게 같이 준다 (전에는 '실시간 날씨를 모른다'고만 답함)"""
        seen = []

        def send(request):
            seen.append(request.data.decode("utf-8"))
            return reply("지금 대구는 기온 6.2도예요")(request)

        now = {"observed": "18시", "temp": 6.2, "feels_like": 3.9, "humidity": 55.0, "rain": "비", "rain_mm": 0.5,
               "comparison": "어제 같은 시각보다 1.2도 낮아요.", "message": "쌀쌀해요."}
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), mock.patch.object(g, "_weather_now", return_value=now):
            result = g.ask({"question": "오늘 날씨 알려줘"}, send=send)
        self.assertTrue(result["ok"])
        for fact in ("기온 6.2도", "체감 3.9도", "습도 55%", "지금 비(1시간 0.5mm)", "대구"):
            self.assertIn(fact, json.loads(seen[0])["systemInstruction"]["parts"][0]["text"])

    def test_other_questions_do_not_fetch_weather(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}),              mock.patch.object(g, "_weather_now", side_effect=AssertionError("날씨를 부르면 안 됨")):
            self.assertTrue(g.ask({"question": "국밥 먹고 싶어"}, send=reply("좋아요"))["ok"])

    def test_weather_failure_says_so_instead_of_making_it_up(self):
        self.assertIn("가져오지 못했어요", g.weather_note("비 와?", lambda: None))
        self.assertEqual(g.weather_note("안녕", lambda: self.fail("부르면 안 됨")), "")

    def test_quota_error(self):
        def send(request):
            raise urllib.error.HTTPError(request.full_url, 429, "x", {}, io.BytesIO())

        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            self.assertIn("한도", g.ask({"question": "q"}, send=send)["text"])

    def busy(self, times):
        """앞에서 times번은 503(붐빔)을 내고 그다음은 답하는 가짜 AI"""
        calls = []

        def send(request):
            calls.append(1)
            if len(calls) <= times:
                raise urllib.error.HTTPError(request.full_url, 503, "busy", {}, io.BytesIO())
            return reply("답")(request)
        return send, calls

    def test_busy_once_is_retried(self):
        """12-03: AI가 잠깐 붐벼(503) 답이 안 오던 문제. 한 번 더 보낸다"""
        send, calls = self.busy(1)
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), mock.patch.object(g.time, "sleep"):
            result = g.ask({"question": "안녕"}, send=send)
        self.assertEqual((result["ok"], result["text"], len(calls)), (True, "답", 2))

    def test_busy_twice_says_so_plainly(self):
        send, calls = self.busy(9)
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), mock.patch.object(g.time, "sleep"):
            result = g.ask({"question": "안녕"}, send=send)
        self.assertFalse(result["ok"])
        self.assertIn("붐벼요", result["text"])
        self.assertEqual(len(calls), 2)                               # 두 번까지만

    def test_weather_still_answered_when_ai_is_busy(self):
        send, _ = self.busy(9)
        now = {"observed": "18시", "temp": 6.2, "feels_like": 3.9, "humidity": 55.0, "rain": "", "rain_mm": 0.0}
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}), mock.patch.object(g.time, "sleep"),              mock.patch.object(g, "_weather_now", return_value=now):
            result = g.ask({"question": "비 와?"}, send=send)
        self.assertTrue(result["ok"])
        self.assertIn("기온 6.2도", result["text"])
        self.assertIn("비·눈 없음", result["text"])

    def test_no_empty_promises(self):
        """앱이 반영하지 못하는 바람(맵기 등)은 약속하지 않고, 추천을 원할 때만 밥톨이들이 바로 고른다고 알려 주라고 한다 (12-03 바로 추천)"""
        self.assertIn("약속하지 말고", g.SYSTEM)
        self.assertIn("want_recommend가 true일 때만", g.SYSTEM)                 # 추천을 시작하지 않을 때는 추천 이야기를 하지 않게
        self.assertIn("바로 골라 드릴게요", g.SYSTEM)


if __name__ == "__main__":
    unittest.main()
