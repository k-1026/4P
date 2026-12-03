# 팀 작업 규칙 (Claude가 따를 것)

자세한 브랜치 · 커밋 규칙은 [git-convention.md](git-convention.md). 팀원 대부분이 비개발자라, 안내할 때는 개발 용어 대신 쉬운 말을 쓰고 명령어는 그대로 복사해 쓸 수 있게 보여 준다. 모든 글은 한국어로 쓴다.

## 이 저장소

- `main`은 **혼밥친구 앱 실행 코드**다. 내려받아 `python run.py`로 바로 켜진다.
- 결과물(조사 · 기획 · DB 만들기 · 발표)과 만든 과정(각 폴더 `수정본/`)은 `혼밥_산출물` 브랜치에 있다. 앱과 상관없는 문서는 main에 넣지 않는다.

```
agents/    추천 서버 (조율자 · 에이전트 · 검증 · 로그인 · 일기)
api/       Vercel 서버 함수 (agents/phone_app.py 를 부름)
public/    화면 (index.html 한 파일 · 처리방침 · PWA)
data/      혼밥 DB 391곳 (지도 링크 비운 판)
supabase/  DB 표 SQL · 클라우드 함수
tools/     혼밥 DB 만들기 · 매주 갱신
tests/     시험 (인터넷 · 키 없이)
docs/      기능 명세 · 에이전트 함수 · DB 사전 · 설계도
brand/     레벨 캐릭터
```

## 고치기 전에 · 고친 뒤에

1. `git status`로 지금 브랜치와 안 올린 변경 확인, `git pull`로 팀원 변경 받기
2. 고친 뒤에는 반드시 시험을 돌린다: `python -m unittest discover -s tests -t .` → 마지막 줄 `OK`
3. 화면이나 서버를 고쳤으면 `python run.py`로 켜서 가입 → 추천까지 직접 확인한다
4. 커밋 전에 바뀐 파일 목록을 먼저 보여 준다

## 지킬 것

- **점수 · 순위 · 탈락 · 검증은 규칙 코드가 정한다.** LLM이 가게나 숫자를 만들게 바꾸지 않는다.
- **공개 저장소다.** 아래는 절대 커밋하지 않는다.
  - `.env` · API 키 · 비밀번호 · 토큰 (키 이름만 `.env.example`에)
  - 지도 링크와 지도 가게 번호 (네이버 · 카카오 지도 가게 주소)
  - 고객 리뷰 · 블로그 · 커뮤니티 글 원문 (요약만)
  - 개인 이메일 · 전화번호, Supabase 프로젝트 주소 (`<프로젝트ID>`로 비움)
- 실행하면 생기는 `data/users.json` 같은 로컬 파일은 올리지 않는다 (`.gitignore`에 있음).
- 시험이 깨진 채로 main에 올리지 않는다. GitHub에서도 `.github/workflows/tests.yml`이 같은 시험을 돌린다.

## 커밋

- 형식: `type : (위치) 설명` — 예: `feat : agents/price 예산 상관없음일 때 모두 5점`, `fix : public 위치 거부 안내가 두 번 뜨는 문제`, `docs : README 실행 방법`
- type: `feat` `fix` `refactor` `test` `docs` `chore` `style` `rename` `delete`
- 커밋 1개 = 의미 있는 변경 1개
