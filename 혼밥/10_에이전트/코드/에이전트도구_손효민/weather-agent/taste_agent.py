"""조율자용 취향 에이전트: 내 별점(가 본 가게)과 내가 알려 준 음식 취향(안 가 본 가게)으로 점수를 낸다.

기준 (10점 만점, 최소 2점)
  가 본 가게     6 + (내 평균 별점 − 3) × 2. 기록이 1번뿐이면 별점 차이를 절반만 반영
  안 가 본 가게  좋아한다고 고른 음식을 팔면 9 / 대표 메뉴가 별로라고 고른 음식이면 3 / 그 밖은 6
                다른 가게에 준 별점으로는 짐작하지 않는다
  최근에 먹음    같은 종류를 오늘·어제 −3, 그제 −1 (taste.REPEAT_PENALTY)
  MBTI          혼밥 MBTI가 있으면 탐험파·단골파 보정(taste.mbti_bonus)을 더한다 (지금 앱은 MBTI를 꺼 둠)
  모름          일기도 고른 취향도 없으면 취향 가중치를 빼고 나머지에 나눈다 (weightless)
일기 읽기·후기 분석은 taste.py를 그대로 쓴다.
"""
import mbti
import taste
from taste import josa

NAME = "취향"
LIKE, NORMAL, DISLIKE = 9, 6, 3
LOW, HIGH = 2, 10
CLEAR_GAP = 2

# (취향 종류, 메뉴 이름에서 찾을 낱말). 위에서부터 먼저 본다. 종류 이름은 앱의 PREF_KINDS와 같아야 한다
# 띄어쓰기와 영문 대소문자는 무시하고 비교한다
PREF_WORDS = (
    ("쌀국수·아시안", ("쌀국수", "팟타이", "나시고랭", "분짜", "커리", "브리야니", "pho", "누들")),
    ("중식", ("짜장", "자장", "짬뽕", "탕수", "마라", "마파", "중화", "차우미엔", "차오미엔", "훠궈", "우육")),
    ("돈까스", ("돈까스", "돈가스", "돈카츠", "카츠", "까스")),
    ("초밥·회", ("초밥", "스시", "사시미", "횟", "물회", "회덮밥", "광어회")),
    ("분식", ("김밥", "떡볶이", "라볶이", "순대볶음", "튀김", "어묵", "오뎅", "만두", "빈대떡", "찌짐")),
    ("덮밥", ("덮밥", "텐동", "규동", "가츠동", "부타동", "우기동", "센동", "호르몬동", "스테이크동", "마구로",
              "카레", "오므라이스", "솥밥", "라이스", "도리밥")),
    ("국밥·탕", ("국밥", "곰탕", "설렁탕", "설농탕", "해장국", "갈비탕", "감자탕", "육개장", "추어탕", "탕", "수육",
                "콩나물국", "육칼")),
    ("찌개·전골", ("찌개", "전골", "샤브", "샤부", "순두부", "김치찜")),
    ("라멘·우동", ("라멘", "라면", "우동", "칼국수", "칼제비", "수제비", "츠케멘", "소바", "쇼유", "돈코츠", "파이탄")),
    ("냉면·국수", ("냉면", "밀면", "국수", "쫄면", "메밀", "비빔면", "소면")),
    ("파스타·피자", ("파스타", "스파게티", "피자", "뇨끼", "리조또", "라구", "까르보나라", "봉골레", "파빠르델레", "올리오")),
    ("버거·샌드위치", ("버거", "burger", "와퍼", "샌드위치", "토스트", "랩", "잠봉", "핫도그")),
    ("백반·비빔밥", ("백반", "정식", "비빔밥", "쌈밥", "보리밥", "홍합밥", "도시락", "밥상", "한상", "1인상")),
    ("고기·구이", ("고기", "구이", "삼겹", "갈비", "스테이크", "닭갈비", "찜닭", "함박", "곱창",
                  "등심", "와규", "우설", "항정", "뭉티기", "꼬치")),
    ("샐러드·포케", ("샐러드", "포케")),
)


def kind_of(text):
    text = str(text or "").replace(" ", "").lower()
    return next((kind for kind, words in PREF_WORDS if any(word in text for word in words)), None)


def main_kind(store):
    """대표 메뉴 -> 가게 이름 -> 업종 순서로 종류를 정한다"""
    return kind_of(store.get("menu")) or kind_of(store.get("name")) or kind_of(store.get("cat"))


def all_kinds(store):
    names = [m.get("name") for m in store.get("menus") or [] if isinstance(m, dict)]
    return {k for k in [main_kind(store), *map(kind_of, names)] if k}


def clean_pref(value):
    """앱이 보낸 취향에서 아는 종류만 남긴다. 좋아함은 3개까지, 겹치면 좋아함이 우선"""
    known = {kind for kind, _ in PREF_WORDS}
    value = value if isinstance(value, dict) else {}

    def pick(key):
        items = value.get(key)
        return list(dict.fromkeys(k for k in items if isinstance(k, str) and k in known)) if isinstance(items, list) else []

    likes = pick("likes")[:3]
    return {"likes": likes, "dislikes": [k for k in pick("dislikes") if k not in likes]}


def _pref(ctx):
    return ctx.get("pref") or {"likes": [], "dislikes": []}


def prepare(ctx):
    return taste.load_profile(today=ctx["now"].date())


