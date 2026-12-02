"""조회 도구 시안. AI 없이 돌아간다.
나중에 MCP 도구(search_restaurants, get_restaurant_details)로 감쌀 부분이다."""

COLS = ("항목", "적용범위", "메뉴명", "인분", "값", "가격", "요지", "출처", "글날짜", "상태", "날짜모름")


def one(values):
    """값이 없으면 모름, 서로 다르면 엇갈림."""
    if not values:
        return "모름"
    return "엇갈림" if len(values) > 1 else next(iter(values))


def detail(c, sid):
    ev = [dict(zip(COLS, r)) for r in c.execute("SELECT " + ",".join(COLS) + " FROM 유효근거 WHERE 식당ID=?", (sid,))]
    name, branch = c.execute("SELECT 상호,지점상태 FROM 식당 WHERE 식당ID=?", (sid,)).fetchone()
    return {
        "식당ID": sid, "상호": name, "지점상태": branch, "근거": ev,
        "최소주문": one({e["인분"] for e in ev if e["항목"] == "최소주문" and e["적용범위"] in ("가게전체", "첫주문")}),
        "혼자입장": one({e["값"] for e in ev if e["항목"] == "혼자입장"}),
        "일인메뉴": [e for e in ev if e["항목"] == "일인메뉴"],
        "마지막검색": c.execute("SELECT 결과,찾은날 FROM 검색기록 WHERE 식당ID=? ORDER BY 찾은날 DESC, 기록ID DESC LIMIT 1", (sid,)).fetchone(),
    }


def place(d, budget, portions):
    """한 식당을 어느 칸에 둘지와 이유. 모르는 것은 조건 충족에 넣지 않는다."""
    if d["지점상태"] == "못 찾음":
        return "뺌", "지도에서 못 찾음"
    seen = [e for e in d["일인메뉴"] if e["상태"] != "추정"]
    if d["지점상태"] == "확인 필요" and any(e["상태"] != "추정" for e in d["근거"]):
        return "확인안됨", "같은 가게인지 확인 필요"
    ok = [e for e in seen if budget is None or (e["가격"] is not None and e["가격"] <= budget)]
    if ok:
        box = "확인" if any(e["상태"] == "사람확인" for e in ok) else "검토전"
        return box, "·".join("%s %s" % (e["메뉴명"], e["가격"]) for e in ok) + " / 혼자입장 " + d["혼자입장"]
    if isinstance(d["최소주문"], int) and d["최소주문"] > portions:
        return "뺌", "최소 %d인분" % d["최소주문"]
    if isinstance(d["최소주문"], int):
        return "확인안됨", "%d인분 주문은 허용 범위. 총액·혼자입장 확인 필요" % d["최소주문"]
    if any(e["가격"] is None for e in seen):
        return "확인안됨", "가격 모름"
    if seen:
        return "뺌", "아는 1인 메뉴가 모두 예산 초과"
    if d["일인메뉴"]:
        return "추정", "메뉴를 보지 않은 추정"
    part = ["%s %d인분부터" % (e["메뉴명"] or "범위 모름", e["인분"]) for e in d["근거"] if e["항목"] == "최소주문"]
    why = "; ".join(part) + " (다른 메뉴는 모름)" if part else "주문 조건 모름"
    return "확인안됨", why + ("" if d["혼자입장"] == "모름" else " / 혼자입장 " + d["혼자입장"])


def search(c, gu, budget=None, portions=1, skip=()):
    out = {"확인": [], "검토전": [], "추정": [], "확인안됨": [], "뺌": []}
    for (sid,) in c.execute("SELECT 식당ID FROM 식당 WHERE 구군=? ORDER BY 상호", (gu,)).fetchall():
        if sid not in skip:
            d = detail(c, sid)
            box, why = place(d, budget, portions)
            out[box].append((d["상호"], why))
    return out
