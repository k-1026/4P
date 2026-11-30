"""중요 순위 읽기 (앱과 같은 글자).

사용자는 다섯 가지의 중요 순위를 정한다 (1위부터).
  W 날씨 · B 자리(혼밥) · N 새로움(취향) · V 가격 · D 거리
글자는 예전 혼밥 MBTI 축의 앞 글자를 그대로 쓴다 (앱·discover 화면이 이 글자를 보낸다).
혼밥 MBTI는 2026-11-30에 지웠다. 순위는 MBTI와 따로 쓴다.
"""
RANK_KEYS = "WBNVD"


def parse_order(order):
    """다섯 항목의 중요 순위 ['V', 'B', 'D', 'N', 'W'] (1위부터). 모양이 틀리면 None.
    거리가 없는 예전 네 칸 순위도 None (앱이 다시 묻는다)."""
    if not isinstance(order, (list, tuple)) or not all(isinstance(x, str) for x in order):
        return None
    letters = [x.upper() for x in order]
    return letters if sorted(letters) == sorted(RANK_KEYS) else None
