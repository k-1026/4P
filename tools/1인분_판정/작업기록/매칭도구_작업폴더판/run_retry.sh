#!/usr/bin/env bash
# run_all.sh 개선판 (2026-11-23, 병목 B1): 동시 실행 수를 줄이고, 사용 한도(429)가 나면 쉬었다가 자동으로 다시 한다.
# 쓰는 법: bash run_retry.sh [동시실행수=2] [최대재시도=6] [쉬는분=15]   (이 폴더에서)
# - 결과에 "수집ID" 머리줄이 있고 rate_limit 오류가 없는 묶음은 건너뛴다.
# - rate_limit 오류가 난 결과는 사용한도실패_보관_20261123/자동/ 로 옮긴 뒤 다시 돌린다.
cd "$(dirname "$0")"
P="${1:-2}"; MAXTRY="${2:-6}"; WAIT="${3:-15}"
mkdir -p 사용한도실패_보관_20261123/자동
done_ok() { [ -s "out_$1.csv" ] && grep -q '"수집ID"' "out_$1.csv" && ! grep -q 'rate_limit_error' "out_$1.csv"; }
run_one() {
  p="$1"; i="${p#prompt_}"; i="${i%.txt}"
  if done_ok "$i"; then echo "건너뜀 $i"; return; fi
  aside exec --effort medium "$(cat "$p")" > "out_${i}.csv" 2> "err_${i}.txt"
  echo "끝 $i exit=$? $(date +%H:%M)"
}
export -f run_one done_ok
for try in $(seq 1 "$MAXTRY"); do
  echo "== $try회차 $(date +%H:%M)"
  ls prompt_*.txt | xargs -P "$P" -I{} bash -c 'run_one "$@"' _ {}
  left=""
  for p in prompt_*.txt; do i="${p#prompt_}"; i="${i%.txt}"
    if ! done_ok "$i"; then
      left="$left $i"
      if [ -f "out_$i.csv" ] && grep -q 'rate_limit_error' "out_$i.csv"; then
        mv "out_$i.csv" "사용한도실패_보관_20261123/자동/out_${i}_${try}회.csv"; mv "err_$i.txt" "사용한도실패_보관_20261123/자동/err_${i}_${try}회.txt" 2>/dev/null
      fi
    fi
  done
  if [ -z "$left" ]; then echo "모두 끝 $(date +%H:%M)"; exit 0; fi
  echo "남은 묶음:$left → ${WAIT}분 쉼"
  sleep $((WAIT * 60))
done
echo "재시도 다 씀. 남은 묶음:$left"
