# [초보 안내] 컴퓨터의 실수 계산(부동소수점)은 반올림이 있어 z3 증명(실수 위)과 틈이 생긴다. 이 틈을 유리수(분수)와 구간 산술로 '답마다' 엄밀히 확인한다.
# (1) sin·cos 두 채널이 참값에서 1 ulp 안인가, (2) Rust 의 π/2 상수 오차, (3) 인증된 결정의 실제 경로가 모든 제약 안인가(반례 0), (4) RK4 적분의 안정성.
"""로봇_구간검증 — 부동소수점 반올림 틈을 칼럼의 도구(유리수 정확 산술 · 나머지 사다리 · π 연분수 · mod 4 규칙)로 닫는다
DB 로봇구간검증

z3 증명(로봇_증명)은 실수 위의 식만 다룬다. 실제 계산은 부동소수점이고, 기구학 상자는 삼각함수의 테일러 나머지에 기댄다.
여기서는 그 틈을 '답마다 엄밀하게' 확인한다 — 결과는 칼럼처럼 증명 / 반례 / 미결 의 세 갈래.

1. 삼각함수: 채널 A(libm)·채널 B(자체 fdlibm) 의 sin·cos 를 나머지 사다리로 묶은 참값 구간(폭 ~1e−30) 과 비교 → 오차 ulp
2. π: 연분수 수렴분수가 π 를 묶는 구간(폭 ~1e−35) 으로 Rust 축약 상수 (π/2 = PIO2_1 + PIO2_1T …) 의 오차를 잰다
3. 결정의 참 경로: 부동소수점으로 '인증' 된 결정마다, 실제 경로 (걸음 + 제동 = 관절 공간 선분 q + s·h·v, 0 ≤ s ≤ σ끝)
   를 측정 불확실 δ + 2E 의 관을 두른 관절 구간으로 잘게 나눠, 끝 위치를 엄밀 구간으로 계산해 모든 제약을 확인한다.
   반례가 0 이면 '부동소수점 인증 ⇒ 실수 세계에서 안전' 이 그 표본마다 증명된다 (반올림·테일러 상자의 틈 포함).
4. mod 4 규칙: 장치 시뮬레이터의 RK4 가 그 걸음에서 안정한지. |R(iy)|² = 1 − y⁶/72 + y⁸/576 을 유리수 다항식으로
   정확히 펼쳐 확인하고, 실축 쪽 가장 빠른 모드(쿨롱 마찰 tanh 의 기울기)의 hλ 에서 |R| ≤ 1 을 구간으로 증명한다.
"""
# math
import math
# os
import os
# random
import random
# struct: 실수를 비트로
import struct
# subprocess
import subprocess
# sys
import sys
# time
import time
# Fraction: 분수
from fractions import Fraction

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 구간 산술 모듈
from 로봇 import 구간 as I  # noqa: E402
# 2계 모델
from 로봇.고차 import 모델2 as M  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# 감시기 경로
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")


# ulp(x): x 다음 실수까지의 간격 (가장 작은 반올림 단위)
def ulp(x):
    # 절댓값
    x = abs(x)
    # 0 이면
    if x == 0.0:
        # 가장 작은 양수
        return 5e-324
    # 비트 정수로
    b = struct.unpack("<q", struct.pack("<d", x))[0]
    # 다음 실수와의 차
    return struct.unpack("<d", struct.pack("<q", b + 1))[0] - x


# ulp오차(f, 참): 계산값 f 가 참값 구간에서 몇 ulp 떨어졌나
def ulp오차(f, 참):
    """f 가 참값 구간에서 몇 ulp 떨어졌나 (구간 안이면 0)"""
    # 분수로
    F = Fraction(f)
    # 구간 안이면
    if 참.아래() <= F <= 참.위():
        # 0
        return 0.0
    # 가까운 끝까지 거리
    d = min(abs(F - 참.아래()), abs(F - 참.위()))
    # ulp 단위로
    return float(d / Fraction(ulp(f)))


