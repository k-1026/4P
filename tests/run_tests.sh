#!/bin/sh
# 혼밥친구 앱 서버 시험을 한 번에 돌린다 (인터넷 · API 키 없이).
# 사용: 저장소 어디서든  sh tests/run_tests.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
OUT="$HERE/결과_$(date +%Y%m%d_%H%M).txt"
PY="$(command -v python3 || command -v python)"
cd "$ROOT"
{
  echo "실행 시각: $(date '+%Y-%m-%d %H:%M')"
  echo "python: $($PY --version 2>&1) / node: $(node --version 2>/dev/null || echo 없음)"
  echo
  # 키가 섞이지 않게 환경 변수를 비우고 돌린다
  env -i PATH="$PATH" HOME="$HOME" "$PY" -m unittest discover -v -s tests -t . 2>&1
} > "$OUT" || true
grep -E "^Ran |^OK|^FAILED" "$OUT"
echo "결과 파일: $OUT"
grep -q "^OK" "$OUT"
