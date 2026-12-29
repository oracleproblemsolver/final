#!/bin/bash
# 프론트/lib 의 계산 코드를 Lambda 꾸러미로 옮긴다: bash pack-lib.sh <저장소> <놓을 곳>. 파일 이름은 ASCII 로 바꾼다 (zip 안의 한글 이름을 피함).
set -euo pipefail
S=$1/프론트/lib D=$2; mkdir -p "$D"; echo '{"type":"module"}' > "$D/package.json"; R=(); i=0
for n in 파일읽기 파일검증 일괄 난제계산 성장계산 로봇판정 실험 경향 참조범위 변환 환율 화학판정 원소 sha256 머클 일괄안내 통과셈; do i=$((i+1)); cp "$S/$n.js" "$D/m$i.js"; R+=(-e "s#\./$n\.js#./m$i.js#g"); done
cp "$1/배포/aws/lambda/worker.js" "$D/worker.js"; sed -i "${R[@]}" "$D"/*.js
! grep -nE "from ['\"]\.?/?@?/?[^'\"]*[^ -~]" "$D"/*.js
