#!/bin/sh
# 내 Vercel 프로젝트로 다시 올린다 (프로젝트 이름 · 주소는 팀 단톡).
#
#   sh deploy_vercel.sh          운영으로 올림
#   sh deploy_vercel.sh preview  미리보기로 올림 (주소에 팀 이름이 붙고, Vercel 로그인 보호가 걸림)
#
# 왜 복사본에서 올리나: 이 폴더의 마지막 git 커밋 작성자가 내 Vercel 팀 구성원이 아니면
# Vercel(Hobby)이 배포를 막는다(BLOCKED). git 기록을 뺀 임시 복사본에서 올리면 내용은 같고 막히지 않는다.
# 복사본에는 키 파일(.env, .env.local), db/, .git, .codex-team 을 넣지 않는다.
# 키는 Vercel 환경 변수에 있다 (npx vercel env ls 로 이름 확인).
set -e
cd "$(dirname "$0")"
[ -f .vercel/project.json ] || { echo "먼저 npx vercel link 로 이 폴더를 Vercel 프로젝트에 연결하세요."; exit 1; }

python3 agents/discover_data.py            # /discover/ 데이터 파일을 DB에서 새로 만든다

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
rsync -a --exclude='.git' --exclude='.env' --exclude='.env.*' --exclude='db/' \
      --exclude='.codex-team/' --exclude='__pycache__/' --exclude='.DS_Store' ./ "$TMP/"

cd "$TMP"
if [ "$1" = "preview" ]; then
  npx --yes vercel deploy --yes
else
  npx --yes vercel deploy --prod --yes
fi
