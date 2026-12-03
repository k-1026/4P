-- 011 개인정보처리방침 판을 Supabase 한 곳에 (2026-12-01, 수정할것 02)
-- 전에는 앱 서버(auth.py POLICY_VERSION)와 웹(index.html POLICY)에 판이 따로 적혀 있어, 한 곳만 바꾸면 앱·웹이 서로 다르게 동의를 받았다.
-- 이제 판은 honbap.settings 의 policy_version 한 줄뿐이다. 앱 서버와 웹은 이 값을 읽는다.
--
-- 판을 바꾸는 날 (순서 중요):
--   1. 앱·웹 privacy.html 두 곳을 고쳐 배포한다 (시행일 = 새 판 날짜)
--   2. 아래 한 줄만 실행한다. 그 순간부터 모두 다음 로그인 때 다시 동의한다
--      update honbap.settings set value = '2026-12-0X' where name = 'policy_version';
--
-- 옛 화면이 옛 판으로 동의를 저장하려 하면 거절한다(hint=policy_changed). 새로 고치면 새 판으로 다시 동의한다.

insert into honbap.settings (name, value)
select 'policy_version', '2026-12-01'
where not exists (select 1 from honbap.settings where name = 'policy_version');

create or replace function app.policy_version() returns text
language sql stable security definer set search_path = '' as $f$
  select s.value from honbap.settings s where s.name = 'policy_version' limit 1
$f$;
comment on function app.policy_version() is '지금 개인정보처리방침 판 (honbap.settings policy_version). 누구나 읽음';
revoke all on function app.policy_version() from public;
grant execute on function app.policy_version() to anon, authenticated, service_role;

create or replace function app.consent_ok() returns boolean
language sql stable security definer set search_path = '' as $f$
  select exists (select 1 from app.consents c
                 where c.user_id = (select auth.uid()) and c.policy_version = app.policy_version())
$f$;
comment on function app.consent_ok() is '로그인한 내가 지금 판에 동의했는지';
revoke all on function app.consent_ok() from public;
grant execute on function app.consent_ok() to authenticated, service_role;

create or replace function app.consents_stamp() returns trigger
language plpgsql set search_path = '' as $f$
begin
  if new.policy_version is distinct from app.policy_version() then
    raise exception '개인정보처리방침이 바뀌었어요. 새로 고친 뒤 다시 동의해 주세요'
      using errcode = 'P0001', hint = 'policy_changed';
  end if;
  new.agreed_at := now();
  return new;
end $f$;
comment on function app.consents_stamp() is '동의 저장: 지금 판이 아니면 거절(hint=policy_changed), 동의 시각은 서버 시각';
