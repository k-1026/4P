-- 006 앱(혼밥친구)·웹(혼밥의 발견) 사용자 데이터 (2026-11-30). 005 다음에 적용한다.
-- 설계: 3_기획문서/앱웹_Supabase_통합_설계_20261130.md
-- 사람 = auth.users.id (구글로 Supabase 로그인), 가게 = 식당ID. 가게 표에는 외래키를 걸지 않는다(매주 폐업 지우기가 막히지 않게).
-- 화면은 공개 키 + 로그인으로 직접 읽고 쓴다. 규칙은 행 보안(RLS)이 지킨다. 비밀 키는 앱 서버(AI 횟수)만.

create schema if not exists app;
comment on schema app is '앱(혼밥친구)·웹(혼밥의 발견) 사용자 데이터. 사람은 auth.users.id, 가게는 식당ID(honbap.restaurants)';
grant usage on schema app to anon, authenticated, service_role;
-- 새 함수는 기본으로 누구나 부를 수 있으므로, 이 구역에서는 처음부터 막고 함수마다 따로 연다
alter default privileges in schema app revoke execute on functions from public;

-- ============================================================ 1. 가게 순번표
create table app.store_ids (
  restaurant_id text primary key check (restaurant_id ~ '^[A-Za-z0-9]{8,40}$'),
  rid           integer not null check (rid >= 1001),
  added_at      timestamptz not null default now()
);
create index store_ids_rid_idx on app.store_ids (rid);
comment on table app.store_ids is '가게 순번: 앱이 쓰는 번호(1001~). 한 번 붙으면 바꾸거나 지우지 않는다(폐업해도 남김). 합쳐진 가게는 두 식당ID가 같은 순번';

create function app.assign_store_id() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  lock table app.store_ids in share row exclusive mode;   -- 동시에 두 가게가 들어와도 번호가 겹치지 않게
  insert into app.store_ids (restaurant_id, rid)
  values (new.restaurant_id, coalesce((select max(s.rid) from app.store_ids s), 1000) + 1)
  on conflict (restaurant_id) do nothing;
  return new;
end $$;
comment on function app.assign_store_id() is '가게 표에 새 가게가 들어오면 다음 순번을 붙인다';
create trigger restaurants_store_id after insert on honbap.restaurants
  for each row execute function app.assign_store_id();

