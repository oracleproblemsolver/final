# docker build -f 배포/Dockerfile .   (프로젝트 뿌리에서)
FROM rust:1-slim-trixie AS rust
WORKDIR /b
COPY 오라클검증기/oracle-verifier .
RUN cargo build --release --locked

FROM python:3.13-slim-trixie AS java
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-21-jdk-headless
COPY . /b
RUN cd /b && LC_ALL=C.UTF-8 python -c "import 준비; 준비.편집기(); 준비.린()"

FROM python:3.13-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-21-jre-headless && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt
WORKDIR /srv/app
COPY . .
COPY --from=java /b/린/준비됨 린/준비됨
COPY --from=rust /b/target/release/oracle-verifier /srv/oracle-verifier
RUN rm -rf 린/LeanAndroid/app/src/main/assets 보관 && useradd -r -u 10001 pj && mkdir /data /keys && chown pj /data /keys && chmod 700 /keys
ENV LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 판정틀_오라클=/srv/oracle-verifier
USER 10001
CMD ["python", "-m", "웹.서버", "--host", "0.0.0.0", "--db", "/data/웹.db", "--public", "svc.example", "--trusted-proxy", "172.30.0.2"]
