# [초보 안내] 무한차원을 적분 부등식 구간에 가두기 — 오일러 항등식 e^{iπ} + 1 = 0 '그 자체' 를 쓴다 (분해 기하가 아님).
#
#   ① e^{iπ} = −1  → 교대급수.  S = Σ_{k≥1} e^{iπ(k−1)} aₖ = Σ (−1)^(k−1) aₖ,  aₖ = k^(−s) 이면 S = η(s) (디리클레 에타).
#        aₖ 가 줄어드는 양수이면 부분합이 극한을 양쪽에서 번갈아 끼운다:
#            S_{2N} ≤ η ≤ S_{2N+1},      |Sₙ − η| ≤ a_{n+1}        ← 대칭 구간 [η − a_{n+1}, η + a_{n+1}]
#        구간의 중심 η 는 급수와 따로, 적분으로 구한다 — 분모의 +1 이 같은 e^{iπ} = −1 에서 온 부호다:
#            η(s) · Γ(s) = ∫₀^∞ x^(s−1) / (eˣ + 1) dx    (= ∫₀^∞ x^(s−1) / (eˣ − e^{iπ}) dx)
#        → 판정틀이 성립한다 (README 「판정틀이 성립하는 곳」): 미분연산자(부호 e^{iπ} × (L/(L+1))^s) · 점화식(항 한 칸) ·
#          독립시행(L 과 상수만 봄) · 매개변수(s, n) 가 정해져 있고, 결과가 적분 부등식 구간과 대칭을 이룬다.
#
#   ② |e^{iθ}| = 1  → 모드 하나하나가 단위원 위에 갇힌다:  |Σ_{n>N} cₙ e^{inx}| ≤ Σ_{n>N} |cₙ| ≤ ∫_N^∞ (적분 판정)
#   ③ e^{2πi} = 1  → ω = e^{2πi/M} 에 대해 Σₖ ω^(k(n−m)) = M·δ(n ≡ m mod M): 무한한 모드가 격자 M 개로 정확히 접힌다.
#        접힘(앨리어싱) 오차는 꼬리 Σ_{|m|≥M/2} |cₘ| 로 묶인다. 3 + 1 공간을 유한 격자로 계산하는 일이 이 구조다.
#   ②③ 은 독립시행이 정해진 점화식이 아니므로 판정틀을 씌우지 않고 클래스 파편으로 둔다.
#
#   공간은 3 + 1 차원, 상태(모드 번호 n)는 무한차원, 계산은 유한 N — 위 구간들이 그 사이를 가둔다. 해석이지 증명이 아니다.
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""오일러교대 — 구조체: 교대구조체 · 교대상태 · 교대결과 / 람다 파편: 오일러 · 적분η · 대칭구간 … / 상속: 오일러교대판정 / 파편: 단위원꼬리 · 앨리어싱"""
# cmath: e^{iπ} 그 자체 / math: Γ · 로그 / dataclasses: 구조체 / numpy: 적분 · FFT
import cmath
import math
import os
import sys
from dataclasses import dataclass

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from 틀.판정뼈대 import 판정뼈대  # noqa: E402

# ── 전역상수: 오일러 항등식 그 자체. e^{iπ} 의 실수부 = −1 (cos π 는 double 에서 정확히 −1), 허수부는 반올림 크기 ──
오일러 = cmath.exp(1j * math.pi).real
오일러허수 = cmath.exp(1j * math.pi).imag
반올림 = 2.0 ** -52


# ══ 구조체 (칸만 — 메서드 없음) ══
@dataclass(frozen=True, slots=True)
class 교대구조체:
    """전역상수: aₖ = k^(−s) 의 모양과 n 의 상한"""
    s: float = 2.0
    최대: int = 1_000_000


@dataclass(frozen=True, slots=True)
class 교대상태:
    """점화식의 항 — 직전 상태 한 칸: 번호 L, 항 (−1)^(L−1) a_L, 부분합 S_L"""
    L: int
    항: float
    합: float


@dataclass(frozen=True, slots=True)
class 교대결과:
    """종속변수: 부분합과 그것을 맞물린 대칭 구간, 판정 한 단어"""
    n: int
    합: float
    하한: float
    상한: float
    판정: str                     # '구간 안' · '어긋남' · '범위밖'


# ══ 함수 = 람다 파편 (구조체 밖에 따로 선다) ══
# 적분 η: x = eᵘ 로 바꾸면 ∫ e^(su) / (e^(eᵘ) + 1) du — 실수 전체에서 매끈해 사다리꼴이 스펙트럼 정확도. 꼬리는 e^(s·u) < 10⁻¹⁵ 에서 자름
_마디 = lambda g: np.arange(-35.0 / g.s, 4.6, 0.002)  # noqa: E731
_피적분 = lambda g, u: np.exp(g.s * u - np.logaddexp(0.0, np.exp(u)))  # noqa: E731
적분η = lambda g: float(np.trapezoid(_피적분(g, _마디(g)), _마디(g)) / math.gamma(g.s))  # noqa: E731
# a_(n+1): 대칭 구간의 반너비 (교대급수 정리)
다음항 = lambda g, n: (n + 1) ** -g.s  # noqa: E731
# 대칭 구간: [η − a_(n+1) − 바닥, η + a_(n+1) + 바닥] — 바닥은 n 번 더한 반올림 (누적틀의 ±1/2 와 같은 몫)
대칭구간 = lambda g, n: (lambda η, 반: (η - 반, η + 반))(적분η(g), 다음항(g, n) + 2 * n * 반올림)  # noqa: E731


# ══ 상속: 뼈대의 칸마다 람다 파편을 꽂는다 ══
class 오일러교대판정(판정뼈대):
    범위 = lambda g, n: g.s > 0 and 1 <= n <= g.최대  # noqa: E731
    초기조건 = lambda g, n: 교대상태(1, 1.0, 1.0)  # noqa: E731          # a₁ = 1, S₁ = 1
    미분연산자 = lambda g, L: 오일러 * (L / (L + 1)) ** g.s  # noqa: E731   # for 칸 — 항_(L+1) / 항_L = e^{iπ} (L/(L+1))^s
    독립시행 = lambda g, L: math.log(L + 1) * g.s > 700  # noqa: E731      # if 칸 — a_(L+1) 이 double 바닥 아래 (L 과 상수만 봄)
    독립걸음 = lambda g, L: 오일러  # noqa: E731                          # 바닥 아래: 크기는 두고 부호만 e^{iπ} 로
    걸음 = lambda s, 배: 교대상태(s.L + 1, s.항 * 배, s.합 + s.항 * 배)  # noqa: E731
    값 = lambda s: s.합  # noqa: E731
    대칭구간 = 대칭구간
    결과 = 교대결과


# ══ ② |e^{iθ}| = 1 — 푸리에 꼬리를 단위원으로 가둔다 (파편) ══
class 단위원꼬리:
    # ── 전역상수: cₙ = 1/n², f(x) = Σ_{n≥1} Re e^{inx}/n² = π²/6 − πx/2 + x²/4 (0 ≤ x ≤ 2π) ──
    점수 = 2001

    @staticmethod
    def 참값(x):
        return math.pi ** 2 / 6 - math.pi * x / 2 + x * x / 4

    # return: 최대 오차 ≤ 꼬리합 Σ_{n>N} 1/n² ≤ 적분 한계 ∫_N^∞ dx/x² = 1/N
    def 재기(나, N):
        x = np.linspace(0, 2 * np.pi, 나.점수)
        n = np.arange(1, N + 1)
        부분 = (np.exp(1j * np.outer(x, n)) / n ** 2).real.sum(axis=1)      # 모드마다 |e^{inx}| = 1
        오차 = float(np.abs(부분 - 나.참값(x)).max())
        꼬리합 = math.pi ** 2 / 6 - float((1.0 / n ** 2).sum())
        return {"오차": 오차, "꼬리합": 꼬리합, "적분한계": 1.0 / N}


# ══ ③ e^{2πi} = 1 — 무한한 모드가 격자 M 개로 접힌다 (파편) ══
class 앨리어싱:
    # ── 전역상수: cₙ = 1/(1 + n²), f(x) = Σ_{n∈Z} cₙ e^{inx} = π cosh(π − x) / sinh π (0 ≤ x < 2π) ──
    @staticmethod
    def 계수(n):
        return 1.0 / (1.0 + n * n)

    # 접힌 합 Σ_j c_(n+jM) 의 닫힌식: (π/M) sinh(2π/M) / (cosh(2π/M) − cos(2πn/M))
    @staticmethod
    def 접힌합(n, M):
        b = 2 * math.pi / M
        return (math.pi / M) * math.sinh(b) / (math.cosh(b) - math.cos(b * n))

    def 재기(나, M):
        ω = cmath.exp(2j * math.pi / M)
        k = np.arange(M)
        직교 = max(abs(sum(ω ** (int(kk) * (a - b)) for kk in k) - (M if (a - b) % M == 0 else 0)) for a in range(M) for b in (0, 1, 3))
        x = 2 * np.pi * k / M
        f = np.pi * np.cosh(np.pi - x) / np.sinh(np.pi)
        c틸데 = np.fft.fft(f) / M                                           # c̃ₙ = (1/M) Σₖ f(xₖ) ω^(−kn)
        번호 = range(-(M // 2) + 1, M // 2)
        접힘 = max(abs(c틸데[n % M] - 나.접힌합(n, M)) for n in 번호)
        별 = max(abs(c틸데[n % M].real - 나.계수(n)) for n in 번호)
        K = M // 2
        꼬리 = math.pi / math.tanh(math.pi) - sum(나.계수(m) for m in range(-K + 1, K))   # Σ_{|m|≥K} cₘ (Σ_Z cₘ = π coth π)
        return {"직교오차": float(직교), "접힘오차": float(접힘), "앨리어싱": float(별), "꼬리": 꼬리, "적분한계": 2 / (K - 0.5)}


# ═══ 실행: 세 절을 찍는다 (메인은 객체를 돌리기만) ═══
class 실행:
    def 돌리기(나):
        판 = 오일러교대판정()
        print(f"[1] e^{{iπ}} = {cmath.exp(1j * math.pi):.3g} → 교대급수 η(s) = Σ (−1)^(k−1) k^(−s), 대칭 구간 [η − a(n+1), η + a(n+1)]")
        for s_ in (0.5, 1.0, 2.0, 3.0):
            g = 교대구조체(s_)
            η = 적분η(g)
            줄 = [판.돌리기(g, n) for n in (10, 1000, 100000)]
            print(f"    s = {s_}: 적분 η = {η:.15f} · " + " · ".join(f"n={r.n} {r.판정} (Sₙ−η = {r.합 - η:+.2e}, 반너비 {(r.상한 - r.하한) / 2:.2e})" for r in 줄))
        u = 단위원꼬리().재기(64)
        print(f"[2] |e^{{iθ}}| = 1 → 푸리에 꼬리 (N = 64): 최대 오차 {u['오차']:.3e} ≤ 꼬리합 {u['꼬리합']:.3e} ≤ 1/N = {u['적분한계']:.3e}")
        a = 앨리어싱().재기(32)
        print(f"[3] e^{{2πi}} = 1 → 격자 M = 32: 직교 오차 {a['직교오차']:.1e} · 접힘 오차 {a['접힘오차']:.1e} · "
              f"앨리어싱 {a['앨리어싱']:.3e} ≤ 꼬리 {a['꼬리']:.3e} ≤ {a['적분한계']:.3e}")
        print("    공간 3 + 1, 상태(모드 번호)는 무한차원, 계산은 유한 N — 위 구간들이 그 사이를 가둔다. 해석이지 증명이 아니다.")


# ══ 어댑터: 유한요소 쪼개기용 (보안/과부하.py) — 항(k) 과 극한, 직접(n) ══
def 구간판정(s):
    g = 교대구조체(s)
    판 = 오일러교대판정()

    class _어댑터:
        이름 = f"오일러 교대 s={s}"
        극한 = 적분η(g)
        항 = staticmethod(lambda k: 오일러 ** (k - 1) * k ** -s)       # 부호 e^{iπ(k−1)} × aₖ
        직접 = staticmethod(lambda n: 판.돌리기(g, n).합)
    return _어댑터


if __name__ == "__main__":
    실행().돌리기()
