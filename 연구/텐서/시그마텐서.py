# [초보 안내] 시그마 · 헤시안 텐서 · 불확정 — 선형대수와 산술 텐서 기하를 같이 쓰는 뜻 (해석이지 증명이 아니다)
#
#   ① 스칼라 · 벡터 · 행렬은 '수열의 합 Σ' 로 쓰는 편이 낫다. 첨자는 수열의 번호이고, 행렬은 그 번호가 둘인 수열이다.
#        스칼라    s = Σᵢ aᵢ                       (0차 — 합이 끝나면 번호가 남지 않음)
#        벡터      v = Σᵢ vᵢ eᵢ                    (1차 — 번호 하나가 남음)
#        행렬곱    (AB)ᵢⱼ = Σₖ AᵢₖBₖⱼ              (2차 — 번호 둘, 가운데 번호 k 를 Σ 로 지움)
#        이차형식  xᵀQx = Σᵢⱼ Qᵢⱼ xᵢ xⱼ            대각합 tr A = Σᵢ Aᵢᵢ        고유분해 H = Σₖ λₖ uₖuₖᵀ
#
#   ② 행렬이 서는 자리는 헤시안이다. 테일러 전개 자체가 텐서의 Σ 이다:
#        f(x + h) = f + Σᵢ gᵢhᵢ + (1/2!) Σᵢⱼ Hᵢⱼhᵢhⱼ + (1/3!) Σᵢⱼₖ Tᵢⱼₖhᵢhⱼhₖ + (1/4!) Σ Uᵢⱼₖₗ hᵢhⱼhₖhₗ + …
#      헤시안 H 는 2차 텐서(n×n 행렬), 3차 미분 T 는 n×n×n, 4차 미분 U 는 n⁴ 칸이다. n ≥ 4 차원이면 그림으로 그릴 수 없지만
#      H 의 고윳값 λₖ (Σ 의 계수)로 곡률 방향을 읽는다. (주의: 헤시안 자체는 언제나 2차 텐서다 — '4차원 이상' 은 변수의 수 n 이거나
#      그 위 차수의 미분 텐서를 말한다.)
#
#   ③ 선형대수(1차 · 2차 Σ)가 남기는 것이 불확정의 자리다.
#      - 테일러를 k 차 텐서에서 자르면 나머지 ~ |h|^(k+1): 선형(1차)만이면 h², 헤시안까지 h³, 3차 텐서까지 h⁴.
#      - 스칼라의 Σ 는 순서를 바꿔도 같다(교환). 행렬은 아니다: [A, B] = AB − BA ≠ 0 이면
#        σ_A σ_B ≥ ½ |⟨[A, B]⟩|  (로버트슨 — 증명된 정리). 교환하지 않는 행렬이 하한을 남긴다.
#      - 가우스 파속 ψ ∝ exp(−½ xᵀAx) 에서 A 는 −log|ψ| 의 헤시안이다. 위치 공분산 Σₓ = (2A)⁻¹, 운동량 공분산 Σₚ = A/2 (ħ = 1),
#        그래서 몇 차원이든 Σₓ Σₚ = I/4. 곡률 A 가 클수록 위치는 좁고 운동량은 넓다 — 헤시안이 불확정을 둘에 나눠 채운다.
#      - 통계 쪽 짝: 피셔 정보 = −E[로그가능도의 헤시안], 추정의 공분산 ≥ 피셔⁻¹ (크라메르–라오).
#
#   ④ 산술 텐서 기하는 비선형 매핑이다(높이 = 로그). 곱 Π 를 합 Σ 로 바꾸고, 지수 성장을 직선으로 바꾼다.
#      매핑한 뒤에야 선형대수(회귀 · 고윳값 · Σ)가 다시 쓰인다. 그래서 둘을 같이 쓴다:
#        산술 텐서 기하 = 비선형을 Σ 로 펴는 매핑      선형대수 = 편 뒤의 Σ 를 계산하는 도구
#        남는 것(테일러 나머지 · 교환자 · 높이의 부등호 h(xy) ≤ h(x) + h(y)) = 둘 다 지우지 못하는 불확정의 몫
#
#   ⑤ 무한차원(모드 번호 n)을 적분 부등식 구간에 가두는 일은 오일러 항등식 그 자체로 한다 → 같은 폴더의 오일러교대.py
#      (e^{iπ} = −1 교대급수의 대칭 구간은 판정틀, |e^{iθ}| = 1 단위원 꼬리 · e^{2πi} = 1 앨리어싱은 파편).
#   이 파일에는 판정틀(틀/판정뼈대.py)을 씌우지 않는다: 이 계산들은 독립시행이 정해진 점화식이 아니어서, 개념을 붙인 클래스 파편으로 둔다.
#   클래스 안의 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
#   명령줄:  python3 연구/텐서/시그마텐서.py        (가둠 안에서도 같음 — 연구 화면 '텐서' 주제)
"""시그마텐서 — 시그마 · 헤시안텐서 · 불확정 · 함께쓰기 — 각 클래스는 독립 객체, 결과는 사전으로 돌려준다."""
# math: 로그 · 계승
import math
# os · sys: ../../틀 에서 통계.py 찾기 (가둠 안에서도 같은 배치)
import os
import sys
# fractions: 정확한 유리수 Σ (반올림 없음)
from fractions import Fraction

