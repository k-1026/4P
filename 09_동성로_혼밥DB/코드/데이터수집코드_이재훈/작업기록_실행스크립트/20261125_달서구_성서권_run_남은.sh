#!/usr/bin/env bash
# 성서권 남은 11묶음을 새 지시문(팀분담_v2)으로 돌린다. 멈추려면 이 폴더에 멈춤.txt를 만든다(진행 중 묶음까지만 하고 끝).
cd "$(dirname "$0")"
run_one() {
  i="$1"; out="out_${i}.csv"; err="err_${i}.txt"
  if [ -e 멈춤.txt ]; then echo "멈춤 $i"; return; fi
  if [ -s "$out" ] && grep -qE '^"?수집ID"?,' "$out"; then echo "건너뜀 $i"; return; fi
  aside exec --effort medium "$(cat "../../팀분담_v2/나_성서권/prompt_${i}.txt")" > "$out" 2> "$err"
  echo "끝 $i exit=$? $(date +%H:%M)"
}
export -f run_one
printf '%s\n' 038 039 040 046 047 048 049 050 051 052 053 | xargs -P "${PAR:-3}" -I{} bash -c 'run_one "$@"' _ {}
echo "모두 끝 $(date +%H:%M)"
