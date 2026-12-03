"""중요 순위 읽기. W 날씨 · B 자리(혼밥) · N 취향 · V 가격 · D 거리

글자는 예전 혼밥 MBTI의 앞 글자를 그대로 쓴다 (두 화면이 이 글자를 보낸다). 혼밥 MBTI는 2026-11-30에 지웠다.
"""
RANK_KEYS = "WBNVD"


def parse_order(order):
    """1위부터 다섯 글자, 또는 거리(D)를 뺀 네 글자. 모양이 틀리면 None"""
    if not isinstance(order, (list, tuple)) or not all(isinstance(x, str) for x in order):
        return None
    letters = [x.upper() for x in order]
    return letters if sorted(letters) in (sorted(RANK_KEYS), sorted(RANK_KEYS[:4])) else None
