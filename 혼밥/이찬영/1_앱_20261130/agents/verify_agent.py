"""🔎 검증 에이전트: 조율자의 최종 답을 규칙 8가지로 점검해 승인 또는 반려만 낸다. 점수와 순위는 고치지 않는다.

기준: 팀 설계 `멀티에이전트_통합프롬프트/prompts/verifier.md`의 R1~R8 (10점 만점 규칙).
AI를 쓰지 않는다. 숫자를 대조하는 일은 규칙 코드가 더 정확하고 빠르다.

  R1 점수 범위      모든 개별 점수가 0~10 정수이거나 없음(null), 총점이 0~10
  R2 점수 누락      살아남은 후보 모두에 점수를 내는 에이전트의 결과가 있다
  R3 탈락 가게      탈락한 가게가 최종 추천에 없다
  R4 예산           최종 추천의 1인 가격이 예산 이하 (예산 상관없음·상한 없음이면 건너뜀)
  R5 근거 숫자      최종 답에 적힌 가게가 점수표의 순위와 같고, 그 가게의 혼밥 후기 수·거리가 처음 받은 가게 자료와 같고,
                    답에 적힌 가격이 메뉴 자료로 다시 계산한 1인 가격과 같고, 답에 적힌 도보 시간이 거리와 맞는다
  R6 총점 계산      가중치 합이 100이고, 총점 = Σ(점수 × 가중치) ÷ 100 (점수가 없으면 0)
  R7 확실도 고지    확실도가 '낮음'인 정보는 답에서 '확실도 낮음'이라고 알렸다
  R8 추천 수        최종 추천이 3곳보다 적으면 이유를 밝혔다

설계와 다른 점 (팀이 정할 일이라 그대로 적어 둔다)
  R5  체감온도와 별점은 대조하지 않는다. 체감온도는 기상청 값 하나뿐이라 대조할 다른 원본이 없고, 가게 별점은 자료에 없다.
  R7  설계는 '중간 이하'를 알리라고 하지만 '낮음'만 본다. 1인석 자료가 아직 0곳이라 혼밥 확실도가 모든 가게에서
      '중간'이어서, 중간까지 알리면 모든 추천에 같은 문구가 붙는다. 1인석 자료가 모이면 '중간'도 넣는다.
  반려 뒤  설계의 '다시 계획하기(replan)'는 만들지 않았다. 반려와 걸린 규칙만 알린다.
"""
import re

import menu_agent
import price_agent

NAME = "검증"
RULES = (("R1", "점수 범위"), ("R2", "점수 누락"), ("R3", "탈락 가게"), ("R4", "예산"),
         ("R5", "근거 숫자"), ("R6", "총점 계산"), ("R7", "확실도 고지"), ("R8", "추천 수"))
WANT = 3            # 최종 추천 수
EPS = 0.005         # 총점은 소수 둘째 자리까지 같아야 한다 (0.01 차이도 걸린다)
WALK_SLACK = 2      # 도보 시간 허용 오차(분): 거리 에이전트의 우회 비율·올림 때문
MINUTES = re.compile(r"(\d+)\s*분")
WON = re.compile(r"([\d,]+)\s*원")
LIKES = re.compile(r"좋아요'?\s*([\d,]+)\s*명")


def _is_score(value):
    """0~10 정수 (6.0도 정수로 본다). None(점수 없음)은 따로 허용한다."""
    whole = isinstance(value, int) or (isinstance(value, float) and value.is_integer())
    return whole and not isinstance(value, bool) and 0 <= value <= 10


def _value(score):
    return score if _is_score(score) else 0   # 점수가 없으면 0으로 계산 (설계 R6)


def _same(a, b):
    """같은 가게인가: 같은 객체이거나, 번호(id)가 있으면 번호로, 없으면 이름으로"""
    if a is b:
        return True
    if a.get("id") is not None and b.get("id") is not None:
        return a.get("id") == b.get("id")
    return a.get("name") == b.get("name")   # 한쪽에라도 번호가 없으면 이름으로


