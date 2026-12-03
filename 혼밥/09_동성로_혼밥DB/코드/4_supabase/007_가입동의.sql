-- 007 가입 동의 기록 (2026-12-01)
-- 회원가입 때 필수 동의 3개(개인정보 수집·이용, AI 추천에 보내는 내용, 만 14세 이상)를 받은 기록.
-- 웹·모바일이 같은 계정을 쓰므로 한 곳에서 동의하면 다른 곳에서는 다시 묻지 않는다.
-- 방침 판(policy_version)이 바뀌면 화면과 서버가 다시 묻는다.
-- 본인 기록만 읽고 쓸 수 있다. 프로필(app.profiles)은 모두가 읽는 표라서 따로 둔다.
-- 탈퇴(auth.users 삭제)하면 함께 지워진다.

create table if not exists app.consents (
  user_id        uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  policy_version text not null check (char_length(policy_version) between 1 and 40),
  privacy        boolean not null check (privacy),
  ai             boolean not null check (ai),
  age14          boolean not null check (age14),
  source         text not null default 'app' check (source in ('app', 'web')),
  agreed_at      timestamptz not null default now()
);

-- 동의한 시각은 서버 시계로만 남긴다 (화면이 보낸 값은 쓰지 않음)
create or replace function app.consents_stamp() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.agreed_at := now();
  return new;
end $$;
revoke execute on function app.consents_stamp() from public, anon, authenticated;

drop trigger if exists consents_stamp on app.consents;
create trigger consents_stamp before insert or update on app.consents
  for each row execute function app.consents_stamp();

alter table app.consents enable row level security;

drop policy if exists consents_read on app.consents;
drop policy if exists consents_insert on app.consents;
drop policy if exists consents_update on app.consents;
create policy consents_read on app.consents for select to authenticated
  using (user_id = (select auth.uid()));
create policy consents_insert on app.consents for insert to authenticated
  with check (user_id = (select auth.uid()));
create policy consents_update on app.consents for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

revoke all on app.consents from anon;
grant select, insert, update on app.consents to authenticated;
grant all on app.consents to service_role;

-- 가입 동의 화면에서 '취소'를 누르면 부른다.
-- 방금(30분 안) 구글로 생겼고, 동의·프로필·기록·관리자 명단 어디에도 없는 빈 계정만 지운다.
-- 예전부터 쓰던 계정(관리자 화면에서 쓰던 계정, 방침 판이 바뀐 기존 회원)은 지우지 않고 false를 돌려준다.
create or replace function app.cancel_signup() returns boolean
language plpgsql security definer set search_path = '' as $$
declare uid uuid := auth.uid();
begin
  if uid is null then return false; end if;
  if exists (select 1 from app.consents where user_id = uid)
     or exists (select 1 from app.profiles where user_id = uid)
     or exists (select 1 from app.user_prefs where user_id = uid)
     or exists (select 1 from app.diary where user_id = uid)
     or exists (select 1 from app.saved where user_id = uid)
     or exists (select 1 from app.visits where user_id = uid)
     or exists (select 1 from private.admins where user_id = uid)
     or not exists (select 1 from auth.users where id = uid and created_at > now() - interval '30 minutes')
  then
    return false;
  end if;
  delete from auth.users where id = uid;
  return true;
end $$;
revoke execute on function app.cancel_signup() from public, anon;
grant execute on function app.cancel_signup() to authenticated;
grant execute on function app.cancel_signup() to service_role;
-- 시험(12-01): 2시간 된 계정·동의한 계정은 안 지움, 방금 만든 빈 계정만 지움, 로그인 안 한 사람은 못 부름

-- 동의 창을 그냥 닫거나 앱을 꺼서 남은 빈 계정을 매일 정리한다.
-- 만든 지 하루가 지났고, 하루 동안 로그인도 없고, 동의·프로필·취향·일기·찜·방문·관리자 명단 어디에도 없는 계정만.
-- 화면에서는 부를 수 없고 예약 작업만 부른다. 매일 새벽 4시(한국 시각).
create or replace function app.cleanup_orphan_accounts() returns integer
language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  with gone as (
    delete from auth.users u
    where u.created_at < now() - interval '1 day'
      and coalesce(u.last_sign_in_at, u.created_at) < now() - interval '1 day'
      and not exists (select 1 from app.consents c where c.user_id = u.id)
      and not exists (select 1 from app.profiles p where p.user_id = u.id)
      and not exists (select 1 from app.user_prefs x where x.user_id = u.id)
      and not exists (select 1 from app.diary d where d.user_id = u.id)
      and not exists (select 1 from app.saved s where s.user_id = u.id)
      and not exists (select 1 from app.visits v where v.user_id = u.id)
      and not exists (select 1 from private.admins a where a.user_id = u.id)
    returning 1
  )
  select count(*) into n from gone;
  return n;
end $$;
revoke execute on function app.cleanup_orphan_accounts() from public, anon, authenticated;
grant execute on function app.cleanup_orphan_accounts() to service_role;
select cron.schedule('honbap-orphan-accounts', '0 19 * * *', $$select app.cleanup_orphan_accounts()$$);
-- 시험(12-01): 사흘 된 빈 계정만 지움. 2시간 된 계정·동의한 계정·최근 로그인한 계정·실제 계정은 남음. 사용자는 못 부름
