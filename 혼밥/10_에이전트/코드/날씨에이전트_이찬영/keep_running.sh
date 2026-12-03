#!/bin/bash
# 동성로_추가1의 수집.py를 멈추면 다시 돌린다(사람이 bat을 다시 누르는 것과 같음).
# 폴더 안 파일은 고치지 않는다.
# 다시 돌리지 않고 멈추는 경우:
#   - 막힘.txt가 생김(캡차·이용 제한·작업 멈춤 확인 못 함) → 사람이 확인
#   - 멈춤.txt가 있음 → 사람이 쉬려고 만든 것
#   - 같은 묶음이 2번 연속 멈춤 → 안내.md대로 담당자에게 알리기
#   - 모든 묶음 끝
DIR="$HOME/Desktop/_()_/honbap/동성로_추가1"
export PATH="$HOME/.local/bin:$PATH"
cd "$DIR" || exit 1

notify() {
  echo "$1"
  osascript -e "display notification \"$1\" with title \"혼밥 수집\" sound name \"Glass\"" >/dev/null 2>&1
}

first_left() {
  for p in prompt_*.txt; do
    t="${p#prompt_}"; t="${t%.txt}"
    [ -f "out_$t.csv" ] || { echo "$t"; return; }
  done
}

last_tag=""; fails=0
while true; do
  if [ -f 막힘.txt ]; then
    notify "막힘.txt가 생겨 멈췄습니다. 터미널 글과 안내.md '멈췄을 때'를 보세요."
    exit 0
  fi
  if [ -f 멈춤.txt ]; then
    echo "멈춤.txt가 있어 멈춥니다. 이어서 하려면 지우고 이 스크립트를 다시 실행하세요."
    exit 0
  fi
  tag="$(first_left)"
  if [ -z "$tag" ]; then
    notify "모두 끝났습니다. 안내.md '끝나면'대로 파일을 보내 주세요."
    exit 0
  fi
  if [ "$tag" = "$last_tag" ]; then
    fails=$((fails + 1))
  else
    last_tag="$tag"; fails=0
  fi
  if [ "$fails" -ge 2 ]; then
    notify "묶음 ${tag}가 두 번 연속 멈췄습니다. 담당자에게 알려 주세요."
    exit 0
  fi
  echo "=== $(date '+%m-%d %H:%M:%S') 묶음 ${tag}부터 시작 (재시도 $fails) ==="
  caffeinate -dims python3 -I -u 수집.py
  sleep 10
done
