"""삼김이에게 말하기 시험 (인터넷 없이): python test_feedback.py"""
import os
import tempfile
import unittest
from unittest import mock

import auth
import diaries
import feedback


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        patcher = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss@example.com", "SESSION_SECRET": "",
                                               "SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""})
        patcher.start()
        self.addCleanup(patcher.stop)
        auth._sessions.clear()
        auth._sessions.update(a="a@example.com", b="b@example.com", boss="boss@example.com",
                              guest="x" + auth.GUEST)

    def call(self, token, action, now=1000.0, **more):
        return feedback.handle({"token": token, "action": action, **more}, self.dir, now=now)

    def test_user_sends_admin_replies_user_sees_reply_once(self):
        self.assertTrue(self.call("a", "send", text="지도에서 가게를 누르면 멈춰요")["ok"])
        self.assertEqual(self.call("boss", "count")["open"], 1)
        listed = self.call("boss", "list")["items"]
        self.assertEqual((len(listed), listed[0]["email"]), (1, "a@example.com"))
        self.assertTrue(self.call("boss", "reply", now=2000.0, id=listed[0]["id"], text="고쳤어요, 고마워요!")["ok"])
        self.assertEqual(self.call("boss", "count")["open"], 0)
        self.assertEqual(self.call("a", "count")["new_replies"], 1)
        mine = self.call("a", "mine", now=3000.0)["items"]
        self.assertEqual(mine[0]["replies"][0]["text"], "고쳤어요, 고마워요!")
        self.assertNotIn("email", mine[0])
        self.assertEqual(self.call("a", "count")["new_replies"], 0)     # 한 번 보면 새 답장 표시가 사라짐

    def test_others_cannot_read_or_reply(self):
        self.call("a", "send", text="불편한 점이 있어요")
        self.assertEqual(self.call("b", "mine")["items"], [])
        self.assertFalse(self.call("b", "list")["ok"])
        item = self.call("boss", "list")["items"][0]
        self.assertFalse(self.call("b", "reply", id=item["id"], text="제가 답할게요")["ok"])
        self.assertNotIn("open", self.call("b", "count"))

    def test_guest_short_text_and_daily_limit(self):
        self.assertFalse(self.call("guest", "send", text="손님도 보낼래요")["ok"])
        self.assertFalse(self.call(None, "send", text="로그인 안 함")["ok"])
        self.assertFalse(self.call("a", "send", text="짧아")["ok"])
        for i in range(feedback.DAILY):
            self.assertTrue(self.call("a", "send", now=1000.0 + i, text=f"불편한 점 {i}번이에요")["ok"])
        self.assertFalse(self.call("a", "send", now=1100.0, text="하나 더 보낼게요")["ok"])
        self.assertTrue(self.call("a", "send", now=1000.0 + 86400 + 10, text="다음 날 다시 보내요")["ok"])

    def test_text_is_cut_and_bad_id_is_refused(self):
        self.call("a", "send", text="가" * 5000)
        item = self.call("boss", "list")["items"][0]
        self.assertEqual(len(item["text"]), feedback.MAX_TEXT)
        self.assertFalse(self.call("boss", "reply", id="../x", text="이상한 번호예요")["ok"])
        self.assertTrue(self.call("boss", "done", id=item["id"], done=True)["ok"])
        self.assertEqual(self.call("boss", "count")["open"], 0)

    def test_withdraw_removes_my_requests(self):
        self.call("a", "send", text="탈퇴하면 지워지나요?")
        self.call("b", "send", text="저는 남아 있어야 해요")
        self.assertTrue(diaries.withdraw({"token": "a", "confirm": True}, self.dir,
                                         os.path.join(self.dir, "users.json"))["ok"])
        left = self.call("boss", "list")["items"]
        self.assertEqual([i["email"] for i in left], ["b@example.com"])

    # ---------- 첨부 사진 (12-03) ----------
    JPG = "data:image/jpeg;base64," + __import__("base64").b64encode(bytes([0xFF, 0xD8, 0xFF, 0xE0]) + b"0" * 100).decode()

    def test_photos_are_kept_private_and_shown_to_sender_and_admin(self):
        self.assertTrue(self.call("a", "send", text="이 화면이 깨져 보여요", photos=[self.JPG, self.JPG])["ok"])
        mine = self.call("a", "mine")["items"][0]["photos"]
        admin = self.call("boss", "list")["items"][0]["photos"]
        self.assertEqual((len(mine), len(admin)), (2, 2))
        self.assertTrue(all(u.startswith("/api/fbphoto/") for u in mine))
        got = feedback.photo(mine[0], self.dir, now=1000.0)
        self.assertEqual(got[1], "image/jpeg")
        self.assertTrue(got[0].startswith(bytes([0xFF, 0xD8, 0xFF])))
        self.assertEqual(self.call("b", "mine")["items"], [])            # 다른 사람은 주소를 받지 못한다
        self.assertFalse(os.path.exists(os.path.join(self.dir, "photos")))  # 공개 사진 저장함에 두지 않는다

    def test_bad_photo_address_or_old_address_is_refused(self):
        self.call("a", "send", text="사진 주소 시험이에요", photos=[self.JPG])
        url = self.call("a", "mine")["items"][0]["photos"][0]
        self.assertIsNone(feedback.photo(url[:-1] + ("0" if url[-1] != "0" else "1"), self.dir, now=1000.0))
        self.assertIsNone(feedback.photo(url, self.dir, now=10 ** 11))   # 기한이 지난 주소
        self.assertIsNone(feedback.photo("/api/fbphoto/../../users.json/1/2", self.dir, now=1000.0))

    def test_too_many_or_not_image_photos_are_refused(self):
        self.assertFalse(self.call("a", "send", text="사진 네 장 보낼게요", photos=[self.JPG] * 4)["ok"])
        self.assertFalse(self.call("a", "send", text="그림이 아닌 파일이에요",
                                   photos=["data:image/jpeg;base64,aGVsbG8="])["ok"])
        self.assertFalse(self.call("a", "send", text="사진 칸이 이상해요", photos="nope")["ok"])
        self.assertTrue(self.call("a", "send", text="사진 없이 보내요", photos=[])["ok"])
        self.assertEqual(self.call("boss", "list")["items"][0]["photos"], [])

    def test_photos_wait_for_the_new_policy(self):
        with mock.patch.object(auth, "supabase_auth", return_value=("https://x", "k")),                 mock.patch.object(auth, "policy_version", return_value="2026-12-03"):
            self.assertFalse(self.call("a", "send", text="사진 붙여서 보내요", photos=[self.JPG])["ok"])
            self.assertTrue(self.call("a", "send", text="글만 보내면 돼요")["ok"])
        with mock.patch.object(auth, "supabase_auth", return_value=("https://x", "k")),                 mock.patch.object(auth, "policy_version", return_value=feedback.PHOTO_POLICY):
            self.assertTrue(self.call("a", "send", now=1001.0, text="이제 사진도 돼요", photos=[self.JPG])["ok"])

    def test_withdraw_removes_my_photos(self):
        self.call("a", "send", text="사진도 지워지나요?", photos=[self.JPG])
        url = self.call("a", "mine")["items"][0]["photos"][0]
        self.assertIsNotNone(feedback.photo(url, self.dir, now=1000.0))
        diaries.withdraw({"token": "a", "confirm": True}, self.dir, os.path.join(self.dir, "users.json"))
        self.assertIsNone(feedback.photo(url, self.dir, now=1000.0))
        self.assertEqual(os.listdir(os.path.join(self.dir, "feedback_photos")), [])


if __name__ == "__main__":
    unittest.main()
