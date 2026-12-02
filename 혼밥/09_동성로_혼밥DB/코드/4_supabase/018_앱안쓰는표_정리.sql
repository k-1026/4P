-- 018 앱이 이제 쓰지 않는 것 정리 (2026-12-02 저녁, 재훈 결정)
-- 효민 PR #12로 앱 일기는 다시 kv(public.kv)에만 둔다. 그래서 일기 표 쪽(014·015·016)과 웹이 쓰던 사진 폴더 규칙이 필요 없어졌다.
-- 남기는 것: 로그인(auth), 동의(app.consents)·방침 판, 이용 기록(app.events·track), 앱 저장소(public.kv)·사진(photos),
--           관리자 명단(private.admins, is_admin), 가게 DB(honbap.*, taste.*)와 매주 갱신
-- 빼는 것: app.diary·app.store_ids·app.store_totals와 그 함수·트리거, 웹 사진 폴더 규칙(storage photos_own_*)

-- 1. 앱이 부르는 함수에서 일기 표를 뺀다
create or replace function app.cancel_signup()
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare uid uuid := auth.uid();
begin
  if uid is null then return false; end if;
  -- 방금(30분 안) 구글로 생겼고, 동의·관리자 명단 어디에도 없는 빈 계정만 지운다
  if exists (select 1 from app.consents where user_id = uid)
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
  -- 앱 일기·사진은 앱 서버가 먼저 지운다(kv). 여기서는 계정을 지우고, 동의 기록은 함께 지워진다
  delete from auth.users where id = v_me;
end $$;

-- 2. 일기 표 쪽
drop trigger if exists restaurants_store_id on honbap.restaurants;
drop function if exists app.server_delete_account(uuid);
drop function if exists app.retire_diaries(uuid);
drop function if exists app.add_store_totals(jsonb);
drop function if exists app.server_extra_stats();
drop function if exists app.server_users();
drop table if exists app.diary, app.store_totals, app.store_ids;
drop function if exists app.diary_guard();
drop function if exists app.assign_store_id();
drop function if exists app.has_tag(text[], text);
drop function if exists app.current_shop(text);
drop function if exists app.short_items(text[], integer);

-- 3. 웹이 쓰던 사진 폴더 규칙 (앱은 서버 비밀 키로 사진을 올리고 지운다)
drop policy if exists photos_own_insert on storage.objects;
drop policy if exists photos_own_read on storage.objects;
drop policy if exists photos_own_delete on storage.objects;
drop function if exists private.account_alive();
