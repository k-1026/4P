-- 012 이용 통계 전체 한도 (2026-12-01, 이찬영 S4)
-- 전에는 방문자 번호 하나에 1시간 600개만 막았다. 번호는 화면이 만드니 바꿔 가며 부르면 끝없이 쌓을 수 있었다.
-- 이제 모두 합쳐 1분 300개, 하루 100,000개를 넘으면 받지 않는다 (지금 쓰임의 수백 배. 하루 꽉 차도 약 20MB).
-- 나머지는 008과 같다.

create or replace function app.track(p_events jsonb) returns integer
language plpgsql security definer set search_path = '' as $f$
declare
  e jsonb; v text; n int := 0; recent int; room int;
begin
  if jsonb_typeof(p_events) <> 'array' or jsonb_array_length(p_events) > 30 then
    return 0;
  end if;
  v := p_events -> 0 ->> 'visitor';
  if v is null or v !~ '^[a-f0-9]{16,32}$' then
    return 0;
  end if;
  room := least(300 - (select count(*) from app.events where at > now() - interval '1 minute'),
                100000 - (select count(*) from app.events where at > now() - interval '1 day'));
  if room <= 0 then
    return 0;
  end if;
  select count(*) into recent from app.events where visitor = v and at > now() - interval '1 hour';
  for e in select * from jsonb_array_elements(p_events) loop
    exit when recent + n >= 600 or n >= room;
    continue when e ->> 'visitor' is distinct from v;
    begin
      insert into app.events (app, visitor, session, name, rid, ctx, ref, utm_source, utm_medium, utm_campaign)
      values (e ->> 'app', v, e ->> 'session', e ->> 'name',
              case when (e ->> 'rid') ~ '^[0-9]{1,7}$' then (e ->> 'rid')::int end,
              left(e ->> 'ctx', 20), left(lower(e ->> 'ref'), 60),
              left(e ->> 'utm_source', 40), left(e ->> 'utm_medium', 40), left(e ->> 'utm_campaign', 60));
      n := n + 1;
    exception when others then
      null;
    end;
  end loop;
  return n;
end $f$;
comment on function app.track(jsonb) is '이용 통계 받기. 방문자당 1시간 600개, 전체 1분 300개·하루 100,000개까지';
