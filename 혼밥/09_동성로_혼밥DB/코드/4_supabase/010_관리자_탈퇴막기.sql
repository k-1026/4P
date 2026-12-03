-- 010 관리자는 탈퇴하지 못하게 (2026-12-01, 팀 결정)
-- app.delete_my_account 맨 앞에 관리자 확인을 더한 판. 나머지는 009(B′+)와 같다.
-- 관리자를 그만두는 사람은 private.admins(그리고 앱 서버 ADMIN_EMAILS)에서 먼저 빼면 탈퇴할 수 있다.
-- 시험(12-01): 관리자는 '관리자 계정은 탈퇴할 수 없어요'(hint=admin)로 거절되고 일기 그대로, 일반 계정은 그대로 탈퇴.

create or replace function app.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $f$
declare v_me uuid := auth.uid();
begin
  if v_me is null then raise exception '로그인이 필요해요'; end if;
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
  where d.user_id = v_me and (d.vis <> 'private' or d.use_stats)
  group by d.restaurant_id
  order by d.restaurant_id
  on conflict (restaurant_id) do update set
    rate_sum = t.rate_sum + excluded.rate_sum, rate_count = t.rate_count + excluded.rate_count,
    tag_quiet_eye = t.tag_quiet_eye + excluded.tag_quiet_eye, tag_solo_seat = t.tag_solo_seat + excluded.tag_solo_seat,
    tag_fast = t.tag_fast + excluded.tag_fast, tag_quiet = t.tag_quiet + excluded.tag_quiet,
    tag_outlet = t.tag_outlet + excluded.tag_outlet, tag_kiosk = t.tag_kiosk + excluded.tag_kiosk,
    tag_portion = t.tag_portion + excluded.tag_portion, tag_kind = t.tag_kind + excluded.tag_kind,
    writers = t.writers + excluded.writers, solo_writers = t.solo_writers + excluded.solo_writers;
  delete from app.diary where user_id = v_me;
  delete from app.comments where user_id = v_me;
  delete from app.likes where user_id = v_me;
  delete from app.shares where user_id = v_me;
  delete from app.friends where user_id = v_me or friend_id = v_me;
  delete from auth.users where id = v_me;
end $f$;
comment on function app.delete_my_account() is '탈퇴. 관리자는 거절(hint=admin). 일기를 가게별 합계에 더한 뒤 모두 지움. 사진이 남아 있으면 멈춤(hint=photos_left)';
