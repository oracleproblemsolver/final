# [초보 안내] 규칙 백엔드의 코드틀. 전략 하나에 (코드, 시험) 한 쌍. 경향에서 온 매개변수를 끼워 넣는다.
#   만든 코드는 사용자 스타일을 따른다: 함수는 클래스로 묶은 독립 객체, 클래스 안은 전역상수 → 매개변수 → 비교 → 종속변수 → return,
#   시험 먼저(DB 없이), 메인은 비움. 판정틀이 성립하는 전략(정확합)만 판정뼈대 + 구조체 + 람다 파편으로 만든다.
#   틀의 수식과 기대값은 연구/경향.py 에서 이미 재 본 것이다 (예: L(11a1,1) = 0.2538418609).
"""코드틀 — 코드틀.만들기(틀이름, 매개변수) → (코드, 시험코드)"""


class 코드틀:
    # ── 전역상수 (default): 틀이름 → (코드, 시험) — {이름} 칸은 매개변수로 채운다 ──
    틀들 = {}

    @classmethod
    def 만들기(cls, 이름, 값=None):
        코드, 시험 = cls.틀들[이름]
        값 = 값 or {}
        for k, v in 값.items():
            코드 = 코드.replace("{" + k + "}", repr(v))
            시험 = 시험.replace("{" + k + "}", repr(v))
        return 코드, 시험


코드틀.틀들["정확합"] = ('''"""정확합 — 합과 평균. 경향: 순진한 누적합 오차 차수 {차수} (√N). 판정틀: 합의 점화식을 하이엄 오차 구간과 대칭으로 맞물린다 (구조체 + 람다 파편)."""
import math
from dataclasses import dataclass

import numpy

from 틀.판정뼈대 import 판정뼈대


@dataclass(frozen=True, slots=True)
class 합구조체:
    """전역상수: 더할 자료와 반올림 단위 (float32 의 u = 2^-24)"""
    자료: tuple
    단위: float = 2.0 ** -24


@dataclass(frozen=True, slots=True)
class 합상태:
    """점화식의 항 — 지금 칸, 방금 더한 값, 지금까지의 float32 합"""
    L: int
    항: float
    합: float


@dataclass(frozen=True, slots=True)
class 합결과:
    L: int
    합: float
    하한: float
    상한: float
    판정: str


# ── 람다 파편 (구조체 밖) ──
반올림32 = lambda x: float(numpy.float32(x))  # noqa: E731
정확합 = lambda g: math.fsum(x for x in g.자료 if math.isfinite(x))  # noqa: E731
절대합 = lambda g: math.fsum(abs(x) for x in g.자료 if math.isfinite(x))  # noqa: E731
감마 = lambda g, m: m * g.단위 / (1 - m * g.단위)  # noqa: E731
정확평균 = lambda 자료: math.fsum(자료) / len(자료)  # noqa: E731


class 합오차판정(판정뼈대):
    범위 = lambda g, n: 1 <= n <= len(g.자료) + 1  # noqa: E731
    초기조건 = lambda g, n: 합상태(1, 0.0, 0.0)  # noqa: E731
    미분연산자 = lambda g, L: g.자료[L - 1]  # noqa: E731
    독립시행 = lambda g, L: not math.isfinite(g.자료[L - 1])  # noqa: E731
    독립걸음 = lambda g, L: 0.0  # noqa: E731
    걸음 = lambda s, x: 합상태(s.L + 1, x, 반올림32(s.합 + x))  # noqa: E731
    값 = lambda s: s.합  # noqa: E731
    대칭구간 = lambda g, n: (정확합(g) - 감마(g, n - 1) * 절대합(g), 정확합(g) + 감마(g, n - 1) * 절대합(g))  # noqa: E731
    결과 = 합결과
''', '''def 시험():
    import numpy
    R = numpy.random.default_rng(7)
    답 = []
    for N in (100, 1000, 10000):
        g = 합구조체(tuple(float(x) for x in R.random(N, dtype=numpy.float32)))
        r = 합오차판정().돌리기(g, N + 1)
        답.append(r.판정 == "구간 안" and r.하한 <= r.합 <= r.상한)
        답.append(abs(정확평균(g.자료) - float(numpy.mean(numpy.array(g.자료, dtype=numpy.float64)))) < 1e-12)
    빈칸 = 합구조체((1.0, float("nan"), 2.0, float("inf"), 3.0))
    답.append(합오차판정().돌리기(빈칸, 6).합 == 6.0)
    g = 합구조체(tuple(float(x) for x in R.random(2000, dtype=numpy.float32)))
    답.append(합오차판정(미분연산자=lambda g, L: g.자료[L - 1] * 1.01).돌리기(g, 2001).판정 == "어긋남")
    답.append(합오차판정().돌리기(g, 0).판정 == "범위밖")
    return 답
''')