# 1. 삼각함수
# ── 1. 삼각함수 ──
# 삼각함수(): 무작위 x 에서 두 채널 sin·cos 의 오차
def 삼각함수(개수=4000):
    # 감시기가 없으면
    if not os.path.exists(RT):
        # 빌드
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.join(루트, "로봇", "실시간"), timeout=600)
    # 난수
    rng = random.Random(3)
    # x 목록
    xs = []
    # 개수만큼
    for i in range(개수):
        # 홀수 번째
        if i % 2:
            # 무작위
            xs.append(rng.uniform(-15, 15))
        # 짝수 번째: π/2 배수 바로 옆 (계산이 어려운 곳)
        else:   # π/2 배수 바로 옆 (축약이 어려운 곳)
            # π/2 배수
            y = rng.randrange(-9, 10) * math.pi / 2
            # 몇 칸 옆으로
            for _ in range(rng.randrange(0, 4)):
                # 다음 실수로
                y = math.nextafter(y, rng.choice((-math.inf, math.inf)))
            # 추가
            xs.append(y)
    # Rust trig 모드로 자체 sin·cos 계산
    out = subprocess.run([RT, "trig"], input="\n".join(map(repr, xs)) + "\n", capture_output=True, text=True,
                         timeout=120).stdout.split("\n")
    # 최악 오차
    최악 = {"libm": 0.0, "자체": 0.0}
    # x 마다
    for x, l in zip(xs, out):
        # Rust 결과
        s_b, c_b = map(float, l.split())
        # 점 구간
        X = I.구간.수(x)
        # 참값 구간
        참s, 참c = I.sin(X), I.cos(X)
        # libm 오차
        최악["libm"] = max(최악["libm"], ulp오차(math.sin(x), 참s), ulp오차(math.cos(x), 참c))
        # 자체 오차
        최악["자체"] = max(최악["자체"], ulp오차(s_b, 참s), ulp오차(c_b, 참c))
    # 결과 (1 ulp 이하면 통과)
    return {"표본": len(xs), "libm_최악ulp": round(최악["libm"], 3), "자체_최악ulp": round(최악["자체"], 3),
            "통과": 최악["libm"] <= 1.0 and 최악["자체"] <= 1.0}


# 2. π
# ── 2. π ──
# π검사(): π 구간과 Rust 상수 확인
def π검사():
    # π 를 묶는 구간
    a, b = I.π구간()
    # 연분수 수렴분수들
    수렴 = I.π수렴분수()
    # 수렴분수가 번갈아 π 를 묶는가
    번갈음 = all((수렴[i] < b) if i % 2 == 0 else (수렴[i] > a) for i in range(len(수렴)))
    # π/2 구간
    반 = (a / 2, b / 2)
    # re
    import re
    # Rust 소스
    src = open(os.path.join(루트, "로봇", "실시간", "src", "trig.rs")).read()
    # 상수들 읽기
    k = {m.group(1): Fraction(float(m.group(2).replace("_", ""))) for m in re.finditer(r"const (PIO2_\w+): f64 = ([\d._e+-]+);", src)}
    # 한 단계 상수 합
    합1 = k["PIO2_1"] + k["PIO2_1T"]                                                 # 한 단계 축약이 쓰는 π/2
    # 세 단계 상수 합
    합3 = k["PIO2_1"] + k["PIO2_2"] + k["PIO2_3"] + k["PIO2_3T"]                      # 세 단계 축약이 쓰는 π/2
    # 오차
    오차1 = max(abs(합1 - 반[0]), abs(합1 - 반[1]))
    # 오차
    오차3 = max(abs(합3 - 반[0]), abs(합3 - 반[1]))
    # 결과
    return {"수렴분수": len(수렴), "π구간폭": float(b - a), "번갈아묶음": 번갈음, "333/106<π<355/113": a > Fraction(333, 106) and b < Fraction(355, 113),
            "PIO2_1+1T 오차": float(오차1), "PIO2 세단계 오차": float(오차3),
            "통과": 번갈음 and float(오차1) < 1e-26 and float(오차3) < 1e-46}


# 3. 결정의 참 경로
# ── 3. 결정의 참 경로 ──
# 관절구간: 경로 조각 [s0, s1] 의 관절각 구간 (관 ρ 포함)
def 관절구간(env, q, v, ρ, s0, s1):
    # 주기
    h = Fraction(env.주기)
    # 구간 목록
    Q = []
    # 관절마다
    for i in range(len(q)):
        # 조각 양 끝
        a, b = q[i] + s0 * h * Fraction(v[i]), q[i] + s1 * h * Fraction(v[i])
        # 구간
        Q.append(I.구간.사이(min(a, b) - ρ, max(a, b) + ρ))
    # 결과
    return Q


