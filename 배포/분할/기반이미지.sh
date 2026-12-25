#!/usr/bin/env bash
# 기반 이미지 pj-base:host — Docker Hub 에 닿지 못하는 곳(이 실험을 돌린 작업 공간)에서, 이 컴퓨터에 깔린 것만 떠서 만든다.
#   들어가는 것: 시스템 라이브러리 · Python 3.13 표준 라이브러리 + 앱이 쓰는 꾸러미(requirements.in) · Java(LeanJ) · nginx · openssl
#   Docker Hub 에 닿는 곳에서는 이 스크립트 대신 배포/Dockerfile 의 공식 기반(python:3.13-slim)을 쓰면 된다.
set -euo pipefail
R=$(mktemp -d)
trap 'rm -rf "$R"' EXIT
담기() { for p in "$@"; do [ -e "$p" ] || continue; mkdir -p "$R$(dirname "$p")"; cp -a "$p" "$R$p"; done; }
담기 /usr/bin /usr/sbin /usr/lib/x86_64-linux-gnu /usr/lib64 /usr/lib/jvm /usr/lib/locale /usr/lib/nginx /usr/lib/ssl \
     /usr/share/zoneinfo /usr/share/ca-certificates /usr/share/nginx /etc /usr/local/bin /usr/local/lib/libpython3.13.so* \
     /usr/lib/os-release /usr/share/java
rm -f "$R/etc/ld.so.preload"   # 이 작업 공간 전용 설정은 이미지에 넣지 않는다
for l in bin lib lib64 sbin; do ln -s "usr/$l" "$R/$l"; done
# Python: 표준 라이브러리 (꾸러미 폴더 빼고) + 앱이 쓰는 꾸러미만
mkdir -p "$R/usr/local/lib/python3.13"
tar -C /usr/local/lib/python3.13 --exclude=./dist-packages --exclude=./site-packages --exclude='*/__pycache__' --exclude=./test -cf - . | tar -C "$R/usr/local/lib/python3.13" -xf -
P=/usr/local/lib/python3.13/dist-packages
mkdir -p "$R$P"; ln -s dist-packages "$R/usr/local/lib/python3.13/site-packages"
for pkg in cryptography cffi _cffi_backend pycparser waitress numpy numpy.libs scipy scipy.libs sympy mpmath; do
  for x in "$P/$pkg" "$P/$pkg"-*.dist-info "$P/$pkg".*.so "$P/$pkg"*.cpython-313*.so; do [ -e "$x" ] && cp -a "$x" "$R$P/"; done
done
mkdir -p "$R/tmp" "$R/var/lib/nginx" "$R/var/log/nginx" "$R/run" "$R/srv" && chmod 1777 "$R/tmp"
tar -C "$R" -cf - . | docker import -c 'ENV PATH=/usr/local/bin:/usr/bin:/usr/sbin LC_ALL=C.UTF-8' - pj-base:host
docker run --rm pj-base:host python3 -c "import cryptography, waitress, numpy, scipy, sympy, mpmath, sqlite3, ssl; print('pj-base:host 준비됨')"