def weightless(state, ctx):
    pref = _pref(ctx)
    return not state["기록수"] and not pref["likes"] and not pref["dislikes"]


def opinion(state, ctx):
    pref = _pref(ctx)
    if weightless(state, ctx):
        return "일기도 고른 취향도 없어서 이번에는 취향을 반영하지 않을게요."
    parts = []
    code = ctx.get("mbti")
    if mbti.has(code, "탐험파"):
        parts.append("탐험파시니 안 가본 곳을 더 볼게요.")
    elif mbti.has(code, "단골파"):
        parts.append("단골파시니 가봤던 곳의 기록을 더 볼게요.")
    if pref["likes"]:
        parts.append(f"좋아한다고 하신 음식은 {josa(', '.join(pref['likes']), '이에요', '예요')}.")
    if pref["dislikes"]:
        parts.append(f"{josa(', '.join(pref['dislikes']), '은', '는')} 별로라고 하셨어요.")
    if state["기록수"]:
        parts.append("가 본 가게는 남겨 주신 별점으로 볼게요.")
        for meal in state["최근"]:
            if meal["종류"] != "기타":
                parts.append(f"{taste.REPEAT_WORDS[meal['며칠전']]} {josa(meal['종류'], '을', '를')} 드셔서 같은 종류는 점수를 낮춰요.")
    return " ".join(parts)


def _judge(state, store, ctx):
    """(점수, 확실도, 이유)"""
    pref, shop = _pref(ctx), state["가게별"].get(store["name"])
    if shop:
        stars, count = shop["평균별점"], shop["횟수"]
        base = NORMAL + (stars - 3) * (2 if count > 1 else 1)
        sure = "높음" if count > 1 else "중간"
        why = f"{count}번 가서 평균 별점 {stars}점을 준 곳이에요."
    else:
        liked = sorted(all_kinds(store) & set(pref["likes"]))
        main = main_kind(store)
        if liked:
            base, sure, why = LIKE, "중간", f"좋아한다고 하신 {josa(liked[0], '을', '를')} 파는 곳이에요."
        elif main in pref["dislikes"]:
            base, sure, why = DISLIKE, "중간", f"별로라고 하신 {josa(main, '이', '가')} 대표 메뉴예요."
        else:
            base, sure, why = NORMAL, "낮음", "가 본 적이 없고 고르신 취향에도 없어서 보통 점수를 줬어요."
    bonus, bonus_why = taste.mbti_bonus(state, store["name"], ctx.get("mbti"))
    if bonus:
        base += bonus
    if bonus_why:
        why += f" ({bonus_why})"
    # 앱에서는 감점도 설문과 같은 15가지로 본다 (phone_app이 설문분류로 요약표를 만든 경우)
    kind = main_kind(store) if state.get("설문분류") else store.get("kind")
    days = taste._repeat(state, kind)
    if days is not None:
        base -= taste.REPEAT_PENALTY.get(days, 0)
        why += f" {taste.REPEAT_WORDS[days]} 드신 {kind} 종류라 낮췄어요."
    return round(min(HIGH, max(LOW, base)), 1), sure, why


def score(state, store, ctx):
    points, sure, why = _judge(state, store, ctx)
    return {"score": points, "확실도": sure, "why": why}


def propose(state, rows, ctx):
    """취향 점수가 1순위보다 CLEAR_GAP 이상 높은 가게가 있으면 제안한다."""
    if weightless(state, ctx) or len(rows) < 2:
        return None
    top = rows[0]
    mine = [(score(state, row["store"], ctx)["score"], row) for row in rows[1:]]
    got, best = max(mine, key=lambda pair: pair[0])
    old = score(state, top["store"], ctx)["score"]
    if got - old < CLEAR_GAP:
        return None
    name, now = best["store"]["name"], top["store"]["name"]
    code, shop = ctx.get("mbti"), state["가게별"].get(name)
    if mbti.has(code, "단골파") and shop:
        text = f"단골파시니 가봤던 {josa(name, '은', '는')} 어떨까요? 별점 {shop['마지막별점']}점을 준 곳이에요."
    elif mbti.has(code, "탐험파") and not shop:
        text = f"탐험파시니 안 가본 {josa(name, '은', '는')} 어떨까요? 취향 점수가 {got:g}점으로 {now}({old:g}점)보다 높아요."
    else:
        text = f"취향으로는 {name}({got:g}점) 쪽이 {now}({old:g}점)보다 나아요."
    return {"proposed": best["store"], "current": top["store"], "message": text}


def rebut(state, sender, proposed, current, ctx):
    if weightless(state, ctx):
        return {"stance": "판단 안 함", "확실도": "낮음", "message": "취향 정보가 없어서 의견을 내지 않을게요."}
    new, sure, why = _judge(state, proposed, ctx)
    old = _judge(state, current, ctx)[0]
    detail = f"{proposed['name']} {new:g}점, {current['name']} {old:g}점이에요. {why}"
    if abs(new - old) < CLEAR_GAP:
        return {"stance": "판단 안 함", "확실도": sure, "message": f"취향 차이는 작아요: {detail}"}
    if new > old:
        return {"stance": "동의", "확실도": sure, "message": f"{sender} 의견에 동의해요. {detail}"}
    return {"stance": "반대", "확실도": sure, "message": f"{sender} 의견에는 반대예요. {detail}"}
