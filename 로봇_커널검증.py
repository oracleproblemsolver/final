# [초보 안내] 두 번째 계산 채널인 C 안전커널을 검증한다: (1) 정적 분석 경고 0, (2) 시험 벡터 12 만여 개에서 파이썬과 C 결과가 비트까지 같음,
# (3) 반복 횟수가 정해 둔 상한 안, (4) 코드 커버리지 100%, (5) 한 주기 판정 시간 측정.
"""로봇 커널 검증 — 두 번째 계산 채널(C 안전커널)이 믿을 만한가

    1 정적 분석     gcc -fanalyzer + 경고 전부(-Wconversion·-Wshadow·…)를 오류로, clang-tidy(bugprone·cert·
                    clang-analyzer·misc·performance·portability·readability 일부) → 경고 0 이어야 함
    2 등가 시험     시험 벡터 12만여 개 (무작위 · 경계값 · 환경 변형 · 닫힌 고리 궤적 · 유한하지 않은 입력)에서
                    Python(모델.py)과 C 가 비트 단위로 같은가 (-O2 빌드와 -O0 커버리지 빌드 둘 다)
    3 최악 경로     반복 수를 계측해 정적 상한(상자 170회 · 관절 술어 33회) 안인지, 최악 실행 시간(같은 입력 3번 중 최소의 최대)
    4 커버리지      gcov 로 C 커널의 줄·분기 커버리지
    5 틀 전체 시간  닫힌 고리에서 한 주기 판정 시간 (최대 · 99.9%) 과 주기예산
DB: 판정.db 로봇커널
"""
# json
import json
# math
import math
# os
import os
# random
import random
# re: 정규식
import re
# shutil: 파일 복사
import shutil
# subprocess
import subprocess
# sys
import sys
# tempfile
import tempfile
# time
import time

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 1계 모델 (파이썬 기준)
from 로봇 import 모델 as M  # noqa: E402
# 1계 시뮬레이터
from 로봇 import 시뮬 as S  # noqa: E402
# C 커널 연결
from 로봇 import 커널 as K  # noqa: E402
# 로봇 패턴들
from 로봇 import 패턴들 as R  # noqa: E402
# 조합
from 로봇.안전틀 import 조합  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 커널 폴더
여기 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "로봇", "커널")
# C 소스
소스 = os.path.join(여기, "안전커널.c")
# 컴파일 경고 옵션 (경고를 오류로)
경고플래그 = ["-std=c11", "-ffp-contract=off", "-fno-fast-math", "-Wall", "-Wextra", "-Wpedantic", "-Wconversion", "-Wshadow",
          "-Wdouble-promotion", "-Wcast-qual", "-Wstrict-prototypes", "-Werror"]
# clang-tidy 검사 목록
티디검사 = ("-*,bugprone-*,cert-*,clang-analyzer-*,misc-*,performance-*,portability-*,readability-braces-around-statements,"
        "readability-isolate-declaration,readability-magic-numbers")
# 상자 계산 반복 상한
상자상한 = 5 * (1 + 1 + 32)          # 면 5개 × (가(0) + 이분법(1.0 한 번 + 32회))
# 관절 술어 반복 상한
관절상한 = 1 + 32


# 정적분석(): gcc -fanalyzer 와 clang-tidy 로 위험 코드 찾기
def 정적분석():
    # 결과
    나온 = {}
    # 임시 폴더
    with tempfile.TemporaryDirectory() as d:
        # gcc 분석
        r = subprocess.run(["gcc", *경고플래그, "-O2", "-fanalyzer", "-c", 소스, "-o", os.path.join(d, "a.o")],
                           capture_output=True, text=True)
        # 결과
        나온["gcc"] = {"통과": r.returncode == 0, "경고": r.stderr.count("warning:") + r.stderr.count("error:")}
    # clang-tidy 가 있으면
    if shutil.which("clang-tidy"):
        # 실행
        r = subprocess.run(["clang-tidy", 소스, f"-checks={티디검사}", "--", "-std=c11"], capture_output=True, text=True)
        # 안전커널.c 에 대한 경고만
        경고 = [x for x in (r.stdout + r.stderr).splitlines() if "warning:" in x and "안전커널.c" in x]
        # 결과
        나온["clang-tidy"] = {"통과": not 경고, "경고": len(경고), "검사": 티디검사, "예": 경고[:5]}
    # 없으면
    else:
        # 건너뜀
        나온["clang-tidy"] = {"통과": None, "경고": None, "사유": "clang-tidy 없음"}
    # 결과
    return 나온