# numpy: 고윳값 · FFT · 난수
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "틀"))
from 통계 import 통계  # noqa: E402


# ═══ ① 시그마: 스칼라 · 벡터 · 행렬을 수열의 합으로 ═══
class 시그마:
    # ── 전역상수 (default · 미분연산자): 합의 시작값 (정확한 0) ──
    영 = Fraction(0)

    # 종속변수: (AB)ᵢⱼ = Σₖ AᵢₖBₖⱼ — 가운데 번호 k 를 Σ 로 지운다
    def 곱(나, A, B):
        return [[sum((A[i][k] * B[k][j] for k in range(len(B))), 나.영) for j in range(len(B[0]))] for i in range(len(A))]

    # 종속변수: xᵀQx = Σᵢⱼ Qᵢⱼ xᵢ xⱼ
    def 이차형식(나, Q, x):
        return sum((Q[i][j] * x[i] * x[j] for i in range(len(x)) for j in range(len(x))), 나.영)

    # 종속변수: tr A = Σᵢ Aᵢᵢ — 번호 둘을 같게 놓고 Σ (2차 → 0차)
    def 대각합(나, A):
        return sum((A[i][i] for i in range(len(A))), 나.영)

    # return: 대칭행렬 S 를 H = Σₖ λₖ uₖuₖᵀ 로 되돌린 상대 오차 (행렬 = 계수 1 행렬들의 Σ)
    def 스펙트럼복원(나, S):
        S = np.array(S, dtype=float)
        λ, U = np.linalg.eigh(S)
        복원 = sum(λ[k] * np.outer(U[:, k], U[:, k]) for k in range(len(λ)))
        return float(np.abs(복원 - S).max() / max(np.abs(S).max(), 1e-300))


