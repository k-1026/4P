# 인터페이스 · API 설계서 — 혼밥친구

> - 기준: `main` 커밋 `87eddec` (2026-12-03)
> - 근거 파일: `vercel.json`, `api/index.py`, `agents/phone_app.py` (`do_GET` · `do_POST` · `do_OPTIONS`), 각 핸들러 `agents/auth.py`, `agents/quota.py`, `agents/gemini_chat.py`, `agents/diaries.py`, `agents/feedback.py`, `agents/ads.py`, `agents/banner_design.py`, `agents/store_photos.py`, `agents/orphan_photos.py`, 외부 연계 `agents/weather.py`, `agents/llm.py`, `agents/crew.py`, `agents/store.py`, `public/index.html`, `supabase/functions/honbap-weekly/index.ts`
> - 핸들러 코드를 읽고 실제 받는 필드 · 돌려주는 필드만 적었다. 확인하지 못한 것은 "확인 필요"로 표시했다.

## 1. 공통 규칙

| 항목 | 내용 |
|---|---|
| 기본 주소 | 배포 https://honbap-bapchingu-v2.vercel.app , PC `localhost:8770` |
| 경로 넘기기 | Vercel이 `/api/무엇`을 `/api/index?route=무엇`으로, `/config.js`를 `route=config.js`로 넘기고, `api/index.py`가 원래 경로로 되돌린다 |
| 요청 | POST는 모두 `Content-Type: application/json`, 본문은 JSON **객체** |
| 인증 | 헤더가 아니라 본문의 `token` 필드로 보낸다. 값은 `/api/login`이 준 로그인 표 (HMAC 서명, 7일) |
| 인증 종류 | 없음 / 로그인(`auth.email_of(token)`이 계정을 돌려줌) / 쓰기 가능(로그인 + 손님 아님) / 관리자(`ADMIN_EMAILS`에 있는 구글 계정) |
| 응답 | `application/json; charset=utf-8`, `Cache-Control: no-store`. 성공 · 실패 모두 보통 **HTTP 200**이고 `ok`로 가른다. 실패면 `{"ok": false, "text": "화면에 보여 줄 한국어 문장"}`, 어떤 경우는 `code`도 있다 |
| 출처 검사 | POST의 `Origin`이 없거나 같은 출처(`http(s)://` + `Host`)일 때만. PC 미리보기 `localhost:8010` · `127.0.0.1:8010`은 CORS 허용 |

### 공통 오류

| 상황 | HTTP | 본문 |
|---|---|---|
| 목록에 없는 POST 경로, 허용 안 된 Host(PC), 다른 출처 | 403 | 기본 오류 페이지 |
| 목록에 없는 GET 경로 | 404 | 기본 오류 페이지 |
| 본문이 너무 큼 (일반 300,000바이트, `/api/diary/*` 2,300,000바이트) | 413 | 기본 오류 페이지 |
| JSON이 아니거나 객체가 아님 | 400 | `{"ok": false, "text": "보낸 값을 읽지 못했어요."}` |
| 핸들러 안에서 예외 | 200 | `{"ok": false, "text": "에이전트 실행 중 오류가 났어요: <저장 설정 문제 또는 예외 이름>"}` (키 값은 넣지 않음) |
| PC 미리보기 출처가 아닌 OPTIONS | 403 | |

## 2. 내부 API 목록