# 벡터들(씨앗): 시험 입력(환경, 관절각, 명령, 여유)을 여러 방식으로 많이 만든다
def 벡터들(씨앗=11):
    # 난수
    rng = random.Random(씨앗)
    # 기본 환경
    e0 = M.기본환경
    # 목록
    나온 = []

    # 넣기: 목록에 하나 추가
    def 넣기(env, q, c, d):
        나온.append((env, q, c, d))
    # 무작위 6 만 개
    for _ in range(60_000):                                    # 무작위 (관절 범위 밖 포함)
        넣기(e0, (rng.uniform(-2.6, 1.6), rng.uniform(-0.5, 3.2)), (rng.uniform(-5, 5), rng.uniform(-5, 5)),
             rng.choice((0.0, 0.006, 0.02, rng.uniform(0, 0.1))))
    # 환경을 바꾼 2 만 개
    for _ in range(20_000):                                    # 환경 변형
        env = e0._replace(주기=rng.uniform(0.001, 0.05), L1=rng.uniform(0.2, 0.6), L2=rng.uniform(0.1, 0.5),
                         표면높이=rng.uniform(-0.4, -0.1), 강성=rng.uniform(50, 5000), 최대힘=rng.uniform(1, 50),
                         최대관절속도=rng.uniform(0.1, 3), 최대끝속도=rng.uniform(0.05, 1), 추종오차=rng.uniform(0, 0.005),
                         표면변동=rng.uniform(0, 0.02))
        # 추가
        넣기(env, (rng.uniform(-2.2, 1.2), rng.uniform(0, 2.8)), (rng.uniform(-3, 3), rng.uniform(-3, 3)), rng.uniform(0, 0.02))
    # 관절 한계 근처 (위·바로 안·바로 밖)
    for i in range(2):                                         # 관절 한계 위·바로 안·바로 밖
        # 하한·상한
        for 값 in (e0.관절하한[i], e0.관절상한[i]):
            # 어긋남
            for 어긋남 in (-0.02, -0.006, -1e-9, 0.0, 1e-9, 0.006, 0.02):
                # 명령 부호
                for 부호 in (-1.0, 0.0, 1.0):
                    # 자세
                    q = [-0.5, 1.5]
                    # 한계 근처로
                    q[i] = 값 + 어긋남
                    # 명령
                    c = [0.3, -0.2]
                    # 부호 적용
                    c[i] = 부호 * 0.8
                    # 추가
                    넣기(e0, tuple(q), tuple(c), 0.006)
    # 0·아주 큰·아주 작은 명령 1 만 개
    for _ in range(10_000):                                    # 0 명령·아주 큰 명령·아주 작은 명령
        # 자세
        q = (rng.uniform(-2, 1), rng.uniform(0.1, 2.6))
        # 추가
        넣기(e0, q, rng.choice(((0.0, 0.0), (1e3, -1e3), (1e-300, 0.0), (-0.0, 0.0), (rng.uniform(-1e-6, 1e-6), 1e-7))),
             0.006)
    # 힘 한계 높이
    한계 = M.힘한계높이(e0)
    # 힘·작업 공간 경계 근처 1 만 개 (역기구학으로)
    for _ in range(10_000):                                    # 힘 한계·작업공간 경계 근처 (끝점을 경계 ±1cm 에 두기)
        # x
        x = rng.uniform(0.1, 0.6)
        # y (경계 근처)
        y = rng.choice((한계, e0.작업하한[1], e0.작업상한[1])) + rng.uniform(-0.01, 0.01)
        # cos q2
        c2 = (x * x + y * y - e0.L1 ** 2 - e0.L2 ** 2) / (2 * e0.L1 * e0.L2)
        # 풀 수 있으면
        if -1 < c2 < 1:
            # q2
            q2 = math.acos(c2)
            # q1
            q = (math.atan2(y, x) - math.atan2(e0.L2 * math.sin(q2), e0.L1 + e0.L2 * math.cos(q2)), q2)
            # 추가
            넣기(e0, q, (rng.uniform(-1, 1), rng.uniform(-1, 1)), 0.006)
    # 닫힌 고리 궤적에서 실제로 나온 (자세, 명령)
    for sd in range(12):                                       # 닫힌 고리 궤적의 실제 (상태, 제안 명령)
        # 기록 목록
        기록 = []
        # 판정기
        d = 조합(R.비례제어)()
        # 원래 제약 함수
        원 = d._제약

        # 감싸기: 제약 호출을 가로채 기록
        def 감싸기(상태, 명령, 원=원):
            기록.append((상태.q, 명령))
            return 원(상태, 명령)
        # 바꿔치기
        d._제약 = 감싸기
        # 에피소드 실행
        S.에피소드(S.틀단계(d), 목표=(rng.uniform(0.2, 0.6), rng.uniform(-0.33, 0.2)), 씨앗=sd, 편향=sd % 2 == 0, 주기수=300)
        # 기록마다
        for q, c in 기록:
            # 추가
            넣기(e0, q, c, 0.006)
    # NaN, 무한대
    nan, inf = float("nan"), float("inf")
    # 유한하지 않은 입력 (C 는 1 과 0 들을 내야)
    for 나쁨 in (nan, inf, -inf):                              # 유한하지 않은 입력 → 반환 1, 모두 0
        넣기(e0, (나쁨, 1.0), (0.1, 0.1), 0.006)
        넣기(e0, (0.0, 1.0), (나쁨, 0.1), 0.006)
        넣기(e0, (0.0, 1.0), (0.1, 0.1), 나쁨)
        넣기(e0._replace(L1=나쁨), (0.0, 1.0), (0.1, 0.1), 0.006)
    # 목록
    return 나온


