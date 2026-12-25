# 분할 배치 이미지 하나 — 입구(edge) · 서비스(app) · 금고 입구(gateway) · 공격자(attacker) 가 같은 이미지를 다른 명령으로 쓴다.
#   기반: pj-base:host (기반이미지.sh — Docker Hub 에 닿지 않는 곳) 또는 --build-arg 기반=python:3.13-slim 계열 (닿는 곳, 꾸러미는 따로 설치)
# docker build -f 배포/분할/Dockerfile -t pj-app:split .   (프로젝트 뿌리에서)
ARG 기반=pj-base:host
FROM ${기반}
WORKDIR /srv/app
COPY . .
RUN rm -rf 보관 .git 실패기록 && (id pj >/dev/null 2>&1 || useradd -r -u 10001 -M -d /nonexistent -s /usr/sbin/nologin pj) \
 && mkdir -p /data /keys /vault /shard1 /shard2 /shard3 && chown 10001 /data /keys /vault /shard1 /shard2 /shard3 && chmod 700 /keys /vault /shard1 /shard2 /shard3
ENV LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 판정틀_오라클=/srv/app/오라클검증기/oracle-verifier/target/release/oracle-verifier
USER 10001
