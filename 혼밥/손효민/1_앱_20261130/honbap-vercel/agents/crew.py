"""밥톨이 서브에이전트 실행 순서. 단계·순서·종료 조건은 이 코드가 정한다.

  1단계  혼밥·거리·가격·취향·날씨 에이전트를 동시에 실행. 각자 자기 점수만 보는 도구로 의견을 낸다
  2단계  조율자 에이전트가 순위와 의견을 도구로 읽고 요약한다
  끝     코드가 답을 확인한다 (후보에 없는 가게, 추천에 없는 가게 이름은 버린다)

점수·순위·탈락·검증은 규칙 코드(coordinator, verify_agent)가 정하고, LLM은 바꾸지 못한다.
실패하거나 설정이 없으면 None — 추천 결과는 그대로 나간다.
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor

import agent_loop
import llm

AGENTS = (("혼밥", "solo"), ("거리", "distance"), ("가격", "price"), ("취향", "taste"), ("날씨", "weather"))
SHOWN = 8            # 에이전트가 보는 상위 가게 수
DEADLINE = 30        # 1단계가 이보다 오래 걸리면 조율자 요약은 건너뛴다 (Vercel 60초 제한)
MAX_COMMENT = 140


def enabled():
    return llm.ready() and os.environ.get("AGENT_LLM", "").strip().lower() != "off"


def _reason(error):
    code = getattr(error, "code", None)      # HTTP 오류면 번호까지 (429: 사용 한도)
    return type(error).__name__ + (f" {code}" if code else "")


def _facts(row):
    store = row["store"]
    keys = ("category", "cat", "menu", "price", "dist_m", "walk_min", "soup", "solo_seat", "cnt")
    return {"id": store.get("id"), "name": store["name"], **{k: store[k] for k in keys if store.get(k) is not None}}


def _tools_for(agent, rows):
    def my_scores():
        return [{**_facts(r), "total_rank": i, "my_score": r["scores"][agent]["score"],
                 "why": r["scores"][agent].get("why", ""), "certainty": r["scores"][agent].get("확실도", "")}
                for i, r in enumerate(rows[:SHOWN], 1)]

    return [agent_loop.tool("my_scores", f"총점 상위 {SHOWN}곳의 정보와 내({agent})가 매긴 점수·이유", my_scores)]


def _opinion(agent, file, rows, condition, send):
    trace = []
    try:
        text = agent_loop.run(agent, file, condition, _tools_for(agent, rows), trace, send=send)
        data = agent_loop.read_json(text)
        pick = int(data["pick_id"])
        comment = " ".join(str(data["comment"]).split())[:MAX_COMMENT]
        row = next(r for r in rows[:SHOWN] if r["store"].get("id") == pick)
        if not comment:
            raise ValueError("빈 의견")
        return {"agent": agent, "pick_id": pick, "pick": row["store"]["name"], "comment": comment}, trace
    except Exception as error:      # 한 에이전트가 실패해도 나머지는 계속
        trace.append({"agent": agent, "type": "error", "text": _reason(error)})
        return None, trace


def _summary(rows, final, opinions, condition, send):
    trace = []

    def ranking():
        return [{"place": f["place"], "name": f["name"], "walk": f.get("walk"), "price": f.get("price"),
                 "total": rows_by[f["id"]]["total"]} for f in final]

    rows_by = {r["store"].get("id"): r for r in rows}
    tools = [agent_loop.tool("ranking", "코드가 확정한 추천 순위", ranking),
             agent_loop.tool("opinions", "다른 밥톨이들의 의견", lambda: opinions)]
    try:
        text = agent_loop.run("조율자", "coordinator", condition, tools, trace, send=send)
        said = " ".join(str(agent_loop.read_json(text)["summary"]).split())[:300]
        names = {f["name"] for f in final}
        wrong = [r["store"]["name"] for r in rows
                 if r["store"]["name"] not in names and r["store"]["name"] in said
                 and not any(r["store"]["name"] in n for n in names)]
        if wrong:                   # 추천에 없는 가게를 말하면 버린다
            trace.append({"agent": "조율자", "type": "rejected", "text": "추천에 없는 가게를 말함"})
            return "", trace
        return said, trace
    except Exception as error:
        trace.append({"agent": "조율자", "type": "error", "text": _reason(error)})
        return "", trace


def run(rows, final, failed, condition, send=llm.send, clock=time.monotonic):
    """rows: coordinator의 순위 행, final: 추천 목록, condition: 에이전트에게 주는 이번 조건 한 문단"""
    if not enabled() or not rows or not final:
        return None
    active = [(a, f) for a, f in AGENTS if a not in failed and a in rows[0]["scores"]]
    if not active:
        return None
    started = clock()
    with ThreadPoolExecutor(max_workers=len(active)) as pool:     # 같은 단계는 동시에
        done = list(pool.map(lambda pair: _opinion(pair[0], pair[1], rows, condition, send), active))
    opinions = [o for o, _ in done if o]
    trace = [line for _, lines in done for line in lines]
    if not opinions:
        print("crew:", trace)
        return None
    summary = ""
    if clock() - started < DEADLINE:
        summary, more = _summary(rows, final, opinions, condition, send)
        trace += more
    return {"provider": llm.name(), "model": llm.model(), "opinions": opinions, "summary": summary, "trace": trace}
