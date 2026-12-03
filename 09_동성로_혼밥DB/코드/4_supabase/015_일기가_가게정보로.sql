-- 015 혼밥일기 → 가게 정보로 되돌려 넣기 (2026-12-02, 이재훈 결정)
-- 순환: 앱·웹 일기(app.diary) + 탈퇴 합계(app.store_totals)
--        → 1인석: 2명 이상이 '🪑 1인석 있음'을 남긴 가게를 taste.solo_seats에 자동으로 넣음 (매일)
--           → honbap.restaurant_summary.solo_seat = '있음' → 앱·웹 추천이 그 가게를 1인석 있음으로 봄 (점수 규칙은 그대로)
--        → 평균 별점·태그: 3명 이상이 쓴 가게만 웹 가게 정보에 보여 줌 (store_stats_public)
-- 사람이 직접 확인한 1인석 줄(checker가 '혼밥일기 자동'이 아닌 것)은 건드리지 않는다.

create or replace function app.sync_solo_seats(p_min integer default 2) returns integer
language plpgsql security definer set search_path = '' as $f$
declare
  today date := (now() at time zone 'Asia/Seoul')::date;
  auto constant text := '혼밥일기 자동';
  n int := 0;
begin
  create temp table if not exists _rep (restaurant_id text primary key, writers int) on commit drop;
  truncate _rep;
  insert into _rep select r.restaurant_id, r.writers from app.seat_reports(greatest(coalesce(p_min, 2), 2)) r
    where r.restaurant_id is not null;
  -- 기준 아래로 내려간 가게의 자동 줄은 지운다 (일기를 지운 경우)
  delete from taste.solo_seats s where s.checker = auto and not exists (select 1 from _rep r where r.restaurant_id = s.restaurant_id);
  -- 이미 있는 자동 줄은 날짜·사람 수만 고친다
  update taste.solo_seats s set has_solo_seat = true, seen_on = today, note = '혼밥일기 ' || r.writers || '명이 1인석 있음'
    from _rep r where s.checker = auto and s.restaurant_id = r.restaurant_id
      and (s.seen_on is distinct from today or s.note is distinct from '혼밥일기 ' || r.writers || '명이 1인석 있음');
  -- 새 가게는 넣는다
  insert into taste.solo_seats (restaurant_id, has_solo_seat, seen_on, note, checker)
  select r.restaurant_id, true, today, '혼밥일기 ' || r.writers || '명이 1인석 있음', auto
  from _rep r
  where exists (select 1 from honbap.restaurants h where h.restaurant_id = r.restaurant_id)
    and not exists (select 1 from taste.solo_seats s where s.checker = auto and s.restaurant_id = r.restaurant_id);
  select count(*) into n from taste.solo_seats s where s.checker = auto;
  return n;
end $f$;
comment on function app.sync_solo_seats(integer) is '혼밥일기 1인석(2명 이상)을 taste.solo_seats에 자동 반영. 매일 04:15(한국) 예약';
revoke all on function app.sync_solo_seats(integer) from public, anon, authenticated;
grant execute on function app.sync_solo_seats(integer) to service_role;

-- 웹 가게 정보에 보여 줄 평균 별점·태그: 3명 이상이 쓴 가게만 (처리방침 5절 "3명 이상이 쓴 가게에만")
-- 로그인하지 않은 사람도 본다. 사람·날짜·글은 없고 가게별 숫자만.
create or replace function app.store_stats_public()
returns table (restaurant_id text, rid integer, avg_rate numeric, rate_count integer, tags jsonb)
language sql stable security definer set search_path = '' as $f$
  select * from app.store_stats(3)
$f$;
revoke all on function app.store_stats_public() from public;
grant execute on function app.store_stats_public() to anon, authenticated, service_role;

-- 매일 04:15(한국) = 19:15 UTC
select cron.unschedule(jobid) from cron.job where jobname = 'honbap-sync-solo-seats';
select cron.schedule('honbap-sync-solo-seats', '15 19 * * *', $$select app.sync_solo_seats(2)$$);
