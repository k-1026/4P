# 손효민 님께: 고칠 것과 Supabase 연결 (2026-12-01)

> 팀원끼리만 봅니다. 공개 4P와 단톡에 올리지 않습니다.
> 키, 비밀번호, 이메일은 이 문서에 적지 않습니다. 값은 이재훈이 개인 메시지로 보냅니다.

혼밥친구 앱(`honbap-bapchingu-v2.vercel.app`)의 가입·로그인을 팀 Supabase(`honbap-dongseongro`)에 잇는 일입니다.
코드는 혼밥친구 PR #3(https://github.com/(비공개 앱 저장소)/pull/3)에 다 들어 있습니다. 손효민 님은 **고칠 것 → 합치기 → 연결** 순서로 해 주시면 됩니다.

## 0. 무엇이 바뀌나

| 곳 | 바뀌는 것 |
|---|---|
| 첫 화면 | **회원가입 / 로그인** 두 버튼. 아래 개인정보처리방침 링크 |
| 회원가입 | 필수 동의 3개(개인정보, AI에 보내는 내용, 만 14세)를 체크해야 구글 버튼이 켜짐 → "가입했어요! 환영해요 🍚" |
| 로그인 | 구글 버튼 하나. 가입 안 한 계정이면 동의 화면이 먼저 뜨고, 취소하면 방금 생긴 빈 계정만 지움 |
| 서버(`auth.py`) | 화면이 보낸 Supabase 표를 Supabase에 물어 **구글이 확인한 이메일**과 **동의 기록**을 확인한 뒤 들임 |
| 관리자 | 지금처럼 `ADMIN_EMAILS`의 구글 계정만 |
| 새 페이지 | `/privacy.html` (`prepare_deploy.py`가 함께 복사) |
| 이용 통계 | 들어옴·추천 결과·가게 열기·찜·길찾기·광고 노출/클릭을 Supabase에 보냄 (계정·이메일·위치 없이) |

- 일기·사진·광고·AI 횟수는 **지금처럼 손효민 님 서버와 저장소**에 있습니다. 옮기는 건 계정·동의·통계뿐입니다.
- 설정 두 개를 넣기 전에는 지금과 똑같이 돌아갑니다. 그래서 먼저 합쳐도 괜찮습니다.

---

## 1. 고칠 것·확인할 것 (손효민 님)

### 1-1. 켜는 날 설정 두 가지 — 꼭

| 설정 | 할 일 | 이유 |
|---|---|---|
| `SESSION_SECRET` | **새 값으로 바꾸기** (32자 이상 무작위, 손효민 님이 직접 만들어 넣음) | 이미 로그인해 있던 사람이 동의 없이 최대 7일 계속 쓰는 것을 막음. 켜는 날 모두 한 번 다시 로그인 |
| `PASSWORD_LOGIN` | **넣지 않기** (지금처럼) | 넣으면 이메일+비밀번호 로그인이 다시 켜지고, 그 길은 동의 확인을 거치지 않음 |

### 1-2. 탈퇴 서버 동작 확인해 주기

탈퇴 순서를 "손효민 님 서버 기록 지우기 → Supabase 계정 지우기"로 바꿔 PR #3에 올렸습니다(서버가 실패하면 아무것도 안 지우고 멈춤).
이 순서가 맞게 돌려면 서버가 다 지운 뒤에만 `ok`를 줘야 합니다. 아래 두 가지만 알려 주세요.

1. `/api/withdraw`가 실패할 때 어떤 응답을 주는지
2. 사진 파일 지우기까지 성공했는지 확인하고 `ok`를 주는지

### 1-3. 구글 로그인 설정 (프로젝트 `honbab1204` 주인)

1. https://console.cloud.google.com → `honbab1204` → API 및 서비스 → OAuth 동의 화면(대상) → **테스트 사용자**에 관리자 4명과 시험 계정 추가 (이메일은 이찬영 님이 모아서 개인 메시지로 전달)
2. 사용자 인증 정보 → OAuth 클라이언트 → 승인된 JavaScript 원본에 아래 두 주소가 있는지 확인 (이미 넣어 둠)
   - `https://honbap-bapchingu-v2.vercel.app`
   - `<옛 배포 주소>`
3. 나중에 처리방침 빈칸을 채우면 '게시'로 바꾸기: 처리방침 주소 `https://honbap-bapchingu-v2.vercel.app/privacy.html`

### 1-4. 그 밖에 확인

| 확인할 것 | 메모 |
|---|---|
| PR #1·#2(13:57에 합친 보안 고침)가 실제 사이트에 배포됐는지 | 안 됐으면 이번 배포 때 같이 나감 |
| 채팅에 적었던 Gemini 키를 새로 발급했는지 | 안 했으면 새로 발급해서 Vercel에 넣기 |
| `POLICY_VERSION`(`auth.py`, 지금 `2026-12-01`) | 혼자 바꾸지 말기. 웹과 같아야 함. 바꿀 일이 있으면 이재훈에게 먼저 |