-- ============================================================ 2. 사람
create table app.profiles (
  user_id    uuid primary key default auth.uid() references auth.users (id) on delete cascade,
  nick       text not null default '혼밥러' check (char_length(nick) between 1 and 12),
  avatar     text check (avatar is null or char_length(avatar) <= 8),
  photo      text check (photo is null or char_length(photo) <= 80000),
  mbti       text check (mbti is null or mbti ~ '^[A-Za-z]{1,4}$'),
  joined_on  date not null default current_date,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table app.profiles is '남에게 보이는 프로필: 닉네임, 그림 글자, 사진, MBTI (로그인한 누구나 읽음)';

create table app.user_prefs (
  user_id    uuid primary key default auth.uid() references auth.users (id) on delete cascade,
  taste      text[] not null default '{}' check (cardinality(taste) <= 20),
  notify     boolean not null default true,
  updated_at timestamptz not null default now()
);
comment on table app.user_prefs is '나만 보는 설정: 취향(웹), 알림';

-- ============================================================ 3. 일기
create function app.short_items(p text[], p_max int) returns boolean
language sql immutable set search_path = '' as $$
  select coalesce(bool_and(char_length(x) between 1 and p_max), true) from unnest(p) x
$$;

create table app.diary (
  diary_id      uuid primary key default gen_random_uuid(),
  user_id       uuid default auth.uid() references auth.users (id) on delete set null,
  writer        uuid not null,
  client_id     text not null check (char_length(client_id) between 1 and 64),
  source        text not null check (source in ('app', 'web')),
  restaurant_id text not null check (restaurant_id ~ '^[A-Za-z0-9]{8,40}$'),
  rid           integer,
  ate_on        date not null default current_date,
  written_at    timestamptz not null default now(),
  rate          smallint check (rate between 1 and 5),
  points        text[] not null default '{}' check (cardinality(points) <= 8 and app.short_items(points, 20)),
  body          text check (body is null or char_length(body) <= 500),
  photos        text[] not null default '{}' check (cardinality(photos) <= 5),
  spent         integer check (spent is null or spent between 0 and 1000000),
  vis           text not null default 'private' check (vis in ('all', 'friends', 'private')),
  updated_at    timestamptz not null default now(),
  unique (user_id, client_id)
);
create index diary_user_idx on app.diary (user_id, written_at desc);
create index diary_restaurant_idx on app.diary (restaurant_id) where vis <> 'private';
comment on table app.diary is '혼밥일기 한 편 (앱·웹 함께). 탈퇴하면 user_id가 비고 글·사진도 비워지며, writer로 순위에서만 한 사람으로 센다';
comment on column app.diary.writer    is '쓴 사람 번호(넣을 때 user_id를 복사). 탈퇴 뒤에는 어떤 계정과도 이어지지 않는 번호';
comment on column app.diary.client_id is '화면이 정한 일기 번호(앱 p-…, 웹 d-…). 같은 번호로 다시 보내면 고침';
comment on column app.diary.vis       is 'all 로그인한 누구나 / friends 글쓴이가 이웃으로 더한 사람 / private 나만';

create function app.diary_guard() returns trigger
language plpgsql set search_path = '' as $$
declare
  folder text;
begin
  if tg_op = 'INSERT' then
    if new.user_id is null then
      raise exception '로그인한 사람만 일기를 쓸 수 있어요';
    end if;
    new.writer := new.user_id;
  else
    if new.writer is distinct from old.writer or new.client_id is distinct from old.client_id then
      raise exception '쓴 사람·일기 번호는 바꿀 수 없어요';
    end if;
    if old.user_id is not null and new.user_id is null then      -- 탈퇴: 이름 없이 남김
      new.body := null;
      new.photos := '{}';
      new.spent := null;
    elsif new.user_id is distinct from old.user_id then
      raise exception '쓴 사람은 바꿀 수 없어요';
    end if;
  end if;
  -- 사진은 이 프로젝트 photos 보관함의 자기 폴더 주소만
  folder := 'https://<프로젝트ID>.supabase.co/storage/v1/object/public/photos/' || new.writer::text || '/';
  if exists (select 1 from unnest(new.photos) u
             where left(u, length(folder)) <> folder or substr(u, length(folder) + 1) !~ '^[0-9a-f]{32}\.(jpg|png)$') then
    raise exception '사진 주소가 맞지 않아요';
  end if;
  new.updated_at := now();
  return new;
end $$;
create trigger diary_guard before insert or update on app.diary
  for each row execute function app.diary_guard();

-- ============================================================ 4. 찜·방문·이웃·공감·공유·댓글
create table app.saved (
  user_id       uuid not null default auth.uid() references auth.users (id) on delete cascade,
  restaurant_id text not null check (restaurant_id ~ '^[A-Za-z0-9]{8,40}$'),
  created_at    timestamptz not null default now(),
  primary key (user_id, restaurant_id)
);
comment on table app.saved is '찜 (나만 봄)';

create table app.visits (
  visit_id      bigint generated always as identity primary key,
  user_id       uuid not null default auth.uid() references auth.users (id) on delete cascade,
  restaurant_id text not null check (restaurant_id ~ '^[A-Za-z0-9]{8,40}$'),
  rid           integer,
  visited_at    timestamptz not null default now(),
  unique (user_id, restaurant_id, visited_at)
);
comment on table app.visits is '방문 기록 (나만 봄. 남에게는 app.visit_counts로 횟수만)';

create table app.friends (
  user_id    uuid not null default auth.uid() references auth.users (id) on delete cascade,
  friend_id  uuid not null references auth.users (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, friend_id),
  check (user_id <> friend_id)
);
create index friends_friend_idx on app.friends (friend_id);
comment on table app.friends is '이웃: user_id가 friend_id를 이웃으로 더함. friend_id는 user_id의 이웃 공개 일기를 볼 수 있음';

create table app.likes (
  user_id    uuid not null default auth.uid() references auth.users (id) on delete cascade,
  diary_id   uuid not null references app.diary (diary_id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, diary_id)
);
create index likes_diary_idx on app.likes (diary_id);
create table app.shares (
  user_id    uuid not null default auth.uid() references auth.users (id) on delete cascade,
  diary_id   uuid not null references app.diary (diary_id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, diary_id)
);
create index shares_diary_idx on app.shares (diary_id);
create table app.comments (
  comment_id uuid primary key default gen_random_uuid(),
  diary_id   uuid not null references app.diary (diary_id) on delete cascade,
  user_id    uuid not null default auth.uid() references auth.users (id) on delete cascade,
  body       text not null check (char_length(btrim(body)) between 1 and 200),
  created_at timestamptz not null default now()
);
create index comments_diary_idx on app.comments (diary_id, created_at);
create index comments_user_idx on app.comments (user_id);
comment on table app.likes    is '공감';
comment on table app.shares   is '공유한 횟수(사람·일기마다 한 번)';
comment on table app.comments is '댓글';

-- ============================================================ 5. AI 횟수·광고 (앱 서버·관리자)
create table app.ai_usage (
  day      date not null,
  user_ref text not null check (user_ref ~ '^([0-9a-f-]{36}|guests)$'),
  used     integer not null default 0 check (used >= 0),
  primary key (day, user_ref)
);
comment on table app.ai_usage is 'AI(제미나이) 하루 사용 횟수. 앱 서버(비밀 키)만 읽고 씀. 손님은 guests 한 묶음';

create table app.ads (
  id         smallint primary key default 1 check (id = 1),
  ad_rids    integer[] not null default '{}',
  banners    jsonb not null default '[]' check (jsonb_typeof(banners) = 'array' and length(banners::text) <= 300000),
  updated_at timestamptz not null default now()
);
insert into app.ads (id) values (1) on conflict do nothing;
comment on table app.ads is '지도 광고 가게(순번)와 배너. 누구나 읽고 관리자만 고침';

-- ============================================================ 6. 행 보안
alter table app.store_ids  enable row level security;
alter table app.profiles   enable row level security;
alter table app.user_prefs enable row level security;
alter table app.diary      enable row level security;
alter table app.saved      enable row level security;
alter table app.visits     enable row level security;
alter table app.friends    enable row level security;
alter table app.likes      enable row level security;
alter table app.shares     enable row level security;
alter table app.comments   enable row level security;
alter table app.ai_usage   enable row level security;   -- 정책 없음: 비밀 키만
alter table app.ads        enable row level security;

create policy store_ids_read on app.store_ids for select to anon, authenticated using (true);
create policy ads_read  on app.ads for select to anon, authenticated using (true);
create policy ads_admin on app.ads for update to authenticated
  using ((select private.is_admin())) with check ((select private.is_admin()));

create policy profiles_read   on app.profiles for select to authenticated using (true);
create policy profiles_insert on app.profiles for insert to authenticated with check (user_id = (select auth.uid()));
create policy profiles_update on app.profiles for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

create policy user_prefs_own on app.user_prefs for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy saved_own on app.saved for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy visits_own on app.visits for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

create policy friends_read   on app.friends for select to authenticated
  using (user_id = (select auth.uid()) or friend_id = (select auth.uid()));
create policy friends_insert on app.friends for insert to authenticated with check (user_id = (select auth.uid()));
create policy friends_delete on app.friends for delete to authenticated using (user_id = (select auth.uid()));

create policy diary_read on app.diary for select to authenticated using (
  user_id = (select auth.uid())
  or (user_id is not null and vis = 'all')
  or (user_id is not null and vis = 'friends' and exists (
        select 1 from app.friends f where f.user_id = diary.user_id and f.friend_id = (select auth.uid())))
  or (user_id is not null and vis <> 'private' and (select private.is_admin())));
create policy diary_insert on app.diary for insert to authenticated with check (user_id = (select auth.uid()));
create policy diary_update on app.diary for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy diary_delete on app.diary for delete to authenticated using (
  user_id = (select auth.uid())
  or (user_id is not null and vis <> 'private' and (select private.is_admin())));

-- 공감·공유·댓글: 그 일기를 볼 수 있을 때만 (안쪽 select에도 일기 보기 규칙이 걸림)
create policy likes_read   on app.likes for select to authenticated
  using (exists (select 1 from app.diary d where d.diary_id = likes.diary_id));
create policy likes_insert on app.likes for insert to authenticated
  with check (user_id = (select auth.uid()) and exists (select 1 from app.diary d where d.diary_id = likes.diary_id));
create policy likes_delete on app.likes for delete to authenticated using (user_id = (select auth.uid()));
create policy shares_read   on app.shares for select to authenticated
  using (exists (select 1 from app.diary d where d.diary_id = shares.diary_id));
create policy shares_insert on app.shares for insert to authenticated
  with check (user_id = (select auth.uid()) and exists (select 1 from app.diary d where d.diary_id = shares.diary_id));
create policy shares_delete on app.shares for delete to authenticated using (user_id = (select auth.uid()));
create policy comments_read   on app.comments for select to authenticated
  using (exists (select 1 from app.diary d where d.diary_id = comments.diary_id));
create policy comments_insert on app.comments for insert to authenticated
  with check (user_id = (select auth.uid()) and exists (select 1 from app.diary d where d.diary_id = comments.diary_id));
create policy comments_delete on app.comments for delete to authenticated
  using (user_id = (select auth.uid()) or (select private.is_admin()));

grant select on app.store_ids, app.ads to anon, authenticated;
grant update on app.ads to authenticated;
grant select, insert, update on app.profiles to authenticated;
grant select, insert, update, delete on app.user_prefs, app.saved, app.visits, app.diary to authenticated;
grant select, insert, delete on app.friends, app.likes, app.shares, app.comments to authenticated;
grant usage, select on all sequences in schema app to authenticated;
grant all on all tables in schema app to service_role;
grant usage, select on all sequences in schema app to service_role;

-- ============================================================ 7. 사진 보관함 (사람마다 자기 폴더)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('photos', 'photos', true, 1600000, array['image/jpeg', 'image/png'])
on conflict (id) do nothing;
create policy photos_own_read on storage.objects for select to authenticated
  using (bucket_id = 'photos' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy photos_own_insert on storage.objects for insert to authenticated
  with check (bucket_id = 'photos' and (storage.foldername(name))[1] = (select auth.uid())::text
              and name ~ '^[0-9a-f-]{36}/[0-9a-f]{32}\.(jpg|png)$');
create policy photos_own_delete on storage.objects for delete to authenticated
  using (bucket_id = 'photos' and (storage.foldername(name))[1] = (select auth.uid())::text);

-- ============================================================ 8. 함수
-- 일기의 식당ID를 지금 가게 표의 가게로 (합쳐진 번호면 남은 가게로). 없으면 null(폐업 등)
create function app.current_shop(p_id text) returns text
language sql stable set search_path = '' as $$
  select coalesce(
    (select r.restaurant_id from honbap.restaurants r where r.restaurant_id = p_id),
    (select r.restaurant_id from honbap.restaurants r
      where p_id = any(regexp_split_to_array(r.merged_ids, '\s*;\s*')) limit 1))
$$;

create function app.diary_rank(p_days int default null, p_min int default 2, p_limit int default 10)
returns table (restaurant_id text, name text, writers int, diaries int, avg_rate numeric, last_written date)
language sql stable security definer set search_path = '' as $$
  with d as (
    select x.writer, x.rate, x.written_at, app.current_shop(x.restaurant_id) as shop
    from app.diary x
    where x.vis <> 'private'
      and (p_days is null or x.written_at >= now() - make_interval(days => least(greatest(p_days, 7), 365)))
  )
  select d.shop, r.name, count(distinct d.writer)::int, count(*)::int, round(avg(d.rate), 1),
         (max(d.written_at) at time zone 'Asia/Seoul')::date
  from d join honbap.restaurants r on r.restaurant_id = d.shop
  group by d.shop, r.name, r.lat, r.lng
  having count(distinct d.writer) >= greatest(coalesce(p_min, 2), 2)
  order by 3 desc, 5 desc nulls last, power(r.lat - 35.869, 2) + power((r.lng - 128.5955) * 0.81, 2)
  limit least(greatest(coalesce(p_limit, 10), 1), 20)
$$;
comment on function app.diary_rank(int, int, int) is '📔 혼밥일기 순위: 가게별 일기를 쓴 서로 다른 사람 수(나만 보기 제외, 최소 2명). 숫자만 돌려줌. 처음엔 (null, 2), 모이면 (30, 3)';

create function app.seat_reports(p_min int default 1)
returns table (restaurant_id text, rid int, writers int)
language sql stable security definer set search_path = '' as $$
  with d as (
    select x.writer, app.current_shop(x.restaurant_id) as shop
    from app.diary x
    where exists (select 1 from unnest(x.points) p where p like '%1인석 있음%')   -- 12-01: 나만 보기도 개수만 셈
  )
  select d.shop, (select min(s.rid) from app.store_ids s where s.restaurant_id = d.shop),
         count(distinct d.writer)::int
  from d where d.shop is not null
  group by d.shop
  having count(distinct d.writer) >= greatest(coalesce(p_min, 1), 1)
$$;
comment on function app.seat_reports(int) is '1인석 있음을 고른 일기(모두·이웃·나만 보기 모두, 이름 없이 개수만)의 가게와 사람 수. 12-01 결정: 앱 안내와 맞춤. 인정 기준(p_min)은 혼밥웹이 정함';

create function app.visit_counts(p_users uuid[])
returns table (user_id uuid, visits int)
language sql stable security definer set search_path = '' as $$
  select v.user_id, count(*)::int from app.visits v
  where v.user_id = any(p_users[1:500]) group by v.user_id
$$;
comment on function app.visit_counts(uuid[]) is '사람별 방문 횟수만 (언제 어디 갔는지는 안 보임). 레벨 계산용';

create function app.admin_members()
returns table (email text, google_name text, nick text, first_seen timestamptz, last_seen timestamptz, shared_diaries int)
language plpgsql stable security definer set search_path = '' as $$
begin
  if not (select private.is_admin()) then
    raise exception '관리자만 볼 수 있어요';
  end if;
  return query
    select u.email::text, coalesce(u.raw_user_meta_data ->> 'full_name', u.raw_user_meta_data ->> 'name'),
           p.nick, u.created_at, u.last_sign_in_at,
           (select count(*)::int from app.diary d where d.user_id = u.id and d.vis <> 'private')
    from auth.users u left join app.profiles p on p.user_id = u.id
    where not exists (select 1 from private.admins a where a.user_id = u.id)
    order by u.last_sign_in_at desc nulls last;
end $$;

create function app.admin_stats() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  if not (select private.is_admin()) then
    raise exception '관리자만 볼 수 있어요';
  end if;
  return jsonb_build_object(
    'users', (select count(*) from auth.users u where not exists (select 1 from private.admins a where a.user_id = u.id)),
    'diaries_app', (select count(*) from app.diary where source = 'app'),
    'diaries_web', (select count(*) from app.diary where source = 'web'),
    'writers_7d', (select count(distinct writer) from app.diary where written_at >= now() - interval '7 days'),
    'saved', (select count(*) from app.saved));
end $$;

create function app.use_ai(p_day date, p_user_ref text, p_limit int)
returns table (used int, allowed boolean)
language plpgsql set search_path = '' as $$
declare
  n int;
begin
  insert into app.ai_usage as a (day, user_ref, used) values (p_day, p_user_ref, 1)
  on conflict (day, user_ref) do update set used = a.used + 1 where a.used < p_limit
  returning a.used into n;
  if n is null then   -- 한도에 닿아 올리지 않음
    return query select a.used, false from app.ai_usage a where a.day = p_day and a.user_ref = p_user_ref;
  else
    return query select n, true;
  end if;
end $$;
comment on function app.use_ai(date, text, int) is '앱 서버(비밀 키)만: AI 횟수를 하나 올림. 한도면 올리지 않고 allowed=false';

create function app.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception '로그인이 필요해요';
  end if;
  delete from auth.users where id = auth.uid();   -- 일기는 이름 없이 남고, 나머지는 함께 지워짐
end $$;
comment on function app.delete_my_account() is '탈퇴. 사진 파일은 화면이 먼저 photos/<내 번호>/ 를 지운다';

revoke execute on all functions in schema app from public, anon, authenticated;
grant execute on function app.diary_rank(int, int, int) to anon, authenticated;
grant execute on function app.seat_reports(int) to authenticated;
grant execute on function app.visit_counts(uuid[]) to authenticated;
grant execute on function app.admin_members(), app.admin_stats(), app.delete_my_account() to authenticated;
grant execute on function app.short_items(text[], int), app.current_shop(text) to anon, authenticated;
grant execute on all functions in schema app to service_role;
