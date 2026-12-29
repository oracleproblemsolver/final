#!/bin/bash
# bash owner.sh voucher <계좌번호> <통화> <금액>  |  bash owner.sh revenue      (AWS 소유자 로그인 상태의 CloudShell 에서)
set -euo pipefail
C=$1; shift; O=$(mktemp)
P=$(python3 -c 'import json,sys;print(json.dumps({"cmd":sys.argv[1],"args":sys.argv[2:]}))' "$C" "$@")
aws lambda invoke --region ap-southeast-2 --function-name pangjeong-bank --cli-binary-format raw-in-base64-out --payload "$P" "$O" >/dev/null
python3 -c 'import json,sys;print(json.load(open(sys.argv[1])))' "$O"
