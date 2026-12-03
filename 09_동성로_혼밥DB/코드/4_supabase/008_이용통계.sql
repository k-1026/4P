-- 008 이용 통계 (2026-12-01)
-- 앱·웹 화면이 보내는 이용 기록을 모아 네 가지 숫자를 Supabase 안에서 계산한다.
--   1) 추천 → 길찾기 전환율   2) 광고 노출 대비 클릭률   3) 유입 경로   4) 재방문
-- 개인 정보는 남기지 않는다: 계정·이메일·이름·위치·검색어를 받지 않는다.
-- 사람 구분은 브라우저에 둔 무작위 번호(visitor)와 탭 하나의 무작위 번호(session)뿐이다.
-- 화면은 app.track만 부를 수 있고, 표를 직접 읽거나 쓰지 못한다. 숫자는 관리자만 본다.
-- 400일이 지난 기록은 매일 지운다.

create table if not exists app.events (
  event_id     bigint generated always as identity primary key,
  at           timestamptz not null default now(),
  app          text not null check (app in ('app', 'web')),
  visitor      text not null check (visitor ~ '^[a-f0-9]{16,32}$'),
  session      text not null check (session ~ '^[a-f0-9]{8,32}$'),
  name         text not null check (name in ('visit', 'reco_shown', 'store_view', 'route_click', 'save', 'ad_view', 'ad_click')),
  rid          integer check (rid between 1 and 1000000),
  ctx          text check (char_length(ctx) <= 20),          -- 어디서: reco·map·list·hall·diary·banner 등
  ref          text check (char_length(ref) <= 60),          -- 들어온 사이트 주소의 호스트만 (예: instagram.com)
  utm_source   text check (char_length(utm_source) <= 40),
  utm_medium   text check (char_length(utm_medium) <= 40),
  utm_campaign text check (char_length(utm_campaign) <= 60)
);
create index if not exists events_at on app.events (at);
create index if not exists events_name_at on app.events (name, at);
create index if not exists events_visitor_at on app.events (visitor, at);
create index if not exists events_session on app.events (session, at);

alter table app.events enable row level security;   -- 규칙이 없으므로 화면에서는 읽기·쓰기 모두 막힘
revoke all on app.events from anon, authenticated;
grant all on app.events to service_role;

-- 화면이 기록을 보낸다. 한 번에 30개까지, 한 사람이 한 시간에 600개까지. 틀린 줄은 버린다.
create or replace function app.track(p_events jsonb) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  e jsonb; v text; n int := 0; recent int;
begin
  if jsonb_typeof(p_events) <> 'array' or jsonb_array_length(p_events) > 30 then
    return 0;
  end if;
  v := p_events -> 0 ->> 'visitor';
  if v is null or v !~ '^[a-f0-9]{16,32}$' then
    return 0;
  end if;
  select count(*) into recent from app.events where visitor = v and at > now() - interval '1 hour';
  for e in select * from jsonb_array_elements(p_events) loop
    exit when recent + n >= 600;
    continue when e ->> 'visitor' is distinct from v;
    begin
      insert into app.events (app, visitor, session, name, rid, ctx, ref, utm_source, utm_medium, utm_campaign)
      values (e ->> 'app', v, e ->> 'session', e ->> 'name',
              case when (e ->> 'rid') ~ '^[0-9]{1,7}$' then (e ->> 'rid')::int end,
              left(e ->> 'ctx', 20), left(lower(e ->> 'ref'), 60),
              left(e ->> 'utm_source', 40), left(e ->> 'utm_medium', 40), left(e ->> 'utm_campaign', 60));
      n := n + 1;
    exception when others then
      null;   -- 틀린 줄은 버리고 다음 줄로
    end;
  end loop;
  return n;
end $$;
revoke execute on function app.track(jsonb) from public;
grant execute on function app.track(jsonb) to anon, authenticated, service_role;

-- 네 가지 숫자. 관리자(또는 SQL Editor)만 부를 수 있다.
--   select app.usage_metrics();                         -- 최근 30일
--   select app.usage_metrics('2026-12-01', '2026-12-31');
create or replace function app.usage_metrics(p_from date default current_date - 30, p_to date default current_date)
returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  t0 timestamptz := (p_from::timestamp at time zone 'Asia/Seoul');
  t1 timestamptz := ((p_to + 1)::timestamp at time zone 'Asia/Seoul');
  result jsonb;
