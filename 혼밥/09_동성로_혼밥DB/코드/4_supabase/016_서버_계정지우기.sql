-- 016 서버(앱 관리자)가 계정 하나를 탈퇴와 똑같이 지우기 (2026-12-02)
-- 앱 관리자 '계정 지우기'가 웹만 쓰는 사람이나 앱·웹을 같이 쓰는 사람도 끝까지 지울 수 있게 한다.
-- 순서: 앱 서버가 사진(저장함의 <계정>/ 폴더)을 먼저 지운다 → 이 함수가 일기를 가게별 합계에 더하고 지운 뒤 계정을 지운다.
-- 동의·프로필·찜·댓글·공감·이웃 기록은 auth.users를 지우면 함께 지워진다(외래 키 cascade).
-- 관리자 계정은 지우지 않는다. 서버 비밀 키(service_role)만 부를 수 있다.

create or replace function app.server_delete_account(p_user uuid)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_user is null then
    return false;
  end if;
  if exists (select 1 from private.admins a where a.user_id = p_user) then
    raise exception '관리자 계정은 지울 수 없어요' using errcode = 'P0001', hint = 'admin';
  end if;
  perform 1 from auth.users u where u.id = p_user for update;
  if not found then
    return false;
  end if;
  if exists (select 1 from storage.objects o
             where o.owner_id = p_user::text
                or (o.bucket_id = 'photos' and split_part(o.name, '/', 1) = p_user::text)) then
    raise exception '사진을 먼저 지워야 해요' using errcode = 'P0001', hint = 'photos_left';
  end if;
  perform app.retire_diaries(p_user);
  delete from auth.users where id = p_user;
  return true;
end
$$;

revoke all on function app.server_delete_account(uuid) from public, anon, authenticated;
grant execute on function app.server_delete_account(uuid) to service_role;