# 끝과기울기(env, Q, v): 관절 구간에서 끝 위치와 경로 방향 미분의 구간
def 끝과기울기(env, Q, v):
    """끝 위치 (x, y) 와 경로 방향 미분 (dx/ds, dy/ds) 의 구간 — w_j = h·Σ_(i≤j) v_i"""
    # 0 구간들
    x = y = dx = dy = I.구간(0)
    # 누적 각
    θ = I.구간(0)
    # 누적 각속도
    w = Fraction(0)
    # 관절마다
    for j in range(len(env.L)):
        # 각 누적
        θ = θ + Q[j]
        # 각속도 누적
        w += Fraction(env.주기) * Fraction(v[j])
        # cos, sin 구간
        c, s = I.cos(θ), I.sin(θ)
        # x
        x = x + env.L[j] * c
        # y
        y = y + env.L[j] * s
        # dx/ds
        dx = dx - (Fraction(env.L[j]) * w) * s
        # dy/ds
        dy = dy + (Fraction(env.L[j]) * w) * c
    # 결과
    return x, y, dx, dy


# _아래제곱(d): 구간 d 의 제곱의 아래 한계
def _아래제곱(d):
    return Fraction(0) if d.아래() <= 0 <= d.위() else min(d.아래() ** 2, d.위() ** 2)


# _위제곱(d): 구간 d 의 제곱의 위 한계
def _위제곱(d):
    return max(d.아래() ** 2, d.위() ** 2)


# 제약들(env, 원들): 확인할 제약 목록
def 제약들(env, 원들):
    """(이름, 종류, 값) — 면은 ('x'|'y', 아래쪽?, 한계), 원은 원"""
    # 힘 한계 높이
    힘한계 = Fraction(env.표면높이) + Fraction(env.표면변동) - Fraction(env.최대힘) / Fraction(env.강성)
    # 작업 공간 네 면 + 접촉 힘
    out = [("작업x아래", "면", ("x", True, Fraction(env.작업하한[0]))), ("작업x위", "면", ("x", False, Fraction(env.작업상한[0]))),
           ("작업y아래", "면", ("y", True, Fraction(env.작업하한[1]))), ("작업y위", "면", ("y", False, Fraction(env.작업상한[1]))),
           ("접촉힘", "면", ("y", True, 힘한계))]
    # + 금지원들
    return out + [(f"원{k}", "원", c) for k, c in enumerate(원들)]


# 안쪽판정: 제약 안이면 1, 밖이면 −1, 걸치면 0
def 안쪽판정(종류, 값, x, y):
    """1 확실히 안 · −1 확실히 밖 · 0 걸침"""
    # 면이면
    if 종류 == "면":
        # 풀기
        좌, 아래쪽, 한계 = 값
        # 좌표
        z = x if 좌 == "x" else y
        # 확실히 안
        if (z.아래() >= 한계) if 아래쪽 else (z.위() <= 한계):
            # 1
            return 1
        # 확실히 밖
        if (z.위() < 한계) if 아래쪽 else (z.아래() > 한계):
            # −1
            return -1
        # 걸침
        return 0
    # 원이면: 중심과의 차
    dx, dy = x - 값.x, y - 값.y
    # 반지름 제곱
    r2 = Fraction(값.반지름) ** 2
    # 확실히 바깥 (원 밖이 안전)
    if _아래제곱(dx) + _아래제곱(dy) >= r2:
        # 1
        return 1
    # 확실히 원 안
    if _위제곱(dx) + _위제곱(dy) < r2:
        # −1
        return -1
    # 걸침
    return 0


# 멀어짐판정: 경로가 제약에서 멀어지는 방향인가
def 멀어짐판정(종류, 값, x, y, dx, dy):
    """경로 방향 미분이 제약에서 멀어지는 쪽(≥ 0)인가: 1 확실 · −1 확실히 반대 · 0 걸침"""
    # 면이면
    if 종류 == "면":
        # 풀기
        좌, 아래쪽, _ = 값
        # 그 좌표의 미분
        d = dx if 좌 == "x" else dy
        # 방향 맞추기
        d = d if 아래쪽 else -d
    # 원이면
    else:
        # 거리 제곱의 미분
        d = (x - 값.x) * dx + (y - 값.y) * dy                  # ½ d/ds |p − c|²
    # 부호 판정
    return 1 if d.아래() >= 0 else (-1 if d.위() < 0 else 0)