코드틀.틀들["L미분"] = ('''"""L미분 — 타원곡선의 해석적 계수를 L^(r)(E,1) 로 직접. 경향: 오일러 곱 성장률은 계수 3 을 '아직 모름' 으로 남김 (log log 수렴)."""
import math

import numpy


class 해석적계수기:
    # ── 전역상수 (default) ──
    마디, 무게 = numpy.polynomial.legendre.leggauss(160)
    문턱 = 1e-8

    # ── 매개변수 (초기조건): 최소 바이어슈트라스 모형 [a1, a2, a3, a4, a6] 과 도체 N ──
    def __init__(나, 모형, 도체):
        나.모형, 나.도체 = tuple(모형), 도체
        나.M = int(12 * math.sqrt(도체)) + 40

    # ── 비교 (비교자료형) · 종속변수 ──
    @staticmethod
    def 소수(n):
        체 = [True] * (n + 1)
        체[0] = 체[1] = False
        for i in range(2, int(n ** 0.5) + 1):
            if 체[i]:
                for j in range(i * i, n + 1, i):
                    체[j] = False
        return [i for i, v in enumerate(체) if v]

    def ap(나, p):
        a1, a2, a3, a4, a6 = 나.모형
        if p == 2:
            return 2 - sum(1 for x in range(2) for y in range(2) if (y * y + a1 * x * y + a3 * y - (x ** 3 + a2 * x * x + a4 * x + a6)) % 2 == 0)
        셈 = 0
        for x in range(p):
            D = (4 * (x ** 3 + a2 * x * x + a4 * x + a6) + (a1 * x + a3) ** 2) % p
            셈 += 1 if D == 0 else (2 if pow(D, (p - 1) // 2, p) == 1 else 0)
        return p - 셈

    def 계수열(나):
        M, P = 나.M, 나.소수(나.M)
        작은 = list(range(M + 1))
        for p in P:
            for m in range(p * p, M + 1, p):
                if 작은[m] == m:
                    작은[m] = p
        거듭 = {}
        for p in P:
            v, q = [1, 나.ap(p)], p
            while q * p <= M:
                v.append(v[1] * v[-1] - (0 if 나.도체 % p == 0 else p) * v[-2])
                q *= p
            거듭[p] = v
        an = [0, 1] + [0] * (M - 1)
        for n in range(2, M + 1):
            p, m, k = 작은[n], n, 0
            while m % p == 0:
                m //= p
                k += 1
            an[n] = 거듭[p][k] * an[m]
        return an

    def G(나, r, x):
        if r == 0:
            return math.exp(-x)
        S = max(1.0, math.log(60.0 / x))
        s = (나.마디 + 1) * S / 2
        return float((나.무게 * numpy.exp(-x * numpy.exp(s)) * s ** (r - 1)).sum()) * S / 2 / math.factorial(r - 1)

    def 계수(나, 최대계수=4):
        an, N, M = 나.계수열(), 나.도체, 나.M
        세타 = [sum(an[n] * math.exp(-2 * math.pi * n * t / math.sqrt(N)) for n in range(1, M + 1)) for t in (1 / 1.1, 1.1)]
        w = round(세타[0] / (1.1 ** 2 * 세타[1]))
        x = 2 * math.pi / math.sqrt(N)
        for r in range(최대계수 + 1):
            if (-1) ** r != w:
                continue
            값 = 2 * math.factorial(r) * sum(an[n] / n * 나.G(r, x * n) for n in range(1, M + 1))
            if abs(값) > 나.문턱:
                return r, 값 / math.factorial(r)
        return None, 0.0
''', '''def 시험():
    r0, c0 = 해석적계수기((0, -1, 1, -10, -20), 11).계수()
    r1, c1 = 해석적계수기((0, 0, 1, -1, 0), 37).계수()
    r2, c2 = 해석적계수기((0, 1, 1, -2, 0), 389).계수()
    r3, c3 = 해석적계수기((0, 0, 1, -7, 6), 5077).계수()
    return [r0 == 0, abs(c0 - 0.2538418608) < 1e-8, r1 == 1, abs(c1 - 0.3059997738) < 1e-8,
            r2 == 2, abs(c2 - 0.7593165003) < 1e-8, r3 == 3, abs(c3 - 1.7318499001) < 1e-8]
''')

