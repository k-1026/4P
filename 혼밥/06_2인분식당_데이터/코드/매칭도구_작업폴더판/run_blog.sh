#!/usr/bin/env bash
# 미상 가게 블로그 확인을 Aside로 4개씩 동시에 돌린다. 결과(CSV 머리줄)가 있는 묶음은 건너뛰므로 끊겨도 다시 실행하면 이어진다.
# 지시문은 매칭도구/blog_daegu.py prep 으로 만든다. 쓰는 법: bash run_blog.sh   (이 폴더에서)
cd "$(dirname "$0")"
run_one() {
  p="$1"; i="${p#blog_prompt_}"; i="${i%.txt}"
  out="blog_out_${i}.csv"; err="blog_err_${i}.txt"
  if [ -s "$out" ] && grep -q '"수집ID"' "$out"; then echo "건너뜀 $i"; return; fi
  aside exec --effort medium "$(cat "$p")" > "$out" 2> "$err"
  echo "끝 $i exit=$?"
}
export -f run_one
ls blog_prompt_*.txt | xargs -P 4 -I{} bash -c 'run_one "$@"' _ {}
echo "모두 끝"
