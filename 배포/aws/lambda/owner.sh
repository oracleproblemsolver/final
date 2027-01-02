#!/bin/bash
# AWS 소유자 로그인 상태의 CloudShell 에서:
#   bash owner.sh operator [회원식별번호]      실제 결제를 켠다. 판매자 정보를 물어보고 사이트에 보인다 (다시 돌리면 고친다)
#   bash owner.sh trade on|off               회원끼리의 크레딧 거래 · 경매장 · 응원을 열거나 닫는다
#   bash owner.sh cash on|off                경매장의 크레딧 ↔ 현금 거래를 열거나 닫는다 (열기 전에 금융감독원 1332 에 등록이 필요한지 묻기)
#   bash owner.sh ai                         수상한 거래를 보는 AI 가 대답하는지 확인
#   bash owner.sh reset <아이디나 회원식별번호>   비밀번호를 잊은 회원의 일회용 코드. 화면에 나온 이메일로 직접 보낸다
#   bash owner.sh admin                      관리자 아이디 · 비밀번호를 난수로 새로 정해 한 번 보여 준다. 그 아이디로 로그인하면 관리자 페이지로 간다
#   bash owner.sh integrity [확인]            크레딧 장부가 맞는지 확인. 멈춘 까닭을 살펴본 뒤 '확인' 을 붙이면 지금을 기준으로 다시 연다
#   bash owner.sh protect                    한 번만: DB 자동 백업(35일)과 삭제 막기를 켜고, 장부의 마지막 해시를 DB 바깥(SSM)에도 적게 한다
#   bash owner.sh backup ['2027-01-02 15:00']   백업 상태 보기. 한국 시각을 붙이면 장부와 게시판을 그때로 되돌린다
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
backup_state() { aws dynamodb describe-continuous-backups --table-name $N --query "ContinuousBackupsDescription.PointInTimeRecoveryDescription.$1" --output text; }
if [ "$C" = backup ]; then
  [ "$(backup_state PointInTimeRecoveryStatus)" = ENABLED ] || { echo '백업이 꺼져 있습니다. bash owner.sh protect 로 켜세요.'; exit 1; }
  kst() { TZ=Asia/Seoul date -d "$1" '+%Y-%m-%d %H:%M'; }; F=$(backup_state EarliestRestorableDateTime); E=$(backup_state LatestRestorableDateTime); echo "백업 켜짐. 되돌릴 수 있는 때(한국 시각): $(kst "$F") ~ $(kst "$E")"; [ $# -gt 0 ] || exit 0
  W=$(TZ=Asia/Seoul date -d "$1" +%s) || exit 1; [ "$W" -ge "$(date -d "$F" +%s)" ] && [ "$W" -le "$(date -d "$E" +%s)" ] || { echo '그때로는 되돌릴 수 없습니다.'; exit 1; }
  echo "장부와 게시판을 $(kst "@$W") 로 되돌립니다. 그 뒤의 가입 · 결제 · 거래 · 글은 사이트에서 사라집니다. 페이앱에서 이미 받은 돈은 그대로이니 그 사이의 결제는 따로 챙기세요."; read -rp '되돌릴까요? (되돌림 이라고 쓰기) ' Y </dev/tty; [ "$Y" = 되돌림 ] || { echo '그만뒀습니다.'; exit 1; }
  R=$N-restore-$(date +%s); D=$(mktemp -d); trap 'rm -rf "$D"' EXIT; echo '그때의 표를 따로 되살립니다. 10분쯤 걸립니다.'
  aws dynamodb restore-table-to-point-in-time --source-table-name $N --target-table-name "$R" --restore-date-time "$W" --billing-mode-override PAY_PER_REQUEST >/dev/null
  until [ "$(aws dynamodb describe-table --table-name "$R" --query Table.TableStatus --output text)" = ACTIVE ]; do sleep 15; printf .; done; echo
  for K in state board; do aws dynamodb get-item --table-name "$R" --key "{\"pk\":{\"S\":\"$K\"}}" --consistent-read --output json > "$D/$K"; done
  python3 - "$D" "$N" <<'P'
import json,sys,os
d,n=sys.argv[1:]; put=[]
for k in ('state','board'):
    x=open(d+'/'+k).read().strip(); i=json.loads(x).get('Item') if x else None
    if i: put.append({'Put':{'TableName':n,'Item':i}})
if not put or put[0]['Put']['Item']['pk']['S']!='state': sys.exit('그때의 장부가 없습니다. 아무것도 바꾸지 않았습니다.')
json.dump(put,open(d+'/put','w'))
P
  aws dynamodb transact-write-items --transact-items "file://$D/put" >/dev/null; aws dynamodb delete-table --table-name "$R" >/dev/null
  echo '되돌렸습니다. 지금은 옛 장부라 크레딧 거래와 환불이 멈춰 있습니다. 아래를 보고 맞으면  bash owner.sh integrity 확인  으로 여세요.'; call integrity; exit; fi
if [ "$C" = protect ]; then A=$(aws sts get-caller-identity --query Account --output text)
  aws iam put-role-policy --role-name $N --policy-name anchor --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"ssm:GetParameter\",\"ssm:PutParameter\"],\"Resource\":\"arn:aws:ssm:$AWS_DEFAULT_REGION:$A:parameter/$N/anchor\"}]}"
  aws dynamodb update-continuous-backups --table-name $N --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true >/dev/null; aws dynamodb update-table --table-name $N --deletion-protection-enabled >/dev/null; echo "DB 자동 백업: $(backup_state PointInTimeRecoveryStatus) (최근 35일)"
  echo '장부 확인을 켭니다. 1분쯤 걸립니다.'; for _ in 1 2 3 4 5 6; do sleep 8; O=$(call integrity); case "$O" in *꺼짐*) ;; *) break;; esac; done; echo "$O"; exit; fi
call "$C" "$@"
