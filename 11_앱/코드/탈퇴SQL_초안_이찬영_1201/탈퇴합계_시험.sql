-- 탈퇴합계_초안.sql의 시험. 아직 실행하지 않았다. 초안을 적용한 시험용 DB에서만 돌린다. 끝에서 모두 되돌린다(rollback).
-- 하나라도 틀리면 오류가 나고, 다 맞으면 '모두 통과'가 나온다. 파일이나 편집기에서 한 번에 실행한다.
begin;
set local plpgsql.check_asserts = on;
do $$
declare
  a uuid := gen_random_uuid(); b uuid := gen_random_uuid(); c uuid := gen_random_uuid();
  s text := 'TESTSHOP0001'; s2 text := 'TESTSHOP0002';
  da uuid; db uuid; n int; ok boolean; t app.store_totals; st record; before record; rk0 int; rk1 int;
begin
  insert into auth.users (id, email) values (a, 'a@example.invalid'), (b, 'b@example.invalid'), (c, 'c@example.invalid');
  insert into honbap.restaurants (restaurant_id, name, gu, road_address, lat, lng, first_added, last_checked)
  values (s, '시험1', '중구', '시험', 35.869, 128.595, current_date, current_date),
         (s2, '시험2', '중구', '시험', 35.869, 128.595, current_date, current_date);
  insert into app.profiles (user_id, nick) values (a, '가'), (b, '나'), (c, '다') on conflict do nothing;
  insert into app.diary (user_id, client_id, source, restaurant_id, rate, points, vis, use_stats) values
    (a, 't-1', 'web', s, 5, array['🪑 1인석 있음', '🤫 조용함'], 'all', false),
    (a, 't-2', 'web', s, 3, array['🪑 1인석 있음'], 'private', true),
    (a, 't-3', 'web', s2, null, array['안 조용함', '조용함'], 'friends', false),
    (a, 't-4', 'app', s, 1, array['🪑 1인석 있음', '🍚 양 넉넉'], 'private', false),   -- 동의하지 않음: 어디에도 세지 않음
    (b, 't-1', 'app', s, 4, array['🔌 콘센트'], 'all', false),
    (c, 't-1', 'app', s, 2, array['👀 눈치 안 보임', '⚡ 빨리 나옴', '🖥 키오스크', '🍚 양 넉넉', '😊 사장님 친절'], 'private', true);
  select diary_id into da from app.diary where user_id = a and client_id = 't-1';
  select diary_id into db from app.diary where user_id = b;
  insert into app.comments (diary_id, user_id, body) values (da, b, '남이 단 댓글'), (db, a, '내가 단 댓글'), (db, c, '남을 댓글');
  insert into app.likes (diary_id, user_id) values (da, b), (db, a), (db, c);
  insert into app.shares (diary_id, user_id) values (da, b), (db, a);
  insert into app.friends (user_id, friend_id) values (a, b), (b, a), (b, c);
  insert into app.saved (user_id, restaurant_id) values (a, s);
  select * into before from app.store_stats(3) x where x.restaurant_id = s;
  assert before.avg_rate = 3.5 and before.rate_count = 4, '탈퇴 전 평균';
  select writers into n from app.seat_reports(1) x where x.restaurant_id = s;
  assert n = 1, '탈퇴 전 1인석: 한 사람은 한 번';
  select writers into rk0 from app.diary_rank(null, 2, 20) x where x.restaurant_id = s;
  assert rk0 = 2, '탈퇴 전 순위';

  -- 로그인하지 않으면 거절
  perform set_config('request.jwt.claims', '', true), set_config('request.jwt.claim.sub', '', true);
  ok := false;
  begin perform app.delete_my_account(); exception when raise_exception then ok := true; end;
  assert ok, '로그인 없이 거절';

  -- 사진이 남으면 멈추고 아무것도 지우지 않는다 (안쪽 묶음은 되돌려서 파일 줄을 남기지 않음)
  perform set_config('request.jwt.claims', json_build_object('sub', a, 'role', 'authenticated')::text, true);
  ok := false;
  begin
    insert into storage.objects (bucket_id, name) values ('photos', a::text || '/' || repeat('a', 32) || '.jpg');
    perform app.delete_my_account();
  exception when raise_exception then ok := sqlerrm like '사진을 모두%'; end;
  assert ok, '사진이 남으면 멈춤';
  assert (select count(*) from app.diary where user_id = a) = 4, '멈추면 일기 그대로';
  assert not exists (select 1 from app.store_totals where restaurant_id = s), '멈추면 합계 그대로';

  -- 탈퇴
  perform app.delete_my_account();
  assert not exists (select 1 from auth.users where id = a), '계정';
  assert not exists (select 1 from app.diary where user_id = a or writer = a), '일기(나만 보기까지)';
  assert not exists (select 1 from app.comments where user_id = a or diary_id = da), '댓글';
  assert not exists (select 1 from app.likes where user_id = a or diary_id = da), '공감';
  assert not exists (select 1 from app.shares where user_id = a or diary_id = da), '공유';
  assert not exists (select 1 from app.friends where user_id = a or friend_id = a), '이웃';
  assert not exists (select 1 from app.profiles where user_id = a), '프로필';
  assert not exists (select 1 from app.saved where user_id = a), '찜';
  assert exists (select 1 from app.comments where user_id = c) and exists (select 1 from app.likes where user_id = c)
     and exists (select 1 from app.friends where user_id = b and friend_id = c), '남의 기록은 그대로';
  select * into t from app.store_totals where restaurant_id = s;
  assert (t.rate_sum, t.rate_count, t.tag_solo_seat, t.tag_quiet, t.tag_outlet, t.writers, t.solo_writers)
       = (8, 2, 2, 1, 0, 1, 1), '합계';
  select * into t from app.store_totals where restaurant_id = s2;
  assert (t.rate_sum, t.rate_count, t.tag_quiet, t.writers, t.solo_writers) = (0, 0, 1, 1, 0), '별점 없는 일기, 직접 쓴 글은 세지 않음';
  assert (select tag_portion from app.store_totals where restaurant_id = s) = 0, '동의하지 않은 나만 보기는 합계에 없음';
  select * into st from app.store_stats(3) x where x.restaurant_id = s;
  assert st is not distinct from before, '탈퇴 앞뒤로 평균·태그 수가 같음';
  select writers into n from app.seat_reports(1) x where x.restaurant_id = s;
  assert n = 1, '1인석은 합계로 그대로';
  select writers into rk1 from app.diary_rank(null, 2, 20) x where x.restaurant_id = s;
  assert rk1 is null, '순위에는 합계가 들어가지 않음';

  -- 응답이 끊겨 다시 눌러도 오류 없이 끝나고 합계는 그대로
  perform app.delete_my_account();
  assert (select writers from app.store_totals where restaurant_id = s) = 1, '두 번 탈퇴';

  -- 계정을 바로 지워도 일기가 남지 않는다
  delete from auth.users where id = b;
  assert not exists (select 1 from app.diary where user_id = b or writer = b), '대시보드에서 지워도 일기 없음';

  -- 두 번째 탈퇴는 더해진다 (남은 태그 5개도 확인)
  perform set_config('request.jwt.claims', json_build_object('sub', c, 'role', 'authenticated')::text, true);
  perform app.delete_my_account();
  select * into t from app.store_totals where restaurant_id = s;
  assert (t.rate_sum, t.rate_count, t.writers, t.solo_writers) = (10, 3, 2, 1), '합계 더하기';
  assert (t.tag_quiet_eye, t.tag_fast, t.tag_kiosk, t.tag_portion, t.tag_kind) = (1, 1, 1, 1, 1), '태그 칸';
  assert not exists (select 1 from app.store_stats(1) x where x.restaurant_id = s2), '1명뿐인 가게는 1을 달라고 해도 감춤';

  -- 화면이 use_stats를 보내지 않으면 꺼짐
  assert (select column_default from information_schema.columns
          where table_schema = 'app' and table_name = 'diary' and column_name = 'use_stats') = 'false', '기본은 세지 않음';

  -- 표와 함수 권한
  assert not has_table_privilege('anon', 'app.store_totals', 'select')
     and not has_table_privilege('authenticated', 'app.store_totals', 'select'), '합계 표는 직접 못 읽음';
  assert not has_function_privilege('anon', 'app.delete_my_account()', 'execute')
     and not has_function_privilege('anon', 'app.store_stats(int)', 'execute')
     and has_function_privilege('authenticated', 'app.delete_my_account()', 'execute')
     and has_function_privilege('authenticated', 'app.store_stats(int)', 'execute')
     and has_function_privilege('authenticated', 'app.seat_reports(int)', 'execute'), '함수 권한';
  raise notice '모두 통과';
end $$;
rollback;