# 테일러아래: 테일러 전개 아래 한계로 f(s) ≥ f(0) 인가
def 테일러아래(종류, 값, 시작, H, s):
    """멀어짐 갈래의 둘째 길: 제약 함수 f 의 f(s) − f(0) ≥ s·f′(0)아래 − s²·(f″ 상한)/2 ≥ 0 (오목이라 조각 양 끝만 보면 됨)
    면: |x″|, |y″| ≤ H = Σ L_j w_j² (|cos|, |sin| ≤ 1) · 원: D = |p − c|², D″ ≥ −2·|p − c|최대·|p″| ≥ −2·R·√2·H"""
    # 면
    if 종류 == "면":
        # 시작 기울기
        g0, _ = 시작
        # 조건
        return s * g0 - s * s * H / 2 >= 0
    # 원
    a0, R = 시작                                      # a0 = ((p − c)·p′)(0) 의 아래, R = |p − c| 의 위 (선분 전체)
    # 조건
    return 2 * s * a0 - s * s * R * Fraction(14143, 10000) * H >= 0


# 멀어짐세분: 시작 관을 잘게 나눠 테일러 길로 증명 (최대 상한 개)
def 멀어짐세분(env, q, v, ρ멀, σ끝, 종류, 값, H, 상한=512):
    """멀어짐 갈래를 참 시작점마다: 시작 관(ρ멀)을 가장 넓은 관절부터 반으로 나눠, 작은 상자마다
    f(σ) − f(0) ≥ σ·f′(0)아래 − σ²·(f″ 상한)/2 ≥ 0 을 σ = σ끝 에서 확인 (오목이라 끝만 보면 [0, σ끝] 전체)"""
    # 관절 수
    n = len(q)
    # 경로 전체 끝 구간
    xa, ya, _, _ = 끝과기울기(env, 관절구간(env, q, v, ρ멀, Fraction(0), σ끝), v)
    # 원이면
    if 종류 == "원":
        # 최대 거리 제곱
        R2 = _위제곱(xa - 값.x) + _위제곱(ya - 값.y)
        # 그 제곱근의 위 한계
        R = Fraction(int(R2 ** 0.5 * 10**12) + 1, 10**12)
        # 위 한계가 맞을 때까지
        while R * R < R2:
            # 키우기
            R += Fraction(1, 10**12)
    # 상자 목록
    상자들 = [[(qi - ρ멀, qi + ρ멀) for qi in q]]
    # 처리 수
    처리 = 0
    # 상자가 남는 동안
    while 상자들:
        # 하나 꺼내기
        b = 상자들.pop()
        # 셈
        처리 += 1
        # 너무 많으면
        if 처리 > 상한:
            # 실패
            return False
        # 구간으로
        Q = [I.구간.사이(lo, hi) for lo, hi in b]
        # 끝·기울기
        x, y, dx, dy = 끝과기울기(env, Q, v)
        # 면이면
        if 종류 == "면":
            # 풀기
            좌, 아래쪽, _ = 값
            # 미분
            d = dx if 좌 == "x" else dy
            # 테일러 조건
            ok = 테일러아래(종류, 값, ((d if 아래쪽 else -d).아래(), None), H, σ끝)
        # 원이면
        else:
            # 테일러 조건
            ok = 테일러아래(종류, 값, (((x - 값.x) * dx + (y - 값.y) * dy).아래(), R), H, σ끝)
        # 안 되면
        if not ok:
            # 가장 넓은 관절
            k = max(range(n), key=lambda i: b[i][1] - b[i][0])
            # 그 범위
            lo, hi = b[k]
            # 가운데
            m = (lo + hi) / 2
            # 반으로 나눠
            상자들.append(b[:k] + [(lo, m)] + b[k + 1:])
            # 넣기
            상자들.append(b[:k] + [(m, hi)] + b[k + 1:])
    # 모두 증명
    return True


# 조각판정: 경로 조각 하나에서 모든 제약 판정 (1 증명, 0 미결, −1 반례)
def 조각판정(env, q, v, ρ안, ρ멀, s0, s1, 제약, 모드, 시작들=None, H=None):
    """조각 [s0, s1]: 모드 '안' 인 제약은 관(ρ안) 전체가 안쪽, '멀어짐' 인 제약은 관(ρ멀) 전체에서 멀어지는 쪽
    (미분이 조각 내내 ≥ 0, 또는 테일러 아래 한계가 조각 양 끝에서 ≥ 0)"""
    # 판정
    판 = 1
    # 조각 끝 구간
    x, y, _, _ = 끝과기울기(env, 관절구간(env, q, v, ρ안, s0, s1), v)
    # 멀어짐용 (필요할 때 계산)
    xm = ym = dxm = dym = None
    # 제약마다
    for (이름, 종류, 값), m in zip(제약, 모드):
        # 이미 증명됐으면
        if m == "증명됨":
            # 건너뜀
            continue
        # '안' 모드
        if m == "안":
            # 안쪽 판정
            p = 안쪽판정(종류, 값, x, y)
        # '멀어짐' 모드
        else:
            # 아직 계산 안 했으면
            if xm is None:
                # 계산
                xm, ym, dxm, dym = 끝과기울기(env, 관절구간(env, q, v, ρ멀, s0, s1), v)
            # 멀어짐 판정
            p = 멀어짐판정(종류, 값, xm, ym, dxm, dym)
            # 안 되면 테일러 길
            if p != 1 and 시작들 is not None and 시작들[이름] is not None:
                p = 1 if (테일러아래(종류, 값, 시작들[이름], H, s0) and 테일러아래(종류, 값, 시작들[이름], H, s1)) else 0
        # 반례면
        if p == -1:
            # 이유와 함께
            return -1, 이름
        # 가장 나쁜 판정
        판 = min(판, p)
    # 결과
    return 판, ""


