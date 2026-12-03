#!/bin/sh
# 혼밥친구를 켠다 (Mac · Linux): sh 실행.sh
cd "$(dirname "$0")" || exit 1
echo "혼밥친구를 켭니다. 브라우저에서 http://localhost:8770 이 열려요. 끄려면 Ctrl+C"
exec python3 실행.py "$@"