# ═══ ② 헤시안 텐서: 테일러 = 미분 텐서들의 Σ ═══
class 헤시안텐서:
    # ── 전역상수 (default · 미분연산자): f(x) = log Σᵢ exp xᵢ (log-sum-exp, 매끈한 비선형) 와 그 미분 텐서 ──
    차분폭 = 1e-4                 # 중심 차분 — 오차 O(폭²)
    씨앗 = 3

    @staticmethod
    def f(x):
        m = x.max()
        return float(m + math.log(np.exp(x - m).sum()))

    @staticmethod
    def p(x):
        e = np.exp(x - x.max())
        return e / e.sum()

    # 2차 텐서: Hᵢⱼ = pᵢδᵢⱼ − pᵢpⱼ
    def 참헤시안(나, x):
        p = 나.p(x)
        return np.diag(p) - np.outer(p, p)

    # 3차 텐서: Tᵢⱼₖ = δᵢⱼₖpᵢ − δᵢⱼpᵢpₖ − δᵢₖpᵢpⱼ − δⱼₖpᵢpⱼ + 2pᵢpⱼpₖ  (첨자 셋 모두 대칭)
    def 참삼차(나, x):
        p = 나.p(x)
        n = len(p)
        I = np.eye(n)
        T = 2 * np.einsum("i,j,k->ijk", p, p, p)
        T -= np.einsum("ij,i,k->ijk", I, p, p) + np.einsum("ik,i,j->ijk", I, p, p) + np.einsum("jk,i,j->ijk", I, p, p)
        T += np.einsum("ij,jk,i->ijk", I, I, p)
        return T

    # 매개변수 (초기조건): 점 x 와 폭 → 차분 헤시안 (f 값만 씀)
    def 헤시안(나, x):
        n, e = len(x), 나.차분폭
        E = np.eye(n) * e
        return np.array([[(나.f(x + E[i] + E[j]) - 나.f(x + E[i] - E[j]) - 나.f(x - E[i] + E[j]) + 나.f(x - E[i] - E[j])) / (4 * e * e)
                          for j in range(n)] for i in range(n)])

    # 비교 (비교자료형): 3차 텐서 — 해석식 대 헤시안의 차분
    def 삼차오차(나, x):
        n, e = len(x), 나.차분폭
        차분 = np.stack([(나.참헤시안(x + e * np.eye(n)[k]) - 나.참헤시안(x - e * np.eye(n)[k])) / (2 * e) for k in range(n)], axis=2)
        return float(np.abs(차분 - 나.참삼차(x)).max())

    def 삼차대칭(나, x):
        T = 나.참삼차(x)
        return float(max(np.abs(T - T.transpose(축)).max() for 축 in ((1, 0, 2), (0, 2, 1), (2, 1, 0))))

    # 종속변수: k 차에서 자른 테일러의 나머지 — Σ_{m ≤ k} (1/m!) D^m f [h, …, h]
    def 자른테일러(나, x, h, k):
        항 = [나.f(x), float(나.p(x) @ h), float(h @ 나.참헤시안(x) @ h), float(np.einsum("ijk,i,j,k->", 나.참삼차(x), h, h, h))]
        return sum(항[m] / math.factorial(m) for m in range(k + 1))

    # return: k = 1, 2, 3 마다 log 나머지 ~ (k+1) log |h| 의 기울기 (h 는 점화식 h ← h/2)
    def 나머지차수(나, n):
        R = np.random.default_rng(나.씨앗)
        x = R.normal(0, 0.5, n)
        u = R.normal(0, 1, n)
        u /= np.linalg.norm(u)
        폭들 = [0.4 / 2 ** j for j in range(6)]
        차수 = {}
        for k in (1, 2, 3):
            나머지 = [abs(나.f(x + t * u) - 나.자른테일러(x, t * u, k)) for t in 폭들]
            차수[k] = 통계.회귀([math.log(t) for t in 폭들], [math.log(r) for r in 나머지])["기울기"]
        return 차수

    # return: 고윳값이 0 인 방향의 수 — log-sum-exp 는 (1, …, 1) 방향으로 평탄 (f(x + c·1) = f(x) + c)
    def 평탄방향수(나, x):
        return int((np.abs(np.linalg.eigvalsh(나.참헤시안(x))) < 1e-10).sum())


