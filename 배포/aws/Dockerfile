# 판정뱅크 라이브 서버 — 가볍게. jlink 최소 JRE(필요한 모듈만) + 슬림 베이스.
#  Rust 검증기 + Java 결제 서버 + Node 금고. DB·WAS 없음. AWS 프리티어(t3.micro)에서 여유.
#  최종 이미지 ≈ 120MB 안팎(표준 JRE 이미지 ~400MB 대비 크게 가벼움), 상시 RSS 100~150MB.

# 1) Rust 오라클 검증기
FROM rust:1-slim AS verifier
WORKDIR /src
COPY 오라클검증기/oracle-verifier /src/oracle-verifier
RUN cd oracle-verifier && cargo build --release && strip target/release/oracle-verifier

# 2) Java 컴파일 + 최소 런타임(jlink): 필요한 모듈만(java.base + jdk.httpserver)
FROM eclipse-temurin:21-jdk-jammy AS jdk
WORKDIR /app
ENV LC_ALL=C.UTF-8 LANG=C.UTF-8
COPY 금융/src /app/금융/src
RUN javac -encoding UTF-8 -d /app/금융/out /app/금융/src/com/pangjeong/finance/*.java \
 && jlink --add-modules java.base,jdk.httpserver,jdk.crypto.ec \
      --strip-debug --no-header-files --no-man-pages --compress=zip-6 \
      --output /opt/minijre

# 3) 최종 — 슬림 베이스 + 슬림 node + 최소 JRE
FROM debian:stable-slim
RUN apt-get update && apt-get install -y --no-install-recommends nodejs ca-certificates \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV LC_ALL=C.UTF-8 LANG=C.UTF-8 \
    PATH=/opt/minijre/bin:$PATH \
    JAVA_TOOL_OPTIONS="-Xmx96m -XX:+UseSerialGC -XX:TieredStopAtLevel=1" \
    판정틀_바인드=0.0.0.0 \
    판정틀_금고=/app/금융/금고/금고.js \
    판정틀_오라클=/app/오라클검증기/oracle-verifier/target/release/oracle-verifier
COPY --from=jdk /opt/minijre /opt/minijre
COPY --from=jdk /app/금융/out /app/금융/out
COPY --from=verifier /src/oracle-verifier/target/release/oracle-verifier /app/오라클검증기/oracle-verifier/target/release/oracle-verifier
COPY 금융/금고 /app/금융/금고
EXPOSE 8099
# 금고 조각 초기화(최초 1회) 후 서버 기동
CMD node /app/금융/금고/금고.js 초기화 && java -cp /app/금융/out com.pangjeong.finance.서버 8099