| # | 방법 | 경로 | 인증 | 하는 일 | 처리 코드 | 화면에서 부름 |
|---|---|---|---|---|---|---|
| 1 | POST | `/api/recommend` | 로그인 | AI 추천 (조율자 + 에이전트 + 검증 + 광고 칸 + 밥톨이 한마디) | `phone_app.recommend_signed` | 예 |
| 2 | POST | `/api/chat` | 로그인 | AI 채팅 한 번 | `quota.chat` → `gemini_chat.ask` | 예 |
| 3 | POST | `/api/quota` | 로그인 | 오늘 남은 AI 채팅 횟수 | `quota.status` | 예 |
| 4 | POST | `/api/login` | 없음 | 로그인 · 로그인 표 받기 | `auth.login` | 예 |
| 5 | POST | `/api/me` | 로그인 | 로그인 표 확인 | `auth.me` | 예 |
| 6 | POST | `/api/logout` | 없음 (표만 받음) | 이 표 끝내기 | `auth.logout` | 예 |
| 7 | POST | `/api/diary/load` | 로그인 | 볼 수 있는 일기 · 계정 문서 받기 | `diaries.load` | 예 |
| 8 | POST | `/api/diary/save` | 쓰기 가능 | 내 계정 문서 + 공개 일기 저장 | `diaries.save` | 예 |
| 9 | POST | `/api/diary/private` | 쓰기 가능 | 나만 보기 일기 저장 | `diaries.save_private` | 예 |
| 10 | POST | `/api/diary/photo` | 쓰기 가능 | 일기 사진 올리기 | `diaries.upload` | 예 |
| 11 | POST | `/api/diary/remove` | 관리자 | 남의 공개 일기 내리기 | `diaries.remove` | 예 |
| 12 | POST | `/api/withdraw` | 쓰기 가능 (관리자 제외) | 회원 탈퇴 (앱 기록 지우기) | `diaries.withdraw` | 예 |
| 13 | POST | `/api/feedback` | 로그인 (손님 제외) / 일부 관리자 | 관리자에게 말하기 | `feedback.handle` | 예 |
| 14 | GET | `/api/ads` | 없음 | 광고 가게 · 배너 읽기 | `ads.read` | 예 |
| 15 | POST | `/api/ads` | 관리자 | 광고 가게 켜기 · 끄기, 배너 저장 | `ads.handle` | 예 |
| 16 | POST | `/api/banner-design` | 관리자 | AI 배너 디자인 안 3개 | `banner_design.handle` | 예 |
| 17 | POST | `/api/store-photos` | 관리자 | 가게 사진 후보 · 게시 결정 | `store_photos.handle` | 예 |
| 18 | POST | `/api/stats` | 관리자 | 사용자 수 | `auth.stats` | 예 |
| 19 | POST | `/api/members` | 관리자 | 사용자 목록 | `diaries.members` | 예 |
| 20 | POST | `/api/admin/remove-account` | 관리자 | 다른 계정을 탈퇴와 똑같이 지우기 | `diaries.remove_account` | 아니오 (확인 필요) |
| 21 | POST | `/api/admin/orphan-photos` | 관리자 · 배포 저장소만 | 안 쓰는 사진 찾기 · 지우기 | `orphan_photos.handle` | 예 |
| 22 | GET | `/api/features` | 없음 | 서버가 받는 취향 · 업종 이름 | `phone_app.features` | 아니오 |
| 23 | GET | `/api/auth-config` | 없음 | 로그인 방식 · 공개 설정 | `auth.config` | 예 |
| 24 | GET | `/config.js` | 없음 | 카카오맵 JavaScript 키 | `phone_app.config_js` | 예 |
| 25 | GET | `/api/pphoto/<이름>/<기한>/<서명>` | 서명 주소 | 나만 보기 사진 | `diaries.private_photo` | 예 |
| 26 | GET | `/photos/<이름>` | 없음 | 공개 사진 (PC 파일 저장일 때만) | `diaries.photo` | 예 (PC) |
| 27 | POST | `/api/reset-request` | 없음 | 비밀번호 재설정 메일 요청 | `auth.request_reset` | 예 (꺼져 있음) |
| 28 | POST | `/api/reset-confirm` | 없음 (메일 링크 값) | 새 비밀번호로 바꾸기 | `auth.confirm_reset` | 예 (꺼져 있음) |
| 29 | GET | 정적 파일 | 없음 | 화면 · 처리방침 · PWA 파일 · 소개 영상 | Vercel `public/` / PC `phone_app.do_GET` | 예 |
| 30 | OPTIONS | 모든 경로 | 없음 | PC 미리보기 CORS 사전 요청 | `phone_app.do_OPTIONS` | PC만 |

- 27 · 28과 `/api/login`의 비밀번호 방식은 서버 환경 변수 `PASSWORD_LOGIN=1`일 때만 동작한다. 배포는 꺼져 있어 `{"ok": false, "code": "password_off", "text": "지금은 구글 로그인으로만 들어올 수 있어요."}`를 돌려준다.

## 3. API 상세

### 3-1. `POST /api/recommend` 추천

요청

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| token | 문자열 | 예 | 로그인 표 |
| location | 객체 `{lat, lng, accuracy_m, time}` | `area_only`가 아니면 예 | 위도 -90~90, 경도 -180~180 숫자. 틀리면 없는 것으로 봄 |
| area_only | 참 · 거짓 | 아니오 | `true`면 위치를 보지 않고 동성로 가운데 기준 |
| budget | 정수 | 아니오 | 원, 1,000~1,000,000. 밖이면 없음 |
| budget_any | 참 · 거짓 | 아니오 | 예산 상관없음 |
| category | 문자열 | 아니오 | `"한식·일식"`처럼 `·`로 여러 개. 한식 · 양식 · 중식 · 일식 · 분식 · 기타 중 아는 것만 |
| order | 문자열 배열 | 아니오 | 중요 순위 1위부터. `W` 날씨 · `B` 자리 · `N` 취향 · `V` 가격 · `D` 거리 (5개, 또는 D 뺀 4개). 예전 이름 `mbti_order`도 받음 |
| choice | 문자열 | 아니오 | 반론 뒤 사용자 선택 `pick:가게` / `keep:가게` (90자까지) |
| pref | 객체 `{likes, dislikes}` | 아니오 | 음식 종류 이름 배열 |
| posts | 배열 | 아니오 | 내 혼밥일기(취향용) `{id, ts, rid, rate, text, points}` 최대 300개. 사진은 받지 않음 |

