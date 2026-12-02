# handoff — 혼밥친구 앱 서버 재현 테스트

- 작성일: 2026-12-02
- 무엇: 혼밥친구 앱 서버(추천 에이전트 · 검증 · 로그인 · 일기 · 광고 · 관리자)의 시험을 한 번에 돌리는 명령과 결과
- 기준 코드: 앱 저장소 `shm4630/honbab-chingu` `main` `fae9329` (2026-12-02 17:44, 웹 연결 끊기 #12 · 앱 전용 처리방침 #13 · 마무리 #15를 합친 뒤)

## 결과 (2026-12-02 17:46)

| 항목 | 값 |
|---|---|
| 시험 파일 | 28개 (`honbap-vercel/agents/test_*.py`) |
| 시험 수 | **425개** |
| 결과 | **모두 통과 (OK)**, 건너뜀 0 |
| 걸린 시간 | 약 2초 |
| 인터넷 · API 키 | 쓰지 않음 (가짜 Supabase, 가짜 날씨 · AI 값으로 시험) |
| 환경 | Python 3.9.6, node v26 (node가 없으면 거리 규칙 JS 비교 3개만 건너뜀) |

- 전체 출력: `결과_20261202_1746.txt`

## 다시 돌리는 방법

1. 앱 저장소를 받는다 (비공개라 팀원 권한이 필요하다).

```bash
gh repo clone shm4630/honbab-chingu ~/honbab-chingu
```

2. 이 폴더에서 실행한다.

```bash
sh run_tests.sh ~/honbab-chingu
```

- 마지막에 `Ran 425 tests`와 `OK`가 나오면 통과다.
- 결과는 이 폴더에 `결과_날짜_시각.txt`로 남는다.
- 키가 섞이지 않게 환경 변수를 비우고 돌린다.
  `.env`나 키 파일은 필요 없다.

## 무엇을 시험하나

| 묶음 | 시험 파일 |
|---|---|
| 추천 에이전트와 조율자 | `test_coordinator`, `test_solo`, `test_price`, `test_taste`, `test_menu`, `test_weather`, `test_distance_parity`, `test_total`, `test_persuade`, `test_same_name`, `test_shared_rules` |
| 검증 R1~R9 | `test_verify` (R1~R8), `test_ad_slot` (광고 칸 · R9) |
| 밥톨이들의 한마디 (LLM 1번) | `test_crew`, `test_crew_note`, `test_gemini`, `test_quota` |
| 가게 데이터 | `test_real_stores` (혼밥 DB 391곳 변환) |
| 로그인 · 동의 · 개인정보 | `test_supabase_login`, `test_password`, `test_privacy` (나만 보기 · 사진 삭제 · 로그아웃 · 탈퇴), `test_store` |
| 혼밥일기 · 사진 · 1인석 2명 기준 | `test_diaries`, `test_store_photos` |
| 관리자 · 광고 · 불편사항 | `test_ads`, `test_banner`, `test_feedback` |
| 예전 요청 호환 | `test_web_compat` |

## 주의

- `test_real_stores`는 실제 가게 DB(`honbap-vercel/data/혼밥_동성로.db`)를 읽는다.
  가게 DB 파일이 없으면 이 시험 9개는 건너뛰고, 가짜 DB로 바꾸면 가게 수 같은 숫자가 달라진다.
  공개 사본을 만들 때 그 판으로 다시 돌려 결과를 따로 남긴다.
- 이 시험은 서버 규칙을 본다.
  휴대폰 화면 흐름은 사용자 검증(손효민, 12-02)과 시연 영상으로 보여 준다.
- 결과 파일에는 키 · 이메일 · 지도 링크가 없다 (2026-12-02 검사).
