"""에이전트끼리 상의하는 모습 보여주기 (취향 담당은 일단 제외)

- 🚶 거리: 실제 코드 (distance_agent.js, node distance_cli.js 로 부름)
- 🌡️ 날씨: 실제 코드 (weather-agent/weather.py 의 score, rebut)
           단, 실제 날씨 API는 부르지 않고 "체감 4도" 리포트를 넣는다
- 🪑 혼밥편의, 💰 예산, 🧭 조율자: 아직 없어서 간단한 규칙으로 흉내 (가짜)

실행: python talk_demo.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "weather-agent"))
import weather  # noqa: E402  (실제 날씨 담당)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 취향 15%를 빼고 남은 비율(85)을 100으로 다시 맞춘다
RAW_WEIGHTS = {"혼밥": 35, "거리": 20, "예산": 20, "날씨": 10}
TOTAL_W = sum(RAW_WEIGHTS.values())
WEIGHTS = {k: v / TOTAL_W for k, v in RAW_WEIGHTS.items()}
BUDGET = 10000

# 날씨 담당에 넣을 리포트 (실제로는 weather.main()이 기상청 API로 만든다)
WEATHER_REPORT = {"feels_like": 4.0, "direction": "따뜻한 국물",
                  "comparison": "어제 같은 시각보다 6도 낮아요.", "message": "따뜻한 국물요리 추천해요!"}

# 가게 정보 (가상). 음식 종류는 날씨 담당의 분류(따뜻한 국물 / 따뜻한 요리 / 차가운 요리)
STORES = {
    "A": {"food": "따뜻한 국물", "price": 9000, "single": True, "seat": "바 자리"},
    "B": {"food": "따뜻한 국물", "price": 9500, "single": True, "seat": "바 자리"},
    "C": {"food": "따뜻한 국물", "price": 9000, "single": False, "seat": None},
    "D": {"food": "따뜻한 요리", "price": 8000, "single": True, "seat": None},
    "E": {"food": "따뜻한 요리", "price": 12000, "single": True, "seat": "1인석"},
}


def josa(word, with_final, without_final):
    last = word[-1] if word else ""
    if not "가" <= last <= "힣":
        return word + without_final
    return word + (with_final if (ord(last) - 0xAC00) % 28 else without_final)


def say(who, text):
    print(f"{who}: {text}")


def section(title):
    print(f"\n──────── {title} ────────")


# ---------------- 🚶 거리 담당 (실제 코드, node로 부름) ----------------
def distance(cmd, payload):
    done = subprocess.run(["node", os.path.join(HERE, "distance_cli.js"), cmd],
                          input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                          capture_output=True, cwd=HERE)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.decode("utf-8", "replace"))
    return json.loads(done.stdout.decode("utf-8"))


# ---------------- 🪑 혼밥편의 (가짜 규칙) ----------------
def solo_check(s):
    if not s["single"]:
        return False, '"2인분부터" 확인'
    return True, f"{s['seat']}, 1인분 확인" if s["seat"] else "1인분 확인, 좌석 알 수 없음"


def solo_score(s):
    return 10 if s["seat"] else 5


def solo_rebut(sender, proposed, p, current, c):
    if not p["seat"] and c["seat"]:
        return "반대", f"{sender} 의견에 대해: {josa(proposed, '은', '는')} 1인석을 확인하지 못했어요. {josa(current, '은', '는')} {c['seat']}가 있어요."
    if p["seat"] and not c["seat"]:
        return "동의", f"{sender} 의견에 대해: {josa(proposed, '은', '는')} {p['seat']}가 있어 혼밥하기 더 편해요."
    return "판단 안 함", f"{sender} 의견에 대해: 혼밥 편의는 두 곳이 비슷해요."


# ---------------- 💰 예산 (가짜 규칙) ----------------
def budget_check(s):
    return (s["price"] <= BUDGET), f"{s['price']:,}원" + ("" if s["price"] <= BUDGET else " (예산 초과)")


def budget_score(s):
    return 10 if s["price"] <= 8000 else 5


def budget_rebut(sender, proposed, p, current, c):
    gap = p["price"] - c["price"]
    if abs(gap) <= 1000:
        return "판단 안 함", f"{sender} 의견에 대해: 둘 다 {BUDGET:,}원 이내라 차이는 작아요."
    return ("반대" if gap > 0 else "동의"), f"{sender} 의견에 대해: {josa(proposed, '이', '가')} {abs(gap):,}원 {'비싸요' if gap > 0 else '싸요'}."


# ---------------- 🧭 조율자 (가짜 규칙) ----------------
def run(title, stores, urgent=False):
    print(f"\n████ {title} ████")
    print(f"상황: 11월 점심, 체감 {WEATHER_REPORT['feels_like']}도, 예산 {BUDGET:,}원"
          + (', "시간이 없어요"' if urgent else "") + " / 취향 담당은 이번엔 빠짐")
    print("가중치: " + " · ".join(f"{k} {RAW_WEIGHTS[k]}%" for k in RAW_WEIGHTS)
          + f" (합 {TOTAL_W}% → 100%로 다시 맞춤)")

    # ① 거리 담당이 가장 먼저 말한다
    section("① 거리 담당이 먼저 말하기")
    rep = distance("report", {"urgent": urgent})
    say("🚶 거리", rep["opening_message"].replace("🚶 ", ""))
    for c in rep["candidates"]:
        print(f"     {c['name']:<8} 도보 {c['walk_label']:<5} 거리 {c['distance_score']:>2}점  ({c['score_reason']})")

    # ② 날씨 담당
    section("② 날씨 담당 (실제 weather.py)")
    say("🌡️ 날씨", f"체감 {WEATHER_REPORT['feels_like']}도예요. {WEATHER_REPORT['comparison']} {WEATHER_REPORT['message']}")

    # ③ 혼밥편의 + 예산: 탈락 조건
    section("③ 혼밥편의 + 예산 확인")
    passed = []
    for c in rep["candidates"]:
        s = stores[c["id"]]
        ok1, n1 = solo_check(s)
        ok2, n2 = budget_check(s)
        print(f"     {c['name']:<8} 🪑 {n1:<16} 💰 {n2:<14} → {'통과' if ok1 and ok2 else '탈락'}")
        if ok1 and ok2:
            passed.append(c)

    # ④ 1차 점수: 각 담당 점수 × 가중치
    section("④ 1차 점수 (조율자)")
    rows = []
    for c in passed:
        s = stores[c["id"]]
        w = weather.score(WEATHER_REPORT, s["food"])["score"]          # 실제 날씨 담당 점수
        pts = {"혼밥": solo_score(s), "거리": c["distance_score"], "예산": budget_score(s), "날씨": w}
        total = round(sum(pts[k] * WEIGHTS[k] for k in pts), 2)
        rows.append({"c": c, "s": s, "pts": pts, "total": total})
    rows.sort(key=lambda r: -r["total"])
    for r in rows:
        p = r["pts"]
        print(f"     {r['c']['name']:<8} 혼밥 {p['혼밥']:>2}  거리 {p['거리']:>2}  예산 {p['예산']:>2}  날씨 {p['날씨']:>2}  → {r['total']:.2f}")

    # ⑤ 상의: 거리 담당 반론 → 다른 담당이 답한다
    section("⑤ 상의 (반론 1회)")
    first_ranking = [{"id": r["c"]["id"], "score": r["total"]} for r in rows]
    obj = distance("objection", {"report": rep, "first_ranking": first_ranking,
                                 "weather": {"temp_c": WEATHER_REPORT["feels_like"]}})
    stances = []
    if not obj:
        say("🚶 거리", "거리 쪽은 이견 없어요.")
        print("     (1순위가 이미 가깝거나, 4분 이상 가까운 박빙 대안이 없어서 반론하지 않음)")
    else:
        say("🚶 거리", obj["message"])
        f = obj["facts"]
        print(f"     (근거: {f['closer_by_min']}분 더 가까움, 점수 차 {f['score_gap']}, 체감 {f['temp_c']}도 / 점수는 바꾸지 않음)")
        prop, cur = obj["prefer_name"], obj["target_name"]
        ps, cs = stores[obj["prefer"]], stores[obj["target"]]
        w = weather.rebut(WEATHER_REPORT, "거리", prop, ps["food"], cur, cs["food"])   # 실제 날씨 담당 반론
        say("🌡️ 날씨", f"[{w['stance']}] {w['message']}")
        st, msg = solo_rebut("거리", prop, ps, cur, cs)
        say("🪑 혼밥편의", f"[{st}] {msg}")
        bt, bmsg = budget_rebut("거리", prop, ps, cur, cs)
        say("💰 예산", f"[{bt}] {bmsg}")
        stances = [("날씨", w["stance"]), ("혼밥편의", st), ("예산", bt)]

    # ⑤-2 다른 담당의 제안: 예산 담당이 통과한 곳 중 가장 싼 가게를 민다 → 거리·날씨가 답한다
    cheapest = min(rows, key=lambda r: r["s"]["price"])
    if cheapest is not rows[0]:
        top = rows[0]
        prop, cur = cheapest["c"], top["c"]
        say("💰 예산", f"{josa(prop['name'], '이', '가')} {cheapest['s']['price']:,}원으로 가장 싸요. "
                      f"{cur['name']}({top['s']['price']:,}원) 대신 어때요?")
        d = distance("rebut", {"report": rep, "sender": "예산", "proposed": prop["id"], "current": cur["id"],
                               "weather": {"temp_c": WEATHER_REPORT["feels_like"]}, "urgent": urgent})
        say("🚶 거리", f"[{d['stance']}] {d['message']}")                       # 실제 거리 담당 답
        w = weather.rebut(WEATHER_REPORT, "예산", prop["name"], cheapest["s"]["food"], cur["name"], top["s"]["food"])
        say("🌡️ 날씨", f"[{w['stance']}] {w['message']}")                       # 실제 날씨 담당 답
        stances += [("거리(예산 제안)", d["stance"]), ("날씨(예산 제안)", w["stance"])]

    # ⑥ 조율자: 점수 순서를 유지하고, 상의 내용을 설명에 반영
    section("⑥ 조율자의 최종 답")
    for i, r in enumerate(rows[:3], 1):
        c, s = r["c"], r["s"]
        note = ""
        if obj and c["id"] == obj["prefer"]:
            note = " ← 거리 담당이 민 곳 (빨리 가려면 여기)"
        if not s["seat"]:
            note += " / 1인석은 확인하지 못했어요"
        print(f"     {i}순위: {c['name']} (도보 {c['walk_label']}, {s['price']:,}원) {r['total']:.2f}점{note}")
    if stances:
        agree = [n for n, x in stances if x == "동의"]
        disagree = [n for n, x in stances if x == "반대"]
        print(f"     상의 결과: 동의 {len(agree)}({', '.join(agree) or '-'}) / 반대 {len(disagree)}({', '.join(disagree) or '-'})"
              f" → 점수 순서 유지")


if __name__ == "__main__":
    # python talk_demo.py real → 날씨 담당이 마지막으로 만든 실제 결과(weather_result.json)를 쓴다
    if len(sys.argv) > 1 and sys.argv[1] == "real":
        with open(os.path.join(HERE, "weather-agent", "weather_result.json"), encoding="utf-8") as f:
            WEATHER_REPORT.update(json.load(f))
        WEATHER_REPORT["comparison"] = WEATHER_REPORT.get("comparison") or "어제와 비교하지 못했어요."
        print(f"(실제 날씨 결과 사용: {WEATHER_REPORT['time']} 기준)")
    run("상의 1: 가상 상황 그대로 (취향 제외)", STORES)
    # B 라멘집의 1인석 정보가 없다고 바꾸면, A가 1순위가 되고 거리 담당이 반론한다
    stores2 = {k: dict(v) for k, v in STORES.items()}
    stores2["B"]["seat"] = None
    run("상의 2: B 라멘집 1인석 정보가 없을 때 (거리 반론이 나오는 경우)", stores2)
