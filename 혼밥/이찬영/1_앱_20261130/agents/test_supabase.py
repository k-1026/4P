"""Supabase 연결 시험 (인터넷 없이 가짜 응답으로). python test_supabase.py"""
import io
import json
import os
import unittest
import urllib.error
from unittest import mock

import real_stores
import solo_agent
import supabase_db

ENV = {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_ANON_KEY": "sb_publishable_test"}
TABLES = {
    "restaurant_summary": [{"restaurant_id": "A1", "name": "가 국밥", "category": "국/탕/찌개류", "dong": "성내1동",
                            "road_address": "대구 중구 1", "lat": 35.87, "lng": 128.59, "map_url": "https://map/1",
                            "solo_review_count": 40, "one_serving_menus": "국밥 9000원", "last_checked": "2026-11-26",
                            "solo_seat": None, "solo_seat_sources": None}],
    "restaurants": [{"restaurant_id": "A1", "merged_ids": None}],
    "evidence": [{"restaurant_id": "A1", "menu_name": "국밥", "price": 9000, "status": "사람확인", "judgment": "확인",
                  "source": "메뉴글", "seen_on": "2026-11-26"},
                 {"restaurant_id": "A1", "menu_name": "옛 국밥", "price": 8000, "status": "검토전", "judgment": "",
                  "source": "메뉴글", "seen_on": "2026-11-01"}],
    "main_menus": [{"restaurant_id": "A1", "menu_name": "국밥", "price": 9000, "price_unit": "단품", "maybe_side": False}],
    "settings": [{"name": "만든날", "value": "2026-11-26"}],
}


class Res(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake(seen=None, score=None):
    def fetch(req, timeout=None):
        path = req.full_url.split("/rest/v1/")[1]
        if seen is not None:
            seen.append((path, dict(req.header_items())))
        if path.startswith("rpc/honbap_score"):
            ids = json.loads(req.data)["p_ids"]
            return Res(json.dumps([score(i) for i in ids]).encode())
        table = path.split("?")[0]
        return Res(json.dumps(TABLES[table] if "offset=0" in path else []).encode())
    return fetch


def broken(req, timeout=None):
    raise urllib.error.URLError("no network")


class Rows(unittest.TestCase):
    def setUp(self):
        supabase_db._CACHE.clear()

    def test_same_shape_as_file_db(self):
        seen = []
        with mock.patch.dict(os.environ, ENV):
            shops, one, mains, made = supabase_db.rows(fetch=fake(seen))
        self.assertEqual(shops[0]["식당ID"], "A1")
        self.assertEqual(shops[0]["혼밥후기수"], 40)
        self.assertEqual(one["A1"]["가격"], 9000)          # 첫 줄(본날 최근)을 쓴다
        self.assertEqual(mains["A1"][0], {"name": "국밥", "price": 9000, "unit": "단품", "side": False})
        self.assertEqual(made["출처"], "Supabase")
        heads = seen[0][1]
        self.assertEqual(heads.get("Accept-profile"), "honbap")
        self.assertEqual(heads.get("Apikey"), ENV["SUPABASE_ANON_KEY"])
        # 파일 DB와 같은 열 이름
        file_shops, _, _, _ = real_stores._rows()
        self.assertTrue(set(file_shops[0].keys()) <= set(shops[0].keys()) | {"일인석출처"})

    def test_not_configured_or_broken(self):
        with mock.patch.dict(os.environ, {"SUPABASE_URL": "", "SUPABASE_ANON_KEY": ""}):
            self.assertFalse(supabase_db.configured())
            with self.assertRaises(supabase_db.Unavailable):
                supabase_db.rows()
        with mock.patch.dict(os.environ, ENV):
            with self.assertRaises(supabase_db.Unavailable):
                supabase_db.rows(fetch=broken)

    def test_failure_is_remembered(self):
        """한 번 실패하면 RETRY_AFTER 동안은 다시 부르지 않는다 (요청 하나에서 시간 초과를 반복하지 않게)"""
        calls = []

        def slow_fail(req, timeout=None):
            calls.append(req.full_url)
            raise TimeoutError("timed out")
        with mock.patch.dict(os.environ, ENV):
            for _ in range(4):
                with self.assertRaises(supabase_db.Unavailable):
                    supabase_db.rows(fetch=slow_fail)
            with self.assertRaises(supabase_db.Unavailable):
                supabase_db.honbap_score(["A1"], fetch=slow_fail)
        first_round = len(calls)   # 첫 시도는 표 5개를 한꺼번에 읽는다 (그 뒤로는 부르지 않음)
        self.assertTrue(1 <= first_round <= len(supabase_db.TABLES), first_round)
        # 쉬는 동안 막힌 요청이 실패 시각을 늘리지 않는다 -> RETRY_AFTER가 지나면 다시 부른다
        first = supabase_db._CACHE["failed_at"]
        with mock.patch.dict(os.environ, ENV), mock.patch.object(supabase_db.time, "time",
                                                                return_value=first + supabase_db.RETRY_AFTER + 1):
            shops, *_ = supabase_db.rows(fetch=fake())
        self.assertEqual(shops[0]["식당ID"], "A1")

    def test_empty_side_table_is_unavailable(self):
        """가게는 왔는데 근거·메뉴 표가 비면 반쪽 데이터라 파일 DB로 간다"""
        for table in ("restaurants", "evidence", "main_menus", "settings"):
            supabase_db._CACHE.clear()
            with mock.patch.dict(TABLES, {table: []}), mock.patch.dict(os.environ, ENV):
                with self.assertRaises(supabase_db.Unavailable, msg=table):
                    supabase_db.rows(fetch=fake())

    def test_slow_tables_hit_budget(self):
        """표를 읽는 데 한도(BUDGET)보다 오래 걸리면 기다리지 않고 Unavailable"""
        import threading
        import time as real_time
        gate = threading.Event()

        def slow(req, timeout=None):
            gate.wait(5)
            return fake()(req, timeout)
        start = real_time.time()
        with mock.patch.dict(os.environ, ENV), mock.patch.object(supabase_db, "BUDGET", 0.3):
            with self.assertRaises(supabase_db.Unavailable):
                supabase_db.rows(fetch=slow)
        gate.set()
        self.assertLess(real_time.time() - start, 3)

    def test_late_failure_does_not_block_after_success(self):
        """한도를 넘겨 버려진 옛 요청이 뒤늦게 실패해도, 그 뒤 성공한 조회가 있으면 쉬는 상태로 돌아가지 않는다"""
        import threading
        import time as real_time
        gate, started = threading.Event(), threading.Event()

        def late_fail(req, timeout=None):
            started.set()
            gate.wait(5)
            raise TimeoutError("late")
        with mock.patch.dict(os.environ, ENV):
            old = threading.Thread(target=lambda: self.assertRaises(supabase_db.Unavailable, supabase_db._request,
                                                                    "settings?select=name", None, "honbap", late_fail))
            old.start()
            started.wait(2)
            real_time.sleep(0.02)
            supabase_db.rows(fetch=fake())          # 그 사이 새 조회가 성공
            gate.set()
            old.join(3)
            self.assertNotIn("failed_at", supabase_db._CACHE)
            self.assertEqual(supabase_db.honbap_score(["A1"], fetch=fake(score=lambda i: {"restaurant_id": i, "score": 5}))["A1"]["score"], 5)

    def test_cut_response_is_unavailable(self):
        import http.client

        def cut(req, timeout=None):
            raise http.client.IncompleteRead(b"[", 100)
        with mock.patch.dict(os.environ, ENV):
            with self.assertRaises(supabase_db.Unavailable):
                supabase_db.rows(fetch=cut)

    def test_real_stores_falls_back_to_file(self):
        real_stores._CACHE.clear()
        with mock.patch.dict(os.environ, ENV), mock.patch.object(supabase_db, "rows", side_effect=supabase_db.Unavailable("x")):
            stores, made = real_stores.load()
        real_stores._CACHE.clear()
        self.assertEqual(made["출처"], "파일")
        self.assertGreater(len(stores), 300)


class Solo(unittest.TestCase):
    STORES = [{"id": 1, "sid": "A1", "name": "가", "cnt": 40}, {"id": 2, "sid": "B2", "name": "나", "cnt": 5}]

    def remote(self, rows, diary=()):
        state = solo_agent.prepare({"diary": [{"가게": n, "혼밥포인트": ["1인석 있음"]} for n in diary]})
        with mock.patch.dict(os.environ, ENV), mock.patch.object(supabase_db, "honbap_score", return_value=rows):
            state, _ = solo_agent.candidates(state, self.STORES, {})
        return state

    def test_uses_honbap_score(self):
        rows = {"A1": {"restaurant_id": "A1", "score": 10, "seat_points": 2, "rank_no": 1, "shop_count": 2, "solo_seat": "있음"},
                "B2": {"restaurant_id": "B2", "score": 4, "seat_points": 0, "rank_no": 2, "shop_count": 2, "solo_seat": "모름"}}
        state = self.remote(rows)
        self.assertEqual([solo_agent.points(state, s) for s in self.STORES], [10, 4])
        self.assertTrue(solo_agent.has_seat(state, self.STORES[0]))
        self.assertEqual(solo_agent.rank_of(state, self.STORES[1]), (2, 2))
        # 내 혼밥일기의 1인석은 Supabase에 없으니 2점을 더한다 (최대 10)
        self.assertEqual(solo_agent.points(self.remote(rows, diary=["나"]), self.STORES[1]), 6)

    def test_slow_score_times_out(self):
        """혼밥 점수가 한도(SCORE_TIMEOUT)보다 오래 걸리면 기다리지 않고 Unavailable"""
        import threading
        gate = threading.Event()

        def slow(req, timeout=None):
            gate.wait(5)
            return Res(b"[]")
        supabase_db._CACHE.clear()
        with mock.patch.dict(os.environ, ENV), mock.patch.object(supabase_db, "SCORE_TIMEOUT", 0.2):
            with self.assertRaises(supabase_db.Unavailable):
                supabase_db.honbap_score(["A1"], fetch=slow)
        gate.set()

    def test_partial_or_failed_score_falls_back(self):
        local = solo_agent.candidates(solo_agent.prepare({}), self.STORES, {})[0]
        want = [solo_agent.points(local, s) for s in self.STORES]
        part = self.remote({"A1": {"restaurant_id": "A1", "score": 1, "seat_points": 0, "rank_no": 1, "shop_count": 2}})
        self.assertEqual(part["remote"], {})
        self.assertEqual([solo_agent.points(part, s) for s in self.STORES], want)
        state = solo_agent.prepare({})
        with mock.patch.dict(os.environ, ENV), mock.patch.object(supabase_db, "honbap_score",
                                                                side_effect=supabase_db.Unavailable("x")):
            state, _ = solo_agent.candidates(state, self.STORES, {})
        self.assertEqual([solo_agent.points(state, s) for s in self.STORES], want)


if __name__ == "__main__":
    unittest.main()
