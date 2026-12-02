#!/usr/bin/env bash
# 790곳 지도 수집을 Aside로 4개씩 동시에 돌린다. 이미 결과(CSV 머리줄)가 있는 묶음은 건너뛰므로 끊겨도 다시 실행하면 이어진다.
# 쓰는 법: bash run_all.sh   (이 폴더에서)
cd "$(dirname "$0")"
run_one() {
  p="$1"; i="${p#prompt_}"; i="${i%.txt}"
  out="out_${i}.csv"; err="err_${i}.txt"
  if [ -s "$out" ] && grep -q '"수집ID"' "$out"; then echo "건너뜀 $i"; return; fi
  aside exec --effort medium "$(cat "$p")" > "$out" 2> "$err"
  echo "끝 $i exit=$?"
}
export -f run_one
ls prompt_*.txt | xargs -P 4 -I{} bash -c 'run_one "$@"' _ {}
echo "모두 끝"
