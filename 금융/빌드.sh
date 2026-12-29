#!/usr/bin/env bash
# 판정코인 빌드·시험 — 블록체인 판정기(오라클 검증기)로 체결. 검증기 먼저 빌드하면 실판정이 돈다.
set -e
cd "$(dirname "$0")"
javac -encoding UTF-8 -d out src/com/pangjeong/finance/*.java
java -cp out com.pangjeong.finance.시험
