"""📣 광고 칸과 검증 R9 (앱 통합 기준 16, 2026-11-30)

추천이 다 끝난 뒤에 따로 붙이는 칸이다. 점수를 매기는 에이전트는 광고를 모른다.
  한 번에 1곳   조건에 맞는 광고 가게가 여럿이면 1분마다 다음 가게로 돌아간다
  조건          추천과 같은 업종·예산(말하지 않으면 13,000원)에 맞는 가게만. 추천된 가게는 넣지 않는다
  맞는 광고가 없으면 칸도 없다
검증 R9(광고 분리): 광고가 점수와 순서를 바꾸지 않았고 [광고]라고 표시됐는지 본다. 걸리면 광고를 보이지 않는다
"""
import copy

import price_agent

LABEL = "광고"
KEPT = ("final", "ranking", "table", "log", "notes", "weights", "choice", "chosen", "text", "verify")   # 광고가 바꾸면 안 되는 것


def _fits(store, ctx):
    if ctx.get("picked") and store.get("category") not in ctx["picked"]:
        return False
    if ctx.get("budget_any"):
        return True
    price = price_agent.person_price(store)
    return price is not None and price <= price_agent.cap_of(ctx)


def fitting(ids, stores, taken, ctx):
    """광고 가게 중 조건에 맞고 추천되지 않은 곳. taken은 추천된 가게 번호"""
    ids = set(ids)
    return [s for s in stores if s["id"] in ids and s["id"] not in taken and _fits(s, ctx)]


def turn(ids, now):
    """지금 차례인 가게 번호. 화면(지도 목록의 광고 칸)도 같은 식으로 고른다"""
    ids = sorted(ids)
    return ids[int(now.timestamp() // 60) % len(ids)] if ids else None


def check(before, after, ad, stores, ctx, ids):
    """R9 -> 걸린 이유 목록 (비어 있으면 통과)"""
    bad = [f"{k}이(가) 광고를 붙이기 전과 다름" for k in KEPT if before.get(k) != after.get(k)]
    store = next((s for s in stores if s["id"] == ad.get("id")), None)
    if ad.get("label") != "광고":
        bad.append("[광고] 표시가 없음")
    if ad.get("id") not in ids or store is None:
        return bad + ["관리자가 등록한 광고 가게가 아님"]
    if ad.get("id") in {f.get("id") for f in after.get("final") or []}:
        bad.append("추천된 가게가 광고에도 있음")
    if ad.get("name") != store["name"] or ad.get("price") != price_agent.person_price(store):
        bad.append("광고의 이름이나 가격이 가게 자료와 다름")
    if not _fits(store, ctx):
        bad.append("고른 업종이나 예산에 맞지 않음")
    return bad


def attach(result, stores, ctx, ids, now):
    """추천 결과에 광고 칸(ad)과 R9 결과(ad_check)를 붙이고, 검증 표에 R9를 더한다.
    R9에 걸리면 광고만 숨긴다. 추천의 승인·반려(R1~R8)는 그대로다"""
    result = _attach(result, stores, ctx, ids, now)
    verdict, r9 = result.get("verify"), result["ad_check"]
    if verdict:
        result["verify"] = {**verdict, "passed": verdict["passed"] + r9["ok"], "total": verdict["total"] + 1,
                            "checks": verdict["checks"] + [{"code": r9["code"], "label": r9["label"], "ok": r9["ok"]}]}
    return result


def _attach(result, stores, ctx, ids, now):
    """광고 칸(ad)과 R9 결과(ad_check). 다른 칸은 건드리지 않는다"""
    result = {**result, "ad": None, "ad_check": {"code": "R9", "label": "광고 분리", "ok": True, "problems": []}}
    if not result.get("ok") or not result.get("final"):
        return result
    before = copy.deepcopy({k: result.get(k) for k in KEPT})
    found = {s["id"]: s for s in fitting(ids, stores, {f.get("id") for f in result["final"]}, ctx)}
    mine = turn(list(found), now)
    if mine is None:
        return result
    store = found[mine]
    ad = {"id": mine, "name": store["name"], "menu": store.get("menu") or "", "price": price_agent.person_price(store), "label": LABEL}
    bad = check(before, result, ad, stores, ctx, ids)
    result["ad"] = None if bad else ad
    result["ad_check"].update(ok=not bad, problems=bad)
    return result