begin
  if auth.uid() is not null and not (select private.is_admin()) then
    raise exception '관리자만 볼 수 있어요';
  end if;

  with ev as (
    select * from app.events where at >= t0 and at < t1
  ),
  -- 1) 추천 → 길찾기: 추천을 본 탭(session) 중, 그 뒤에 길찾기를 누른 탭
  reco as (
    select session, app, min(at) first_reco from ev where name = 'reco_shown' group by session, app
  ),
  reco_conv as (
    select r.app, count(*) sessions,
           count(*) filter (where exists (select 1 from ev x where x.session = r.session and x.name = 'route_click' and x.at >= r.first_reco)) converted
    from reco r group by r.app
  ),
  -- 가게를 연 탭 중 길찾기를 누른 탭 (추천과 상관없이)
  view_conv as (
    select app, count(distinct session) sessions,
           count(distinct session) filter (where session in (select session from ev where name = 'route_click')) converted
    from ev where name = 'store_view' group by app
  ),
  -- 2) 광고: 가게별 노출·클릭
  ads as (
    select rid, count(*) filter (where name = 'ad_view') views, count(*) filter (where name = 'ad_click') clicks
    from ev where name in ('ad_view', 'ad_click') and rid is not null group by rid
  ),
  -- 3) 유입 경로: 탭이 처음 열릴 때(visit)의 utm_source, 없으면 들어온 사이트, 없으면 direct
  entry as (
    select distinct on (session) session, visitor, coalesce(nullif(utm_source, ''), nullif(ref, ''), 'direct') source
    from ev where name = 'visit' order by session, at
  ),
  sources as (
    select source, count(distinct visitor) visitors, count(*) sessions,
           count(*) filter (where session in (select session from ev where name = 'route_click')) route_sessions
    from entry group by source
  ),
  -- 4) 재방문: 기간 안에 들어온 날이 며칠인지 (한국 날짜 기준)
  days as (
    select visitor, count(distinct (at at time zone 'Asia/Seoul')::date) d from ev where name = 'visit' group by visitor
  ),
  top_stores as (
    select rid, count(*) filter (where name = 'route_click') routes, count(*) filter (where name = 'save') saves,
           count(*) filter (where name = 'store_view') views
    from ev where rid is not null and name in ('route_click', 'save', 'store_view') group by rid
  )
  select jsonb_build_object(
    'from', p_from, 'to', p_to,
    'visitors', (select count(distinct visitor) from ev where name = 'visit'),
    'sessions', (select count(distinct session) from ev),
    'reco_to_route', (select coalesce(jsonb_agg(jsonb_build_object('app', app, 'sessions', sessions, 'converted', converted,
                        'rate', round(converted::numeric / nullif(sessions, 0), 4))), '[]') from reco_conv),
    'view_to_route', (select coalesce(jsonb_agg(jsonb_build_object('app', app, 'sessions', sessions, 'converted', converted,
                        'rate', round(converted::numeric / nullif(sessions, 0), 4))), '[]') from view_conv),
    'ads_total', (select jsonb_build_object('views', coalesce(sum(views), 0), 'clicks', coalesce(sum(clicks), 0),
                        'ctr', round(sum(clicks)::numeric / nullif(sum(views), 0), 4)) from ads),
    'ads_by_store', (select coalesce(jsonb_agg(jsonb_build_object('rid', rid, 'views', views, 'clicks', clicks,
                        'ctr', round(clicks::numeric / nullif(views, 0), 4)) order by views desc), '[]') from ads),
    'sources', (select coalesce(jsonb_agg(jsonb_build_object('source', source, 'visitors', visitors, 'sessions', sessions,
                        'route_rate', round(route_sessions::numeric / nullif(sessions, 0), 4)) order by visitors desc), '[]') from sources),
    'revisit', (select jsonb_build_object('visitors', count(*), 'came_2plus_days', count(*) filter (where d >= 2),
                        'revisit_rate', round((count(*) filter (where d >= 2))::numeric / nullif(count(*), 0), 4),
                        'avg_days', round(avg(d), 2),
                        'per_year_estimate', round(avg(d) * 365.0 / greatest(p_to - p_from + 1, 1), 1)) from days),
    'top_stores', (select coalesce(jsonb_agg(jsonb_build_object('rid', rid, 'routes', routes, 'saves', saves, 'views', views)
                        order by routes desc, saves desc), '[]') from (select * from top_stores order by routes desc, saves desc limit 20) t)
  ) into result;
  return result;
end $$;
revoke execute on function app.usage_metrics(date, date) from public, anon;
grant execute on function app.usage_metrics(date, date) to authenticated, service_role;

-- 400일이 지난 기록은 매일 새벽 3시 30분(한국 시각)에 지운다
select cron.schedule('honbap-events-cleanup', '30 18 * * *',
  $$delete from app.events where at < now() - interval '400 days'$$);
