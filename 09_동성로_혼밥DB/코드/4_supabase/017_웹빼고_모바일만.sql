-- 017 웹(혼밥의 발견)을 닫고 모바일(혼밥친구)만 남기기 (2026-12-02 저녁, 재훈 결정)
-- 남기는 것: 로그인(auth), 동의(app.consents)·방침 판, 앱 일기 표(app.diary)·가게 번호(app.store_ids)·탈퇴 합계(app.store_totals),
--           앱 서버 저장소(public.kv)·사진(photos), 이용 기록(app.events, 앱이 보냄), 관리자 명단(private.admins),
--           가게 DB(honbap.*, taste.*)와 매주 갱신. 앱 서버 함수(server_*, retire_diaries, add_store_totals, server_delete_account)
-- 빼는 것: 웹만 쓰던 표 10개와 함수, 웹 일기·웹 이용 기록, 웹 전용 예약 작업 2개
-- 일기 표는 이제 앱 서버(비밀 키)만 읽고 쓴다 (로그인한 사람이 브라우저에서 직접 읽고 쓰는 길을 닫음)

-- 1. 웹 전용 예약 작업 멈춤
select cron.unschedule('honbap-sync-solo-seats');
select cron.unschedule('honbap-ai-usage-cleanup');

-- 2. 웹 데이터
delete from app.diary where source = 'web';
delete from app.events where app = 'web';

-- 3. 앱이 쓰는 함수에서 웹 표 빼기
create or replace function app.cancel_signup()
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare uid uuid := auth.uid();
begin
  if uid is null then return false; end if;
  -- 방금(30분 안) 구글로 생겼고, 동의·일기·관리자 명단 어디에도 없는 빈 계정만 지운다
  if exists (select 1 from app.consents where user_id = uid)
     or exists (select 1 from app.diary where user_id = uid)
     or exists (select 1 from private.admins where user_id = uid)
     or not exists (select 1 from auth.users where id = uid and created_at > now() - interval '30 minutes')
  then
    return false;
  end if;
  delete from auth.users where id = uid;
  return true;
end $$;

create or replace function app.cleanup_orphan_accounts()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare n int;
begin
  with gone as (
    delete from auth.users u
    where u.created_at < now() - interval '1 day'
      and coalesce(u.last_sign_in_at, u.created_at) < now() - interval '1 day'
      and not exists (select 1 from app.consents c where c.user_id = u.id)
      and not exists (select 1 from app.diary d where d.user_id = u.id)
      and not exists (select 1 from private.admins a where a.user_id = u.id)
    returning 1
  )
  select count(*) into n from gone;
  return n;
end $$;

create or replace function app.delete_my_account()
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare v_me uuid := auth.uid();
begin
  if v_me is null then raise exception '로그인이 필요해요'; end if;
  -- 관리자는 탈퇴하지 못한다 (실수 방지). 먼저 관리자 명단(private.admins)에서 빼야 한다
  if exists (select 1 from private.admins a where a.user_id = v_me) then
    raise exception '관리자 계정은 탈퇴할 수 없어요. 팀에 알려 관리자 명단에서 먼저 빼 주세요' using errcode = 'P0001', hint = 'admin';
  end if;
  perform 1 from auth.users u where u.id = v_me for update;
  if not found then return; end if;
  if exists (select 1 from storage.objects o
             where o.owner_id = v_me::text
                or (o.bucket_id = 'photos' and split_part(o.name, '/', 1) = v_me::text)) then
    raise exception '사진을 모두 지운 뒤 다시 탈퇴해 주세요' using errcode = 'P0001', hint = 'photos_left';
  end if;
  perform app.retire_diaries(v_me);      -- 일기는 가게별 합계에 더하고 지운다 (B′+)
  delete from auth.users where id = v_me; -- 동의 기록 등은 함께 지워진다
end $$;

-- 4. 일기 표: 앱 서버(비밀 키)만
drop policy if exists diary_read on app.diary;
drop policy if exists diary_insert on app.diary;
drop policy if exists diary_update on app.diary;
drop policy if exists diary_delete on app.diary;
revoke all on app.diary from anon, authenticated;

-- 5. 웹만 쓰던 함수
drop function if exists app.admin_members();
drop function if exists app.admin_stats();
drop function if exists app.usage_metrics(date, date);
drop function if exists app.visit_counts(uuid[]);
drop function if exists app.diary_rank(integer, integer, integer);
drop function if exists app.store_stats_public();
drop function if exists app.store_stats(integer);
drop function if exists app.sync_solo_seats(integer);
drop function if exists app.seat_reports(integer);
drop function if exists app.consent_ok();
drop function if exists app.use_ai(date, text, integer);

-- 6. 웹만 쓰던 표 (프로필·취향·찜·방문·이웃·공감·공유·댓글·웹 광고·웹 AI 사용량)
drop table if exists app.comments, app.likes, app.shares, app.friends, app.saved, app.visits,
                     app.user_prefs, app.profiles, app.ads, app.ai_usage;
