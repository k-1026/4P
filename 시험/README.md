# 시험 — 혼밥친구 앱 서버 재현 테스트

- 작성일: 2026-12-02
- 무엇: 혼밥친구 앱 서버(추천 에이전트 · 검증 · 로그인 · 일기 · 광고 · 관리자)의 시험을 한 번에 돌리는 명령과 결과
- 기준 코드: 이 저장소의 `app/` (팀 비공개 저장소 2026-12-02 17:44 판에서 지도 링크를 비운 것)

## 다시 돌린 결과 (2026-12-03, 이 저장소 main 코드)

- Windows · Python 3.15, 키 없이: **451개 모두 통과 (OK)**. 앱 코드가 12-02 저녁 판으로 바뀌어 시험 수가 늘었다.

## 결과 (2026-12-02, 공개본으로 돌림)

| 항목 | 값 |
|---|---|
| 시험 파일 | 28개 (`honbap-vercel/agents/test_*.py`) |
| 시험 수 | **425개** |
| 결과 | **모두 통과 (OK)**, 건너뜀 0 |
| 걸린 시간 | 약 2초 |
| 인터넷 · API 키 | 쓰지 않음 (가짜 Supabase, 가짜 날씨 · AI 값으로 시험) |
| 환경 | Python 3.9.6, node v26 (node가 없으면 거리 규칙 JS 비교 3개만 건너뜀) |

- 전체 출력: 이 폴더의 `결과_날짜_시각.txt`

## 다시 돌리는 방법

이 폴더에서 실행한다.

```bash
sh run_tests.sh
```

- 마지막에 `Ran 425 tests`와 `OK`가 나오면 통과다.
- 결과는 이 폴더에 `결과_날짜_시각.txt`로 남는다.
- 키가 섞이지 않게 환경 변수를 비우고 돌린다.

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

- 가게 DB는 지도 링크 · 지도 가게 번호 칸을 비운 판이다.
  가게 수 · 가격 · 후기 수는 원본과 같아서 시험 숫자도 같다.
- 이 시험은 서버 규칙을 본다.
  휴대폰 화면 흐름은 사용자 검증과 시연 영상으로 보여 준다.