응답 (성공)

| 필드 | 설명 |
|---|---|
| ok, text, log | 성공 여부, 전체 설명 글, 단계별 말 목록 |
| final | 최종 추천 `[{place, head, notes, id, name, walk, price}]` |
| ranking | `[{id, name, total, scores: {혼밥, 거리, 가격, 취향, 날씨}}]` |
| notes, table, lacking, weights, failed | 참고 글, 점수표, 모자란 자료, 가중치, 실패한 에이전트 |
| choice, chosen | 반론 질문(있으면)과 사용자가 고른 결과 |
| verify | 검증 결과 `{agent, decision: approve 또는 reject, checks: [{code, label, ok}], passed, total ...}` (R9 포함) |
| ad, ad_check | 광고 칸 `{id, name, menu, price, label}` 또는 null, R9 결과 |
| location | `{lat, lng, accuracy_m, label}` (위치를 안 쓰면 lat · lng가 null) |
| location_denied, moved_to_area, area, sample_stores, diary_count | 위치를 안 씀, 1km 안 가게가 없어 가운데로 옮김, 지역 이름, 늘 false, 읽은 일기 수 |
| crew | 밥톨이들의 한마디 `{provider, model, opinions: [{agent, pick_id, pick, comment}], summary, trace, mode}` (없을 수 있음) |
| crew_note | 한마디가 없는 이유 `"limit"`(오늘 5번을 다 씀) 또는 `"busy"`(AI 실패) |

오류

| 경우 | 응답 |
|---|---|
| 로그인 안 함 | `{"ok": false, "login": true, "text": "로그인한 뒤에 추천을 받을 수 있어요."}` |
| 위치도 없고 `area_only`도 아님 | `{"ok": false, "need_location": true, "text": "위치 정보가 없어서 추천을 시작하지 않았어요."}` |
| 추천 조건을 못 채움 | `{"ok": false, "text": ..., "log": [...]}` |
| LLM 실패 | 추천은 그대로 주고 `crew_note: "busy"`, 센 횟수는 돌려줌 |

요청 예시

```json
{
  "token": "<로그인 표>",
  "location": {"lat": 35.8690, "lng": 128.5955, "accuracy_m": 30},
  "budget": 10000,
  "budget_any": false,
  "category": "한식·일식",
  "order": ["B", "D", "V", "N", "W"],
  "pref": {"likes": ["국밥·탕"], "dislikes": ["초밥·회"]},
  "posts": []
}
```

응답 예시 (줄임)

```json
{
  "ok": true,
  "final": [
    {"place": 1, "id": 1001, "name": "<가게 이름>", "walk": 4, "price": 9000,
     "head": "1순위: <가게 이름> (도보 약 4분, 9,000원) - 8.2점", "notes": ["..."]}
  ],
  "ranking": [{"id": 1001, "name": "<가게 이름>", "total": 8.2,
               "scores": {"혼밥": 9, "거리": 8, "가격": 8, "취향": 7, "날씨": 6}}],
  "verify": {"decision": "approve", "passed": 9, "total": 9},
  "ad": null,
  "location": {"lat": 35.869, "lng": 128.5955, "accuracy_m": 30, "label": "..."},
  "location_denied": false,
  "moved_to_area": false,
  "crew": {"provider": "제미나이", "opinions": [{"agent": "혼밥", "pick_id": 1001, "pick": "<가게 이름>", "comment": "..."}], "summary": "..."}
}
```

> 예시의 숫자 · 이름은 모양을 보여 주려는 값이다.

### 3-2. `POST /api/chat` AI 채팅

| 구분 | 내용 |
|---|---|
| 요청 | `{token, question}` — question은 300자까지 |
| 응답 | `{ok, text, hints, used, limit, model, provider, mine}` |
| hints | `likes` · `dislikes`(아는 음식 종류만), `category`(사용자가 그 낱말을 직접 말했을 때만), `budget`(1,000~1,000,000), `want_recommend` |
| mine | `{limit, left, reset_in}` 내 남은 횟수 (관리자는 limit · left가 null) |
| 세는 법 | AI 회사에 실제로 보낸 때만 1번 센다. 한 사람 하루 `GEMINI_USER_LIMIT`(없으면 20) |
| 날씨 질문 | "날씨 · 기온 · 비 · 우산" 같은 말이 있으면 기상청 실황(대구 격자)을 가져와 AI에게 함께 준다. AI가 실패해도 날씨만은 답한다 |
| 오류 | 로그인 안 함 "다시 로그인해 주세요." / 오늘 다 씀 `{ok:false, text, mine}` / 질문 비어 있음 / 키 없음 / 서버 하루 한도 / 429 "AI 사용 한도를 넘었어요…" / 500 · 502 · 503 · 504는 0.8초 뒤 한 번 더 보내고 또 실패하면 "AI가 잠깐 붐벼요…" |

