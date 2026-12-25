> 자동 생성 초안 (2026-12-16, `python 인증자료_생성.py`). 서명·승인 전에는 효력이 없다.

# SOUP (출처를 아는 외부 소프트웨어)

| 이름 | 판본 | 쓰임 | 안전 관련성 |
|---|---|---|---|
| CPython | 3.13.18 | 실행 환경 (틀·패턴·모델) | 높음 — 판정 경로 전체 |
| NumPy | 2.5.3 | 엔진의 배열 검사(판정틀 쪽), 로봇 판정 경로는 쓰지 않음 | 낮음 |
| glibc libm | glibc-2.39 | sin·cos·sqrt (Python·C 두 채널 모두) | 높음 — 공통 원인 (두 채널이 같은 libm) |
| GCC | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | C 커널 컴파일 (-ffp-contract=off) | 중간 — 두 번째 채널 |
| SQLite | 3.53.1 | 판정.db (기록·검증 증거) | 낮음 — 판정 경로 밖 |
| OpenSSL (hashlib·hmac) | OpenSSL 3.5.9 29 Sep 2026 | 블랙박스·무결성 프록시의 SHA-256·HMAC | 중간 |
| coverage.py | 7.18.0 | 시험 도구 (커버리지) | 도구 |
| mpmath | 1.4.1 | 시험 도구 (libm 검증의 50자리 참값) | 도구 |
| clang-tidy | Ubuntu LLVM version 18.1.3 | 시험 도구 (정적 분석) | 도구 |
| gcov | gcov (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | 시험 도구 (C 커버리지) | 도구 |

요구 사항과 알려진 결함 목록 검토는 사람이 판본마다 한다 (IEC 62304 7.1.3).
