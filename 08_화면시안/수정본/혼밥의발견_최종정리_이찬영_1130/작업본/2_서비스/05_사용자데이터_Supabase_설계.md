# 사용자 데이터 Supabase 설계안 — 혼밥의 발견

- 작성일: 2026-11-30
- 상태: (제안) 설계만 했다.
  표는 아직 만들지 않았고, 화면 코드도 고치지 않았다.
- 주의 (2026-11-30): 모바일 앱에 구글 로그인과 서버 저장이 이미 있다는 것을 모르고 쓴 설계다.
  로그인 방식은 모바일에 맞추고, 9절(브라우저 기록 올리기)은 데이터를 옮기지 않기로 해서 쓰지 않는다.
- 주의 (2026-12-01): 이재훈이 "세 앱이 한 프로젝트에 바로 연결"로 정했고 표와 규칙을 이미 만들었다.
  그 SQL이 기준이고, 8절의 SQL 초안은 실행하지 않는다.
  받은 SQL에는 가게 외래키가 없고, 우리 기준과 어긋난 12가지는 06의 5-2절에 있다.
  일기 · 찜을 가게에 외래키로 이을 때 `on delete cascade`를 쓰지 않는다(`06_앱통합_검토_웹과모바일.md` 5-1절).
- 대상: 혼밥의 발견 (`1_앱/public/discover/index.html`), 기존 앱 (`1_앱/public/index.html`), 관리자 모드 (`1_앱/public/discover/admin.html`)
- 바탕: `1_앱/db/supabase/001_틀.sql`, `1_앱/agents/supabase_db.py`, `1_앱/agents/discover_data.py`
- 먼저 정할 일: 사용자 데이터를 서버에 저장할지 (`../4_현황_남은일.md` 3절 6번).
  저장하지 않기로 하면 이 설계안은 쓰지 않는다.

## 1. 지금 상태

| 화면 | 가게 정보 | 사용자 데이터 |
|---|---|---|
| 혼밥의 발견 | 배포할 때 만든 `stores.js` | 브라우저 저장소 `honbap.discover.v1`: 사용자(닉네임 · 가입일 · 취향 · 알림), 혼밥일기, 찜 |
| 기존 앱 | 화면 파일 안 가게 목록 | 브라우저 저장소 `honbap3`: 닉네임, 글(posts), 찜, 방문, 좋아요, 댓글, 친구, 사진 |
| 관리자 모드 | 배포할 때 만든 `admin_data.js` (DB 집계) | 없음 |

- 가게 정보는 세 화면 모두 같은 혼밥 DB에서 나온다.
- 사용자 데이터는 브라우저마다 따로 있고, 서버에는 남지 않는다.
  추천을 요청할 때만 혼밥일기를 서버에 잠깐 보낸다.
- Supabase에는 가게 · 근거 · 메뉴 · 갱신 기록 표만 있다.
  사용자 표는 없다.

## 2. 그냥 연결하면 생기는 중복

| # | 겹치는 경우 | 왜 |
|---|---|---|
| C1 | 같은 가게가 두 가게로 쌓임 | 혼밥의 발견은 `식당ID`(`MA01…`)를, 기존 앱은 순번(`1001` 등)을 가게 번호로 쓴다. 순번은 DB를 다시 만들면 바뀔 수 있다 |
| C2 | 같은 사람이 두 사람으로 쌓임 | 로그인이 닉네임뿐이라 웹과 앱, 휴대폰과 PC가 서로 다른 사람이 된다 |
| C3 | 다른 사람이 한 사람으로 쌓임 | 같은 닉네임을 쓰면 구별할 수 없다 |
| C4 | 같은 글이 두 번 쌓임 | 네트워크가 끊겨 다시 보내거나, 브라우저 기록을 두 번 올릴 때 |
| C5 | 같은 가게를 두 번 찜 | 찜을 글처럼 한 줄씩 더하면 생긴다 |
| C6 | 관리자 지표가 부풀려짐 | 위 C1~C5가 그대로 집계된다 |

## 3. 원칙