# 경로판정: 결정 하나의 전체 경로(걸음 + 제동)를 증명
def 경로판정(env, q, v, 여유, 원들, 깊이=10):
    """선분 q + s·h·v (0 ≤ s ≤ σ끝). 시작 관(여유 + 2E)이 제약 안이면 경로 전체가 안 (명세 (가)),
    시작이 이미 밖이면 기준 경로(관 여유 + E)가 그 제약에서 멀어지기만 하는지 (명세 (나)) 를 조각마다 엄밀히 본다."""
    # 경로 끝 s
    σ끝 = Fraction(1.0 + M.제동시그마(env, v))
    # '안' 관 폭
    ρ안 = Fraction(여유) + 2 * Fraction(env.추종오차)
    # '멀어짐' 관 폭
    ρ멀 = Fraction(여유) + Fraction(env.추종오차)
    # 분수로
    q = [Fraction(x) for x in q]
    # 관절 판정
    관절 = 1
    # 관절마다
    for i in range(len(q)):
        # 경로 끝
        끝 = q[i] + σ끝 * Fraction(env.주기) * Fraction(v[i])
        # 아래·위 끝
        for 값, 시작 in ((min(q[i], 끝) - ρ안, q[i] - ρ안), (max(q[i], 끝) + ρ안, q[i] + ρ안)):
            # 하한 아래로 넘어가면
            if 값 < Fraction(env.관절하한[i]) and 값 < 시작:
                관절 = -1 if Fraction(env.관절하한[i]) - 값 > Fraction(1e-12) else min(관절, 0)
            # 상한 위로 넘어가면
            if 값 > Fraction(env.관절상한[i]) and 값 > 시작:
                관절 = -1 if 값 - Fraction(env.관절상한[i]) > Fraction(1e-12) else min(관절, 0)
    # 관절 반례면
    if 관절 == -1:
        # 반례
        return -1, "관절", ()
    # 제약 목록
    제약 = 제약들(env, 원들)
    # 시작 구간
    x0, y0, _, _ = 끝과기울기(env, 관절구간(env, q, v, ρ안, Fraction(0), Fraction(0)), v)
    # 제약별 모드
    모드 = tuple("안" if 안쪽판정(종류, 값, x0, y0) == 1 else "멀어짐" for _, 종류, 값 in 제약)
    # 멀어짐 갈래의 테일러 길에 쓸 시작 값 (관 ρ멀, s = 0) 과 정확한 H
    # 시작 기울기
    xs, ys, dxs, dys = 끝과기울기(env, 관절구간(env, q, v, ρ멀, Fraction(0), Fraction(0)), v)
    # 전체 경로 구간
    xa, ya, _, _ = 끝과기울기(env, 관절구간(env, q, v, ρ멀, Fraction(0), σ끝), v)
    # H 계산
    w, H = Fraction(0), Fraction(0)
    # 관절마다
    for j in range(len(q)):
        # 누적 각속도
        w += Fraction(env.주기) * Fraction(v[j])
        # H 누적
        H += Fraction(env.L[j]) * w * w
    # 제약별 시작 값
    시작들 = {}
    # 제약마다
    for (이름, 종류, 값), m in zip(제약, 모드):
        # 안 모드면
        if m != "멀어짐":
            # 없음
            시작들[이름] = None
        # 면이면
        elif 종류 == "면":
            # 풀기
            좌, 아래쪽, _ = 값
            # 미분
            d = dxs if 좌 == "x" else dys
            # 시작 값
            시작들[이름] = ((d if 아래쪽 else -d).아래(), None)
        # 원이면
        else:
            # 시작 값
            a0 = ((xs - 값.x) * dxs + (ys - 값.y) * dys).아래()
            # 최대 거리 제곱
            R2 = _위제곱(xa - 값.x) + _위제곱(ya - 값.y)
            # 제곱근 위 한계
            R = Fraction(int(R2 ** 0.5 * 10**12) + 1, 10**12)     # √ 의 위 한계 (유리수)
            # 맞을 때까지
            while R * R < R2:
                # 키우기
                R += Fraction(1, 10**12)
            # 기록
            시작들[이름] = (a0, R)
    # 멀어짐 갈래는 먼저 참 시작점마다(시작 관 세분) 테일러 길로 한 번에 증명해 본다 — 되면 조각 검사에서 뺀다
    # 멀어짐 제약을 먼저 증명해 보기
    모드 = tuple("증명됨" if m == "멀어짐" and 멀어짐세분(env, q, v, ρ멀, σ끝, 종류, 값, H) else m
                for (_, 종류, 값), m in zip(제약, 모드))
    # 할 일: (조각 시작, 끝, 깊이)
    할일 = [(Fraction(0), σ끝, 0)]
    # 미결 수
    미결 = 0
    # 할 일이 있는 동안
    while 할일:
        # 꺼내기
        a, b, d = 할일.pop()
        # 조각 판정
        p, 왜 = 조각판정(env, q, v, ρ안, ρ멀, a, b, 제약, 모드, 시작들, H)
        # 반례면
        if p == -1:
            # 반례
            return -1, 왜, 모드
        # 미결이면
        if p == 0:
            # 깊이 한계면
            if d >= 깊이:
                # 미결
                미결 += 1
                # 다음
                continue
            # 가운데
            m = (a + b) / 2
            # 반으로 나눠 다시
            할일 += [(a, m, d + 1), (m, b, d + 1)]
    # 결과
    return (0 if 미결 or 관절 == 0 else 1), ("미결조각" if 미결 else ""), 모드


