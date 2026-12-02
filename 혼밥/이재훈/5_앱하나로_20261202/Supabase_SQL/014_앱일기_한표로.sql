-- 014 앱 일기와 웹 일기를 app.diary 한 표로 (2026-12-02)
-- 앱 서버(혼밥친구, 비밀 키 = service_role)가 일기를 kv 대신 app.diary에 읽고 쓴다. 웹은 지금처럼 공개 키로 자기 일기만.
-- 지금 돌고 있는 앱·웹에는 영향이 없다: 새 칸은 기본값이 있고, 새 함수는 비밀 키로만 부를 수 있다.

-- 1. 앱 일기에만 있는 값
alter table app.diary add column if not exists app_mod bigint;                          -- 앱이 마지막으로 고친 시각(ms). 두 기기 합치기에 씀
alter table app.diary add column if not exists store_ok boolean not null default false; -- 이 사진을 가게 사진으로 써도 된다는 동의

-- 2. 사진 주소 검사: 앱 서버(service_role)가 쓰는 앱 일기는 앱 모양 주소도 받는다
--    앱 모양: 공개 사진 photos/<32자>.jpg|png, 나만 보기 사진 private:<32자>.jpg|png
--    웹(공개 키)은 지금처럼 photos/<내 번호>/<32자> 만
create or replace function app.diary_guard() returns trigger
language plpgsql set search_path = '' as $f$
declare
  folder text;
  app_photo constant text := '^(https://<프로젝트>\.supabase\.co/storage/v1/object/public/photos/|private:)[0-9a-f]{32}\.(jpg|png)$';
begin
  if tg_op = 'INSERT' then
    if new.user_id is null then
      raise exception '로그인한 사람만 일기를 쓸 수 있어요';
    end if;
    new.writer := new.user_id;
  else
    if new.writer is distinct from old.writer or new.client_id is distinct from old.client_id then
      raise exception '쓴 사람·일기 번호는 바꿀 수 없어요';
    end if;
    if old.user_id is not null and new.user_id is null then
      new.body := null;
      new.photos := '{}';
      new.spent := null;
    elsif new.user_id is distinct from old.user_id then
      raise exception '쓴 사람은 바꿀 수 없어요';
    end if;
  end if;
  if new.source = 'app' and (select auth.role()) = 'service_role' then
    if exists (select 1 from unnest(new.photos) u where u !~ app_photo) then
      raise exception '사진 주소가 맞지 않아요 (앱)';
    end if;
  else
    folder := 'https://<프로젝트>.supabase.co/storage/v1/object/public/photos/' || new.writer::text || '/';
    if exists (select 1 from unnest(new.photos) u
               where left(u, length(folder)) <> folder or substr(u, length(folder) + 1) !~ '^[0-9a-f]{32}\.(jpg|png)$') then
      raise exception '사진 주소가 맞지 않아요';
    end if;
  end if;
  new.updated_at := now();
  return new;
end $f$;

-- 3. 앱 서버가 앱 계정(이메일 해시)과 Supabase 계정을 짝짓는 목록
create or replace function app.server_users() returns table (user_id uuid, email text)
language sql stable security definer set search_path = '' as $f$
  select u.id, lower(u.email) from auth.users u where u.email is not null
$f$;

-- 4. 앱 탈퇴: 일기의 별점·태그를 가게별 합계에 더한 뒤 일기만 지운다 (계정은 화면이 delete_my_account로 지움)
--    규칙은 delete_my_account와 같다: 모두·이웃 공개 + 모아 쓴다는 안내를 본 뒤 쓴 나만 보기
create or replace function app.retire_diaries(p_user uuid) returns integer
language plpgsql security definer set search_path = '' as $f$
declare n int;
begin
  perform 1 from app.diary d where d.user_id = p_user order by d.diary_id for update;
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
  where d.user_id = p_user and (d.vis <> 'private' or d.use_stats)
  group by d.restaurant_id
  order by d.restaurant_id
  on conflict (restaurant_id) do update set
    rate_sum = t.rate_sum + excluded.rate_sum, rate_count = t.rate_count + excluded.rate_count,
    tag_quiet_eye = t.tag_quiet_eye + excluded.tag_quiet_eye, tag_solo_seat = t.tag_solo_seat + excluded.tag_solo_seat,
    tag_fast = t.tag_fast + excluded.tag_fast, tag_quiet = t.tag_quiet + excluded.tag_quiet,
    tag_outlet = t.tag_outlet + excluded.tag_outlet, tag_kiosk = t.tag_kiosk + excluded.tag_kiosk,
    tag_portion = t.tag_portion + excluded.tag_portion, tag_kind = t.tag_kind + excluded.tag_kind,
    writers = t.writers + excluded.writers, solo_writers = t.solo_writers + excluded.solo_writers;
  delete from app.diary where user_id = p_user;
  get diagnostics n = row_count;
  return n;
end $f$;