1. **사람 하나 = 번호 하나.**
   Supabase 로그인(Auth)의 사용자 번호(`auth.users.id`)만 쓴다.
   웹과 앱이 같은 Supabase 프로젝트로 로그인한다.
2. **가게 하나 = 번호 하나.**
   모든 표는 `honbap.restaurants.restaurant_id`(=`식당ID`)만 참조한다.
   기존 앱의 순번은 화면 안에서만 쓰고, 보낼 때 `sid`로 바꾼다.
   기존 앱의 가게 목록에 이미 `sid` 칸이 있다.
3. **기록 하나 = 화면이 정한 번호 하나.**
   글을 만들 때 화면이 고유 번호(`client_id`)를 정해 같이 보낸다.
   서버는 `(user_id, client_id)`가 같으면 새로 넣지 않고 고친다(upsert).
4. **관계 하나 = 한 줄.**
   찜은 `(user_id, restaurant_id)`를 기본키로 둔다.
5. **관리자는 집계만 본다.**
   관리자 화면은 표를 직접 읽지 않고, 서버 집계 함수의 결과만 받는다.
   닉네임 · 메모 원문은 집계 결과에 넣지 않는다.

## 4. 표

새 구역(schema) `app`에 둔다.
기존 틀은 에이전트마다 구역을 나누므로, 화면 사용자 데이터는 따로 둔다.

| 표 | 한 줄은 | 중복을 막는 열쇠 | 주요 칸 |
|---|---|---|---|
| `app.profiles` | 사용자 한 명 | `user_id` 기본키, 닉네임 `unique` (대소문자 무시) | 닉네임, 가입일, 취향, 알림, 동의 시각 |
| `app.diary` | 혼밥일기 한 편 | `(user_id, client_id)` `unique` | 가게, 먹은 날, 별점 1~5, 포인트 8개 중 고른 것, 쓴 돈, 메모, 공개 여부, 어느 화면에서 썼는지 |
| `app.saved` | 찜 하나 | `(user_id, restaurant_id)` 기본키 | 찜한 시각 |
| `app.recommend_log` | 추천 요청 한 번 | `request_id` `unique` | 시각, 화면, 중요 순위, 예산, 업종, 추천 3곳, 검증 승인 여부, 가중치 |
| `app.admins` | 관리자 한 명 | `user_id` 기본키 | 추가한 날 |

- 포인트는 혼밥의 발견의 8개 태그(눈치 안 보임 · 1인석 있음 · 빨리 나옴 · 조용함 · 콘센트 · 키오스크 · 양 넉넉 · 사장님 친절)를 그대로 쓴다.
- 추천 기록에는 위치 좌표를 넣지 않는다.
  기준점이 동성로 가운데였는지만 남긴다.
- 지운 글은 바로 지우지 않고 `deleted_at`만 채운다.
  다시 보내도 같은 `client_id`라서 되살아나지 않게 막는다.
- 기존 앱의 좋아요 · 댓글 · 친구 · 사진은 2단계로 미룬다 (6절).

## 5. 겹치는 경우별 막는 법

| # | 막는 법 |
|---|---|
| C1 | `restaurant_id` 외래키. 기존 앱은 보내기 전에 순번을 `sid`로 바꾼다. 없는 가게 번호는 DB가 거절한다 |
| C2 | Auth 로그인 하나를 두 화면이 함께 쓴다 |
| C3 | 닉네임 `unique`. 이미 있으면 화면이 다른 닉네임을 고르게 한다 |
| C4 | `(user_id, client_id)` `unique` + upsert. 브라우저 기록을 올릴 때도 기록마다 정해 둔 `client_id`를 쓰므로 두 번 올려도 한 줄이다 |
| C5 | `(user_id, restaurant_id)` 기본키 |
| C6 | 집계 함수는 `count(distinct user_id)`처럼 사람 수와 글 수를 따로 센다. 지운 글은 빼고 센다 |

- 같은 사람이 같은 날 같은 가게 일기를 두 편 쓰는 것은 막지 않는다.
  하루에 두 번 갈 수 있기 때문이다.
  대신 화면에서 "오늘 이 가게 일기가 이미 있어요"라고 알린다.

## 6. 화면별 할 일