# 결정검사: 무작위 결정 1500 개의 참 경로 증명
def 결정검사(개수=1500, 씨앗=20261211):
    # 난수
    rng = random.Random(씨앗)
    # 세기
    세기 = {"증명": 0, "미결": 0, "반례": 0, "인증아님": 0, "제동만": 0, "멀어짐갈래": 0}
    # 반례 목록
    반례들 = []
    # 개수만큼
    for i in range(개수):
        # 관절 수
        n = (2, 3, 4)[i % 3]
        # 환경
        env = M.기본환경2(n)
        # 금지원 없음
        원들 = ()
        # 시작 자세 찾기
        for _ in range(500):
            # 무작위
            q = tuple(rng.uniform(lo * 0.8, hi * 0.8) for lo, hi in zip(env.관절하한, env.관절상한))
            # 끝 위치
            x, y = M.끝위치(env, q)
            # 안쪽이면
            if env.작업하한[0] + 0.005 < x < env.작업상한[0] - 0.005 and env.표면높이 + 0.004 < y < env.작업상한[1] - 0.005:
                # 그만
                break
        # 홀수 번째: 끝 옆 금지원
        if i % 2:   # 끝 바로 옆의 금지원
            # 반지름
            반 = rng.uniform(0.01, 0.04)
            # 방향
            각 = rng.uniform(0, 6.283)
            # 거리
            거리 = 반 + rng.uniform(0.004, 0.03)
            # 원
            원들 = (M.원(x + 거리 * math.cos(각), y + 거리 * math.sin(각), 반),)
        # 앞 속도
        v앞 = tuple(rng.uniform(-1, 1) * env.최대관절속도 * rng.random() * 0.5 for _ in range(n))
        # 명령
        명령 = tuple(rng.uniform(-3, 3) for _ in range(n))
        # 여유
        δ = rng.uniform(0.0025, 0.006)
        # 결정
        s, v, 표, 인증 = M.결정(env, q, v앞, 명령, δ, 원들)
        # 인증 아니면
        if not 인증:
            # 세고
            세기["인증아님"] += 1
            # 건너뜀
            continue
        # 제동만이면
        if s == 0.0:
            # 세고
            세기["제동만"] += 1          # s = 0 은 앞 주기 인증으로 안전 (제동 귀납, 로봇_증명 P5)
            # 건너뜀
            continue
        # 경로 판정
        p, 왜, 모드 = 경로판정(env, q, v, δ, 원들)
        # 미결이면
        if p == 0:
            # 더 깊게
            p, 왜, 모드 = 경로판정(env, q, v, δ, 원들, 깊이=16)        # 남은 미결만 더 잘게
        # 멀어짐 갈래 수
        세기["멀어짐갈래"] += any(m in ("멀어짐", "증명됨") for m in 모드)
        # 세기
        세기[{1: "증명", 0: "미결", -1: "반례"}[p]] += 1
        # 반례면
        if p == -1:
            # 기록
            반례들.append({"n": n, "q": q, "v": v, "δ": δ, "원": 원들, "왜": 왜})
    # 결과 (반례 0)
    return {**세기, "반례예": 반례들[:3], "통과": 세기["반례"] == 0 and 세기["증명"] >= 300}