코드틀.틀들["구조판별"] = ('''"""구조판별 — GF(2) 이차 연립을 풀기 전에 구조를 본다. 경향: 무차별 탐색은 기울기 1, 과결정 사례는 선형화로 다항."""
import itertools

import numpy


class MQ풀이:
    # ── 전역상수 (default) ──
    길들 = ("선형화", "전수")

    # ── 매개변수 (초기조건): 변수 수 n, 식들 = [(Q 상삼각, b, c)] ──
    def __init__(나, n, 식들):
        나.n, 나.식들 = n, 식들

    # ── 비교 (비교자료형): 식 수가 단항식 수 이상이면 선형화 ──
    def 고르기(나):
        return "선형화" if len(나.식들) >= 나.n * (나.n - 1) // 2 + 나.n else "전수"

    def 맞나(나, x):
        return all((x @ Q @ x + b @ x) % 2 == c for Q, b, c in 나.식들)

    # ── 종속변수 ──
    def 선형화(나):
        n = 나.n
        자리 = [(i, j) for i in range(n) for j in range(i + 1, n)]
        열 = len(자리) + n
        A = numpy.zeros((len(나.식들), 열 + 1), dtype=numpy.uint8)
        for e, (Q, b, c) in enumerate(나.식들):
            for k, (i, j) in enumerate(자리):
                A[e, k] = (Q[i, j] + Q[j, i]) & 1
            A[e, len(자리):열] = (b + numpy.diag(Q)) & 1
            A[e, 열] = c
        행, 중심 = 0, []
        for k in range(열):
            있음 = numpy.flatnonzero(A[행:, k]) + 행
            if not len(있음):
                continue
            A[[행, 있음[0]]] = A[[있음[0], 행]]
            지울 = numpy.flatnonzero(A[:, k])
            A[지울[지울 != 행]] ^= A[행]
            중심.append(k)
            행 += 1
            if 행 == len(나.식들):
                break
        if len(중심) < 열:
            return None
        return A[:len(중심), 열][numpy.argsort(중심)][len(자리):].astype(numpy.int64)

    def 전수(나):
        for 비트 in itertools.product((0, 1), repeat=나.n):
            x = numpy.array(비트, dtype=numpy.int64)
            if 나.맞나(x):
                return x
        return None

    def 풀기(나):
        길 = 나.고르기()
        x = 나.선형화() if 길 == "선형화" else 나.전수()
        return 길, x
''', '''def 시험():
    import numpy
    R = numpy.random.default_rng(11)
    답 = []
    for n, m in ((8, 8 * 9 // 2 + 8), (8, 8)):
        비밀 = R.integers(0, 2, n)
        식들 = []
        for _ in range(m):
            Q = numpy.triu(R.integers(0, 2, (n, n)), 1)
            b = R.integers(0, 2, n)
            식들.append((Q, b, int((비밀 @ Q @ 비밀 + b @ 비밀) % 2)))
        풀이 = MQ풀이(n, 식들)
        길, x = 풀이.풀기()
        답.append(길 == ("선형화" if m > n else "전수"))
        답.append(x is not None and 풀이.맞나(x))
        if 길 == "선형화":
            답.append(bool((x == 비밀).all()))
    return 답
''')

코드틀.틀들["해상도수렴"] = ('''"""해상도수렴 — 같은 지표를 해상도를 올리며 다시 재고, 수렴하면 리처드슨 외삽. 경향: BKM 적분이 해상도에 따라 바뀜 (허용 {허용})."""


class 해상도수렴:
    # ── 전역상수 (default) ──
    허용 = {허용}
    차수 = 2.0

    # ── 매개변수 (초기조건): 풀이(N) → 지표 값, 해상도 목록 ──
    def __init__(나, 풀이, 해상도들):
        나.풀이, 나.해상도들 = 풀이, tuple(해상도들)

    # ── 비교 (비교자료형) ──
    def 수렴했나(나, 앞, 뒤):
        return abs(뒤 - 앞) <= 나.허용 * abs(뒤)

    # ── 종속변수 → return ──
    def 리처드슨(나, N1, v1, N2, v2):
        r = (N2 / N1) ** 나.차수
        return (r * v2 - v1) / (r - 1)

    def 돌리기(나):
        값들 = []
        for N in 나.해상도들:
            값들.append((N, 나.풀이(N)))
            if len(값들) >= 2 and 나.수렴했나(값들[-2][1], 값들[-1][1]):
                (N1, v1), (N2, v2) = 값들[-2:]
                return {"수렴": True, "값들": 값들, "극한": 나.리처드슨(N1, v1, N2, v2)}
        return {"수렴": False, "값들": 값들, "극한": None}
''', '''def 시험():
    참 = 5.0
    r = 해상도수렴(lambda N: 참 + 3.0 / N ** 2, (8, 16, 32, 64, 128)).돌리기()
    안됨 = 해상도수렴(lambda N: float(N), (8, 16, 32)).돌리기()
    return [r["수렴"], abs(r["극한"] - 참) < 1e-9, not 안됨["수렴"], 안됨["극한"] is None]
''')