| 화면 | 1단계 | 2단계 |
|---|---|---|
| 혼밥의 발견 | 닉네임 시작을 Supabase 로그인으로 바꿈. 혼밥일기 · 찜을 `app` 표에 저장. 첫 로그인 때 브라우저 기록 올리기 | 공개 일기 모아 보기 |
| 기존 앱 | 같은 로그인. 글(posts)을 `app.diary`로, 찜을 `app.saved`로 저장. 순번 → `sid` 바꾸기 | 좋아요 · 댓글 · 친구 · 사진 표 |
| 관리자 모드 | 관리자 로그인 후 `app.admin_summary()` 결과를 읽음. 가게 지표는 지금처럼 `admin_data.js` | 가게 지표도 Supabase 함수로 옮겨 다시 배포 없이 갱신 |
| 추천 API | 요청마다 `app.recommend_log`에 한 줄 (서버 키로 씀) | 로그인한 사람의 일기를 서버가 직접 읽음 |

- 화면은 지금처럼 공개(anon) 키를 쓴다.
  표마다 행 보안(RLS)을 걸어 자기 줄만 읽고 쓰게 한다.
- 추천 기록은 서버만 쓴다.
  서버 키(service role)는 Vercel 환경 변수에만 두고 화면에 넣지 않는다.

## 7. 관리자 화면이 받을 집계 (제안)

| 지표 | 계산 |
|---|---|
| 가입자 수 | `app.profiles` 줄 수 |
| 이번 주 쓴 사람 | 이번 주 일기 · 찜 · 추천 기록이 있는 `user_id` 수 |
| 혼밥일기 수 | 지우지 않은 일기 수, 화면별 |
| 가게별 일기 수 상위 10 | 가게 이름과 수만 |
| 찜 수 상위 10 | 가게 이름과 수만 |
| 포인트별 수 | 8개 태그별 수 (1인석 제보 수 포함) |
| 추천 요청 수 · 검증 승인 비율 | `app.recommend_log` |
| 중요 순위 1위 분포 | 날씨 · 자리 · 취향 · 가격 · 거리 |

- 집계 함수는 `app.admins`에 있는 사람만 부를 수 있게 한다.
- 지금 관리자 모드는 로그인 없이 열린다 (`../00_웹사이트_주소.md`).
  사용자 집계를 붙이기 전에 관리자 로그인부터 넣는다.

## 8. SQL 초안 (`1_앱/db/supabase/004_사용자.sql` 후보, 아직 실행하지 않음)

```sql
create schema if not exists app;

create table app.profiles (
  user_id    uuid primary key references auth.users (id) on delete cascade,
  nick       text not null check (length(nick) between 2 and 20),
  since      date not null default current_date,
  taste      text[] not null default '{}',
  notify     boolean not null default true,
  consent_at timestamptz not null,
  created_at timestamptz not null default now()
);
create unique index profiles_nick_uq on app.profiles (lower(nick));

create table app.diary (
  diary_id      bigint generated always as identity primary key,
  user_id       uuid not null references auth.users (id) on delete cascade,
  client_id     text not null check (length(client_id) between 8 and 64),
  restaurant_id text not null references honbap.restaurants (restaurant_id),
  ate_on        date not null,
  rate          smallint check (rate between 1 and 5),
  points        text[] not null default '{}',
  won           integer check (won is null or won between 0 and 1000000),
  memo          text check (memo is null or length(memo) <= 500),
  is_public     boolean not null default false,
  source        text not null check (source in ('discover', 'app')),
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  deleted_at    timestamptz,
  unique (user_id, client_id)
);
create index diary_restaurant_idx on app.diary (restaurant_id) where deleted_at is null;

create table app.saved (
  user_id       uuid not null references auth.users (id) on delete cascade,
  restaurant_id text not null references honbap.restaurants (restaurant_id),
  created_at    timestamptz not null default now(),
  primary key (user_id, restaurant_id)
);

create table app.recommend_log (
  log_id     bigint generated always as identity primary key,
  request_id text not null unique,
  user_id    uuid references auth.users (id) on delete set null,
  asked_at   timestamptz not null default now(),
  source     text not null check (source in ('discover', 'app')),
  rank_order text check (rank_order ~ '^[WBNVD]{5}$'),
  budget     integer,
  category   text,
  area_only  boolean not null default false,
  top3       text[] not null default '{}',
  verify_ok  boolean,
  weights    jsonb
);

create table app.admins (
  user_id  uuid primary key references auth.users (id) on delete cascade,
  added_on date not null default current_date
);

alter table app.profiles      enable row level security;
alter table app.diary         enable row level security;
alter table app.saved         enable row level security;
alter table app.recommend_log enable row level security;
alter table app.admins        enable row level security;

create policy profiles_own on app.profiles for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy diary_own on app.diary for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy saved_own on app.saved for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
-- recommend_log · admins: 화면용 정책 없음. 서버 키와 아래 함수로만 쓴다.
```

