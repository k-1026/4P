-- 관리자 웹이 쓸 권한 (2026-11-30). 001·002 다음에 적용한다.
-- 원칙: 웹에는 공개 키(publishable)만 넣는다. 관리자는 Supabase Auth로 로그인하고,
--       private.admins 명단에 있는 사람만 아래 표를 고칠 수 있다(RLS). 비밀 키(secret)는 웹에 절대 넣지 않는다.
-- 모바일(사용자용)은 지금처럼 읽기만: 바뀌는 것 없음.

-- 1. 관리자 명단 (API로 열리지 않는 private 구역)
create schema if not exists private;
comment on schema private is '앱에 열지 않는 안쪽 구역: 관리자 명단 등';

create table if not exists private.admins (
  user_id  uuid primary key references auth.users (id) on delete cascade,
  email    text not null,
  note     text,
  added_at timestamptz not null default now()
);
comment on table private.admins is '관리자 명단: 여기 있는 Supabase 로그인 계정만 혼밥 DB를 고칠 수 있다. 추가·삭제는 대시보드(SQL)에서';
alter table private.admins enable row level security;   -- 정책 없음: 웹에서는 아무도 읽거나 고칠 수 없음

create or replace function private.is_admin()
returns boolean
language sql stable security definer set search_path = ''
as $$
  select exists (select 1 from private.admins a where a.user_id = (select auth.uid()));
$$;
comment on function private.is_admin() is '지금 로그인한 사람이 관리자 명단에 있는지';
revoke all on function private.is_admin() from public, anon;
grant usage on schema private to authenticated;
grant execute on function private.is_admin() to authenticated;

-- 2. 관리자에게 줄 표 권한 (실제로 되는지는 아래 RLS가 정함: 관리자만)
grant insert, update, delete on honbap.restaurants, honbap.evidence, honbap.main_menus, honbap.search_log to authenticated;
grant select, update on honbap.check_queue to authenticated;
grant select on honbap.weekly_runs, honbap.closed_log, honbap.recheck_targets, honbap.recheck_log to authenticated;
grant insert, update, delete on taste.solo_seats to authenticated;
grant usage, select on all sequences in schema honbap to authenticated;
grant usage, select on all sequences in schema taste to authenticated;

-- 3. 관리자만 쓰기 (읽기 정책은 001에 있음: 가게·근거·메뉴·1인석은 누구나 읽기)
--    넣기·고치기·지우기를 따로 둔다('for all'로 하면 읽기 정책과 겹쳐 느려진다는 Supabase 경고가 남)
do $$
declare t text[];
begin
  foreach t slice 1 in array array[
    ['honbap','restaurants'],['honbap','evidence'],['honbap','main_menus'],['honbap','search_log'],['taste','solo_seats']]
  loop
    execute format('create policy %I on %I.%I for insert to authenticated with check ((select private.is_admin()))', t[2] || '_admin_insert', t[1], t[2]);
    execute format('create policy %I on %I.%I for update to authenticated using ((select private.is_admin())) with check ((select private.is_admin()))', t[2] || '_admin_update', t[1], t[2]);
    execute format('create policy %I on %I.%I for delete to authenticated using ((select private.is_admin()))', t[2] || '_admin_delete', t[1], t[2]);
  end loop;
end $$;

-- 확인 대기: 관리자만 보고, 결과(status·result·note)를 적을 수 있음. 새로 쌓기·지우기는 매주 갱신만
create policy check_queue_admin_read on honbap.check_queue for select to authenticated using ((select private.is_admin()));
create policy check_queue_admin_update on honbap.check_queue for update to authenticated
  using ((select private.is_admin())) with check ((select private.is_admin()));

-- 매주 갱신 기록·폐업 기록·후기 다시 보기: 관리자만 보기
create policy weekly_runs_admin_read on honbap.weekly_runs for select to authenticated using ((select private.is_admin()));
create policy closed_log_admin_read on honbap.closed_log for select to authenticated using ((select private.is_admin()));
create policy recheck_targets_admin_read on honbap.recheck_targets for select to authenticated using ((select private.is_admin()));
create policy recheck_log_admin_read on honbap.recheck_log for select to authenticated using ((select private.is_admin()));
