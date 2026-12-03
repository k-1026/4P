"""사용자별 제미나이 횟수 시험 (인터넷 없이): python test_quota.py"""
import os
import tempfile
import unittest
from unittest import mock

import auth
import gemini_chat
import quota


def sent(body):
    gemini_chat._used["count"] += 1
    return {"ok": True, "text": "답"}


class QuotaTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "usage.json")
        patcher = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss@example.com", "GEMINI_USER_LIMIT": "2"})
        patcher.start()
        self.addCleanup(patcher.stop)
        gemini_chat._used.update(day=gemini_chat.quota_day(), count=0)
        auth._sessions.clear()
        auth._sessions.update(a="a@example.com", b="b@example.com", boss="boss@example.com")

    def chat(self, token, ask=sent):
        return quota.chat({"token": token, "question": "q"}, path=self.path, ask=ask)

    def test_each_user_has_own_count(self):
        self.assertEqual([self.chat("a")["mine"]["left"] for _ in range(2)], [1, 0])
        third = self.chat("a", ask=lambda body: self.fail("보내면 안 됨"))
        self.assertFalse(third["ok"])
        self.assertEqual(quota.status({"token": "b"}, path=self.path)["left"], 2)
        with open(self.path, encoding="utf-8") as file:
            self.assertNotIn("example.com", file.read())

    def test_reset_is_5pm_korea(self):
        from datetime import datetime, timezone
        at = lambda h, m=0: datetime(2026, 11, 30, h, m, tzinfo=timezone.utc)
        self.assertEqual(quota.reset_in(at(7, 59)), 60)       # 한국 16:59
        self.assertEqual(quota.reset_in(at(8, 0)), 86400)     # 한국 17:00 방금 채워짐

    def test_admin_unlimited_and_login_required(self):
        self.assertIsNone(self.chat("boss")["mine"]["left"])
        self.assertFalse(self.chat("nobody", ask=lambda body: self.fail("보내면 안 됨"))["ok"])

    def test_not_counted_when_nothing_was_sent(self):
        self.assertEqual(self.chat("a", ask=lambda body: {"ok": False, "text": "키 없음"})["mine"]["left"], 2)


if __name__ == "__main__":
    unittest.main()
