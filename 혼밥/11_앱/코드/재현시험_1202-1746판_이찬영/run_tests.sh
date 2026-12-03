#!/bin/sh
# 혼밥친구 앱 서버 시험을 한 번에 돌린다 (인터넷 · API 키 없이).
# 사용: sh run_tests.sh <앱 저장소 폴더>
# 예:   sh run_tests.sh ~/honbab-chingu
set -e
REPO="${1:?앱 저장소 폴더를 적어 주세요}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/결과_$(date +%Y%m%d_%H%M).txt"
COMMIT=$(git -C "$REPO" log -1 --format='%h %cd' --date=format:'%Y-%m-%d %H:%M' 2>/dev/null || echo "모름")
cd "$REPO/honbap-vercel/agents"
{
  echo "기준 커밋: $COMMIT"
  echo "실행 시각: $(date '+%Y-%m-%d %H:%M')"
  echo "python: $(python3 --version 2>&1) / node: $(node --version 2>/dev/null || echo 없음)"
  echo
  # 키가 새어 들어가지 않게 환경 변수를 비우고 돌린다
  env -i PATH="$PATH" HOME="$HOME" python3 -m unittest discover -v -p 'test_*.py' 2>&1
} > "$OUT" || true
grep -E "^Ran |^OK|^FAILED" "$OUT"
echo "결과 파일: $OUT"
grep -q "^OK" "$OUT"
