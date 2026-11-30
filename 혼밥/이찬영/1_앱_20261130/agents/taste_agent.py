"""조율자용 취향기록 에이전트 (taste.py를 조율자 규칙에 맞게 감싼 것)."""
import taste

NAME = "취향"


def prepare(ctx):
    return taste.load_profile(today=ctx["now"].date())


def opinion(state, ctx):
    return taste.opinion(state)


def score(state, store, ctx):
    result = taste.score(state, store["name"], store["kind"])
    why = taste.reason(state, store["name"], store["kind"])
    return {"score": result["score"], "확실도": result["확실도"], "why": why}


def propose(state, rows, ctx):
    """취향 점수로 1순위보다 2점 이상 나은 가게가 있으면 제안한다."""
    top = rows[0]
    mine = {id(row): score(state, row["store"], ctx)["score"] for row in rows}
    best = max(rows, key=lambda row: (mine[id(row)], row is top))
    if best is top or mine[id(best)] - mine[id(top)] < 2:
        return None
    name, now = best["store"]["name"], top["store"]["name"]
    new, old = mine[id(best)], mine[id(top)]
    text = f"취향으로는 {name}({new:g}점) 쪽이 {now}({old:g}점)보다 나아요."
    return {"proposed": best["store"], "current": top["store"], "message": text}


def rebut(state, sender, proposed, current, ctx):
    answer = taste.rebut(state, sender, proposed["name"], proposed["kind"],
                         current["name"], current["kind"], ctx.get("hurry", False))
    return {"stance": answer["stance"], "확실도": answer["확실도"],
            "message": answer["message"].split(": ", 1)[-1]}
