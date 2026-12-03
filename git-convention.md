# 📚 Git Convention

이 저장소에서 쓰는 **브랜치 역할과 커밋 메시지 규칙**이다.

> 용어 한 줄 정리
> - **브랜치(branch)**: 원본을 건드리지 않고 따로 작업하는 "복사본 작업 공간"
> - **커밋(commit)**: 작업 중간중간 남기는 "저장 기록" (무엇을 바꿨는지 메모 포함)
> - **푸시(push)**: 내 컴퓨터의 저장 기록을 팀 저장소(GitHub)에 올리기
> - **PR(Pull Request)**: "내 작업을 합쳐 주세요" 요청서
> - **머지(merge)**: 요청서를 확인한 뒤 실제로 합치기

---

## 🌿 브랜치

| 브랜치 | 들어 있는 것 | 누가 올리나 |
| --- | --- | --- |
| `main` | 혼밥친구 **앱 실행 코드** (내려받아 `python run.py`) | PR로만 합친다 |
| `혼밥_산출물` | 혼밥 프로젝트 **결과물**: 근거 자료 · 페르소나 · 페인포인트 · 밸류체인 · DB 만들기 · 에이전트 설계 · 디자인 · 발표 | 정리 담당 |
| `혼밥_수정본` | `혼밥_산출물` + 각 폴더 `수정본/`(초안 · 검토판 · 이전 판) | 팀원 모두 (`혼밥/<내 이름>/`에 올림) |
| `피보팅_전_아이디어` | 주제를 바꾸기 전(버틴집)의 기록 | — |
| `feat/*` · `fix/*` | 앱 코드 고치기 (작업 하나 = 브랜치 하나 = PR 하나) | 각자 |

### 앱 코드를 고칠 때

```bash
git checkout main
git pull origin main
git checkout -b feat/기능-이름          # 버그면 fix/고칠-것
# 고치기
python -m unittest discover -s tests -t .   # 마지막 줄 OK
git add 바꾼-파일
git commit -m "feat : agents/price 예산 상관없음일 때 모두 5점"
git push -u origin feat/기능-이름
```

GitHub에서 **Compare & pull request** → 보내는 곳(base)은 `main` → `.github/pull_request_template.md` 양식을 채워 PR을 만든다. GitHub의 시험(Actions)이 초록색이고 팀원 1명이 확인하면 **Merge**.

### 작업 기록 · 문서를 올릴 때

```bash
git checkout 혼밥_수정본
git pull origin 혼밥_수정본
# 혼밥/<내 이름>/ 폴더에 파일 넣기
git add 혼밥/<내 이름>
git commit -m "docs : 혼밥/<내 이름> 무엇을 했는지"
git push origin 혼밥_수정본
```

정리 담당이 번호 폴더로 나누고, 결과물은 `혼밥_산출물`로 옮긴다.

---

## 📝 커밋 메시지

```
type : (위치) 설명
```

- type은 소문자 영어, 설명은 한글로 쓴다. 커밋 1개 = 의미 있는 변경 1개.
- 예: `feat : agents/weather 체감온도로 음식 종류 점수`, `fix : public 지도 핀이 10개를 넘는 문제`, `test : tests/test_price 예산 넘는 가게 탈락 확인`

| type | 언제 |
| --- | --- |
| `feat` | 새 기능 |
| `fix` | 버그 수정 |
| `refactor` | 동작은 같고 코드 구조만 바꿈 |
| `test` | 시험 추가 · 수정 |
| `docs` | 문서 (README · docs/ 등) |
| `chore` | 설정 · 빌드 · 정리 (.gitignore · vercel.json 등) |
| `style` | 화면 꾸밈 · 글자 모양 (동작 변화 없음) |
| `rename` · `delete` | 파일 이름 바꾸기 · 지우기 |

---

## 🚫 올리면 안 되는 것 (공개 저장소)

- `.env` · API 키 · 비밀번호 · 토큰 → 키 이름만 `.env.example`에
- 지도 링크 · 지도 가게 번호, 고객 리뷰 · 커뮤니티 글 원문, 개인 이메일 · 전화번호
- 실행하면 생기는 `data/users.json` · `data/diaries.json` 같은 로컬 파일 (`.gitignore`가 막음)
