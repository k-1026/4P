# 혼밥친구 — 대구 동성로 혼밥 식당 추천 앱

혼자 먹는 점심, 1인분이 되는 집만 골라 추천하는 모바일 웹앱(PWA)이에요.
밥톨이 에이전트 5명(혼밥 · 거리 · 가격 · 취향 · 날씨)이 내가 정한 중요 순위대로 상의해 동성로 391곳 중 3곳을 고르고, 검증 에이전트가 규칙 8가지로 답을 점검해요.

> 이 브랜치(`main`)는 **내려받아 바로 실행하는 앱 코드**예요.
> 조사 · 페르소나 · 페인포인트 · 밸류체인 · 동성로 혼밥 DB 만들기 · 에이전트 설계 · 발표 같은 결과물은 [`혼밥_산출물`](https://github.com/k-1026/4P/tree/혼밥_산출물) 브랜치에 있어요.

## 실행

파이썬 3.9 이상만 있으면 돼요. 추가로 설치할 패키지는 없어요(표준 라이브러리만 씀).

```bash
git clone https://github.com/k-1026/4P.git
cd 4P
python 실행.py        # Mac · Linux: python3 실행.py
```

- Windows는 `실행.bat`을 더블클릭해도 돼요.
- 브라우저에서 http://localhost:8770 이 열려요. 포트를 바꾸려면 `python 실행.py 8780`
- 처음 화면에서 **가입**을 누르고 아무 지메일 주소와 8자 이상 비밀번호를 넣으면 들어가요. 계정은 이 컴퓨터(`app/honbap-vercel/data/`)에만 저장돼요.
- 중요 순위 · 음식 종류 · 예산을 고르고 위치를 허용하면 추천이 나와요. 위치를 거부하면 동성로 가운데를 기준으로 추천해요.

## 키 없이 되는 것 / 키가 있어야 되는 것

| 기능 | 키 없이 | 켜는 방법 (`app/honbap-vercel/.env`) |
|---|---|---|
| 추천: 후보 선정 · 탈락 · 점수 · 상의 · 최종 3곳 · 검증 | 됨 | — |
| 혼밥일기 · 찜 · 마이 | 됨 (이 컴퓨터에 저장) | 여러 기기가 함께 보려면 `SUPABASE_URL` · `SUPABASE_SERVICE_KEY` |
| 지도 탭 | 안 됨 | `KAKAO_JS_KEY` (카카오 JavaScript 키, SDK 도메인에 `http://localhost:8770` 등록) |
| 날씨 에이전트 | 빼고 계산함 | `KMA_API_KEY` (기상청 단기예보 · ASOS) |
| 밥톨이 한마디 · 채팅(AI) | 빼고 보여 줌 | `GEMINI_API_KEY` (`LLM_PROVIDER`로 openai · claude도 됨) |
| 구글 로그인 · 관리자 | 지메일+비밀번호 가입으로 대신함 | `GOOGLE_CLIENT_ID` · `SESSION_SECRET` · `ADMIN_EMAILS` |

```bash
cp app/honbap-vercel/.env.example app/honbap-vercel/.env   # Windows: copy
```

키 값은 저장소에 없어요. 각자 발급해서 `.env`에만 넣어요(`.env`는 올라가지 않아요).

## 시험

인터넷과 키 없이 돌아가요. 2026-12-03 이 코드로 451개 모두 통과했어요.

```bash
cd app/honbap-vercel/agents
python -m unittest discover -p "test_*.py"      # 마지막에 OK
```

Mac · Linux는 `sh 시험/run_tests.sh`로 돌리면 결과가 `시험/결과_날짜_시각.txt`에 남아요.

## 구조

```
실행.py · 실행.bat · 실행.sh     앱 켜기 (로컬 서버 + 브라우저 열기)
app/honbap-live/                 화면: index.html 한 파일, PWA(manifest · sw.js · icons), 로컬 서버 실행 파일
app/honbap-vercel/agents/        추천 서버: 조율자, 에이전트 5명(혼밥 · 거리 · 가격 · 취향 · 날씨),
                                 메뉴 · 검증 에이전트, 로그인 · 일기 · 광고 · 관리자, 시험 test_*.py
app/honbap-vercel/api/           Vercel 서버 함수 (배포할 때)
app/honbap-vercel/data/          동성로 혼밥 DB 391곳(SQLite, 지도 링크 비운 판), 가게 번호
app/캐릭터/                       레벨 캐릭터 밥톨이 10장
시험/                             시험을 한 번에 돌리는 스크립트와 결과
```

| 에이전트 | 파일 | 하는 일 |
|---|---|---|
| 조율자 | `agents/coordinator.py` · `agents/crew.py` | 순서 · 단계 관리, 같은 단계 에이전트 동시 실행, 점수 합치기 |
| 혼밥 | `agents/solo_agent.py` | '혼밥하기 좋아요' 순위 + 1인석 |
| 거리 | `agents/distance_agent.py` · `agents/distance_rules.py` | 1km 안 후보 20곳 (못 채우면 1.5 → 2 → 3km) |
| 가격 | `agents/price_agent.py` | 1인분 근거 메뉴 값, 예산 넘으면 탈락 |
| 취향 | `agents/taste_agent.py` | 고른 음식 종류와 내 일기 |
| 날씨 | `agents/weather_agent.py` · `agents/weather.py` | 기상청 체감온도로 음식 종류 점수 |
| 검증 | `agents/verify_agent.py` · `agents/ad_slot.py` | 규칙 R1~R8 승인 · 반려, 광고 분리 R9 |

점수 · 순위 · 탈락 · 검증은 규칙 코드가 정하고, LLM은 추천 카드의 설명만 써요.

## 브랜치

| 브랜치 | 들어 있는 것 |
|---|---|
| `main` (지금 보는 곳) | 혼밥친구 앱 실행 코드 |
| `혼밥_산출물` | 혼밥 프로젝트 결과물: 근거 자료, 페르소나, 페인포인트, 고객여정지도, 밸류체인, 1인분 판정, 챗봇, 동성로 혼밥 DB, 에이전트 설계, 앱 문서, 디자인 · 홍보, 발표 (단계별 코드 포함) |
| `혼밥_수정본` | `혼밥_산출물`에 각 폴더 `수정본/`(초안 · 검토판 · 이전 판)이 더 있음 |
| `피보팅_전_아이디어` | 주제를 바꾸기 전(버틴집 — 대구 업력 맛집 지도)의 기록 |

## 만든 사람

4P 혼밥 팀 — 손효민(앱 화면 · 서버), 이재훈(데이터 · 자동화 · Supabase), 이찬영(에이전트 설계 · 문서), 이건협(디자인 · 발표)