# 기대값: 파이썬 모델로 계산한 기대 결과 (반환 코드, 배율 5 개)
def 기대값(env, q, c, d):
    # 유한하지 않으면
    if not all(math.isfinite(x) for x in K.환경값(env) + tuple(q) + tuple(c) + (d,)):
        # 1 과 0 들
        return 1, (0.0,) * 5
    # 배율 다섯 가지
    return 0, (M.관절속도배율(env, c), M.끝속도배율(env, c), M.관절한계배율(env, q, c, d), M.작업공간배율(env, q, c, d),
               M.접촉힘배율(env, q, c, d))


# 구동기돌리기: C 시간재기 프로그램에 벡터를 넣고 결과·통계를 받는다
def 구동기돌리기(실행파일, 벡터, 작업폴더):
    # 입력 글자 (줄마다 벡터 하나)
    글 = "\n".join(" ".join(repr(float(x)) for x in K.환경값(env) + tuple(q) + tuple(c) + (d,)) for env, q, c, d in 벡터)
    # 실행
    r = subprocess.run([실행파일], input=글.replace("nan", "nan").replace("inf", "inf"), capture_output=True, text=True,
                       cwd=작업폴더, timeout=600)
    # 출력 줄들
    줄들 = r.stdout.splitlines()
    # 통계 줄 (반복 수·시간)
    통계 = re.search(r"통계 (\d+) (\d+) (\d+) ([\d.]+) ([\d.]+)", r.stderr)
    # 결과 (16 진 실수 → 정확한 값)
    결과 = [(int(x.split()[0]), tuple(float.fromhex(v) for v in x.split()[1:])) for x in 줄들]
    # 결과와 통계
    return 결과, ({"벡터": int(통계.group(1)), "최대상자": int(통계.group(2)), "최대관절술어": int(통계.group(3)),
                 "최대ns": float(통계.group(4)), "평균ns": float(통계.group(5))} if 통계 else {"오류": r.stderr[-300:]})


