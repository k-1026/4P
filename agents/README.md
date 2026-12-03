# agents — 혼밥친구 추천 서버

파이썬 표준 라이브러리만 쓴다. 로컬에서는 맨 위 `run.py`가, Vercel에서는 `api/index.py`가 이 폴더의 `phone_app.py` 서버를 부른다.

## 추천이 도는 순서

1. 날씨 · 취향 에이전트가 첫 의견을 낸다.
2. 거리 에이전트가 내 위치 1km 안 후보 20곳을 고른다 (3곳을 못 채우면 1.5 → 2 → 3km).
3. 혼밥 · 거리 · 가격 에이전트가 탈락 조건을 확인한다 (예산을 넘거나 2인분만 되는 가게 등).
4. 사용자가 정한 중요 순위로 비중을 나눠 점수를 낸다 (1위부터 33 · 27 · 20 · 13 · 7%).
5. 반론을 한 번 받고, 1 · 2위가 비슷하면 사용자가 고른다.
6. 최종 3곳을 고른다.
7. 검증 에이전트가 규칙 8가지(R1~R8)로 승인 · 반려한다. 광고는 점수 밖 칸에 따로 붙고 R9로 본다.

점수 · 순위 · 탈락 · 검증은 규칙 코드가 정한다. LLM은 추천 한 번에 한 번만 불러 "밥톨이들의 한마디" 설명만 쓴다.

## 파일

| 묶음 | 파일 | 하는 일 |
|---|---|---|
| 조율 | `coordinator.py` · `crew.py` · `agent_loop.py` · `rank.py` · `total.py` · `agent_template.py` | 단계 · 순서 · 종료, 같은 단계 동시 실행, LLM 호출 → 도구 실행 → 결과 재주입 루프, 중요 순위 읽기, 가중치 계산, 새 에이전트 틀 |
| 에이전트 | `solo_agent.py` · `distance_agent.py` · `distance_rules.py` · `price_agent.py` · `taste_agent.py` · `taste.py` · `weather_agent.py` · `weather.py` · `menu_agent.py` | 혼밥 · 거리 · 가격 · 취향 · 날씨 · 메뉴 |
| 검증 | `verify_agent.py` · `ad_slot.py` | 최종 답 점검 R1~R8, 광고 칸 R9 |
| 지침 | `prompts/*.md` | 에이전트별 지침 (코드가 읽어 시스템 프롬프트로 넣음) |
| LLM | `llm.py` · `gemini_chat.py` | 제미나이(기본) · GPT · 클로드 바꿔 쓰기, 채팅 |
| 가게 · 위치 | `real_stores.py` · `user_location.py` | 혼밥 DB 읽기, 위치로 거리 · 날씨 격자 · 가까운 관측소 계산 |
| 서버 | `phone_app.py` | 화면(`public/`)과 `/api/*` 를 함께 내보내는 서버 |
| 계정 · 저장 | `auth.py` · `diaries.py` · `store.py` · `store_photos.py` · `orphan_photos.py` · `quota.py` · `feedback.py` | 로그인 · 가입 · 탈퇴, 혼밥일기 · 사진, Supabase 저장, 하루 AI 사용량, 관리자에게 말하기 |
| 광고 | `ads.py` · `banner_design.py` | 광고 카드, 광고 배너 디자인 에이전트(광고주 사이트를 읽고 제미나이가 배너 안 3개) |
| 시연 · 점검 | `app.py` · `app_data.py` · `mock_agents.py` · `sample_stores.py` · `scenario_demo.py` · `simulate.py` · `role_check.py` · `db_update.py` | 초기 시연 화면, 임시 에이전트 · 예시 가게, 가정 상황 돌려 보기, 에이전트 역할 점검, 새 혼밥 DB 받아 바꾸기 |
| 원본 규칙 | `distance_agent.js` | 거리 규칙의 원래 JS 판 (시험에서 파이썬 판과 같은지 비교) |

시험은 맨 위 [`tests/`](../tests/)에 있다.