### 3-3. `POST /api/quota`

| 요청 | 응답 |
|---|---|
| `{token}` | `{ok: true, limit, left, reset_in}` (관리자는 `limit: null, left: null`) · 로그인 안 함 `{ok: false, text}` |

### 3-4. `POST /api/login` 로그인

요청은 서버 설정에 따라 다르다.

| 서버 설정 | 요청 | 확인하는 것 |
|---|---|---|
| 배포: `AUTH_SUPABASE_*` + `GOOGLE_CLIENT_ID` | `{supabase_token}` (화면이 구글 → Supabase로 로그인해 받은 표) | Supabase `/auth/v1/user`로 사용자 확인, 처음부터 구글로 만든 계정이고 구글이 확인한 이메일인지(`identities`), `app.consents`의 동의 판이 지금 판과 같은지 |
| `GOOGLE_CLIENT_ID`만 | `{credential}` (구글 ID 토큰) | 구글 tokeninfo로 `aud`(클라이언트 ID) · `email_verified` · `iss` 확인 |
| 구글 설정 없음 + PC 직접 접속 | `{email}` | 시험 모드 (본인 확인 없음) |
| `PASSWORD_LOGIN=1` | `{email, password, signup?}` | 지메일 주소만, 비밀번호 8~128자, 5번 틀리면 15분 잠금, 하루 가입 50 |
| `ALLOW_GUEST=1` | `{guest: true}` | 손님 (보기만) |

응답

| 경우 | 본문 |
|---|---|
| 성공 | `{"ok": true, "token": "<로그인 표>", "email": "<이메일>", "admin": false}` |
| 옛 방식 요청 | `{"ok": false, "code": "supabase_only", "text": "앱을 새로 고친 뒤 구글로 다시 로그인해 주세요."}` |
| 가입 동의 없음 | `{"ok": false, "code": "need_consent", "text": "가입 동의가 필요해요."}` |
| 방침 판이 바뀜 | `{"ok": false, "code": "need_reconsent", "text": "개인정보처리방침이 바뀌었어요. 다시 동의해 주세요."}` |
| Supabase · 구글에 묻지 못함, 지금 판을 모름 | `{"ok": false, "text": "로그인을 확인하지 못했어요. 다시 시도해 주세요."}` |
| 구글 계정이 아님 | `{"ok": false, "text": "구글 계정으로 로그인해 주세요."}` |
| 비밀번호 방식 꺼짐 | `code: "password_off"` · 이미 가입 `code: "already_signed_up"` |

요청 예시 (배포)

```json
{"supabase_token": "<Supabase access token>"}
```

### 3-5. `POST /api/me` · `POST /api/logout`

| 경로 | 요청 | 응답 |
|---|---|---|
| `/api/me` | `{token}` | `{ok: true, email, admin}` · 표가 틀리거나 끝남 `{ok: false, text: "다시 로그인해 주세요."}` |
| `/api/logout` | `{token}` | 늘 `{ok: true}`. 서명한 표면 그 표 번호를 kv `revoked:`에 넣어 이 기기만 로그아웃 |

### 3-6. 혼밥일기 `POST /api/diary/*`

| 경로 | 요청 | 응답 · 동작 | 오류 |
|---|---|---|---|
| `load` | `{token}` | `{ok, me, old, write, owner, total, users, anon, private, storePhotos}` — `me` 화면용 내 번호, `old` 서버 안 계정 번호, `write` 쓸 수 있음, `owner` 관리자, `total` 사용자 수, `users` {화면용 번호: 볼 수 있는 계정 문서}, `anon` {rid: {n, sum, tags}} 이름 없는 합계, `private` 내 나만 보기 일기(사진은 서명 주소), `storePhotos` {rid: [게시된 사진 주소]} | 로그인 안 함 "다시 로그인해 주세요." |
| `save` | `{token, doc: {nick, av, photo, saved, visits, friends, posts, likes, shares, comments}, gone: [지운 일기 번호]}` | `{ok: true}`. 서버가 모양을 다시 검사(후기 15자 이상, 사진 1장 이상, 개수 한도). 두 기기에서 저장해도 고친 시각(`mod`)이 늦은 쪽을 남김. 지운 일기의 별점 · 태그는 가게 합계에 더함 | 손님 `code: "invalid_argument"` |
| `private` | `{token, posts: [나만 보기 일기], gone: [...]}` | `{ok: true}` | 손님 `code: "invalid_argument"` |
| `photo` | `{token, data: "data:image/jpeg;base64,...", private: true 또는 false}` | `{ok: true, url}` — 공개면 Storage 공개 주소, 나만 보기면 `/api/pphoto/…` 서명 주소 | "JPG나 PNG 사진(1.5MB 이하)만 올릴 수 있어요." |
| `remove` | `{token, uid: 화면용 번호, id: 일기 번호}` | `{ok: true}`. 관리자만, 고치지는 못함. 글쓴이 앱이 다시 올리지 못하게 `gone`에 넣음 | "관리자만 할 수 있어요." · "이미 없는 일기예요." |