화면이 일기를 보낼 때는 같은 번호면 고치도록 보낸다.

```js
await sb.schema('app').from('diary')
  .upsert(row, { onConflict: 'user_id,client_id' });
```

관리자 집계 함수 `app.admin_summary()`는 `security definer`로 만들고, 맨 앞에서 `auth.uid()`가 `app.admins`에 없으면 오류를 낸다.
본문은 7절 지표를 계산해 `jsonb` 하나로 돌려준다.

## 9. 브라우저 기록 올리기

1. 로그인에 처음 성공하면 브라우저 저장소의 일기 · 찜을 읽는다.
2. 기록마다 `client_id`를 정한다.
   혼밥의 발견은 `d-` + 일기의 `k`, 기존 앱은 `p-` + 글의 `id`를 쓴다.
   그래서 같은 기록은 몇 번 올려도 같은 번호다.
3. 기존 앱의 가게 순번은 `sid`로 바꾼다.
   바꿀 수 없는 기록은 올리지 않고 개수만 알린다.
4. upsert로 한꺼번에 보낸다.
5. 성공하면 브라우저에 "올림" 표시만 남기고, 원래 기록은 지우지 않는다.

## 10. 시험 (만들 때 함께)

| 시험 | 기대 |
|---|---|
| 같은 일기를 두 번 보냄 | 한 줄 |
| 브라우저 기록 올리기를 두 번 함 | 줄 수 그대로 |
| 같은 가게를 두 번 찜 | 한 줄 |
| 기존 앱 순번으로 보낸 일기 | `식당ID`로 저장, 혼밥의 발견 일기와 같은 가게로 집계 |
| 없는 가게 번호 | 거절 |
| 다른 사람 일기 읽기 | 0줄 |
| 관리자 아닌 사람이 `admin_summary()` 부름 | 오류 |
| 지운 일기 | 집계에서 빠짐 |

## 11. 팀이 정할 일

| # | 정할 것 | 선택지 |
|---|---|---|
| P1 | 사용자 데이터를 서버에 저장할지 | **저장으로 정함** (2026-12-01). 연결은 12-04 제출 뒤 |
| P2 | 로그인 방식 | **구글 로그인으로 정함** (2026-12-01, Supabase가 확인) |
| P3 | 일기 공개 기본값 | 비공개 (제안) / 공개 |
| P4 | 일기 '1인석 있음'을 `taste.solo_seats`에 넣는 기준 | 서로 다른 사람 2명 이상 (제안) / 1명 / 넣지 않음 · 추천 점수에는 1명이면 바로 반영하기로 정함(2026-11-30, 앱 통합 기준 11). 표에 넣는 기준은 아직 |
| P5 | 보관 기간과 탈퇴 | 탈퇴하면 바로 지움 (제안) / 기간을 정해 지움. 받은 SQL은 일기를 이름 없이 남김. **아직 정하지 않음** (06의 Q2) |
| P6 | 동의 문구 | 수집 항목 · 목적 · 보관 기간을 적은 문구를 누가 쓸지 |

- 1인석 제보를 `taste.solo_seats`에 넣을 때도 사용자 번호와 닉네임은 넣지 않는다.
  그 표는 작성자를 넣지 않게 만들어져 있다 (`001_틀.sql`).
