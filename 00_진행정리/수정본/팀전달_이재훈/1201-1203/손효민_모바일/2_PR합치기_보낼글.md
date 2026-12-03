효민님, 혼밥친구 가입·로그인을 팀 Supabase로 바꾸는 PR 합쳐도 돼요. 아래 순서대로만 하면 돼요.
(합쳐도 4번 설정을 넣기 전에는 지금과 똑같이 돌아가요)

■ 준비물
- GitHub 로그인 (honbab-chingu 주인 계정)
- Vercel 로그인 (honbap-bapchingu-v2 프로젝트)
- 제가 개인 메시지로 보내는 값 2개: Supabase 주소, 공개 키(sb_publishable_로 시작)
- 구글 클라우드 콘솔 로그인 (honbab1204 프로젝트)

■ 1. PR 합치기 (GitHub, 1분)
1) https://github.com/(비공개 앱 저장소)/pull/3 열기
2) 맨 아래 초록 버튼 [Merge pull request] → [Confirm merge]
3) "This branch has conflicts"가 뜨면 누르지 말고 저한테 알려 주세요 (제가 풀어요)

■ 2. PC에 최신 코드 받기
honbab-chingu 폴더에서:
git checkout main
git pull

■ 3. 구글 테스트 사용자 등록 (구글 콘솔, 2분)
1) https://console.cloud.google.com → 위쪽 프로젝트 honbab1204
2) API 및 서비스 → OAuth 동의 화면(대상) → 테스트 사용자 → [+ Add users]
3) 관리자 4명 + 시연할 계정 구글 이메일 넣고 저장 (이메일은 찬영님이 개인 메시지로 보내요)

■ 4. Vercel 설정 넣기 (Vercel, 3분)
⚠️ Vercel의 [Integrations → Supabase 연결] 버튼은 누르지 마세요. 비밀 키까지 넣고, 효민님 저장소용 SUPABASE_URL을 덮어써서 일기·사진 저장이 깨져요.
1) https://vercel.com → honbap-bapchingu-v2 → Settings → Environment Variables
2) 아래 3개를 [Add New]로 넣기. Environments는 Production, Preview 체크
   - AUTH_SUPABASE_URL  = 제가 보낸 Supabase 주소
   - AUTH_SUPABASE_KEY  = 제가 보낸 공개 키 (sb_publishable_…)
   - SESSION_SECRET     = 새 값으로 [Edit] (아무 글자 32자 이상, 효민님이 직접 만들어서. 채팅에 적지 마세요)
3) 그대로 둘 것: GOOGLE_CLIENT_ID, ADMIN_EMAILS, SUPABASE_URL, SUPABASE_SERVICE_KEY
4) 넣지 말 것: PASSWORD_LOGIN

■ 5. 배포 (PC, 2분)
honbap-vercel 폴더에서:
python prepare_deploy.py
npx vercel --prod

■ 6. 휴대폰으로 확인 (테스트 사용자로 등록한 계정)
https://honbap-bapchingu-v2.vercel.app
[ ] 첫 화면에 회원가입·로그인 두 버튼
[ ] 회원가입 → 체크 전엔 구글 버튼이 흐림
[ ] 3개 체크 → 구글로 가입 → "가입했어요! 환영해요 🍚"
[ ] 마이 → 로그아웃 → 로그인 → 바로 "환영해요!"
[ ] 관리자 계정 → "관리자로 들어왔어요"
안 되면 화면 찍어서 보내 주세요 (이메일 보이면 가리고)

■ 되돌리기 (문제 생기면)
Vercel에서 AUTH_SUPABASE_URL, AUTH_SUPABASE_KEY 지우고 다시 npx vercel --prod → 예전 로그인으로 돌아가요.

■ 하나만 알려 주세요
탈퇴(/api/withdraw)가 사진까지 다 지운 뒤에만 ok를 주는지요. 탈퇴 순서를 "효민님 서버 먼저 → Supabase 계정 나중"으로 바꿔 뒀거든요.

자세한 설명: 손효민_모바일/1_고칠것과_Supabase연결.md
