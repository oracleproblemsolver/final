#!/bin/bash
# bash owner.sh voucher <계좌번호> <통화> <금액>  |  bash owner.sh revenue  |  bash owner.sh operator <계좌번호>   크레딧 결제를 받을 운영자 계좌(페이앱 연결된 계좌)를 정함  |  bash owner.sh board <글번호> 가림|확인|지움   신고된 글 처리      (AWS 소유자 로그인 상태의 CloudShell 에서)
set -euo pipefail
C=$1; shift; O=$(mktemp)
if [ "$C" = operator ]; then [[ "$1" =~ ^CH-판정-[0-9A-F]{10}$ ]] || { echo '계좌번호를 확인하세요'; exit 1; }
  aws lambda update-function-configuration --region ap-southeast-2 --function-name pangjeong-bank --environment "{\"Variables\":{\"TABLE\":\"pangjeong-bank\",\"OPERATOR\":\"$1\"}}" --query LastUpdateStatus --output text; exit; fi
P=$(python3 -c 'import json,sys;print(json.dumps({"cmd":sys.argv[1],"args":sys.argv[2:]}))' "$C" "$@")
aws lambda invoke --region ap-southeast-2 --function-name pangjeong-bank --cli-binary-format raw-in-base64-out --payload "$P" "$O" >/dev/null
python3 -c 'import json,sys;print(json.load(open(sys.argv[1])))' "$O"
