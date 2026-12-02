"""제미나이 연결 시험 (인터넷 없이): python test_gemini.py"""
import io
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

    def test_plain_text_answer_still_works(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            result = g.ask({"question": "q"}, send=reply("그냥 글"))
        self.assertEqual((result["text"], result["hints"]), ("그냥 글", {}))

    def test_quota_error(self):
        def send(request):
            raise urllib.error.HTTPError(request.full_url, 429, "x", {}, io.BytesIO())

        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k"}):
            self.assertIn("한도", g.ask({"question": "q"}, send=send)["text"])


if __name__ == "__main__":
    unittest.main()
