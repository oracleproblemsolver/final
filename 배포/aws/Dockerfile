# 판정뱅크 라이브 서버 — AWS 프리티어(t2.micro/t3.micro, 1GB)에서 도는 정도의 경량 이미지.
#  Rust 오라클 검증기 + Java 결제 서버 + Node 금고(샤미르)를 한 컨테이너에. DB·WAS 없음.

# 1) Rust 검증기 빌드
FROM rust:1-slim AS verifier
WORKDIR /src
COPY 오라클검증기/oracle-verifier /src/oracle-verifier
RUN cd oracle-verifier && cargo build --release

# 2) 런타임 (JDK 21 + Node)
FROM eclipse-temurin:21-jre-jammy
RUN apt-get update && apt-get install -y --no-install-recommends nodejs ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV LC_ALL=C.UTF-8 LANG=C.UTF-8
# 검증기 바이너리
COPY --from=verifier /src/oracle-verifier/target/release/oracle-verifier /app/오라클검증기/oracle-verifier/target/release/oracle-verifier
# 금융 소스 + Node 금고
COPY 금융 /app/금융
# Java 컴파일 (JDK 필요 → temurin jdk 로 교체 빌드)
FROM eclipse-temurin:21-jdk-jammy AS javabuild
WORKDIR /app
ENV LC_ALL=C.UTF-8 LANG=C.UTF-8
COPY 금융 /app/금융
RUN javac -encoding UTF-8 -d /app/금융/out /app/금융/src/com/pangjeong/finance/*.java

# 3) 최종
FROM eclipse-temurin:21-jre-jammy
RUN apt-get update && apt-get install -y --no-install-recommends nodejs ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV LC_ALL=C.UTF-8 LANG=C.UTF-8 \
    판정틀_바인드=0.0.0.0 \
    판정틀_금고=/app/금융/금고/금고.js \
    판정틀_오라클=/app/오라클검증기/oracle-verifier/target/release/oracle-verifier
COPY --from=verifier /src/oracle-verifier/target/release/oracle-verifier /app/오라클검증기/oracle-verifier/target/release/oracle-verifier
COPY --from=javabuild /app/금융/out /app/금융/out
COPY 금융/금고 /app/금융/금고
COPY 금융/src /app/금융/src
EXPOSE 8099
# 금고 조각 초기화(최초 1회) 후 서버 기동
CMD node /app/금융/금고/금고.js 초기화 && java -cp /app/금융/out com.pangjeong.finance.서버 8099
