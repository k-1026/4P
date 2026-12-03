# 효민님 Claude에 그대로 붙여 넣을 글 (2026-12-02 저녁)

> 아래 줄부터 끝까지 복사해서 효민님 Claude Code에 붙여 넣으면 돼요.
> 키·비밀번호·이메일은 들어 있지 않아요.

---

혼밥친구 앱(GitHub `(비공개 앱 저장소)`, Vercel 프로젝트 `honbap-bapchingu-v2`) 마무리 작업이야. 이재훈 쪽(팀 Supabase 관리)에서 점검한 뒤 정한 것들이고, 아래 4가지를 **PR 하나**로 처리하고 배포까지 해 줘. 막히거나 애매한 건 임의로 정하지 말고 나(효민)에게 물어봐.

## 지금 상황 (참고)

- 웹(혼밥의 발견)은 닫았어. 앱 하나만 남아. 앱 일기는 Supabase `public.kv`에만 저장해(PR #12).
- main은 `72d1898`(PR #13까지). 이재훈 쪽에서 이 main으로 시험 401개 통과를 확인했어.
- 이재훈 쪽이 팀 Supabase에서 앱이 안 쓰는 것을 모두 지웠어(웹 전용 표, `app.diary`·`store_ids`·`store_totals`와 그 함수, 웹 사진 폴더 규칙).
- 앱이 쓰는 Supabase 기능은 그대로야: `cancel_signup`, `delete_my_account`, `track`, `app.consents`, `policy_version`, `public.kv`, 사진 저장함(`photos`).
- 위 6가지 말고 다른 Supabase 표나 함수를 부르는 코드가 있으면 이제 없는 것이니, 찾으면 나에게 알려 줘.

## 규칙

- main에서 새 브랜치 `효민/마무리-12-03판`을 만들어 작업하고 PR로 올려.
- 이 4가지 말고 다른 것(영상 카드, 사진 정리 안전장치 등)은 이번 PR에 섞지 마.
- Supabase 설정이나 데이터는 건드리지 마. 처리방침 판 값은 이재훈 쪽이 배포 시각에 맞춰 바꿔.
- 키·비밀번호를 화면, 커밋, PR에 쓰지 마.
- 추천 점수 규칙은 3번에서 말한 1인석 부분만 바꿔. 다른 점수는 건드리지 마.

## 할 일

### 1. 탈퇴 확인 창에서 웹 문장 빼기

`honbap-live/index.html`의 탈퇴 확인(`askConfirm('정말 탈퇴할까요?', …)`, 1884번째 줄쯤)에 아래가 남아 있어.

```js
+(SB_WANTED?'<br>같은 계정을 쓰는 혼밥의 발견(웹)의 찜·취향·프로필도 함께 지워져요.':'')
```

이 덧붙임을 통째로 빼. 다른 문장은 그대로 둬.

### 2. 처리방침 마무리 (12-03판)

`honbap-live/privacy.html`

1. 33번째 줄쯤 `<div class="draft"><b>초안입니다.</b> …</div>`를 통째로 빼.
2. 빨간 `[팀 확인]` 두 곳을 빼.
   - 120번째 줄쯤 `<p class="todo">[팀 확인: 위 표가 …]</p>` 줄 전체
   - 141번째 줄쯤 `만 14세 미만은 가입할 수 없습니다.` 뒤의 `<span class="todo">[팀 확인]</span>`
3. 시행일과 판을 **2026-12-03**으로 바꿔.
   - 31번째 줄쯤 `시행일: 2026-12-02` → `시행일: 2026-12-03`
   - 147번째 줄쯤 `이 방침의 판(2026-12-02)` → `이 방침의 판(2026-12-03)`
4. 149번째 줄쯤 `2026-12-02 저녁에 고친 점:`을 `2026-12-03에 바뀐 점:`으로 바꾸고, 문단 끝에 `이전 판은 2026-12-02입니다.`를 붙여. 148번째 줄(12-02판 설명)은 그대로 둬.
5. 4절의 나만 보기 일기 문장, 7절의 내려받기(관리자에게 요청) 문장은 지금 그대로 둬.
6. `.todo` CSS가 더 쓰이지 않으면 빼도 되고 둬도 돼.
7. 앱 코드 안에 처리방침 판 값(`2026-12-02`)을 직접 적어 둔 곳이 있으면 알려 줘. 앱은 Supabase `policy_version`을 읽는 게 맞아.

### 3. 1인석은 서로 다른 2명 이상일 때만 남에게 인정

팀 결정이야. 지금은 한 사람만 "🪑 1인석 있음"을 달아도 그 가게에 1인석 +2점이 붙어.

- `honbap-vercel/agents/diaries.py`의 `seat_stores()`를 바꿔.
  - 지금은 1인석 태그가 있는 가게 번호를 모아.
  - **가게마다 서로 다른 글쓴이(계정) 수**를 세서 **2명 이상**인 가게만 돌려줘.
  - 한 사람이 같은 가게에 여러 번 써도 1명이야.
  - 셀 일기는 지금과 같아: 모두·이웃 공개 일기 + `use`를 켠 나만 보기 일기.
  - 탈퇴 합계 문서(`totals`, B′+)의 `seat` 값은 그 가게에서 1인석을 단 탈퇴자 수로 보고 더해.
- `phone_app.py`의 `shared_seats`로 들어가는 값이 이것이니, 남의 일기로 인정하는 1인석은 이 규칙을 따르게 돼.
- `solo_agent.py`의 **내 일기 1인석(`diary_seat`, `diary_ids`, `diary_names`)은 그대로 둬.** 내가 직접 본 것이니 나에게 추천할 때는 1명(나)이어도 괜찮아. 이 판단이 맞는지 마지막 보고에 한 줄로 적어 줘.
- 시험:
  - `test_privacy.py`의 `seat_stores` 시험(109, 399, 445번째 줄쯤)은 1명만 쓴 경우라 기대값이 바뀔 거야. 2명이 쓴 경우로 고쳐.
  - 새 시험을 더해: 1명 → 빈 값, 같은 사람 2번 → 빈 값, 서로 다른 2명 → 그 가게, 산 사람 1명 + 탈퇴 합계 `seat` 1 → 그 가게.

### 4. 시험 → PR → 합치기 → 배포

1. `honbap-vercel/agents`에서 전체 시험을 한 번에 돌려. 인터넷·키가 필요한 `test_crew`, `test_weather`는 빼도 돼. 모두 통과해야 해.

```powershell
python -m unittest test_ad_slot test_ads test_banner test_coordinator test_crew_note test_diaries test_distance_parity test_feedback test_gemini test_menu test_one_table test_password test_persuade test_price test_privacy test_quota test_real_stores test_same_name test_shared_rules test_solo test_store test_store_photos test_supabase_login test_taste test_total test_verify test_web_compat
```

   (없는 시험 파일이 있으면 그 이름만 빼고 돌려.)
2. 커밋하고 PR을 올려. PR 설명에 바꾼 것 3가지와 시험 결과를 적어.
3. 효민(나)이 확인하면 합치고, main에서 배포해:

```powershell
git checkout main
```

```powershell
git pull
```

```powershell
python prepare_deploy.py
```

```powershell
npx vercel --prod
```

4. 배포한 뒤 사이트를 열어 확인해:
   - 첫 화면이 열리는지
   - `/privacy.html`에 "초안입니다"와 `[팀 확인]`이 없고, 시행일이 2026-12-03인지
5. 끝나면 이재훈에게 보낼 짧은 글을 만들어 줘. **"12-03판 올렸어요. 처리방침 판 값 바꿔 주세요"**와 PR 번호, 배포 시각이 들어가면 돼.

## 마지막 보고 (나에게)

- PR 번호와 합친 커밋
- 시험 결과(몇 개 통과)
- 3번에서 내 일기 1인석을 그대로 둔 판단에 대한 한 줄
- 6가지 말고 다른 Supabase 기능을 부르는 코드가 있었는지
- 이재훈에게 보낼 글
