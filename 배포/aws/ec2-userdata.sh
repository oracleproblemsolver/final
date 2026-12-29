#!/bin/bash
# AWS EC2 프리티어(t3.micro, Amazon Linux 2023) user-data — 판정뱅크를 Docker 로 띄운다.
# EC2 인스턴스 시작 때 "고급 세부 정보 > 사용자 데이터" 에 붙여넣으면 부팅 시 1회 실행된다.
# 보안그룹은 443(HTTPS)만 열고 8099 는 열지 말 것(프록시 뒤 루프백).
set -euxo pipefail

dnf install -y docker git nginx
systemctl enable --now docker

# 저장소 받기 (공개 저장소)
cd /opt
git clone --depth 1 https://github.com/oracleproblemsolver/final.git 판정틀 || (cd 판정틀 && git pull)
cd /opt/판정틀

# 가벼운 이미지 빌드(jlink 최소 JRE) 후 컨테이너 기동, 계좌 XML 은 볼륨에 영속화
docker build -f 배포/aws/Dockerfile -t 판정뱅크 .
docker rm -f 판정뱅크 2>/dev/null || true
docker run -d --restart unless-stopped --name 판정뱅크 \
  -p 127.0.0.1:8099:8099 -v 판정뱅크data:/app/금융/data 판정뱅크

# nginx 리버스 프록시 — 저장소의 배포/프록시/nginx.conf 를 쓰거나 아래 최소 설정
cat > /etc/nginx/conf.d/판정뱅크.conf <<'NGINX'
server {
  listen 80 default_server;
  # TLS 는 certbot 으로: certbot --nginx -d <도메인>
  location /api/ { proxy_pass http://127.0.0.1:8099; proxy_set_header Host $host; }
  location / { return 200 "판정뱅크 백엔드 가동 중. /api/ 로 호출하세요.\n"; add_header Content-Type text/plain; }
}
NGINX
# 기본 server 블록과 충돌 방지
sed -i 's/listen       80 default_server;/listen 8081;/' /etc/nginx/nginx.conf || true
systemctl enable --now nginx
systemctl restart nginx

echo "판정뱅크 배포 완료 — 보안그룹에서 443 만 열고 certbot 으로 TLS 발급 후 프론트 API 를 https://<도메인>/api 로."