# 4. mod 4 규칙 · RK4 안정
# ── 4. mod 4 규칙 · RK4 안정 ──
# 다항곱(a, b): 다항식 곱 (계수 목록)
def 다항곱(a, b):
    r = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    return r


# rk4안정(): RK4 의 안정 성질을 분수로 확인
def rk4안정():
    # R(z) = 1 + z + z²/2 + z³/6 + z⁴/24,  z = iy 에서 |R|² = Re² + Im²
    # 실수부
    re = [Fraction(1), 0, Fraction(-1, 2), 0, Fraction(1, 24)]            # 1 − y²/2 + y⁴/24
    # 허수부
    im = [0, Fraction(1), 0, Fraction(-1, 6)]                             # y − y³/6
    # |R|² 계수
    합 = [Fraction(0)] * 9
    # 두 제곱
    for p in (다항곱(re, re), 다항곱(im, im)):
        # 계수마다
        for i, c in enumerate(p):
            # 더하기
            합[i] += c
    # 칼럼에 적힌 식
    칼럼식 = [Fraction(1), 0, 0, 0, 0, 0, Fraction(-1, 72), 0, Fraction(1, 576)]
    # 같은가
    허수축 = 합 == 칼럼식            # |R(iy)|² = 1 − y⁶/72 + y⁸/576  (칼럼의 RK4 줄, mod 4 = 0 → 안정)
    # mod 4 규칙: p 차 절단의 허수축 첫 어긋남 항의 부호 — p = 1..8
    # 부호 목록
    부호 = []
    # p = 1~8
    for p_ in range(1, 9):
        # 테일러 계수
        계수 = [Fraction(1, math.factorial(k)) for k in range(p_ + 1)]
        # 실수부
        re_ = [0] * (p_ + 1)
        # 허수부
        im_ = [0] * (p_ + 1)
        # 계수마다
        for k, c in enumerate(계수):
            # i^k 의 부호
            (re_ if k % 2 == 0 else im_)[k] = c * (1 if k % 4 in (0, 1) else -1)
        # |R|²
        tot = [Fraction(0)] * (2 * p_ + 1)
        # 두 제곱
        for p2 in (다항곱(re_, re_), 다항곱(im_, im_)):
            # 계수마다
            for i, c in enumerate(p2):
                # 더하기
                tot[i] += c
        # 첫 0 아닌 항
        첫 = next(i for i in range(1, len(tot)) if tot[i] != 0)
        # 안정/증폭
        부호.append((p_, p_ % 4, "안정" if tot[첫] < 0 else "증폭"))
    # p mod 4 가 3 이나 0 일 때만 안정
    칼럼규칙 = all((s == "안정") == (m in (3, 0)) for _, m, s in 부호)
    # 장치 시뮬레이터: 가장 빠른 실축 모드 — 쿨롱 마찰 0.3·tanh(q̇/0.002) 의 기울기 150 N·m·s 를 가장 작은 관성 Jr = 0.02 로 나눔
    # λ (마찰 기울기)
    λ = Fraction(-150) / Fraction(2, 100)
    # h·λ
    hλ = Fraction(25, 100000) * λ                                         # 0.25 ms × (−7500) = −1.875
    # R(z): RK4 증폭 인자
    def R(z):
        return 1 + z + z * z / 2 + z ** 3 / 6 + z ** 4 / 24
    # [hλ, 0) 에서 −1 ≤ R(z) ≤ 1 을 조각마다 엄밀히:
    #   R(z) ≤ 1  ⇔ z·g(z) ≤ 0, g(z) = 1 + z/2 + z²/6 + z³/24  → z < 0 이면 g(z) ≥ 0 을 보인다
    #   R(z) ≥ −1 ⇔ R(z) + 1 ≥ 0
    # 조각 [a, b] 의 아래 한계 = f(가운데) − (|f′| 상한)·반폭
    조각 = 4000
    최소g = 최소R1 = None
    m = abs(hλ)
    Lg = Fraction(1, 2) + m / 3 + m * m / 8                              # |g′| ≤ 1/2 + |z|/3 + z²/8
    LR = 1 + m + m * m / 2 + m ** 3 / 6                                  # |R′| ≤ …
    # g(z)
    def g(z):
        return 1 + z / 2 + z * z / 6 + z ** 3 / 24
    # 조각마다
    for k in range(조각):
        # 왼쪽 끝
        a = hλ * Fraction(조각 - k, 조각)
        # 오른쪽 끝
        b = hλ * Fraction(조각 - k - 1, 조각)
        # 가운데, 반폭
        c, r = (a + b) / 2, (b - a) / 2
        # g 아래 한계
        lg = g(c) - Lg * r
        # R+1 아래 한계
        lr = R(c) + 1 - LR * r
        # 최소 갱신
        최소g = lg if 최소g is None else min(최소g, lg)
        # 최소 갱신
        최소R1 = lr if 최소R1 is None else min(최소R1, lr)
    # |R| ≤ 1 이면 1
    최대 = Fraction(1) if 최소g >= 0 and 최소R1 >= 0 else Fraction(2)
    # 접촉 진동 hω
    진동 = Fraction(25, 100000) * 50                                       # 접촉 강성 √(2000/0.8) ≈ 50 rad/s 의 hω
    # 안정 범위 안인가
    진동ok = 진동 ** 2 <= 8                                                # 1 − y⁶/72 + y⁸/576 ≤ 1 ⇔ y² ≤ 8
    # 결과
    return {"허수축식_칼럼과같음": 허수축, "mod4_규칙_p1~8": 칼럼규칙, "규칙표": 부호, "실축_hλ": float(hλ),
            "실축_|R|최대상한": float(최대), "g아래": float(최소g), "R+1아래": float(최소R1), "진동_hω": float(진동), "통과": 허수축 and 칼럼규칙 and 최대 <= 1 and 진동ok}