-- 5. 앱이 가게 평균 별점·태그 수·1인석에 더해 쓸 숫자: 웹에서 쓴 일기 + 탈퇴 합계 (앱에서 쓴 일기는 앱이 직접 센다)
--    {rid: {"n", "sum", "tags": {태그: 수}, "seat": 0|1}}  사람·날짜·글 없음
create or replace function app.server_extra_stats() returns jsonb
language sql stable security definer set search_path = '' as $f$
  with labels(label, col) as (values
    ('👀 눈치 안 보임', 1), ('🪑 1인석 있음', 2), ('⚡ 빨리 나옴', 3), ('🤫 조용함', 4),
    ('🔌 콘센트', 5), ('🖥 키오스크', 6), ('🍚 양 넉넉', 7), ('😊 사장님 친절', 8)),
  web as (
    select d.restaurant_id, coalesce(sum(d.rate), 0) s, count(d.rate) n,
           array[count(*) filter (where app.has_tag(d.points, '👀 눈치 안 보임')),
                 count(*) filter (where app.has_tag(d.points, '🪑 1인석 있음')),
                 count(*) filter (where app.has_tag(d.points, '⚡ 빨리 나옴')),
                 count(*) filter (where app.has_tag(d.points, '🤫 조용함')),
                 count(*) filter (where app.has_tag(d.points, '🔌 콘센트')),
                 count(*) filter (where app.has_tag(d.points, '🖥 키오스크')),
                 count(*) filter (where app.has_tag(d.points, '🍚 양 넉넉')),
                 count(*) filter (where app.has_tag(d.points, '😊 사장님 친절'))]::bigint[] tags
    from app.diary d
    where d.source = 'web' and (d.vis <> 'private' or d.use_stats)
    group by d.restaurant_id
    union all
    select t.restaurant_id, t.rate_sum, t.rate_count,
           array[t.tag_quiet_eye, t.tag_solo_seat, t.tag_fast, t.tag_quiet, t.tag_outlet, t.tag_kiosk, t.tag_portion, t.tag_kind]::bigint[]
    from app.store_totals t),
  per as (
    select w.restaurant_id, sum(w.s) s, sum(w.n) n,
           array[sum(w.tags[1]), sum(w.tags[2]), sum(w.tags[3]), sum(w.tags[4]),
                 sum(w.tags[5]), sum(w.tags[6]), sum(w.tags[7]), sum(w.tags[8])] tags
    from web w group by w.restaurant_id)
  select coalesce(jsonb_object_agg(i.rid::text, jsonb_build_object(
           'n', p.n, 'sum', p.s,
           'tags', (select coalesce(jsonb_object_agg(l.label, p.tags[l.col]) filter (where p.tags[l.col] > 0), '{}'::jsonb) from labels l),
           'seat', case when p.tags[2] > 0 then 1 else 0 end)), '{}'::jsonb)
  from per p join app.store_ids i on i.restaurant_id = p.restaurant_id
$f$;

-- 6. 앱 서버의 예전 탈퇴 합계(kv gtotals)를 store_totals로 옮길 때 쓴다 (한 번)
--    p_rows: {rid: {"n", "sum", "tags": {태그: 수}, "writers", "seat"}}
create or replace function app.add_store_totals(p_rows jsonb) returns integer
language plpgsql security definer set search_path = '' as $f$
declare n int;
begin
  insert into app.store_totals as t
    (restaurant_id, rate_sum, rate_count, tag_quiet_eye, tag_solo_seat, tag_fast, tag_quiet,
     tag_outlet, tag_kiosk, tag_portion, tag_kind, writers, solo_writers)
  select i.restaurant_id, coalesce((r.v->>'sum')::int, 0), coalesce((r.v->>'n')::int, 0),
         coalesce((r.v->'tags'->>'👀 눈치 안 보임')::int, 0), coalesce((r.v->'tags'->>'🪑 1인석 있음')::int, 0),
         coalesce((r.v->'tags'->>'⚡ 빨리 나옴')::int, 0), coalesce((r.v->'tags'->>'🤫 조용함')::int, 0),
         coalesce((r.v->'tags'->>'🔌 콘센트')::int, 0), coalesce((r.v->'tags'->>'🖥 키오스크')::int, 0),
         coalesce((r.v->'tags'->>'🍚 양 넉넉')::int, 0), coalesce((r.v->'tags'->>'😊 사장님 친절')::int, 0),
         coalesce((r.v->>'writers')::int, 0), coalesce((r.v->>'seat')::int, 0)
  from jsonb_each(p_rows) r(k, v) join app.store_ids i on i.rid = r.k::int
  on conflict (restaurant_id) do update set
    rate_sum = t.rate_sum + excluded.rate_sum, rate_count = t.rate_count + excluded.rate_count,
    tag_quiet_eye = t.tag_quiet_eye + excluded.tag_quiet_eye, tag_solo_seat = t.tag_solo_seat + excluded.tag_solo_seat,
    tag_fast = t.tag_fast + excluded.tag_fast, tag_quiet = t.tag_quiet + excluded.tag_quiet,
    tag_outlet = t.tag_outlet + excluded.tag_outlet, tag_kiosk = t.tag_kiosk + excluded.tag_kiosk,
    tag_portion = t.tag_portion + excluded.tag_portion, tag_kind = t.tag_kind + excluded.tag_kind,
    writers = t.writers + excluded.writers, solo_writers = t.solo_writers + excluded.solo_writers;
  get diagnostics n = row_count;
  return n;
end $f$;

-- 3~6은 앱 서버(비밀 키)만 부른다
revoke all on function app.server_users() from public, anon, authenticated;
revoke all on function app.retire_diaries(uuid) from public, anon, authenticated;
revoke all on function app.server_extra_stats() from public, anon, authenticated;
revoke all on function app.add_store_totals(jsonb) from public, anon, authenticated;
grant execute on function app.server_users() to service_role;
grant execute on function app.retire_diaries(uuid) to service_role;
grant execute on function app.server_extra_stats() to service_role;
grant execute on function app.add_store_totals(jsonb) to service_role;
