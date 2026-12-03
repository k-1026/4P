-- 013 혼밥친구(앱) 서버 저장 표를 팀 Supabase로 (2026-12-02)
-- 앱 서버(honbap-vercel/agents/store.py)는 일기·광고·사용자·횟수·관리자에게 말하기를 kv 표(키 -> JSON) 하나에,
-- 사진을 photos 저장함에 둔다. 전에는 손효민 님 Supabase(시드니)에 있었고, 오늘 이 프로젝트(서울)로 옮긴다.
-- 모양은 <앱 저장소>/honbap-vercel/supabase_setup.sql 과 같다. photos 저장함은 이미 있다(공개, 1.6MB, jpeg·png).

create table if not exists public.kv (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);
comment on table public.kv is '혼밥친구 앱 서버 저장 (일기·광고·사용자·횟수 등). 서버의 비밀 키로만 읽고 씀';

-- 정책을 만들지 않는다: 앱·웹의 공개 키(anon·authenticated)로는 읽지도 쓰지도 못한다. 서버 비밀 키(service_role)만
alter table public.kv enable row level security;
revoke all on table public.kv from anon, authenticated;
grant all on table public.kv to service_role;