# ═══ ③ 불확정: 선형대수가 남기는 몫 ═══
class 불확정:
    # ── 전역상수 (default · 미분연산자) ──
    허용 = 1e-12
    씨앗 = 5
    격자, 길이 = 256, 24.0        # 가우스 파속의 2차원 격자 (FFT)

    @staticmethod
    def 에르미트(R, d):
        M = R.normal(size=(d, d)) + 1j * R.normal(size=(d, d))
        return (M + M.conj().T) / 2

    @staticmethod
    def 기댓값(A, ψ):
        return complex(ψ.conj() @ A @ ψ)

    # 종속변수: σ_A σ_B 와 ½|⟨[A, B]⟩| 의 비 (≥ 1 이어야 함)
    def 로버트슨(나, 차원, 시행):
        R = np.random.default_rng(나.씨앗)
        어김, 최소비 = 0, math.inf
        for _ in range(시행):
            A, B = 나.에르미트(R, 차원), 나.에르미트(R, 차원)
            ψ = R.normal(size=차원) + 1j * R.normal(size=차원)
            ψ /= np.linalg.norm(ψ)
            σA = math.sqrt(max(나.기댓값(A @ A, ψ).real - 나.기댓값(A, ψ).real ** 2, 0))
            σB = math.sqrt(max(나.기댓값(B @ B, ψ).real - 나.기댓값(B, ψ).real ** 2, 0))
            하한 = abs(나.기댓값(A @ B - B @ A, ψ)) / 2
            # 비교: 정리가 어긋나는가 (반올림 허용)
            if σA * σB < 하한 - 나.허용:
                어김 += 1
            최소비 = min(최소비, σA * σB / 하한) if 하한 > 0 else 최소비
        return {"어김": 어김, "최소비": 최소비, "시행": 시행}

    # 비교: 교환하는(대각) 행렬 쌍이면 교환자는 0 — 스칼라의 Σ 처럼 하한이 사라진다
    def 교환자크기(나, 교환=True):
        R = np.random.default_rng(나.씨앗)
        A = np.diag(R.normal(size=6)) if 교환 else 나.에르미트(R, 6)
        B = np.diag(R.normal(size=6)) if 교환 else 나.에르미트(R, 6)
        return float(np.abs(A @ B - B @ A).max())

    # 매개변수 (초기조건): 헤시안 A → 위치 · 운동량 공분산 (격자 위 수치)
    def 공분산쌍(나, A):
        N, L = 나.격자, 나.길이
        x = (np.arange(N) - N // 2) * (L / N)
        X, Y = np.meshgrid(x, x, indexing="ij")
        ψ = np.exp(-0.5 * (A[0, 0] * X * X + 2 * A[0, 1] * X * Y + A[1, 1] * Y * Y))
        k = np.fft.fftshift(np.fft.fftfreq(N, L / N)) * 2 * np.pi
        KX, KY = np.meshgrid(k, k, indexing="ij")
        φ = np.fft.fftshift(np.fft.fft2(np.fft.ifftshift(ψ)))

        def 공분산(P, U, V):
            P = P / P.sum()
            return np.array([[(P * U * U).sum(), (P * U * V).sum()], [(P * V * U).sum(), (P * V * V).sum()]])
        return 공분산(np.abs(ψ) ** 2, X, Y), 공분산(np.abs(φ) ** 2, KX, KY)

    # return: Σₓ Σₚ 와 I/4 의 차, 그리고 곡률이 퍼짐을 나누는 모습
    def 가우스(나, A=None):
        A = np.array([[1.0, 0.3], [0.3, 0.5]]) if A is None else A
        오차 = 0.0
        퍼짐 = {}
        for 이름, 배 in (("완만", 1.0), ("뾰족", 4.0)):
            Sx, Sp = 나.공분산쌍(배 * A)
            오차 = max(오차, float(np.abs(Sx @ Sp - np.eye(2) / 4).max()))
            퍼짐[이름] = (float(np.trace(Sx)), float(np.trace(Sp)))
        return {"오차": 오차, "완만": 퍼짐["완만"][0], "뾰족": 퍼짐["뾰족"][0],
                "운동량": {"완만": 퍼짐["완만"][1], "뾰족": 퍼짐["뾰족"][1]}}

    # return: 표본 평균의 공분산 × 피셔 정보(= −E[헤시안] = Σ⁻¹) 의 평균 고윳값 (크라메르–라오 하한이면 1)
    def 크라메르라오(나, 차원, 표본=50, 반복=2000):
        R = np.random.default_rng(나.씨앗)
        M = R.normal(size=(차원, 차원))
        Σ = M @ M.T + 차원 * np.eye(차원)
        피셔 = np.linalg.inv(Σ)                                   # 한 표본의 −E[∇² log p] (가우스 평균)
        평균들 = R.multivariate_normal(np.zeros(차원), Σ, size=(반복, 표본)).mean(axis=1)
        비 = float(np.trace(표본 * np.cov(평균들.T) @ 피셔) / 차원)
        return {"비": 비, "반복": 반복, "표본": 표본}


# ═══ ④ 함께쓰기: 산술 텐서 기하(비선형 매핑) → 선형대수(Σ) ═══
class 함께쓰기:
    # ── 전역상수 (default · 미분연산자) ──
    씨앗 = 7
    율, 첫값, 길이 = 1.07, 3.0, 40

    # 높이: H(p/q) = max(|p|, |q|) (기약분수), h = log H — 정수로 비교해 반올림이 없다
    @staticmethod
    def 높이(x):
        return max(abs(x.numerator), abs(x.denominator))

    # 종속변수: h(xy) ≤ h(x) + h(y) — 곱이 합으로 펴지되 약분만큼 부등호가 남는다
    def 높이매핑(나, 개수):
        R = np.random.default_rng(나.씨앗)
        어김 = 같음 = 0
        for _ in range(개수):
            x, y = (Fraction(int(R.integers(-999, 1000)) or 1, int(R.integers(1, 1000))) for _ in range(2))
            왼, 오른 = 나.높이(x * y), 나.높이(x) * 나.높이(y)
            어김 += 왼 > 오른
            같음 += 왼 == 오른
        return {"어김": 어김, "같음": 같음, "개수": 개수}

    # return: yₗ = c·rᴸ — 로그로 펴면 회귀 기울기 = log r, 펴지 않으면 직선이 맞지 않는다
    def 지수직선(나):
        L = list(range(1, 나.길이 + 1))
        y = [나.첫값 * 나.율 ** l for l in L]
        로그 = [math.log(v) for v in y]
        펴짐 = 통계.회귀(L, 로그)

        def 잔차(ys):
            b, a = np.polyfit(L, ys, 1)
            return float(sum((v - a - b * l) ** 2 for l, v in zip(L, ys)))
        return {"기울기": 펴짐["기울기"], "참": math.log(나.율), "매핑잔차": 잔차(로그), "매핑없는잔차": 잔차(y)}


# ═══ 실행: 다섯 절을 찍는다 (메인은 비움 — 객체를 돌리기만) ═══
class 실행:
    def 돌리기(나):
        시 = 시그마()
        A = [[Fraction(1, 2), Fraction(-1, 3)], [Fraction(2), Fraction(1, 5)]]
        B = [[Fraction(3), Fraction(1, 7)], [Fraction(-1), Fraction(4)]]
        print("[1] 시그마 — 스칼라 · 벡터 · 행렬을 수열의 합으로")
        print(f"    (AB) = Σₖ AᵢₖBₖⱼ = {[[str(v) for v in 행] for 행 in 시.곱(A, B)]}  (정확한 유리수)")
        print(f"    tr(AB) = {시.대각합(시.곱(A, B))} = tr(BA) = {시.대각합(시.곱(B, A))}")
        print(f"    H = Σₖ λₖuₖuₖᵀ 복원 오차 {시.스펙트럼복원([[2, 1, 0, 0], [1, 3, 1, 0], [0, 1, 4, 1], [0, 0, 1, 5]]):.1e}")

        헤 = 헤시안텐서()
        x = np.linspace(-0.7, 0.9, 6)
        print("[2] 헤시안 텐서 — 테일러 = 미분 텐서의 Σ (n = 6 차원 log-sum-exp)")
        print(f"    차분 헤시안 오차 {np.abs(헤.헤시안(x) - 헤.참헤시안(x)).max():.1e} · 3차 텐서(6×6×6) 오차 {헤.삼차오차(x):.1e}"
              f" · 고윳값 {np.round(np.linalg.eigvalsh(헤.참헤시안(x)), 4)}")
        print(f"    k 차에서 자른 나머지의 차수 {({k: round(v, 3) for k, v in 헤.나머지차수(6).items()})}  — 이론 2 · 3 · 4")

        불 = 불확정()
        r, g, c = 불.로버트슨(6, 400), 불.가우스(), 불.크라메르라오(4)
        print("[3] 불확정 — 선형대수가 남기는 몫")
        print(f"    로버트슨 σ_Aσ_B ≥ ½|⟨[A,B]⟩|: 400개 중 어김 {r['어김']}, 최소 비 {r['최소비']:.3f} · 교환 행렬의 교환자 {불.교환자크기():.0e}")
        print(f"    가우스 파속: Σₓ·Σₚ − I/4 최대 {g['오차']:.1e} · 위치 퍼짐 완만 {g['완만']:.3f} → 뾰족 {g['뾰족']:.3f}"
              f" · 운동량 퍼짐 {g['운동량']['완만']:.3f} → {g['운동량']['뾰족']:.3f}")
        print(f"    크라메르–라오 (4차원): 공분산 × 피셔 = {c['비']:.3f} (하한 1)")

        함 = 함께쓰기()
        h, s = 함.높이매핑(300), 함.지수직선()
        print("[4] 함께쓰기 — 산술 텐서 기하(높이 매핑) 뒤에 선형대수")
        print(f"    h(xy) ≤ h(x) + h(y): 300쌍 어김 {h['어김']}, 등호 {h['같음']} (나머지는 약분만큼 남는 부등호)")
        print(f"    지수 성장 → 로그 회귀 기울기 {s['기울기']:.12f} (참 {s['참']:.12f}) · 잔차 매핑 {s['매핑잔차']:.1e} / 매핑 없음 {s['매핑없는잔차']:.1e}")
        print("[5] 해석이지 증명이 아니다 — 위 결과는 이 범위에서 모순이 없다는 것까지다.")


if __name__ == "__main__":
    실행().돌리기()
