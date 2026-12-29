# 판정뱅크 — Lambda + DynamoDB 배포

항상 켜 두는 서버 없이 Java 서버(`금융/`)를 그대로 Lambda 안에서 돌린다. 상태 파일(장부 · 수익 · 로그인제한 · 예금전표 · 충전주문)은
한 묶음으로 DynamoDB 에 저장하고, 다른 인스턴스가 먼저 저장했으면 버리고 다시 처리한다.

| 파일 | 하는 일 |
|---|---|
| `deploy.sh` | 빌드 · 시험 · 배포. CloudShell 에서 `bash deploy.sh` (커밋을 주면 그 커밋) |
| `index.mjs` | Lambda 처리기. 월 사용량이 무료 한도에 가까우면 스스로 멈춤 |
| `owner.sh` | 소유자 도구. `voucher <계좌> <통화> <금액>` 입금 전표 · `revenue` 수익 합계 |

`owner.sh` 는 AWS 소유자 권한(IAM 서명)으로만 부를 수 있고, 공개 주소로는 닿지 않는다.
