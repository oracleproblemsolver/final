# [초보 안내] 무한차원 행렬식 — 오일러 항등식 e^{iπ} + 1 = 0 '그 자체' 로 적분 부등식 구간에 가둔다 (분해 기하가 아님).
#
#   ① 정의 (프레드홀름 행렬식). K 가 대각합류(trace class, Σ|λₖ| < ∞) 이면 무한차원에서도 행렬식이 선다:
#        det(I + K) = Πₖ (1 + λₖ) = exp( Σ_{n≥1} e^{iπ(n−1)} tr(Kⁿ) / n )      (스펙트럼 반지름 < 1 에서 급수로)
#        |det(I + K)| ≤ exp(‖K‖₁)                                              (‖K‖₁ = Σ|λₖ|)
#      부호 (−1)^(n−1) 은 e^{iπ(n−1)} 그 자체다. 오일러교대.py 의 교대급수와 같은 구조다.
#
#   ② 본보기: D = diag(1, 1/4, 1/9, …) = diag(1/k²), K = zD (0 < z ≤ 1).
#        tr(Kⁿ) = zⁿ ζ(2n),   ζ(2n) = (−1)^(n+1) B₂ₙ (2π)^(2n) / (2·(2n)!)   (오일러 — 베르누이 수, 정확한 유리수)
#        det(I + zD) = Πₖ (1 + z/k²) = sinh(π√z) / (π√z)
#        닫힌식도 오일러 항등식에서 온다: sin(πw)/(πw) = Π(1 − w²/k²), sin(πw) = (e^{iπw} − e^{−iπw})/(2i), w = i√z.
#
#   ③ 가둠 둘
#      - 교대 구간 (판정틀): bₙ = zⁿζ(2n)/n 이 줄어드므로 |Sₙ − log det| ≤ bₙ₊₁ → 대칭 구간 [log det − bₙ₊₁, log det + bₙ₊₁]
#      - 꼬리 적분 (파편): |log det − Σ_{k≤N} log(1 + z/k²)| ≤ Σ_{k>N} z/k² ≤ ∫_N^∞ z/x² dx = z/N
#
#   ④ P vs NP 의 한계 (에필로그.md). 같은 순열 위의 Σ 에서
#        det A  = Σ_σ e^{iπ·inv(σ)} Πᵢ a_(i,σ(i))      — 가우스 소거로 n³ 꼴 (P)
#        perm A = Σ_σ             Πᵢ a_(i,σ(i))      — #P-완전 (발리언트 1979), 알려진 최선은 라이저 2ⁿ·n 꼴
#      다른 것은 부호 e^{iπ·inv(σ)} 하나다. 그러나 적분 부등식 구간은 값을 가둘 뿐 계산 비용의 하한을 주지 않는다 — 해석학의 결론은 없다.
#
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""무한행렬식 — 구조체: 행렬식구조체 · 행렬식상태 · 행렬식결과 / 람다 파편: 제타짝 · 닫힌값 · 대칭구간 … / 상속: 무한행렬식판정 / 파편: 꼬리구간 · 순열합"""
# cmath: e^{iπ} 그 자체 / math · fractions: 베르누이 수 / itertools: 순열 / dataclasses: 구조체 / numpy: 대조
import cmath
import itertools
import math
import os
import sys
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from 틀.판정뼈대 import 판정뼈대  # noqa: E402

# ── 전역상수: 오일러 항등식 그 자체 (e^{iπ} 의 실수부 = −1), double 의 반올림 ──
오일러 = cmath.exp(1j * math.pi).real
반올림 = 2.0 ** -52
짝상한 = 26                      # ζ(2n) 을 베르누이로 정확히 구하는 n 의 상한 — 그 위에서는 ζ(2n) = 1 + 4⁻ⁿ + 9⁻ⁿ (double 에서 같음)


# 베르누이 수 B₀ … B₂·짝상한 (정확한 유리수, Σ 점화식 Σ_{j<m} C(m+1, j) Bⱼ = −(m+1) Bₘ)
def _베르누이(m):
    B = [Fraction(1)]
    for k in range(1, m + 1):
        B.append(-sum(Fraction(math.comb(k + 1, j)) * B[j] for j in range(k)) / (k + 1))
    return tuple(B)


베르누이 = _베르누이(2 * 짝상한)


# ══ 구조체 (칸만 — 메서드 없음) ══
@dataclass(frozen=True, slots=True)
class 행렬식구조체:
    """전역상수: K = zD, D = diag(1/k²) 의 세기 z 와 n 의 상한"""
    z: float = 1.0
    최대: int = 100_000


@dataclass(frozen=True, slots=True)
class 행렬식상태:
    """점화식의 항 — 직전 상태 한 칸: 번호 L, 항 e^{iπ(L−1)} tr(K^L)/L, 부분합 S_L"""
    L: int
    항: float
    합: float


@dataclass(frozen=True, slots=True)
class 행렬식결과:
    """종속변수: 부분합과 그것을 맞물린 대칭 구간, 판정 한 단어"""
    n: int
    합: float
    하한: float
    상한: float
    판정: str                     # '구간 안' · '어긋남' · '범위밖'


# ══ 함수 = 람다 파편 (구조체 밖에 따로 선다) ══
# ζ(2n): 오일러 공식 (정확한 베르누이 수) — 짝상한 위에서는 double 에서 1 + 4⁻ⁿ + 9⁻ⁿ 과 같다
제타짝 = lambda n: (float((-1) ** (n + 1) * 베르누이[2 * n] * Fraction(2) ** (2 * n - 1) / math.factorial(2 * n)) * math.pi ** (2 * n)  # noqa: E731
                   if n <= 짝상한 else 1.0 + 4.0 ** -n + 9.0 ** -n)
# 닫힌값: log det(I + zD) = log( sinh(π√z) / (π√z) )
닫힌값 = lambda g: math.log(math.sinh(math.pi * math.sqrt(g.z)) / (math.pi * math.sqrt(g.z)))  # noqa: E731
# bₙ = zⁿ ζ(2n) / n — 교대급수 항의 크기 (대칭 구간의 반너비)
항크기 = lambda g, n: g.z ** n * 제타짝(n) / n  # noqa: E731
# 대칭 구간: [log det − bₙ₊₁ − 바닥, log det + bₙ₊₁ + 바닥] — 바닥은 n 번 더한 반올림
대칭구간 = lambda g, n: (lambda c, 반: (c - 반, c + 반))(닫힌값(g), 항크기(g, n + 1) + 2 * n * 반올림 + 4 * 반올림)  # noqa: E731
# 잘린 곱: Π_{k≤N} (1 + z/k²) (유한차원 행렬식)
잘린곱 = lambda z, N: float(np.exp(np.log1p(z / np.arange(1, N + 1, dtype=float) ** 2).sum()))  # noqa: E731


# ══ 상속: 뼈대의 칸마다 람다 파편을 꽂는다 ══
class 무한행렬식판정(판정뼈대):
    범위 = lambda g, n: 0 < g.z <= 1 and 1 <= n <= g.최대  # noqa: E731            # bₙ 이 줄어드는 곳만 (교대 정리)
    초기조건 = lambda g, n: 행렬식상태(1, g.z * 제타짝(1), g.z * 제타짝(1))  # noqa: E731   # S₁ = tr K = z π²/6
    미분연산자 = lambda g, L: 오일러 * g.z * 제타짝(L + 1) / 제타짝(L) * L / (L + 1)  # noqa: E731   # for 칸 — 항비 (L 과 상수만)
    독립시행 = lambda g, L: L >= 짝상한  # noqa: E731                               # if 칸 — ζ 비가 double 에서 1 이 되는 곳
    독립걸음 = lambda g, L: 오일러 * g.z * L / (L + 1)  # noqa: E731                # ζ(2L+2)/ζ(2L) = 1 로 둔 걸음
    걸음 = lambda s, 배: 행렬식상태(s.L + 1, s.항 * 배, s.합 + s.항 * 배)  # noqa: E731
    값 = lambda s: s.합  # noqa: E731
    대칭구간 = 대칭구간
    결과 = 행렬식결과


# ══ 꼬리 적분: 무한차원 → 유한 N 의 차를 ∫_N^∞ z/x² 로 (람다 파편, 판정틀 밖) ══
꼬리구간 = lambda z, N: {"오차": abs(닫힌값(행렬식구조체(z)) - math.log(잘린곱(z, N))), "적분한계": z / N}  # noqa: E731


# ══ 순열합: 행렬식과 퍼머넌트는 e^{iπ·inv(σ)} 하나 차이 (파편) ══
class 순열계산:
    # ── 전역상수: 크기들과 씨앗 ──
    작은크기 = range(2, 8)
    비용크기 = range(8, 15)
    씨앗 = 11

    # 역순 수 inv(σ) — 부호는 e^{iπ·inv(σ)}
    @staticmethod
    def 역순(σ):
        return sum(σ[i] > σ[j] for i in range(len(σ)) for j in range(i + 1, len(σ)))

    # 종속변수: Σ_σ (부호) Π a — 부호를 켜면 행렬식, 끄면 퍼머넌트
    def 순열식(나, A, 부호):
        n = len(A)
        return sum((cmath.exp(1j * math.pi * 나.역순(σ)).real if 부호 else 1.0) * math.prod(A[i][σ[i]] for i in range(n))
                   for σ in itertools.permutations(range(n)))

    # 가우스 소거 (연산 수를 센다): n³ 꼴
    @staticmethod
    def 소거(A):
        M = [list(map(float, 행)) for 행 in A]
        n, 값, 연산 = len(M), 1.0, 0
        for k in range(n):
            p = max(range(k, n), key=lambda i: abs(M[i][k]))
            if M[p][k] == 0:
                return 0.0, 연산
            if p != k:
                M[k], M[p] = M[p], M[k]
                값 *= 오일러                                  # 행 바꿈 한 번 = e^{iπ}
            값 *= M[k][k]
            for i in range(k + 1, n):
                r = M[i][k] / M[k][k]
                for j in range(k, n):
                    M[i][j] -= r * M[k][j]
                    연산 += 1
        return 값, 연산

    # 라이저 공식 (연산 수를 센다): perm A = (−1)ⁿ Σ_{S⊆[n]} (−1)^|S| Πᵢ Σ_{j∈S} aᵢⱼ — 부호가 있어도 2ⁿ 꼴
    @staticmethod
    def 라이저(A):
        n, 합, 연산 = len(A), 0.0, 0
        for S in range(1, 1 << n):
            열 = [j for j in range(n) if S >> j & 1]
            곱 = 1.0
            for i in range(n):
                곱 *= sum(A[i][j] for j in 열)
                연산 += 1
            합 += (오일러 ** len(열)) * 곱
        return (오일러 ** n) * 합, 연산

    # return: 두 식의 대조와 연산 수의 log₂ 기울기 (n 하나당)
    def 돌리기(나):
        R = np.random.default_rng(나.씨앗)
        행렬식오차 = 퍼머넌트오차 = 0.0
        for n in 나.작은크기:
            A = R.normal(size=(n, n)).tolist()
            행렬식오차 = max(행렬식오차, abs(나.순열식(A, True) - float(np.linalg.det(np.array(A)))))
            퍼머넌트오차 = max(퍼머넌트오차, abs(나.순열식(A, False) - 나.라이저(A)[0]))
        ns = list(나.비용크기)
        소 = [math.log2(나.소거(R.normal(size=(n, n)).tolist())[1]) for n in ns]
        라 = [math.log2(나.라이저(R.normal(size=(n, n)).tolist())[1]) for n in ns]
        기울기 = lambda ys: float(np.polyfit(ns, ys, 1)[0])  # noqa: E731
        return {"행렬식오차": 행렬식오차, "퍼머넌트오차": 퍼머넌트오차, "소거기울기": 기울기(소), "라이저기울기": 기울기(라),
                "크기": (ns[0], ns[-1])}


순열합 = lambda: 순열계산().돌리기()  # noqa: E731


# ═══ 실행: 네 절을 찍는다 (메인은 객체를 돌리기만) ═══
class 실행:
    def 돌리기(나):
        판 = 무한행렬식판정()
        print("[1] 무한차원 행렬식 det(I + zD), D = diag(1/k²): log det = Σ e^{iπ(n−1)} zⁿζ(2n)/n, 닫힌식 sinh(π√z)/(π√z)")
        for z in (0.25, 0.5, 1.0):
            g = 행렬식구조체(z)
            줄 = [판.돌리기(g, n) for n in (3, 10, 40)]
            print(f"    z = {z}: log det = {닫힌값(g):.15f} · " + " · ".join(
                f"n={r.n} {r.판정} (Sₙ − log det = {r.합 - 닫힌값(g):+.2e}, 반너비 {(r.상한 - r.하한) / 2:.2e})" for r in 줄))
        꼬 = 꼬리구간(0.5, 50)
        print(f"[2] 꼬리 적분: |log det − log det₅₀| = {꼬['오차']:.4e} ≤ ∫_50^∞ z/x² dx = {꼬['적분한계']:.4e}  (z = 0.5)")
        순 = 순열합()
        print(f"[3] det = Σ_σ e^{{iπ·inv(σ)}} Π a (numpy 와 차 {순['행렬식오차']:.1e}) · perm = 같은 Σ 에서 부호만 뺌 (라이저와 차 {순['퍼머넌트오차']:.1e})")
        print(f"    연산 수의 log₂ 기울기 (n = {순['크기'][0]}…{순['크기'][1]}): 소거 {순['소거기울기']:.3f} (다항) · 라이저 {순['라이저기울기']:.3f} (지수)")
        print("[4] 적분 부등식 구간은 값을 가둘 뿐 계산 비용의 하한을 주지 않는다 — P vs NP 에 대해 해석학의 결론은 없다 (에필로그.md).")


# ══ 어댑터: 유한요소 쪼개기용 (보안/과부하.py) ══
def 구간판정(z):
    g = 행렬식구조체(z)
    판 = 무한행렬식판정()

    class _어댑터:
        이름 = f"무한 행렬식 z={z}"
        극한 = 닫힌값(g)
        항 = staticmethod(lambda k: 오일러 ** (k - 1) * z ** k * 제타짝(k) / k)
        직접 = staticmethod(lambda n: 판.돌리기(g, n).합)
    return _어댑터


if __name__ == "__main__":
    실행().돌리기()
