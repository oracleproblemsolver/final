#!/bin/bash
# 한 번만: 깃허브의 배포 작업(.github/workflows/deploy.yml)이 이 함수의 코드만 바꿀 수 있게 연결한다. AWS 소유자의 CloudShell 에서  bash autodeploy.sh
#   비밀번호나 열쇠를 깃허브에 두지 않는다. 깃허브가 그때그때 내는 증명(OIDC)을 이 저장소의 main 가지에서 온 것만 받는다.
#   끊으려면:  bash autodeploy.sh off
set -euo pipefail
export AWS_PAGER= AWS_DEFAULT_REGION=ap-southeast-2 LC_ALL=C.UTF-8 LANG=C.UTF-8
N=pangjeong-bank; R=$N-deploy; H=token.actions.githubusercontent.com; A=$(aws sts get-caller-identity --query Account --output text); P=arn:aws:iam::$A:oidc-provider/$H
if [ "${1:-}" = off ]; then aws iam delete-role-policy --role-name $R --policy-name deploy; aws iam delete-role --role-name $R; echo '깃허브 자동 배포를 끊었습니다.'; exit; fi
aws iam get-open-id-connect-provider --open-id-connect-provider-arn $P >/dev/null 2>&1 || aws iam create-open-id-connect-provider --url https://$H --client-id-list sts.amazonaws.com >/dev/null
TRUST="{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Principal\":{\"Federated\":\"$P\"},\"Action\":\"sts:AssumeRoleWithWebIdentity\",\"Condition\":{\"StringEquals\":{\"$H:aud\":\"sts.amazonaws.com\",\"$H:sub\":\"repo:oracleproblemsolver@129237908/final@1511138100:ref:refs/heads/main\"}}}]}"
if aws iam get-role --role-name $R >/dev/null 2>&1; then aws iam update-assume-role-policy --role-name $R --policy-document "$TRUST"; else aws iam create-role --role-name $R --assume-role-policy-document "$TRUST" --max-session-duration 3600 >/dev/null; fi
aws iam put-role-policy --role-name $R --policy-name deploy --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"lambda:UpdateFunctionCode\",\"lambda:GetFunction\"],\"Resource\":\"arn:aws:lambda:$AWS_DEFAULT_REGION:$A:function:$N\"}]}"
echo '연결했습니다. 이제 깃허브에서 배포합니다.'
