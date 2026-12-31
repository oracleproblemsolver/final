#!/bin/bash
# AWS 소유자 로그인 상태의 CloudShell 에서:
#   bash owner.sh operator [회원식별번호]      실제 결제를 켠다. 판매자 정보를 물어보고 사이트에 보인다 (다시 돌리면 고친다)
#   bash owner.sh trade on|off               회원끼리의 크레딧 거래 · 경매장 · 응원을 열거나 닫는다
#   bash owner.sh cash on|off                경매장의 크레딧 ↔ 현금 거래를 열거나 닫는다 (열기 전에 금융감독원 1332 에 등록이 필요한지 묻기)
#   bash owner.sh ai                         수상한 거래를 보는 AI 가 대답하는지 확인
#   bash owner.sh reset <아이디나 회원식별번호>   비밀번호를 잊은 회원의 일회용 코드. 화면에 나온 이메일로 직접 보낸다
#   bash owner.sh admin                      관리자 아이디 · 비밀번호를 난수로 새로 정해 한 번 보여 준다. 그 아이디로 로그인하면 관리자 페이지로 간다
#   bash owner.sh keys                       열쇠 조각이 세 곳에 나뉘어 있고 장부가 잠겼는지 확인
#   bash owner.sh keys aws                   복구 조각 둘을 아마존의 다른 두 곳(SSM · S3)에 넣고 여기 파일을 지운다
#   bash owner.sh keys restore               서버 쪽 조각을 잃었을 때 복구 조각으로 되살려 다시 나눈다
#   bash owner.sh mock                       모의 결제로 되돌린다
#   bash owner.sh board <글번호> 가림|확인|지움   신고된 글 처리
#   bash owner.sh voucher <회원식별번호> <통화> <금액>  |  bash owner.sh revenue  |  bash owner.sh sales
set -euo pipefail
export LC_ALL=C.UTF-8 LANG=C.UTF-8 AWS_PAGER= AWS_DEFAULT_REGION=ap-southeast-2
N=pangjeong-bank; C=${1:-}; [ $# -gt 0 ] && shift
call() { local P O; P=$(python3 -c 'import json,sys;print(json.dumps({"cmd":sys.argv[1],"args":sys.argv[2:]}))' "$@"); O=$(mktemp); aws lambda invoke --function-name $N --cli-binary-format raw-in-base64-out --payload "$P" "$O" >/dev/null; python3 -c 'import json,sys;print(json.load(open(sys.argv[1])))' "$O"; }
# 지금 설정에 덮어쓸 것만 바꾼다 (다른 설정은 그대로)
setenv() { aws lambda get-function-configuration --function-name $N --query Environment.Variables --output json > /tmp/env.now; python3 - "$@" <<'P'
import json,sys
v=json.load(open('/tmp/env.now')) or {}
for a in sys.argv[1:]:
    k,x=a.split('=',1); v.pop(k,None)
    if x: v[k]=x
json.dump({'Variables':v},open('/tmp/env.new','w'))
P
  aws lambda update-function-configuration --function-name $N --environment file:///tmp/env.new --query LastUpdateStatus --output text >/dev/null; aws lambda wait function-updated-v2 --function-name $N; rm -f /tmp/env.now /tmp/env.new; }
ask() { local v; while :; do read -rp "$1: " v </dev/tty; v=$(echo "$v" | sed 's/^ *//;s/ *$//'); [ -n "$v" ] || [ "${2:-}" = 빈칸 ] && break; echo '  꼭 필요합니다.' >&2; done; echo "$v"; }
if [ "$C" = mock ]; then setenv OPERATOR=; echo '모의 결제로 바꿨습니다.'; exit; fi
if [ "$C" = trade ]; then case "${1:-}" in on) setenv TRADE=1; echo '회원끼리의 크레딧 거래를 열었습니다.';; off) setenv TRADE=; echo '회원끼리의 크레딧 거래를 닫았습니다.';; *) echo 'on 또는 off'; exit 1;; esac; exit; fi
if [ "$C" = cash ]; then case "${1:-}" in on) setenv CASHTRADE=1; echo '크레딧 ↔ 현금 거래를 열었습니다.';; off) setenv CASHTRADE=; echo '크레딧 ↔ 현금 거래를 닫았습니다.';; *) echo 'on 또는 off'; exit 1;; esac; exit; fi
if [ "$C" = keys ] && [ $# -gt 0 ]; then node ~/bank/key-split.mjs "$@"; exit; fi
if [ "$C" = operator ]; then
  A=${1:-}; [ -n "$A" ] || A=$(ask '회원식별번호 (내 계정에 있는 CH-판정-…)')
  [[ "$A" =~ ^CH-판정-[0-9A-F]{10}$ ]] || { echo '회원식별번호가 아닙니다. 사이트 오른쪽 위 "내 계정" 의 CH-판정-… 을 넣으세요.'; exit 1; }
  [ "$(call check "$A")" = 연결됨 ] || { echo '이 계좌에 페이앱이 연결돼 있지 않습니다. 사이트의 직접 판매(/sell/) 화면에서 먼저 연결하세요.'; exit 1; }
  echo; echo '판매자 정보를 넣으세요. 법에 따라 사이트에 그대로 보입니다. 주민등록번호 · 비밀번호는 넣지 마세요.'
  S1=$(ask '상호'); S2=$(ask '대표자 이름'); S3=$(ask '주소'); S4=$(ask '전화번호'); S5=$(ask '이메일'); S6=$(ask '사업자등록번호 (없으면 Enter)' 빈칸); S7=$(ask '통신판매업 신고번호 (없으면 Enter)' 빈칸)
  J=$(python3 -c 'import json,sys;print(json.dumps({k:v[:120] for k,v in zip(["상호","대표자","주소","전화","이메일","사업자등록번호","통신판매업"],sys.argv[1:]) if v},ensure_ascii=False))' "$S1" "$S2" "$S3" "$S4" "$S5" "$S6" "$S7")
  echo; echo "$J"; read -rp '이대로 실제 결제를 켤까요? (y/n) ' Y </dev/tty; [ "$Y" = y ] || { echo '켜지 않았습니다.'; exit 1; }
  setenv "OPERATOR=$A" "SELLER=$J"; echo '실제 결제를 켰습니다. 크레딧 화면에서 1,000원을 결제해 확인하세요.'; exit
fi
call "$C" "$@"