def check(rows, dropped, final, weights, ctx, source=None, notes=()):
    """rows: 점수 낸 후보(순위대로), dropped: [(가게, 이유들)],
    final: 최종 답 [{"place", "head", "notes", "name", "walk", "price"}] (name·walk·price는 답에 적힌 글),
    weights: {에이전트: %}, source: 조율자가 처음 받은 가게 목록, notes: 최종 답의 참고 글.
    돌려주는 값: {"decision": "approve"|"reject", "passed": 통과 수, "checks": [...], "violations": [...]}"""
    bad = {code: [] for code, _ in RULES}

    def miss(code, store, detail):
        bad[code].append({"code": code, "store": store, "detail": detail})

    for row in rows:
        name = row["store"]["name"]
        for agent, s in row["scores"].items():                                    # R1
            if s.get("score") is not None and not _is_score(s.get("score")):
                miss("R1", name, f"{agent} 점수 {s.get('score')!r}")
        if not isinstance(row["total"], (int, float)) or isinstance(row["total"], bool) or not 0 <= row["total"] <= 10:
            miss("R1", name, f"총점 {row['total']!r}")
            continue
        lacking = [agent for agent in weights if agent not in row["scores"]]      # R2
        if lacking:
            miss("R2", name, f"{', '.join(lacking)} 점수 없음")
            continue
        want = round(sum(_value(row["scores"][a].get("score")) * w / 100 for a, w in weights.items()), 2)   # R6
        if abs(want - row["total"]) > EPS:
            miss("R6", name, f"총점 {row['total']:g} ≠ 계산값 {want:g}")
    if abs(sum(weights.values()) - 100) > 0.01:
        miss("R6", None, f"가중치 합 {sum(weights.values()):g}")

    gone = [store for store, _ in dropped]
    menus = menu_agent.prepare(ctx) if ctx.get("menus") is not None else None   # 원본 메뉴 자료 (가격을 다시 계산)
    cap = None if ctx.get("budget_any") else price_agent.cap_of(ctx)
    if len(final) > len(rows):
        miss("R5", None, f"최종 답 {len(final)}곳이 점수표 {len(rows)}곳보다 많음")
    for place, shown in enumerate(final):
        if place >= len(rows):
            break
        row = rows[place]
        store, name = row["store"], row["store"]["name"]
        told = shown.get("name")
        if told is not None and told != name:                                       # R5: 답에 적힌 가게 = 점수표 순위
            miss("R5", told, f"최종 답 {place + 1}순위가 점수표의 {name}과 다름")
        if any(_same(store, g) for g in gone) or (told is not None and any(g.get("name") == told for g in gone)):   # R3
            miss("R3", told or name, "탈락한 가게가 최종 추천에 있음")
        price = price_agent.person_price(store)                                    # R4
        if cap is not None and price is not None and price > cap:
            miss("R4", name, f"{price:,}원 > 상한 {cap:,}원")
        if source is not None:                                                      # R5: 원본과 대조
            first = next((s for s in source if _same(s, store)), None)
            if first is None:
                miss("R5", name, "처음 받은 가게 자료에 없는 가게")
            else:
                for key, label in (("cnt", "혼밥 후기 수"), ("dist_m", "거리(m)")):
                    if first.get(key) != store.get(key):
                        miss("R5", name, f"{label} {store.get(key)!r} ≠ 원본 {first.get(key)!r}")
                if menus is not None:   # 가격: 원본 가게 + 원본 메뉴 자료로 다시 계산한 값과 같아야 한다
                    solo = menu_agent.menus_of(menus, first)[0]
                    origin = price_agent.person_price({**first, "menus": solo}) if solo else None
                    if origin != price:
                        miss("R5", name, f"1인 가격 {price!r} ≠ 원본 자료로 계산한 {origin!r}")
        if shown.get("price") is not None:                                          # R5: 답에 적힌 가격 (숫자만 대조)
            found = WON.search(str(shown["price"]))
            told_price = int(found.group(1).replace(",", "")) if found else None
            if told_price != price:
                want_price = "가격 모름" if price is None else f"{price:,}원"
                miss("R5", name, f"답의 가격 '{shown['price']}' ≠ 메뉴 자료로 계산한 '{want_price}'")
        dist = store.get("dist_m")                                                  # R5: 답에 적힌 도보 시간
        found = MINUTES.search(str(shown.get("walk") or ""))
        walk = int(found.group(1)) if found else store.get("walk_min")
        if isinstance(dist, (int, float)) and isinstance(walk, (int, float)):
            if not dist / 80 - WALK_SLACK <= walk <= dist * 1.3 / 60 + WALK_SLACK:   # 분당 60~80m, 우회 1.3배까지
                miss("R5", name, f"도보 {walk}분이 거리 {dist}m와 맞지 않음")
        head = str(shown.get("head") or "")                                         # R5: 화면에 나가는 제목과 설명
        if "name" in shown:
            for label, part in (("가게 이름", told), ("도보 시간", shown.get("walk")), ("가격", shown.get("price")),
                                ("총점", f"{row['total']:g}점")):
                if label == "가격" and not WON.search(str(part or "")):
                    continue   # 가격을 모르는 가게는 제목에 가격을 적지 않는다
                if part and str(part) not in head:
                    miss("R5", name, f"제목에 {label} '{part}'이 없음: {head}")
        for note in shown.get("notes", []):
            for said in LIKES.findall(str(note)):
                if store.get("cnt") is not None and int(said.replace(",", "")) != store["cnt"]:
                    miss("R5", name, f"설명의 혼밥 후기 {said}명 ≠ 자료 {store['cnt']:,}명")
        low_sure = [a for a, s in row["scores"].items() if s.get("확실도") == "낮음"]   # R7
        if low_sure and not any("확실도 낮음" in note for note in shown.get("notes", [])):
            miss("R7", name, f"{', '.join(low_sure)} 확실도 낮음을 알리지 않음")
    if len(final) < WANT and not any("곳뿐" in note or "탈락" in note for note in notes):   # R8
        miss("R8", None, f"최종 추천 {len(final)}곳인데 이유가 없음")

    checks = [{"code": code, "label": label, "ok": not bad[code]} for code, label in RULES]
    violations = [v for code, _ in RULES for v in bad[code]]
    return {"agent": NAME, "decision": "reject" if violations else "approve",
            "passed": sum(c["ok"] for c in checks), "total": len(RULES), "checks": checks, "violations": violations}


def summary(result):
    """사람이 읽는 한 줄"""
    if result["decision"] == "approve":
        return f"규칙 {result['total']}가지를 점검했어요. 모두 통과해서 승인해요."
    codes = sorted({v["code"] for v in result["violations"]})
    first = result["violations"][0]
    where = f"{first['store']}: " if first.get("store") else ""
    more = f" 외 {len(result['violations']) - 1}건" if len(result["violations"]) > 1 else ""
    return (f"규칙 {result['total']}가지 중 {result['passed']}가지만 통과해서 반려해요. "
            f"걸린 규칙: {', '.join(codes)} ({where}{first['detail']}{more}).")