# 등가와계측(벡터): 두 가지 빌드(O2, O0+커버리지)에서 파이썬과 C 결과 비교
def 등가와계측(벡터):
    # 기대 결과
    기대 = [기대값(*v) for v in 벡터]
    # 결과
    나온 = {}
    # 임시 폴더
    with tempfile.TemporaryDirectory() as d:
        # 소스 복사
        shutil.copy(소스, d)
        shutil.copy(os.path.join(여기, "시간재기.c"), d)
        # 빌드 두 가지
        빌드 = {"O2": ["-O2"], "O0_커버리지": ["-O0", "--coverage"]}
        # 빌드마다
        for 이름, 추가 in 빌드.items():
            # 실행 파일 경로
            exe = os.path.join(d, f"시간재기_{이름}")
            # 컴파일
            r = subprocess.run(["gcc", *[f for f in 경고플래그 if f != "-Wpedantic"], *추가, "-D_POSIX_C_SOURCE=199309L",
                                "-c", "시간재기.c", "-o", "시간재기.o"], capture_output=True, text=True, cwd=d)
            # 성공이면
            if r.returncode == 0:
                # 링크
                r = subprocess.run(["gcc", *추가, "-o", exe, "시간재기.o", "-lm"], capture_output=True, text=True, cwd=d)
            # 실패면
            if r.returncode != 0:
                # 기록
                나온[이름] = {"빌드오류": r.stderr[-400:]}
                # 다음
                continue
            # 실행
            결과, 통계 = 구동기돌리기(exe, 벡터, d)
            # 다른 벡터 찾기 (−0.0 과 0.0 도 구별)
            다름 = [i for i, (a, b) in enumerate(zip(결과, 기대)) if a[0] != b[0] or any(
                not (x == y and math.copysign(1, x) == math.copysign(1, y)) for x, y in zip(a[1], b[1]))]
            # 결과
            나온[이름] = dict(통계, 개수=len(결과), 다름=len(다름), 다름예=[repr(벡터[i]) for i in 다름[:3]])
            # 커버리지 빌드면
            if 이름 == "O0_커버리지":
                # gcov 실행
                gc = subprocess.run(["gcov", "-b", "시간재기.c"], capture_output=True, text=True, cwd=d)
                # 파일별로 나누기
                부분 = gc.stdout.split("File '")
                # 커널 부분
                커널 = next((x for x in 부분 if x.startswith("안전커널.c") or "안전커널.c'" in x[:80]), "")
                # 줄 비율
                줄 = re.search(r"Lines executed:([\d.]+)% of (\d+)", 커널)
                # 분기 실행 비율
                분기 = re.search(r"Branches executed:([\d.]+)% of (\d+)", 커널)
                # 분기 양쪽 비율
                참거짓 = re.search(r"Taken at least once:([\d.]+)% of (\d+)", 커널)
                # 기록
                나온["커버리지"] = {"줄%": float(줄.group(1)) if 줄 else None, "줄수": int(줄.group(2)) if 줄 else None,
                                "분기실행%": float(분기.group(1)) if 분기 else None,
                                "분기양쪽%": float(참거짓.group(1)) if 참거짓 else None,
                                "분기수": int(참거짓.group(2)) if 참거짓 else None}
                # gcov 상세 파일
                gcov파일 = os.path.join(d, "안전커널.c.gcov")
                # 있으면
                if os.path.exists(gcov파일):
                    # 읽어서
                    with open(gcov파일, encoding="utf-8", errors="replace") as f:
                        # 실행 안 된 줄 목록
                        나온["커버리지"]["안쓴줄"] = [x.strip()[:90] for x in f if x.strip().startswith("#####")][:10]
    # 결과
    return 나온


