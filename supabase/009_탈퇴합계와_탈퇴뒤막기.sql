-- 009 탈퇴 합계(B′+)와 탈퇴 뒤 막기, AI 횟수 매일 지우기 (2026-12-01)
-- 1부: 이찬영 초안 2판(탈퇴합계_초안.sql) 그대로. 시험(탈퇴합계_시험.sql) 33개 통과 뒤 적용.
-- 2부: 탈퇴한 뒤 남은 로그인 표(최대 1시간)로 일기 읽기·사진 올리기 막기, AI 하루 횟수 매일 지우기. 시험 4개 통과.
-- 정한 것(12-01): 나만 보기 일기는 '이름 없이 모아 쓰기'(use_stats)를 켠 것만 합계·평균·1인석에 셈. 이웃 공개는 셈.

-- 탈퇴하면 일기를 모두 지우고 가게별 합계만 남기기 (B'+ 방식) 초안 2판. 2026-12-01 이찬영
-- 확인한 커밋: lit PR #5 a532c25, 혼밥친구 main 644833b (12-01 16:01)
-- 아직 어디에서도 실행하지 않았다. 이재훈 님이 시험용 DB에서 가짜 계정으로 시험한 뒤 적용한다.
-- 001, 002, 003, 005, 006, 006b, 007 다음에 적용한다. 007은 보지 못하고 썼으므로 겹치는지 먼저 확인한다.
begin;

-- 0. 멈춤: 이름 없이 남은 옛 일기가 있으면 마음대로 지우지 않고 멈춘다
lock table app.diary in access exclusive mode;
do $$
begin
  if exists (select 1 from app.diary where user_id is null) then
    raise exception '쓴 사람이 빈 일기가 있어요. 개수를 세 사람이 확인한 뒤 다시 실행해 주세요';
  end if;
end $$;

-- 1. 가게별 합계. 날짜·시각·사람 번호·일기 번호·글은 두지 않는다
create table app.store_totals (
  restaurant_id text primary key check (restaurant_id ~ '^[A-Za-z0-9]{8,40}$'),
  rate_sum      bigint  not null default 0,
  rate_count    integer not null default 0,
  tag_quiet_eye integer not null default 0,   -- 눈치 안 보임
  tag_solo_seat integer not null default 0,   -- 1인석 있음
  tag_fast      integer not null default 0,   -- 빨리 나옴
  tag_quiet     integer not null default 0,   -- 조용함
  tag_outlet    integer not null default 0,   -- 콘센트
  tag_kiosk     integer not null default 0,   -- 키오스크
  tag_portion   integer not null default 0,   -- 양 넉넉
  tag_kind      integer not null default 0,   -- 사장님 친절
  writers       integer not null default 0,   -- 탈퇴한 사람 수 (가게마다 한 사람은 한 번)
  solo_writers  integer not null default 0    -- 그 가운데 1인석 있음을 고른 사람 수
);
comment on table app.store_totals is '탈퇴한 사람의 일기를 지우기 전에 더한 가게별 숫자. 한 편씩 남지 않고 혼밥일기 순위에는 쓰지 않음. 앱에서 직접 읽을 수 없음';
alter table app.store_totals enable row level security;   -- 정책 없음
revoke all on app.store_totals from public, anon, authenticated;

-- 나만 보기 일기는 사용자가 '이름 없이 모아 쓰기'를 켠 것만 센다 (기준 11, 혼밥친구의 use === true와 같음)
-- 기본은 꺼짐. 화면이 이 칸을 보내기 전까지 나만 보기는 세지 않는다
alter table app.diary add column use_stats boolean not null default false;
comment on column app.diary.use_stats is '나만 보기 일기의 별점·태그를 이름 없이 세어도 되는지. 모두·이웃 공개는 이 값과 상관없이 셈';

-- 두 앱이 쓰는 글자('🤫 조용함')나 그림을 뗀 글자('조용함')와 똑같을 때만 센다. '안 조용함' 같은 직접 쓴 글은 세지 않는다
create function app.has_tag(p_points text[], p_label text) returns boolean
language sql immutable set search_path = '' as $$
  select exists (select 1 from unnest(p_points) p
                 where replace(p, chr(65039), '') in (p_label, substr(p_label, strpos(p_label, ' ') + 1)))
$$;

-- 2. 계정을 어떤 길로 지워도(대시보드 포함) 일기가 남지 않게: 비우기 → 함께 지우기
--    대시보드에서 바로 지우면 합계에는 더해지지 않는다. 일기는 지워진다
alter table app.diary drop constraint diary_user_id_fkey;
alter table app.diary alter column user_id set not null;
alter table app.diary add constraint diary_user_id_fkey
  foreign key (user_id) references auth.users (id) on delete cascade;
comment on table app.diary is '혼밥일기 한 편 (앱·웹 함께). 탈퇴하면 나만 보기까지 모두 지움';
comment on column app.diary.writer is '쓴 사람 번호(넣을 때 user_id를 복사). 탈퇴하면 일기와 함께 지움';

-- 3. 탈퇴. 하나라도 실패하면 모두 되돌아간다
create or replace function app.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
declare
  v_me uuid := auth.uid();
begin
  if v_me is null then
    raise exception '로그인이 필요해요';
  end if;
  -- 계정 줄을 잡는다: 다른 기기의 새 일기 저장은 기다렸다가 실패하고, 탈퇴를 두 번 눌러도 합계가 두 번 더해지지 않는다
  perform 1 from auth.users u where u.id = v_me for update;
  if not found then
    return;   -- 이미 지워짐. 응답이 끊겨 다시 눌러도 끝난 것으로 답한다 (합계는 다시 더하지 않음)
  end if;
  -- 사진은 화면이 저장소 API로 먼저 지운다. 남아 있으면 여기서 멈춘다
  if exists (select 1 from storage.objects o
             where o.owner_id = v_me::text
                or (o.bucket_id = 'photos' and split_part(o.name, '/', 1) = v_me::text)) then
    raise exception '사진을 모두 지운 뒤 다시 탈퇴해 주세요' using errcode = 'P0001', hint = 'photos_left';
  end if;

  -- 새 일기는 위에서 막았지만, 이미 있는 일기를 다른 기기가 고치는 것도 막는다
  perform 1 from app.diary d where d.user_id = v_me order by d.diary_id for update;

  insert into app.store_totals as t
    (restaurant_id, rate_sum, rate_count, tag_quiet_eye, tag_solo_seat, tag_fast, tag_quiet,
     tag_outlet, tag_kiosk, tag_portion, tag_kind, writers, solo_writers)
  select d.restaurant_id, coalesce(sum(d.rate), 0), count(d.rate),
         count(*) filter (where app.has_tag(d.points, '👀 눈치 안 보임')),
         count(*) filter (where app.has_tag(d.points, '🪑 1인석 있음')),
         count(*) filter (where app.has_tag(d.points, '⚡ 빨리 나옴')),
         count(*) filter (where app.has_tag(d.points, '🤫 조용함')),
         count(*) filter (where app.has_tag(d.points, '🔌 콘센트')),
         count(*) filter (where app.has_tag(d.points, '🖥 키오스크')),
         count(*) filter (where app.has_tag(d.points, '🍚 양 넉넉')),
         count(*) filter (where app.has_tag(d.points, '😊 사장님 친절')),
         1,
         case when bool_or(app.has_tag(d.points, '🪑 1인석 있음')) then 1 else 0 end
  from app.diary d
  where d.user_id = v_me and (d.vis <> 'private' or d.use_stats)   -- 동의하지 않은 나만 보기는 지우기만
  group by d.restaurant_id
  order by d.restaurant_id                       -- 여러 사람이 동시에 탈퇴해도 서로 막히지 않게 같은 순서로
  on conflict (restaurant_id) do update set
    rate_sum      = t.rate_sum      + excluded.rate_sum,
    rate_count    = t.rate_count    + excluded.rate_count,
    tag_quiet_eye = t.tag_quiet_eye + excluded.tag_quiet_eye,
    tag_solo_seat = t.tag_solo_seat + excluded.tag_solo_seat,
    tag_fast      = t.tag_fast      + excluded.tag_fast,
    tag_quiet     = t.tag_quiet     + excluded.tag_quiet,
    tag_outlet    = t.tag_outlet    + excluded.tag_outlet,
    tag_kiosk     = t.tag_kiosk     + excluded.tag_kiosk,
    tag_portion   = t.tag_portion   + excluded.tag_portion,
    tag_kind      = t.tag_kind      + excluded.tag_kind,
    writers       = t.writers       + excluded.writers,
    solo_writers  = t.solo_writers  + excluded.solo_writers;

  -- 내 일기(나만 보기까지). 내 일기에 달린 댓글·공감·공유는 함께 지워진다
  delete from app.diary    where user_id = v_me;
  delete from app.comments where user_id = v_me;
  delete from app.likes    where user_id = v_me;
  delete from app.shares   where user_id = v_me;
  delete from app.friends  where user_id = v_me or friend_id = v_me;
  delete from auth.users   where id = v_me;      -- 프로필·취향·찜·방문·동의는 함께 지워진다
end $$;
comment on function app.delete_my_account() is '탈퇴. 일기를 가게별 합계에 더한 뒤 모두 지움. 사진이 남아 있으면 멈춤(hint=photos_left)';

-- 4. 1인석: 남은 일기 + 합계. 한 가게에서 한 사람은 한 번만 센다
create or replace function app.seat_reports(p_min int default 1)
returns table (restaurant_id text, rid int, writers int)
language sql stable security definer set search_path = '' as $$
  with one as (
    select app.current_shop(x.restaurant_id) as shop, count(distinct x.writer)::int as n
    from app.diary x
    where app.has_tag(x.points, '🪑 1인석 있음') and (x.vis <> 'private' or x.use_stats)
    group by 1
    union all
    select app.current_shop(t.restaurant_id), t.solo_writers from app.store_totals t
  )
  select one.shop, (select min(s.rid) from app.store_ids s where s.restaurant_id = one.shop), sum(one.n)::int
  from one
  where one.shop is not null
  group by one.shop
  having sum(one.n) >= greatest(coalesce(p_min, 1), 1)
$$;
comment on function app.seat_reports(int) is '1인석 있음을 고른 사람 수: 남은 일기(나만 보기는 use_stats만) + 탈퇴한 사람의 합계. 이름 없이 숫자만';

-- 5. 평균 별점·태그 수: 남은 일기 + 합계
--    p_min명 이상이 쓴 가게만 돌려준다(기본 3, 2보다 작게는 안 됨). 한 사람의 나만 보기 별점이 그대로 드러나지 않게
create function app.store_stats(p_min int default 3)
returns table (restaurant_id text, rid int, avg_rate numeric, rate_count int, tags jsonb)
language sql stable security definer set search_path = '' as $$
  with one as (
    select app.current_shop(x.restaurant_id) as shop, coalesce(sum(x.rate), 0)::bigint as rs, count(x.rate)::int as rc,
           (count(*) filter (where app.has_tag(x.points, '👀 눈치 안 보임')))::int as t1,
           (count(*) filter (where app.has_tag(x.points, '🪑 1인석 있음')))::int as t2,
           (count(*) filter (where app.has_tag(x.points, '⚡ 빨리 나옴')))::int as t3,
           (count(*) filter (where app.has_tag(x.points, '🤫 조용함')))::int as t4,
           (count(*) filter (where app.has_tag(x.points, '🔌 콘센트')))::int as t5,
           (count(*) filter (where app.has_tag(x.points, '🖥 키오스크')))::int as t6,
           (count(*) filter (where app.has_tag(x.points, '🍚 양 넉넉')))::int as t7,
           (count(*) filter (where app.has_tag(x.points, '😊 사장님 친절')))::int as t8,
           count(distinct x.writer)::int as w
    from app.diary x where x.vis <> 'private' or x.use_stats group by 1
    union all
    select app.current_shop(t.restaurant_id), t.rate_sum, t.rate_count, t.tag_quiet_eye, t.tag_solo_seat, t.tag_fast,
           t.tag_quiet, t.tag_outlet, t.tag_kiosk, t.tag_portion, t.tag_kind, t.writers
    from app.store_totals t
  )
  select one.shop, (select min(s.rid) from app.store_ids s where s.restaurant_id = one.shop),
         round(sum(one.rs) / nullif(sum(one.rc), 0), 1), sum(one.rc)::int,
         jsonb_build_object('눈치 안 보임', sum(one.t1), '1인석 있음', sum(one.t2), '빨리 나옴', sum(one.t3),
           '조용함', sum(one.t4), '콘센트', sum(one.t5), '키오스크', sum(one.t6), '양 넉넉', sum(one.t7), '사장님 친절', sum(one.t8))
  from one
  where one.shop is not null
  group by one.shop
  having sum(one.w) >= greatest(coalesce(p_min, 3), 2)
$$;
comment on function app.store_stats(int) is '가게별 평균 별점·태그 수: 남은 일기 + 탈퇴한 사람의 합계. 3명 이상 쓴 가게만. 숫자만';

-- 6. 혼밥일기 순위(app.diary_rank)는 고치지 않는다: app.diary만 세므로 합계가 들어가지 않는다

-- 7. 부를 수 있는 사람
revoke execute on function app.has_tag(text[], text), app.store_stats(int) from public, anon, authenticated;
grant execute on function app.store_stats(int) to authenticated;
revoke execute on function app.delete_my_account() from public, anon;
grant execute on function app.delete_my_account() to authenticated;
revoke execute on function app.seat_reports(int) from public, anon;
grant execute on function app.seat_reports(int) to authenticated;

commit;


-- ===== 2부 =====
create or replace function private.account_alive() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from auth.users where id = (select auth.uid()))
$$;
revoke execute on function private.account_alive() from public, anon;
grant execute on function private.account_alive() to authenticated, service_role;

alter policy diary_read on app.diary using (
  (select private.account_alive()) and (
    (user_id = (select auth.uid()))
    or ((user_id is not null) and (vis = 'all'))
    or ((user_id is not null) and (vis = 'friends') and exists (select 1 from app.friends f where f.user_id = diary.user_id and f.friend_id = (select auth.uid())))
    or ((user_id is not null) and (vis <> 'private') and (select private.is_admin()))
  )
);

alter policy photos_own_insert on storage.objects with check (
  bucket_id = 'photos'
  and (storage.foldername(name))[1] = ((select auth.uid()))::text
  and name ~ '^[0-9a-f-]{36}/[0-9a-f]{32}\.(jpg|png)$'
  and (select private.account_alive())
);

select cron.schedule('honbap-ai-usage-cleanup', '5 15 * * *',
  $$delete from app.ai_usage where day < (now() at time zone 'Asia/Seoul')::date$$);
