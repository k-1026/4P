"""배너 디자인 에이전트 시험 (인터넷 없이): python test_banner.py"""
import json
import os
import unittest
from unittest import mock

import ads
import auth
import banner_design as b


def resolve_to(ip):
    return lambda *a, **k: [(2, 1, 6, "", (ip, 443))]


class BannerTest(unittest.TestCase):
    def setUp(self):
        auth._sessions.clear()
        auth._sessions.update(boss="boss@example.com", user="a@example.com")
        patcher = mock.patch.dict(os.environ, {"ADMIN_EMAILS": "boss@example.com", "GEMINI_API_KEY": "k",
                                               "GEMINI_DAILY_LIMIT": ""})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_only_public_https(self):
        for url, ip in (("http://a.example", "93.184.216.34"), ("https://a.example", "127.0.0.1"),
                        ("https://a.example", "192.168.0.1"), ("https://a.example", "169.254.169.254")):
            with self.assertRaises(ValueError):
                b.check_url(url, resolve=resolve_to(ip))
        self.assertEqual(b.check_url("https://a.example", resolve=resolve_to("93.184.216.34")), "https://a.example")

    def test_admin_makes_checked_designs(self):
        designs = {"designs": [{"title": "국밥 한 그릇", "sub": "든든한 점심", "emoji": "🍲", "bg": "#ffffff", "fg": "#eeeeee"},
                               {"title": "", "bg": "#000000"}, {"title": "나쁜 색", "bg": "red"}]}
        send = lambda request: {"candidates": [{"content": {"parts": [{"text": json.dumps(designs)}]}}]}
        page = '<title>가게</title><meta name="description" content="따뜻한 &amp; 든든한">'
        body = {"url": "https://a.example", "prompt": "따뜻하게"}
        self.assertFalse(b.handle({**body, "token": "user"}, send=send)["ok"])
        result = b.handle({**body, "token": "boss"}, send=send, download=lambda u: page, check=lambda u: u)
        self.assertEqual(result["site"], "가게 / 따뜻한 & 든든한")
        self.assertEqual(result["designs"], [{"image": None, "text": "국밥 한 그릇", "sub": "든든한 점심", "emoji": "🍲",
                                              "bg": "#ffffff", "fg": "#111111"}])

    def test_site_images_are_read_and_shown_to_the_model(self):
        jpg, tiny = b"\xff\xd8\xff" + b"0" * 5000, b"\xff\xd8\xff0"
        page = ('<title>가게</title><meta property="og:image" content="/a.jpg">'
                '<img src="https://cdn.example/icon.jpg"><img src="http://x.example/no.jpg">'
                '<img src="https://cdn.example/evil.svg">')
        files = {"https://a.example/a.jpg": jpg, "https://cdn.example/icon.jpg": tiny,
                 "https://cdn.example/evil.svg": b"<svg>" + b"0" * 5000}
        seen = []

        def send(request):
            seen.append(json.loads(request.data))
            text = '{"designs": [{"title": "가", "bg": "#000000", "fg": "#ffffff", "image": 0},'
            text += '{"title": "나", "bg": "#000000", "image": 7}]}'
            return {"candidates": [{"content": {"parts": [{"text": text}]}}]}

        result = b.handle({"url": "https://a.example/", "token": "boss"}, send=send,
                          download=lambda u: page, check=lambda u: u, fetch=files.__getitem__)
        self.assertEqual([d["image"] for d in result["designs"]], [0, None])
        self.assertEqual(len(result["images"]), 1)
        self.assertTrue(result["images"][0].startswith("data:image/jpeg;base64,"))
        parts = seen[0]["contents"][0]["parts"]
        self.assertEqual(parts[-1]["inlineData"]["mimeType"], "image/jpeg")

    def test_saved_image_must_be_small_jpeg(self):
        good = "data:image/jpeg;base64,/9j/AAAA"
        saved = ads._banners([{"text": "a", "img": good}, {"text": "b", "img": "https://x.example/a.jpg"},
                              {"text": "c", "img": "data:image/jpeg;base64," + "A" * 50000}])
        self.assertEqual([x["img"] for x in saved], [good, "", ""])

    def test_saved_banner_keeps_only_safe_design(self):
        saved = ads._banners([{"text": "a", "sub": "s", "emoji": "🍲", "bg": "#102030", "fg": "#ffffff"},
                              {"text": "b", "bg": "url(x)", "fg": "#fff"}])
        self.assertEqual(saved[0]["bg"], "#102030")
        self.assertEqual((saved[1]["bg"], saved[1]["fg"]), ("", ""))


if __name__ == "__main__":
    unittest.main()