`save` 요청 예시 (줄임)

```json
{
  "token": "<로그인 표>",
  "doc": {
    "nick": "혼밥러",
    "saved": [1001],
    "friends": [],
    "posts": [{"id": "p1a2b3", "rid": 1001, "rate": 5, "ts": 1764720000000, "mod": 1764720000000,
               "text": "1인석이 있어서 혼자 가기 편했어요", "imgs": ["<사진 주소>"],
               "points": ["🪑 1인석 있음"], "vis": "all", "storeOk": false}],
    "likes": [], "shares": [], "comments": []
  },
  "gone": []
}
```

### 3-7. `POST /api/withdraw` 회원 탈퇴

| 구분 | 내용 |
|---|---|
| 요청 | `{token, confirm: true}` |
| 순서 | 사진 지우기(못 지우면 멈춤) → 일기 · 이웃 · 공감 · 댓글 정리, 공개 일기와 모아 쓰기 나만 보기의 별점 · 태그를 `diary:gtotals`에 더함 → 관리자에게 말하기 기록 → 로그인 표 모두 끝냄 → `user:` · 비밀번호 기록 → 오늘 AI 사용 기록 |
| 응답 | `{ok: true}` |
| 오류 | 로그인 안 함 · 손님 "다시 로그인해 주세요." / confirm 없음 "탈퇴 확인이 필요해요." / 관리자 `code: "admin"` / 사진 실패 "사진을 지우지 못했어요. 잠시 후 다시 시도해 주세요." |
| 그다음 | 화면이 Supabase `app.delete_my_account()`를 불러 계정 · 동의를 지운다 (7-2절) |

### 3-8. `POST /api/feedback` 관리자에게 말하기

| action | 인증 | 추가 요청 필드 | 응답 |
|---|---|---|---|
| `send` | 로그인(손님 제외) | `text` 5~1,000자 | `{ok, id}`. 하루 5개까지 |
| `mine` | 로그인 | | `{ok, items: [{id, text, ts, done, replies: [{text, ts}]}]}` 볼 때 새 답장을 읽음으로 |
| `count` | 로그인 | | `{ok, new_replies}` + 관리자면 `open`(답 없는 요청 수) |
| `list` | 관리자 | | `{ok, items: [... + email]}` 새것부터 |
| `reply` | 관리자 | `id`, `text` 5~1,000자 | `{ok}`. 답장은 20개까지 남기고 처리 끝으로 표시 |
| `done` | 관리자 | `id`, `done` 참 · 거짓 | `{ok}` |

오류: 로그인 안 함 "로그인하면 관리자에게 말할 수 있어요." / 짧은 글 "5자 이상 적어 주세요." / 하루 한도 / 관리자 아님 / "없는 요청이에요." / "알 수 없는 요청이에요."

### 3-9. 광고 · 배너

| 경로 | 요청 | 응답 | 오류 |
|---|---|---|---|
| `GET /api/ads` | 없음 | `{ok, ads: [rid], banners: [{text, link, sub, emoji, bg, fg, img, app}]}` | 저장소를 못 읽으면 빈 목록 |
| `POST /api/ads` | `{token, id?: rid, on?: 참 · 거짓, banners?: [...]}` | `{ok, ads, banners}`. 배너는 문구 있는 것만 최대 5개, 링크는 https만, 색은 `#rrggbb`만, 사진은 40,000자 이하 JPEG data URL | "관리자만 바꿀 수 있어요. 다시 로그인해 주세요." |
| `POST /api/banner-design` | `{token, url?, prompt?}` (각 300자) | `{ok, designs: [{image, text, sub, emoji, bg, fg}] 최대 3, images: [data URL], site, note, used, limit, model, provider}` | 주소 · 설명 둘 다 없음 / https 아님 · 내부망 주소 / 사이트를 못 읽음 / 키 없음 / 한도 / 429 / 디자인 못 만듦 |

### 3-10. 관리자 기능

