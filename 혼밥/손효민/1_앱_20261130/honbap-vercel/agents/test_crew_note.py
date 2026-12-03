"""밥톨이 한마디가 없을 때 이유 알려 주기 (12-02): python test_crew_note.py"""
import json
import os
import tempfile
import unittest
from unittest import mock

import auth
import crew
import phone_app
import quota


class CrewNoteTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.usage = os.path.join(folder.name, "usage.json")
        patches = [mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss@example.com", "AGENT_USER_LIMIT": "2",
                                                "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""}),
                   mock.patch.object(crew, "enabled", lambda: True)]
        take, give = quota.take_agents, quota.give_back_agents      # 기본 경로가 아니라 임시 파일에 센다
        patches += [mock.patch.object(quota, "take_agents", lambda e, path=None: take(e, self.usage)),
                    mock.patch.object(quota, "give_back_agents", lambda e, path=None: give(e, self.usage))]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.keep = {"result": {"ranking": [], "final": [], "failed": []}, "ctx": {"budget": None, "pref": {}}}
        self.answer = {"ok": True}

    def used(self):
        if not os.path.exists(self.usage):
            return 0
        data = json.load(open(self.usage, encoding="utf-8"))
        return data["used"].get("agents-" + quota._key("a@example.com"), 0)

    def explain(self, run_result):
        note = {}
        with mock.patch.object(crew, "run", return_value=run_result):
            said = phone_app.explain("a@example.com", self.answer, self.keep, note)
        return said, note.get("why")

    def test_busy_ai_says_why_and_does_not_use_up_a_turn(self):
        self.assertEqual(self.explain(None), (None, "busy"))
        self.assertEqual(self.used(), 0)                    # 못 받았으니 세지 않음

    def test_daily_limit_says_why(self):
        ok = {"opinions": [{"agent": "혼밥"}]}
        self.assertEqual(self.explain(ok), (ok, None))
        self.assertEqual(self.explain(ok), (ok, None))
        self.assertEqual(self.explain(ok), (None, "limit"))
        self.assertEqual(self.used(), 2)

    def test_while_choosing_no_note(self):
        self.answer = {"ok": True, "choice": {"question": "?"}, "chosen": None}
        self.assertEqual(self.explain({"opinions": [1]}), (None, None))

    def test_admin_is_never_limited_or_counted(self):
        self.assertFalse(quota.take_agents("boss@example.com") is False)
        quota.give_back_agents("boss@example.com")          # 관리자는 세지 않으니 돌려줄 것도 없음 (오류 없이 끝남)


if __name__ == "__main__":
    unittest.main()
