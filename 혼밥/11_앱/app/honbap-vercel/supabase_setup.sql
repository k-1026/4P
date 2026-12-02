-- Supabase 대시보드 > SQL Editor 에 붙여 넣고 Run 을 누르세요 (한 번만)

-- 일기·광고·사용자·횟수를 담는 표
create table if not exists public.kv (
  key text primary key,
  value jsonb not null,
  updated_at timestamptz not null default now()
);
-- 정책을 만들지 않으므로 서버의 서비스 키로만 읽고 쓸 수 있다 (화면의 공개 키로는 접근 불가)
alter table public.kv enable row level security;
grant all on table public.kv to service_role;

-- 일기 사진 저장함 (주소를 아는 사람은 볼 수 있음. 이름은 추측할 수 없는 32자리)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('photos', 'photos', true, 1600000, array['image/jpeg', 'image/png'])
on conflict (id) do nothing;