| 경로 | 요청 | 응답 | 오류 |
|---|---|---|---|
| `/api/stats` | `{token}` | `{ok, users}` 관리자 계정을 뺀 사용자 수 | "관리자만 볼 수 있어요." |
| `/api/members` | `{token}` | `{ok, members: [{email, name, seen, first, count, nick, posts, ai_limit, ai_left, agent_limit, agent_left}]}` 마지막 로그인 순 | "관리자만 볼 수 있어요." |
| `/api/store-photos` | `{token, key?: "rid:사진이름", action?: approve · reject · reset}` | `{ok, items: [{key, rid, url, status: wait · ok · no}]}` | "관리자만 할 수 있어요." · "이미 없는 사진이에요." |
| `/api/admin/orphan-photos` | `{token}` 또는 `{token, delete: true, names: [...]}` | 목록 `{ok, used, public, private, public_urls}` · 지우기 `{ok, deleted}` (그사이 일기에 쓰인 사진은 남김, 1시간 안 사진은 남김) | "관리자만 할 수 있어요." · "배포 저장소에서만 써요." |
| `/api/admin/remove-account` | `{token, email, confirm: true}` | `{ok, removed: 지운 계정 수}` (구글 계정 · 비밀번호 계정 중 있는 쪽) | 관리자 이메일 · 틀린 이메일 "지울 수 없는 이메일이에요." / "삭제 확인이 필요해요." / "그런 계정이 없어요." |

- `/api/admin/remove-account`는 앱 기록만 지운다. Supabase Auth 계정까지 지우는 코드는 이 경로에 없다 → **확인 필요**.

### 3-11. GET 경로

| 경로 | 응답 | 비고 |
|---|---|---|
| `/api/auth-config` | `{ok, password, reset, google_client_id, test_mode, guest, supabase: {url, key} 또는 null, policy}` — `key`는 공개 키, `policy`는 지금 방침 판 | 화면이 가장 먼저 부름 |
| `/config.js` | `window.KAKAO_JS_KEY = "<키>";` (`application/javascript`) | 브라우저용 키라 화면에 보내도 되는 값 |
| `/api/features` | `{ok, pref: [음식 종류 15개], pref_likes: 3, categories: [업종 6개]}` | 화면에서 부르는 곳 없음 |
| `/api/ads` | 3-9 | |
| `/api/pphoto/<32자리>.jpg 또는 .png/<기한>/<서명32자>` | 사진 바이트 (`image/jpeg` · `image/png`) | 서명이 맞고 기한(6~12시간) 안일 때만. 아니면 404 |
| `/photos/<32자리>.jpg 또는 .png` | 사진 바이트 | PC 파일 저장일 때. 배포 공개 사진은 Supabase Storage 공개 주소로 바로 받음 |
| `/`, `/index.html` | 앱 화면 | 배포는 Vercel `public/`이 주고, 서버 함수는 404 |
| `/privacy.html`, `/manifest.json`, `/sw.js`, `/icons/icon-192.png` · `icon-512.png` · `icon-maskable-512.png`, `/promo.mp4`, `/promo-poster.jpg` | 각 파일 | 배포는 Vercel `public/`, PC는 `phone_app`이 같은 파일을 줌 |

## 4. 외부 연계

### 4-1. 목록

