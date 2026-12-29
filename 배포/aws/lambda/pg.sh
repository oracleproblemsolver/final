#!/bin/bash
# 토스페이먼츠 열쇠를 Lambda 환경변수에 등록한다. 시크릿 키는 화면·명령 기록·저장소에 남지 않는다.
# 개발자센터 > API 키 의 '주문서형, 결제창형 연동 키' 한 세트를 넣는다:  bash pg.sh        끄기:  bash pg.sh off
# 테스트 키는 테스트 장부, 라이브 키는 실거래 장부를 쓴다. 끄면 쓰던 장부는 그대로 두고 충전만 닫는다.
set -euo pipefail
umask 077; T=$(mktemp); trap 'rm -f "$T"' EXIT
C=; S=
if [ "${1:-}" != off ]; then
  read -rp '클라이언트 키 (test_gck_… 또는 live_gck_…): ' C; read -rsp '시크릿 키 (입력해도 보이지 않음): ' S; echo
  [[ $C =~ ^(test|live)_(g?)ck_[A-Za-z0-9_]+$ ]] || { echo '클라이언트 키 꼴이 아닙니다'; exit 1; }
  P=${BASH_REMATCH[1]}_${BASH_REMATCH[2]}; [[ $S =~ ^${P}sk_[A-Za-z0-9_]+$ ]] || { echo "시크릿 키가 클라이언트 키와 같은 세트(${P}sk_…)가 아닙니다"; exit 1; }
  if [[ $C == live_* ]]; then read -rp '실제 돈이 결제됩니다. 계속하려면 live 를 입력: ' A; [ "$A" = live ] || exit 1; fi
fi
G=test; [[ $C != live_* ]] || G=live
[ -n "$C" ] || G=$(aws lambda get-function-configuration --region ap-southeast-2 --function-name pangjeong-bank --query 'Environment.Variables.LEDGER' --output text)
G=$G C=$C S=$S python3 -c 'import json,os;c,s,g=(os.environ[k] for k in "CSG");v={"TABLE":"pangjeong-bank","LEDGER":"live" if g=="live" else "test"};v.update({"TOSS_CLIENT_KEY":c,"TOSS_SECRET_KEY":s} if s else {});print(json.dumps({"Variables":v}))' > "$T"
aws lambda update-function-configuration --region ap-southeast-2 --function-name pangjeong-bank --environment "file://$T" --query LastUpdateStatus --output text
aws lambda wait function-updated-v2 --region ap-southeast-2 --function-name pangjeong-bank
echo "완료"
