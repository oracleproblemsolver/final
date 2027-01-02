#!/bin/bash
# 판정뱅크를 Lambda + DynamoDB 로 배포한다. AWS 소유자 로그인 상태의 CloudShell(ap-southeast-2)에서:  bash deploy.sh [커밋|main]
set -euo pipefail
export AWS_PAGER= AWS_DEFAULT_REGION=ap-southeast-2 LC_ALL=C.UTF-8 LANG=C.UTF-8
N=pangjeong-bank; RT=nodejs24.x; SHA=${1:-main}; B=/tmp/bankbuild
step() { echo "== $*"; }
[ -n "${BUILD_ONLY:-}" ] || A=$(aws sts get-caller-identity --query Account --output text)   # BUILD_ONLY: 깃허브에서 꾸러미만 만든다 (.github/workflows/deploy.yml)
step build tools
sudo dnf install -y -q rust cargo java-21-amazon-corretto-devel java-21-amazon-corretto-jmods git zip >/tmp/dnf.log 2>&1 || { tail -5 /tmp/dnf.log; exit 1; }
JH=$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")
step source
rm -rf $B; mkdir -p $B/p; git init -q $B/src; cd $B/src
git fetch -q --depth 1 https://github.com/oracleproblemsolver/final $SHA; git checkout -q FETCH_HEAD
git log -1 --format="commit %h %s"; L=배포/aws/lambda
step verifier; (cd 오라클검증기/oracle-verifier; CARGO_TARGET_DIR=$B/t cargo build --release --locked 2>&1 | tail -2); cp $B/t/release/oracle-verifier $B/p/; strip $B/p/oracle-verifier || true
step java; javac -encoding UTF-8 -d $B/out 금융/src/com/pangjeong/finance/*.java
for t in 시험 수익시험 안전시험 직판시험 구독시험 거래시험 게시판시험 환불시험 경매시험 가입시험; do (cd $B; env 판정틀_금고=$B/src/금융/금고/금고.js 판정틀_오라클=$B/p/oracle-verifier java -cp $B/out com.pangjeong.finance.$t | tail -1); done
echo 'Main-Class: com.pangjeong.finance.서버' > $B/m.txt; "$JH/bin/jar" cfm $B/p/bank.jar $B/m.txt -C $B/out .
"$JH/bin/jlink" --add-modules java.base,jdk.httpserver,jdk.crypto.ec --strip-debug --no-header-files --no-man-pages --compress=zip-6 --output $B/p/jre
bash $L/pack-lib.sh $B/src $B/p/lib; cp 금융/금고/금고.js $B/p/vault.js; cp $L/index.mjs $L/buy.html $B/p/; mkdir -p ~/bank; cp $L/key-split.mjs $B/p/vault.js ~/bank/
step front; (cd 프론트; export NEXT_TELEMETRY_DISABLED=1 PUPPETEER_SKIP_DOWNLOAD=1; npm ci --no-audit --no-fund >/tmp/npm.log 2>&1 && env 판정틀_오라클=$B/p/oracle-verifier npm run build >>/tmp/npm.log 2>&1 || { tail -20 /tmp/npm.log; exit 1; }); cp -r 프론트/out $B/p/web; node $L/pack-web.mjs $B/p/web
cd $B/p; chmod -R a+rX .; rm -f ../f.zip; zip -qry ../f.zip .; ls -lh ../f.zip | awk '{print "zip",$5}'
[ -z "${BUILD_ONLY:-}" ] || { echo BUILT; exit 0; }
step table
aws dynamodb describe-table --table-name $N >/dev/null 2>&1 || aws dynamodb create-table --table-name $N --attribute-definitions AttributeName=pk,AttributeType=S --key-schema AttributeName=pk,KeyType=HASH --billing-mode PROVISIONED --provisioned-throughput ReadCapacityUnits=20,WriteCapacityUnits=20 >/dev/null
aws dynamodb wait table-exists --table-name $N
aws dynamodb update-continuous-backups --table-name $N --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true >/dev/null; aws dynamodb update-table --table-name $N --deletion-protection-enabled >/dev/null   # 35일 안의 아무 때로나 되돌릴 수 있다 (owner.sh backup)
step role
aws iam get-role --role-name $N >/dev/null 2>&1 || { aws iam create-role --role-name $N --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null; NEW=1; }
aws iam put-role-policy --role-name $N --policy-name run --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"dynamodb:GetItem\",\"dynamodb:PutItem\",\"dynamodb:UpdateItem\"],\"Resource\":\"arn:aws:dynamodb:$AWS_DEFAULT_REGION:$A:table/$N\"},{\"Effect\":\"Allow\",\"Action\":[\"logs:CreateLogStream\",\"logs:PutLogEvents\"],\"Resource\":\"arn:aws:logs:$AWS_DEFAULT_REGION:$A:log-group:/aws/lambda/$N:*\"},{\"Effect\":\"Allow\",\"Action\":\"lambda:PutFunctionConcurrency\",\"Resource\":\"arn:aws:lambda:$AWS_DEFAULT_REGION:$A:function:$N\"},{\"Effect\":\"Allow\",\"Action\":\"ssm:GetParameter\",\"Resource\":\"arn:aws:ssm:$AWS_DEFAULT_REGION:$A:parameter/$N/keyshare/*\"},{\"Effect\":\"Allow\",\"Action\":[\"ssm:GetParameter\",\"ssm:PutParameter\"],\"Resource\":\"arn:aws:ssm:$AWS_DEFAULT_REGION:$A:parameter/$N/anchor\"},{\"Effect\":\"Allow\",\"Action\":\"bedrock:InvokeModel\",\"Resource\":[\"arn:aws:bedrock:*::foundation-model/amazon.nova-micro-v1:0\",\"arn:aws:bedrock:*::foundation-model/amazon.nova-2-lite-v1:0\",\"arn:aws:bedrock:::foundation-model/amazon.nova-2-lite-v1:0\",\"arn:aws:bedrock:*:$A:inference-profile/*amazon.nova-*\"]}]}"
[ -z "${NEW:-}" ] || sleep 15
aws logs create-log-group --log-group-name /aws/lambda/$N 2>/dev/null || true
aws logs put-retention-policy --log-group-name /aws/lambda/$N --retention-in-days 7
step function
if aws lambda get-function --function-name $N >/dev/null 2>&1; then aws lambda update-function-code --function-name $N --zip-file fileb://$B/f.zip >/dev/null; aws lambda wait function-updated-v2 --function-name $N
  [ "$(aws lambda get-function-configuration --function-name $N --query Runtime --output text)" = $RT ] || aws lambda update-function-configuration --function-name $N --runtime $RT >/dev/null   # 코드는 두 버전에서 다 돌므로 코드부터 바꾸고 실행 환경을 올린다
else aws lambda create-function --function-name $N --runtime $RT --handler index.handler --architectures x86_64 --memory-size 1024 --timeout 25 --role arn:aws:iam::$A:role/$N --environment "Variables={TABLE=$N}" --zip-file fileb://$B/f.zip >/dev/null; fi
aws lambda wait function-active-v2 --function-name $N; aws lambda wait function-updated-v2 --function-name $N
step keys; node ~/bank/key-split.mjs split || echo '열쇠 나누기가 끝나지 않았습니다. 사이트는 돌고 있습니다. 위 글을 보내 주세요.'
step url
aws lambda get-function-url-config --function-name $N >/dev/null 2>&1 || aws lambda create-function-url-config --function-name $N --auth-type NONE >/dev/null
aws lambda add-permission --function-name $N --statement-id url --action lambda:InvokeFunctionUrl --principal '*' --function-url-auth-type NONE >/dev/null 2>&1 || true
aws lambda add-permission --function-name $N --statement-id urlinvoke --action lambda:InvokeFunction --principal '*' --invoked-via-function-url >/dev/null 2>&1 || true
aws lambda get-policy --function-name $N --query Policy --output text | grep -o '"Sid":"[a-z]*"' | tr '\n' ' '
U=$(aws lambda get-function-url-config --function-name $N --query FunctionUrl --output text)
echo; for p in '' api/%ED%99%98%EC%9C%A8 api/%EB%AC%B4%EA%B2%B0%EC%84%B1; do curl -s -m 40 -w ' [%{http_code} %{time_total}s]\n' "$U$p" | cut -c1-260; done
echo "runtime $(aws lambda get-function-configuration --function-name $N --query Runtime --output text)"; echo "URL $U"; echo ALLDONE