| # | 연계 | 누가 부름 | 요청 | 응답에서 쓰는 것 | 시간 제한 | 실패하면 |
|---|---|---|---|---|---|---|
| E1 | 기상청 초단기실황 `VilageFcstInfoService_2.0/getUltraSrtNcst` (공공데이터포털) | 서버 `weather.py` | `serviceKey`, `pageNo=1`, `numOfRows=10`, `dataType=JSON`, `base_date`, `base_time=HH00`, `nx`, `ny` (내 위치 격자, 없으면 대구 90 · 91) | `T1H` 기온, `REH` 습도, `WSD` 풍속, `PTY` 강수 형태, `RN1` 1시간 강수 | 5초, 연결 오류면 1번 더 | 이번 시각이 아직 없으면 1시간 전 자료. 그래도 없으면 날씨 에이전트를 이번 계산에서 뺀다 (`weather_agent.prepare` → None) |
| E2 | 기상청 ASOS 시간자료 `AsosHourlyInfoService/getWthrDataList` | 서버 `weather.py` | `dataCd=ASOS`, `dateCd=HR`, `startDt` · `startHh` · `endDt` · `endHh`(전날 같은 시각), `stnIds`(가까운 관측소, 기본 143 대구) | `ta`, `hm`, `ws` | 5초, 1번 더 | 초단기실황 23시간 전 값으로 대신, 그것도 없으면 전날 비교를 빼고 계속 |
| E3 | 기상청 단기예보 | — | — | — | — | 코드에서 부르지 않음 (`.env.example` 설명에만 있음) → 확인 필요 |
| E4 | 카카오맵 JavaScript SDK (`v2/maps/sdk.js`, `autoload=false`) | 브라우저 지도 탭 | `appkey` = `/config.js`의 `KAKAO_JS_KEY` | 지도 · 마커 · 오버레이 | 9초 | 키 없음 · 막힘 · 시간 초과를 나눠 "카카오맵을 불러오지 못했어요"와 도메인 등록 안내. 목록은 그대로 |
| E5 | 카카오 JavaScript SDK 2.7.4 (공유) | 브라우저 공유 시트 | 같은 키로 `Kakao.init` | 카카오톡 공유 | — | 글 복사로 대신 |
| E6 | 카카오맵 길찾기 링크 | 브라우저 (새 창) | 가게 이름 · 위도 · 경도 | — | — | 링크만 연다 |
| E7 | Gemini API `v1beta/models/{모델}:generateContent` (기본) | 서버 `llm.py` | 헤더 `x-goog-api-key`, `systemInstruction`, `contents`, `generationConfig.maxOutputTokens`, JSON 답이면 `responseMimeType` | `candidates[0].content.parts`의 text (생각 부분 제외) | 20초 | 아래 4-2 |
| E8 | OpenAI `v1/chat/completions` (`LLM_PROVIDER=openai`) | 서버 `llm.py` | `Authorization: Bearer`, `model`(`LLM_MODEL` 필수), `messages`, `max_completion_tokens`, `response_format` | `choices[0].message.content` | 20초 | 아래 4-2 |
| E9 | Anthropic `v1/messages` (`LLM_PROVIDER=claude`) | 서버 `llm.py` | `x-api-key`, `anthropic-version: 2023-06-01`, `model`(기본 `claude-opus-5-5`), `max_tokens`(최소 4000), `system`, `messages`. 기본 모델이면 `output_config.effort=low`, `fallbacks=default`, beta 헤더 | `content`의 text. `stop_reason`이 refusal이면 실패로 봄 | 20초 | 아래 4-2 |
| E10 | 구글 로그인 Google Identity Services | 브라우저 | `client_id`, `nonce`(무작위 값의 SHA-256) | 구글 ID 토큰(credential) | — | "구글 로그인을 불러오지 못했어요. 새로 고쳐 주세요." |
| E11 | Supabase Auth `signInWithIdToken` (supabase-js 2.45.4) | 브라우저 | `provider: google`, `token`, `nonce`(원래 값), 공개 키 | Supabase 세션(access token) | — | "구글 로그인을 확인하지 못했어요." |
| E12 | Supabase Auth `GET /auth/v1/user` | 서버 `auth.py` | `apikey` 공개 키, `Authorization: Bearer <access token>` | `app_metadata.provider`, `identities[].identity_data`(email, email_verified, full_name) | 10초 | "로그인을 확인하지 못했어요. 다시 시도해 주세요." |
| E13 | Supabase REST `app.consents` 읽기 · `rpc/policy_version` | 서버 `auth.py` | `Accept-Profile: app` / `Content-Profile: app`, 사용자 표 · 공개 키 | `policy_version` | 10초, 방침 판은 60초 기억 | 판을 모르면 로그인시키지 않음 |
| E14 | 구글 tokeninfo | 서버 `auth.py` (Supabase 로그인 설정이 없을 때만) | `id_token` | `aud`, `email_verified`, `iss`, `email`, `name` | 10초 | "구글 로그인을 확인하지 못했어요." |
| E15 | Supabase REST `public.kv` | 서버 `store.py` | `apikey` 서비스 키(옛 모양 키면 `Authorization`도). 읽기 `GET ?key=eq.` · `?key=like.<접두어>*`(1000개씩), 쓰기 `POST` + `Prefer: resolution=merge-duplicates,return=minimal`, 지우기 `DELETE ?key=eq.` | `value` | 10초 | 예외가 핸들러 밖으로 나와 `{"ok": false, "text": "에이전트 실행 중 오류가 났어요: …"}`. 추천 안의 광고 · 1인석 읽기는 빈 값으로 보고 추천은 계속 |
| E16 | Supabase Storage `photos` | 서버 `store.py` | 올리기 `POST /storage/v1/object/photos/<이름>`, 읽기 `GET`, 지우기 `DELETE`, 목록 `POST /storage/v1/object/list/photos` | 공개 주소 `…/storage/v1/object/public/photos/<이름>` | 10초 | 일기 저장 중 정리는 무시하고 계속, 탈퇴는 '이미 없음'(404 · 400 not_found)만 지운 것으로 치고 나머지는 멈춤 |
| E17 | Supabase REST (브라우저 → 공개 키) | 브라우저 | `app.consents` upsert, `rpc cancel_signup`, `rpc delete_my_account`, `rpc track` (`keepalive`, 30개씩, 3초 모아 보냄) | 성공 여부, hint `policy_changed` · `admin` · `photos_left` | — | 동의 실패면 다시 동의, 탈퇴 마지막 단계 실패면 다시 로그인해 한 번 더, 이용 기록 실패는 무시 |
| E18 | 광고주 사이트 | 서버 `banner_design.py` | https만, 공개(전역) IP만, 옮겨 가는 주소도 같은 검사 | `<title>`, `description` · `og:*` 메타, 이미지 최대 3장(3KB~1.5MB, JPEG · PNG · WebP) | 페이지 10초(600KB까지), 이미지 8초 | 글로만 만들거나 "설명을 직접 적어 주세요" |
| E19 | SMTP (비밀번호 재설정 메일) | 서버 `auth.py` | STARTTLS, `SMTP_*` | — | 10초 | 계정이 있는지 드러나지 않게 늘 같은 글 (배포는 꺼짐) |
| E20 | 공공데이터 일반음식점 인허가 `general_restaurants/info` | Edge Function `honbap-weekly` | `serviceKey`(Vault), 대구광역시 중구, 지난번 이후 바뀐 것, 100줄씩 최대 200쪽 | 인허가 줄 | pg_net 요청 150초 | `honbap.weekly_runs`에 '멈춤'과 이유 |
| E21 | CDN 글꼴 · 스크립트 | 브라우저 | Pretendard 글꼴, supabase-js | — | — | 글꼴은 기본 글꼴로, supabase-js를 못 불러오면 "로그인을 불러오지 못했어요" |