# main
def main():
    # 시작
    t = time.perf_counter()
    # 결과
    결과 = {}
    # 삼각함수
    결과["삼각함수"] = s = 삼각함수()
    # 출력
    print(f"[{'증명' if s['통과'] else '실패'}] 삼각함수 {s['표본']}개: libm 최악 {s['libm_최악ulp']} ulp · 자체(채널 B) 최악 {s['자체_최악ulp']} ulp "
          f"(참값 = 나머지 사다리 구간, 폭 ~1e−30)")
    # π
    결과["π"] = p = π검사()
    # 출력
    print(f"[{'증명' if p['통과'] else '실패'}] π 연분수 {p['수렴분수']} 수렴분수, 구간 폭 {p['π구간폭']:.1e}, 위아래 번갈아 묶음 {p['번갈아묶음']} · "
          f"Rust 축약 상수 π/2 오차: 한 단계 {p['PIO2_1+1T 오차']:.1e}, 세 단계 {p['PIO2 세단계 오차']:.1e}")
    # 결정
    결과["결정"] = d = 결정검사()
    # 출력
    print(f"[{'증명' if d['통과'] else '실패'}] 인증된 결정의 참 경로 (유리수 구간): 증명 {d['증명']} · 미결 {d['미결']} · 반례 {d['반례']} "
          f"— 그중 시작이 이미 제약 밖이라 '멀어짐' 으로 본 것 {d['멀어짐갈래']} (인증 아님 {d['인증아님']}, 제동만 {d['제동만']})")
    # 반례 출력
    for x in d["반례예"]:
        print("     반례:", x)
    # RK4
    결과["RK4"] = r = rk4안정()
    # 출력
    print(f"[{'증명' if r['통과'] else '실패'}] mod 4 규칙: |R(iy)|² = 1 − y⁶/72 + y⁸/576 (칼럼과 같음 {r['허수축식_칼럼과같음']}) · "
          f"p = 1~8 안정/증폭이 p mod 4 와 맞음 {r['mod4_규칙_p1~8']} · 장치 RK4 실축 hλ = {r['실축_hλ']} 에서 |R| ≤ {r['실축_|R|최대상한']:.3f} · "
          f"진동 hω = {r['진동_hω']}")
    # 모두 통과?
    ok = all(v["통과"] for v in 결과.values())
    # DB 저장
    저장소.기록("로봇구간검증", [(k, v) for k, v in 결과.items()] + [("요약", {"통과": ok, "초": round(time.perf_counter() - t, 1)})])
    # 출력
    print(f"구간 검증: {'통과' if ok else '실패'} / {time.perf_counter() - t:.1f}초")
    # 결과
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