> Claude가 고쳐 PR #3에 올린 것(손효민 님은 합치기만): 탈퇴 순서 바꾸기, 탈퇴 확인 문구에 웹 기록도 지워진다는 말 추가. 동의 화면에서 앱을 그냥 꺼서 남은 빈 계정은 Supabase가 하루 뒤 매일 정리합니다.

---

## 2. 합치기

이재훈이 "합쳐도 돼요"라고 알린 뒤:

1. PR #3 → **Files changed** 확인 → **Merge pull request**

   | 파일 | 무엇 |
   |---|---|
   | `honbap-vercel/agents/auth.py` | Supabase 확인, 구글 이메일만 믿기, 동의 기록 확인 |
   | `honbap-live/index.html` | 회원가입·로그인·동의 화면, 로그아웃·탈퇴 정리, 이용 통계 |
   | `honbap-live/privacy.html` | 개인정보처리방침 (새 파일) |
   | `honbap-vercel/prepare_deploy.py` | `privacy.html`도 복사 |
   | `honbap-vercel/agents/phone_app.py` | PC 서버가 `/privacy.html`도 보여 줌 |
   | `honbap-vercel/agents/test_supabase_login.py` | 시험 27개 |
   | `.gitignore`, `honbap-vercel/배포안내.md` | 정리 |

2. 걱정되면 `honbap-vercel/agents`에서 시험:

```powershell
python test_supabase_login.py
```

---

## 3. Supabase 연결

이재훈에게 개인 메시지로 **Supabase 주소**와 **공개 키(publishable)**를 받습니다. 비밀 키(secret)는 받지도 넣지도 않습니다.

1. Vercel → `honbap-bapchingu-v2` → Settings → Environment Variables. **Production과 Preview**:

   | 이름 | 값 |
   |---|---|
   | `AUTH_SUPABASE_URL` | Supabase 주소 (`https://`로 시작) |
   | `AUTH_SUPABASE_KEY` | 공개 키 (`sb_publishable_`로 시작) |
   | `SESSION_SECRET` | **새 값** (1-1) |

   `GOOGLE_CLIENT_ID`, `ADMIN_EMAILS`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`는 **그대로** 둡니다.
   (`SUPABASE_URL`·`SUPABASE_SERVICE_KEY`는 손효민 님 저장소용이라 이번 것과 다릅니다.)

2. 배포:

```powershell
python prepare_deploy.py
```

```powershell
npx vercel --prod
```

3. 확인 (휴대폰, 테스트 사용자로 등록된 계정)

   | 해 볼 것 | 기대 |
   |---|---|
   | 앱 열기 (전에 로그인해 있었어도) | 회원가입·로그인 두 버튼 |
   | 회원가입 → 체크 전 | 구글 버튼이 흐리고 안 눌림 |
   | 3개 체크 → 구글로 가입 | "가입했어요! 환영해요 🍚" |
   | 마이 → 로그아웃 → 로그인 | 동의 화면 없이 "환영해요!" |
   | 가입 안 한 계정으로 '로그인' | "아직 가입하지 않은 계정이에요" 동의 화면. 취소하면 첫 화면 |
   | 전에 쓰던 구글 계정 | 처음 한 번 동의 → 일기·찜 그대로 |
   | 관리자 계정 | "관리자로 들어왔어요" |
   | '보기' 링크 | 처리방침의 해당 칸이 열림 |

   > `AUTH_SUPABASE_KEY`에 비밀 키를 잘못 넣으면 서버가 무시하고 예전 로그인으로 돌아갑니다. 공개 키로 바꿔 넣고 다시 배포합니다.

4. 되돌리기: `AUTH_SUPABASE_URL`, `AUTH_SUPABASE_KEY`를 지우고 다시 배포하면 예전 구글 로그인으로 돌아갑니다. 코드를 되돌릴 필요는 없습니다.

---

## 4. 알고 있을 것

- 탈퇴하면 Supabase 계정(동의 기록 포함)도 함께 지웁니다.
- 처리방침에는 아직 '초안'과 빈칸이 있습니다. 팀이 채우면 `honbap-live/privacy.html`을 바꿔 다시 배포합니다.
- 이용 통계 숫자는 Supabase SQL Editor에서 `select app.usage_metrics();`로 봅니다(`팀전체/이용통계_보는법.md`).
- 구글 로그인이 '테스트 중'이라 등록된 계정만 로그인됩니다. 시연 전에 시연할 계정을 꼭 등록해 주세요.

## 손효민 님 할 일 한눈에

| 순서 | 할 일 | 언제 |
|---|---|---|
| 1 | 탈퇴 서버 동작 두 가지 알려 주기 (1-2) | 이번 주 |
| 2 | 구글 테스트 사용자 등록 (1-3) | 관리자 계정을 받으면 |
| 3 | PR #1·#2 배포 여부, Gemini 키 새로 발급 확인 (1-4) | 지금 |
| 4 | PR #3 합치기 | "합쳐도 돼요" 받은 뒤 |
| 5 | Vercel 설정 3개 넣고 배포 (3) | 값 받은 뒤 |
| 6 | 휴대폰으로 확인표 채우기 | 배포 뒤 |
