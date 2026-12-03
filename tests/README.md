# tests — 혼밥친구 앱 서버 시험

추천 에이전트 · 검증 · 로그인 · 일기 · 광고 · 관리자 기능을 **인터넷과 API 키 없이** 시험한다.
Supabase · 날씨 · AI는 가짜 값으로 대신한다.

## 돌리기

저장소 맨 위에서:

```bash
python -m unittest discover -s tests -t .      # 마지막 줄에 OK
```

결과를 파일로 남기려면 `sh tests/run_tests.sh` (Mac · Linux · Git Bash). 결과는 `tests/결과_날짜_시각.txt`에 생긴다.
GitHub에 올리면 `.github/workflows/tests.yml`이 같은 시험을 자동으로 돌린다.

## 결과

| 날짜 | 환경 | 시험 수 | 결과 |
|---|---|---|---|
| 2026-12-03 | Windows · Python 3.15, 키 없음 | 451 | **모두 통과 (OK)** |
| 2026-12-02 | macOS · Python 3.9.6, 키 없음 (`결과_20261202_1833.txt`) | 425 | 모두 통과 (OK) |

- 12-03에 시험 수가 늘어난 것은 12-02 저녁 판 앱 코드(채팅 날씨 · 일기 합계 보존 등)의 시험이 더해졌기 때문이다.
- `node`가 없으면 거리 규칙의 파이썬 판과 원래 JS 판(`agents/distance_agent.js`)을 비교하는 시험 3개만 건너뛴다.

## 파일

| 파일 | 무엇을 시험하나 |
|---|---|
| `test_coordinator.py` · `test_crew.py` · `test_crew_note.py` · `test_persuade.py` | 조율자 단계 · 같은 단계 동시 실행 · 상의(반론) |
| `test_solo.py` · `test_distance_parity.py` · `test_price.py` · `test_taste.py` · `test_weather.py` · `test_menu.py` | 에이전트별 점수와 탈락 규칙 |
| `test_verify.py` · `test_ad_slot.py` | 검증 규칙 R1~R8, 광고 칸 R9 |
| `test_shared_rules.py` | 에이전트끼리 같은 규칙(순위 비중 · 반경 등)을 쓰는지 |
| 그 밖의 `test_*.py` | 로그인 · 일기 · 사진 · 광고 · 관리자 · 사용량 · 채팅 |
| `__init__.py` | 시험이 `agents/`의 모듈을 부를 수 있게 경로를 더함 |