# 틀시간(주기수): 닫힌 고리에서 한 주기 판정 시간 재기
def 틀시간(주기수=3000):
    # 판정기
    d = 조합(R.비례제어, R.금지구역, R.표면근접감속, R.감속처리, R.블랙박스기록)()
    # 시간 목록
    시간들 = []

    # 잼: 단계 시간을 재는 틀단계
    class 잼(S.틀단계):
        # 단계
        def 단계(self, 패킷, 목표):
            # 시작
            t = time.perf_counter()
            # 원래 단계
            v = super().단계(패킷, 목표)
            # 기록
            시간들.append(time.perf_counter() - t)
            # 결과
            return v
    # 10 에피소드
    for sd in range(주기수 // 300):
        # 실행
        S.에피소드(잼(d.__class__()), 목표=(0.4, -0.27), 씨앗=sd, 주기수=300, 편향=True)
    # 정렬
    시간들.sort()
    # 최대·99.9%·중앙
    return {"주기": len(시간들), "최대ms": round(시간들[-1] * 1e3, 3), "99.9%ms": round(시간들[int(0.999 * len(시간들))] * 1e3, 3),
            "중앙ms": round(시간들[len(시간들) // 2] * 1e3, 3), "주기예산ms": d.주기예산 * 1e3, "주기ms": d.환경.주기 * 1e3}


# main
def main():
    # 시작 시각
    t = time.perf_counter()
    # 정적 분석
    분석 = 정적분석()
    # 벡터
    벡터 = 벡터들()
    # 등가와 계측
    등가 = 등가와계측(벡터)
    # 시간
    시간 = 틀시간()
    # O2 결과, 커버리지
    O2, 커 = 등가.get("O2", {}), 등가.get("커버리지", {})
    # 모든 조건이 맞으면 통과
    ok = (분석["gcc"]["통과"] and 분석["clang-tidy"]["통과"] is not False and O2.get("다름") == 0
          and 등가.get("O0_커버리지", {}).get("다름") == 0 and O2.get("최대상자", 1e9) <= 상자상한
          and O2.get("최대관절술어", 1e9) <= 관절상한 and (커.get("줄%") or 0) == 100.0)
    # 요약
    요약 = {"정적분석": 분석, "등가": 등가, "정적상한": {"상자": 상자상한, "관절술어": 관절상한}, "틀한주기": 시간,
          "초": round(time.perf_counter() - t, 1)}
    # DB 저장
    거부 = 저장소.기록("로봇커널", [("요약", 요약)])
    # 출력
    print(f"정적 분석: gcc -fanalyzer 경고 {분석['gcc']['경고']}, clang-tidy 경고 {분석['clang-tidy']['경고']}")
    print(f"등가: 벡터 {O2.get('개수')}개, Python≠C (O2) {O2.get('다름')}, (O0) {등가.get('O0_커버리지', {}).get('다름')}")
    print(f"최악 경로: 상자 {O2.get('최대상자')}/{상자상한}, 관절 술어 {O2.get('최대관절술어')}/{관절상한}, "
          f"커널 최대 {O2.get('최대ns', 0) / 1000:.1f}µs (평균 {O2.get('평균ns', 0) / 1000:.2f}µs)")
    print(f"C 커버리지: 줄 {커.get('줄%')}% / 분기 양쪽 {커.get('분기양쪽%')}% ({커.get('분기수')}) 안 쓴 줄 {커.get('안쓴줄')}")
    print(f"틀 한 주기(Python+C): 중앙 {시간['중앙ms']}ms, 99.9% {시간['99.9%ms']}ms, 최대 {시간['최대ms']}ms / 예산 {시간['주기예산ms']}ms")
    # 출력
    print(f"커널 검증 {'통과' if ok and not 거부 else '실패'}")
    # 결과
    return bool(ok) and not 거부


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