### 4-2. LLM 호출 실패 처리

| 어디서 | 실패 종류 | 처리 |
|---|---|---|
| 추천의 밥톨이 한마디 (`crew.py`) | 키 없음 · `AGENT_LLM=off` | 부르지 않음. 추천만 나감 |
| | 오늘 5번을 다 씀 | 부르지 않고 `crew_note: "limit"` |
| | HTTP 오류 · 시간 초과 · JSON이 아님 · 의견이 하나도 없음 | 한마디 없이 추천만, 센 횟수 돌려줌, `crew_note: "busy"` |
| | 답에 후보 밖 가게 · 추천에 없는 가게 이름 | 그 의견 · 요약만 버림 |
| 채팅 (`gemini_chat.py`) | 429 | "AI 사용 한도를 넘었어요…" (날씨 질문이면 기상청 실황으로 답) |
| | 500 · 502 · 503 · 504 | 0.8초 뒤 1번 더, 또 실패면 "AI가 잠깐 붐벼요…" |
| | 그 밖 | "AI가 요청을 받지 않았어요 (오류 n)." 또는 "AI에게서 답을 받지 못했어요." |
| | 답이 JSON이 아님 | 글 전체를 답으로, 힌트는 비움 |
| 배너 (`banner_design.py`) | 429 · 그 밖 | "AI 사용 한도를 넘었어요." · "디자인을 만들지 못했어요. 다시 눌러 주세요." |

- LLM에 보내지 않는 것: 위치 좌표, 일기 글, 이름 · 이메일 (추천 설명). 채팅은 사용자가 입력한 말 한 줄(+ 날씨 질문이면 대구 기준 실황)만 보낸다.

## 5. 탈퇴 연계 순서

```mermaid
sequenceDiagram
  autonumber
  participant S as 화면
  participant P as 앱 서버
  participant K as Supabase kv · photos
  participant A as Supabase Auth · app
  S->>A: getSession 확인
  S->>P: POST /api/withdraw {token, confirm true}
  P->>K: 사진 지우기 · 못 지우면 멈춤
  P->>K: diary · dpost · fb · user · usage 정리, gtotals에 합계
  P->>K: revoked에 로그인 표 무효 기록
  P-->>S: ok true
  S->>A: rpc app.delete_my_account
  A-->>S: 성공 또는 hint admin · photos_left
  S->>A: signOut local
```

## 6. 확인 필요

| 항목 | 이유 |
|---|---|
| `/api/admin/remove-account` | 화면에서 부르는 곳이 없고, Supabase Auth 계정 삭제는 이 경로에 없다 (016의 `server_delete_account`는 018에서 지워짐) |
| 기상청 단기예보 | 코드에서 부르지 않는다 |
| Vercel 요청 본문 한도 | 앱 코드의 한도(2,300,000바이트)보다 Vercel 쪽 한도가 먼저 걸리는지는 확인하지 못했다 |
| 외부 API 요금 · 할당량 | 각 회사 화면의 값이라 저장소에서 확인할 수 없다 |

## 12-03 오후 추가 (`main` `3d5125b`)

| API | 바뀐 것 |
|---|---|
| `POST /api/chat` | 답 JSON에 `want_recommend`(추천을 원하면 true)가 붙을 수 있다. true이면 화면이 바로 밥톨이 상의를 시작하고, 말 속 메뉴 이름(`menu_kinds()`, 예: 텐동 → 덮밥)을 좋아하는 음식 종류로 넘긴다 |
| `POST /api/feedback` `action: "send"` | 요청 본문에 `photos`(사진 3장까지, 골랐을 때만)를 더 받는다. 하루 5개까지 |
| `POST /api/feedback` `mine` · `list` | 첨부 사진은 서명한 기한 주소(`/api/fbphoto/<이름>/<기한>/<서명>`)로만 준다. 보낸 사람과 관리자만 받는다 |
| `GET /api/fbphoto/<이름>/<기한>/<서명>` | 새 경로. 서명 · 기한이 맞으면 사진(jpg · png)을 준다. 틀리면 404 |
