찬영님, 웹 가입·로그인과 관리자 로그인을 팀 Supabase로 바꾸는 PR 합쳐도 돼요. 아래 순서대로만 하면 돼요.
(합쳐도 설정을 넣기 전에는 지금과 똑같이 돌아가요)

■ 준비물
- GitHub 로그인 (lit 저장소 주인 계정)
- Vercel 로그인 (honbap-discover 프로젝트)
- 관리자 배포를 하던 PC (06_앱_관리자배포 폴더의 원본/, 배포본/ 이 있는 PC)
- 제가 개인 메시지로 보내는 값 2개: Supabase 주소, 공개 키(sb_publishable_로 시작)

■ 1. PR 합치기 (GitHub, 1분)
1) https://github.com/이찬영/lit/pull/5 열기
2) 맨 아래 초록 버튼 [Merge pull request] → [Confirm merge]
3) "This branch has conflicts"가 뜨면 누르지 말고 저한테 알려 주세요 (제가 풀어요)

■ 2. PC에 최신 코드 받기
lit 폴더에서:
git checkout main
git pull

■ 3. 관리자 화면 파일 맞추기
만들기.py는 PC의 ../1_앱/public/discover/admin.html 을 읽어요.
lit 의 아래 세 파일을 PC 배포 폴더 쪽에 덮어쓰기 (하나만 옮기면 서버는 예전 로그인을 씀):
- honbap/06_앱/public/discover/admin.html → PC의 1_앱/public/discover/admin.html
- honbap/06_앱_관리자배포/admin_api.py → PC 배포 폴더의 admin_api.py
- honbap/06_앱_관리자배포/test_admin_api.py → PC 배포 폴더의 test_admin_api.py

■ 4. Vercel 설정 넣기 (Vercel, 2분) — 웹 관리자용
⚠️ Vercel의 [Integrations → Supabase 연결] 버튼은 누르지 마세요. 비밀 키까지 자동으로 들어가요.
1) https://vercel.com → honbap-discover → Settings → Environment Variables
2) 아래 2개를 [Add New]로 넣기. Environments는 Production
   - AUTH_SUPABASE_URL  = 제가 보낸 Supabase 주소
   - AUTH_SUPABASE_KEY  = 제가 보낸 공개 키 (sb_publishable_…)
3) 그대로 둘 것: ADMIN_EMAILS, SESSION_SECRET

■ 5. 관리자 화면 올리기 (PC, 2분)
06_앱_관리자배포 폴더에서:
sh 올리기.sh prod

■ 6. 확인
<옛 배포 주소>/discover/admin.html
[ ] 관리자 구글 계정 → 관리자 화면 열림
[ ] 관리자 아닌 계정 → "관리자 계정이 아니에요"
[ ] 로그아웃 → 숫자 사라지고 잠김

■ 되돌리기 (문제 생기면)
Vercel에서 AUTH_SUPABASE_URL, AUTH_SUPABASE_KEY 지우고 다시 sh 올리기.sh prod → 예전 로그인으로 돌아가요.

■ 지금 같이 해 주실 것
1) 관리자 4명 구글 이메일 모아서 → ADMIN_EMAILS 에 넣고 → 효민님께 개인 메시지로 전달 (구글 테스트 사용자 등록용)
2) 12-03까지 탈퇴 SQL 초안(B′+): 탈퇴하면 일기 전부 지우고 가게별 별점 합·개수·태그 수만 남기기. 초안 주시면 제가 시험하고 Supabase에 넣어요

■ 웹 사용자 화면(혼밥의 발견 회원가입)은 아직 올리지 마세요
지금 사이트의 사용자 화면은 11-30 판이라, 회원가입은 따로 올려야 나가요. 2)의 탈퇴 SQL이 Supabase에 들어간 뒤, 언제·어떻게 올릴지 같이 정해요.
그때 필요한 값: SUPABASE_URL, SUPABASE_ANON_KEY(공개 키), GOOGLE_CLIENT_ID

자세한 설명: 이찬영_웹관리자/1_고칠것과_Supabase연결.md
