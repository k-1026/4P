"""인터넷과 API 키 없이, 가짜 값으로 판단 규칙을 시험한다."""
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock
from urllib.error import URLError

import weather


def fake(temp):
    return {"T1H": temp, "REH": 50.0, "WSD": 0.0}


class WeatherTest(unittest.TestCase):
    def test_rules(self):
        cases = {-5: "따뜻한 국물", 0: "따뜻한 국물", 0.1: "따뜻한 요리", 10: "따뜻한 요리",
                 10.1: "없음", 20: "없음", 20.1: "차가운 요리", 27.9: "차가운 요리", 28: "폭염", 35: "폭염"}
        for temp, expected in cases.items():
            self.assertEqual(weather.recommend(temp)[0], expected, temp)

    def test_message_has_example_foods(self):
        for temp, food in {-3: "국밥", 5: "칼국수", 15: "김밥", 24: "비빔국수", 30: "삼계탕"}.items():
            self.assertIn(food, weather.recommend(temp)[1], temp)

    def test_reply(self):
        # (지금 날씨 방향, 가게 음식 종류) -> 날씨에 맞는지 (None은 판단할 것이 없음)
        cases = {("따뜻한 국물", "따뜻한 국물"): True, ("따뜻한 국물", "따뜻한 요리"): True,
                 ("따뜻한 국물", "차가운 요리"): False, ("따뜻한 요리", "따뜻한 국물"): True,
                 ("차가운 요리", "차가운 요리"): True, ("차가운 요리", "따뜻한 국물"): False,
                 ("차가운 요리", "따뜻한 요리"): True,  # 점수 5점: 국물이 아니면 괜찮음
                 ("없음", "차가운 요리"): None, ("따뜻한 국물", "모름"): None,
                 ("폭염", "차가운 요리"): True, ("폭염", "따뜻한 국물"): True}  # 보양식
        for (direction, food), expected in cases.items():
            report = {"direction": direction, "feels_like": 4.0}
            answer = weather.reply(report, "거리", "B 라멘", food)
            self.assertIs(answer["fits"], expected, (direction, food))
            self.assertIn("B 라멘", answer["message"])
            self.assertIn("거리", answer["message"])

    def test_compare_sentence(self):
        self.assertEqual(weather.compare(4.0, 10.0, "ASOS"), "어제 같은 시각보다 6.0도 낮아요.")
        self.assertEqual(weather.compare(10.3, -0.1, "ASOS"), "어제 같은 시각보다 10.4도 높아요.")
        self.assertEqual(weather.compare(4.0, 4.0, "ASOS"), "어제 같은 시각과 같아요.")
        # 대체값이나 전날 값이 없으면 비교하는 말을 하지 않는다
        self.assertIsNone(weather.compare(4.0, 10.0, "대체값"))
        self.assertIsNone(weather.compare(4.0, None, None))

    def test_score(self):
        foods = ("따뜻한 국물", "따뜻한 요리", "차가운 요리")
        table = {"따뜻한 국물": (8, 4, 0), "따뜻한 요리": (8, 8, 0),
                 "없음": (4, 4, 4), "차가운 요리": (0, 4, 8), "폭염": (4, 4, 8)}
        for direction, expected in table.items():
            report = {"direction": direction}
            got = tuple(weather.score(report, food)["score"] for food in foods)
            self.assertEqual(got, expected, direction)
            unknown = weather.score(report, "모름")
            self.assertEqual((unknown["score"], unknown["confirmed"]), (4, False))
        self.assertTrue(weather.score({"direction": "없음"}, foods[0])["confirmed"])

    def test_bonus_for_menu_matching_the_weather(self):
        def got(direction, food, *names):
            result = weather.score({"direction": direction}, food, names)
            return result["score"], result["bonus"]

        self.assertEqual(got("따뜻한 요리", "따뜻한 국물", "명동", "바지락칼국수"), (10, "칼국수"))
        self.assertEqual(got("따뜻한 요리", "따뜻한 국물", "장터국밥"), (10, "국밥"))  # 쌀쌀한 날엔 한파 메뉴도 가산
        self.assertEqual(got("따뜻한 국물", "따뜻한 국물", "명동칼국수"), (8, None))  # 반대로는 아님
        self.assertEqual(got("따뜻한 국물", "따뜻한 국물", "장터국밥"), (10, "국밥"))
        self.assertEqual(got("없음", "따뜻한 요리", "김밥천국"), (6, "김밥"))
        self.assertEqual(got("따뜻한 요리", "차가운 요리", "냉우동"), (0, None))  # 안 맞는 음식엔 가산 없음

    def test_rebut_counts_bonus(self):
        report = {"direction": "없음", "feels_like": 15.0}
        answer = weather.rebut(report, "거리", "돈까스집", "따뜻한 요리", "김밥집", "따뜻한 요리")
        self.assertEqual(answer["stance"], "반대")

    def test_rebut(self):
        # (날씨 방향, 상대가 미는 가게 음식, 지금 1순위 음식) -> 날씨 에이전트의 입장
        cases = {("따뜻한 국물", "차가운 요리", "따뜻한 국물"): "반대",
                 ("따뜻한 국물", "따뜻한 요리", "따뜻한 국물"): "반대",
                 ("따뜻한 국물", "따뜻한 국물", "따뜻한 국물"): "동의",
                 ("따뜻한 국물", "따뜻한 국물", "따뜻한 요리"): "동의",
                 ("따뜻한 요리", "따뜻한 요리", "따뜻한 국물"): "동의",
                 ("차가운 요리", "따뜻한 국물", "차가운 요리"): "반대",
                 ("차가운 요리", "따뜻한 국물", "따뜻한 요리"): "반대",  # 둘 다 안 맞음
                 ("없음", "차가운 요리", "따뜻한 국물"): "판단 안 함",
                 ("폭염", "따뜻한 국물", "차가운 요리"): "반대",
                 ("따뜻한 국물", "모름", "따뜻한 국물"): "판단 안 함"}
        for (direction, proposed, current), expected in cases.items():
            report = {"direction": direction, "feels_like": 4.0}
            answer = weather.rebut(report, "거리", "B 가게", proposed, "A 가게", current)
            self.assertEqual(answer["stance"], expected, (direction, proposed, current))
            self.assertIn("B 가게", answer["message"])

    def test_feels_like(self):
        self.assertEqual(weather.feels_like(fake(20.0), 11), 20.0)
        self.assertLess(weather.feels_like({"T1H": 4.0, "REH": 50.0, "WSD": 3.0}, 11), 4.0)
        self.assertTrue(25 < weather.feels_like(fake(30.0), 8) < 35)

    def test_compares_same_hour_of_previous_day(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "api_key.txt"), "w", encoding="utf-8") as file:
                file.write("testkey")
            asked = []

            def past(key, when):
                asked.append(when)
                return fake(14.0)

            now = datetime(2026, 11, 2, 12, 20)
            report = weather.main(now, lambda key, when: fake(11.0), folder, past)
            self.assertEqual((asked[0].day, asked[0].hour), (1, 12))
            self.assertEqual(report["yesterday"], 14.0)
            self.assertEqual(report["direction"], "없음")

            self.assertEqual(report["yesterday_source"], "ASOS")

            # ASOS가 안 되면 23시간 전 실황값으로 대체
            asked.clear()

            def current(key, when):
                asked.append(when)
                return fake(11.0)

            report = weather.main(datetime(2026, 11, 2, 9, 20), current, folder, lambda key, when: None)
            self.assertEqual((asked[-1].day, asked[-1].hour), (1, 10))
            self.assertEqual(report["yesterday_source"], "대체값")

            # 23시대에는 대체값도 없다
            report = weather.main(datetime(2026, 11, 2, 23, 20), current, folder, lambda key, when: None)
            self.assertIsNone(report["yesterday"])
            self.assertIsNone(report["yesterday_source"])

    def test_uses_latest_hour(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "api_key.txt"), "w", encoding="utf-8") as file:
                file.write("testkey")
            past = lambda key, when: fake(3.0)

            # 10시 자료가 올라와 있으면 10시 3분에도 10시 값을 쓴다
            report = weather.main(datetime(2026, 11, 2, 10, 3), lambda key, when: fake(float(when.hour)),
                                  folder, past)
            self.assertEqual((report["feels_like"], report["observed"]), (10.0, "10시"))

            # 아직 안 올라왔으면 9시 값을 쓰고, 어제도 9시와 비교한다
            asked = []

            def old_past(key, when):
                asked.append(when.hour)
                return fake(3.0)

            report = weather.main(datetime(2026, 11, 2, 10, 3),
                                  lambda key, when: None if when.hour == 10 else fake(float(when.hour)),
                                  folder, old_past)
            self.assertEqual((report["feels_like"], report["observed"], asked), (9.0, "09시", [9]))

    def test_retries_once_when_connection_fails(self):
        body = io.BytesIO(json.dumps({"response": {"body": {"items": {"item": [
            {"category": name, "obsrValue": "1"} for name in ("T1H", "REH", "WSD")]}}}}).encode())
        with mock.patch.object(weather, "urlopen", side_effect=[URLError("끊김"), body]) as call:
            data = weather.get_weather("testkey", datetime(2026, 11, 2, 10, 0))
        self.assertEqual((data["T1H"], call.call_count), (1.0, 2))

    def test_missing_key(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "api_key.txt"), "w", encoding="utf-8") as file:
                file.write("여기에 API 키를 넣으세요")
            self.assertIsNone(weather.main(datetime(2026, 11, 1, 12, 0), None, folder))


if __name__ == "__main__":
    unittest.main()