코드틀.틀들["GEVP"] = ('''"""GEVP — 상관행렬의 일반화 고유값으로 질량(간극)을 나눈다. 경향: 한 상관함수 읽기는 상태 하나인 모형에서만 맞음."""
import math

import numpy


class 일반화고유값질량:
    # ── 전역상수 (default) ──
    기준시각 = 1

    # ── 매개변수 (초기조건): 상관행렬 C(t), t = 0, 1, 2, … ──
    def __init__(나, 상관행렬들):
        나.C = [numpy.asarray(c, dtype=float) for c in 상관행렬들]

    # ── 비교 (비교자료형) · 종속변수 → return ──
    def 질량(나, t):
        t0 = 나.기준시각
        λ = numpy.linalg.eigvals(numpy.linalg.solve(나.C[t0], 나.C[t])).real
        return sorted(-math.log(x) / (t - t0) for x in λ if x > 0)

    def 유효질량(나, t, i=0, j=0):
        return math.log(나.C[t][i, j] / 나.C[t + 1][i, j])
''', '''def 시험():
    import numpy
    질량 = numpy.array([1.0, 1.7])
    Z = numpy.array([[1.0, 0.6], [0.5, 1.0]])
    C = [Z @ numpy.diag(numpy.exp(-질량 * t)) @ Z.T for t in range(8)]
    g = 일반화고유값질량(C)
    m = g.질량(4)
    섞인 = g.유효질량(1)
    return [abs(m[0] - 1.0) < 1e-9, abs(m[1] - 1.7) < 1e-9, 섞인 > 1.0 + 1e-3]
''')

코드틀.틀들["스미스표준형"] = ('''"""스미스표준형 — 정수 행렬의 기본 약수를 정확히. 두 격자가 같은지(선형 사이클 격자 vs 호지 격자)를 기본 약수로 비교한다."""
import math


class 스미스표준형:
    # ── 전역상수 (default) ──
    이름 = "기본 약수 (정수 정확 연산)"

    # ── 매개변수 (초기조건): 정수 행렬 ──
    def __init__(나, 행렬):
        나.A = [list(map(int, 행)) for 행 in 행렬]

    # ── 비교 (비교자료형) · 종속변수 ──
    def 기본약수(나):
        A = [행[:] for 행 in 나.A]
        m, n = len(A), len(A[0]) if A else 0
        답 = []
        for k in range(min(m, n)):
            칸 = [(abs(A[i][j]), i, j) for i in range(k, m) for j in range(k, n) if A[i][j]]
            if not 칸:
                break
            _, i, j = min(칸)
            A[k], A[i] = A[i], A[k]
            for 행 in A:
                행[k], 행[j] = 행[j], 행[k]
            while True:
                바뀜 = False
                for i in range(k + 1, m):
                    q = A[i][k] // A[k][k]
                    A[i] = [a - q * b for a, b in zip(A[i], A[k])]
                    if A[i][k]:
                        A[k], A[i] = A[i], A[k]
                        바뀜 = True
                for j in range(k + 1, n):
                    q = A[k][j] // A[k][k]
                    for 행 in A:
                        행[j] -= q * 행[k]
                    if A[k][j]:
                        for 행 in A:
                            행[k], 행[j] = 행[j], 행[k]
                        바뀜 = True
                if not 바뀜:
                    나눔 = [(i, j) for i in range(k + 1, m) for j in range(k + 1, n) if A[i][j] % A[k][k]]
                    if not 나눔:
                        break
                    i, _ = 나눔[0]
                    A[k] = [a + b for a, b in zip(A[k], A[i])]
            답.append(abs(A[k][k]))
        return 답

    def 같은격자(나, 다른):
        return 나.기본약수() == 다른.기본약수()

    def 행렬식크기(나):
        return math.prod(나.기본약수()) if len(나.A) == len(나.A[0]) and len(나.기본약수()) == len(나.A) else 0
''', '''def 시험():
    A = 스미스표준형([[2, 4, 4], [-6, 6, 12], [10, -4, -16]])
    B = 스미스표준형([[2, 0, 0], [0, 6, 0], [0, 0, 12]])
    C = 스미스표준형([[1, 0], [0, 4]])
    D = 스미스표준형([[2, 0], [0, 2]])
    return [A.기본약수() == [2, 6, 12], A.같은격자(B), A.행렬식크기() == 144, not C.같은격자(D), C.기본약수() == [1, 4]]
''')

코드틀.틀들["기록만"] = ('''"""기록만 — 경향이 전략을 고를 만큼 뚜렷하지 않아 코드를 바꾸지 않는다."""


class 경향기록:
    # ── 전역상수 (default) ──
    말 = "코드를 바꾸지 않음"

    def 보이기(나):
        return 나.말
''', '''def 시험():
    return [경향기록().보이기() == "코드를 바꾸지 않음"]
''')
