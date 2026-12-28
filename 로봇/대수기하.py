# [초보 안내] 대수기하 — 한계(실패한 실험)를 방어하는 관점. 실패는 공백이 아니라 정확히 계산되는 대수 대상이고, 그것이 구간의 폭을 준다.
#
#   실패 = 영점이 아님 = 나머지 r. r 은 조립제법으로 정확히 나오고, |f(x) − 근사| 를 가두는 폭이 된다.
#
#   ① 인수정리 (영점 scheme). f(a) = f 를 (x − a) 로 나눈 나머지 r. r = 0 ⟺ (x − a) | f ⟺ a ∈ V(f).
#      "a 에서 정확히 떨어지지 않는다"(실패)는 공백이 아니라 정확한 r 로 덮인다 — r 이 바로 한계의 크기다.
#   ② jet 절단 (미분·유한요소의 대수기하). f = Σ_k c_k (x − a)^k, c_k = f⁽ᵏ⁾(a)/k! (조립제법 거듭나누기).
#      차수 k 에서 자른 결함 = Σ_{j>k} c_j (x − a)^j (유한·정확). |결함| ≤ Σ_{j>k} |c_j| h^j (h = |x − a|).
#      x^n 둘레 a 에서 c_j = nCj·a^{n−j} — 프롤로그의 nCr b^{r−1} 나머지, 곧 m^{k+1} (극대 이데알의 거듭제곱)에 사는 몫.
#   ③ 행렬식의 곱셈성 (P vs NP 방어). det(AB) = det A · det B — det 은 GL_n → k^* 의 사상(morphism)이라 소거로 다항(P).
#      perm 은 곱셈성이 없다(perm(AB) ≠ perm A · perm B). 이 구조 차이가 'det 은 쉽고 perm 은 #P-완전'의 대수기하적 바탕이다.
#   ④ Spec ℤ (소인수 divisor). nCr = Π_p p^{v_p}, v_p 는 각 소수점(닫힌점)에서의 값매김. 르장드르·쿠머로 정확 — 연구/텐서/프롤로그_미분.py.
#
#   한 줄: 한계를 덮는 부등식의 양끝은 모두 정확한 대수 대상(나머지 r · jet 결함 · 사상 구조 · divisor)이다. 그래서 방어 수식이 대수기하적으로 맞다.
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
# 로봇 맥락(제어공학): 실패한 데이터는 수치해석·선형대수·산술 텐서 기하의 개념이 아니라 대수기하의 개념이다 — 그래서 제어공학으로 로봇에 쓰인다.
#   닫힌 고리 x[k+1] = A x[k] 의 안정성은 특성다항식 det(xI − A) 의 극(= 대수기하의 영점)이 단위원 안에 있는가로 읽고, 실기 오차는 인증 상계(로봇/모델.py)로 정확히 가둔다.
"""대수기하 — 대수기하방어(인수정리·jet·행렬식 곱셈성·Spec ℤ) + 극배치(특성다항식의 극으로 안정성) — 실패한 데이터를 제어공학으로 로봇에."""
import itertools
import math
import os
import sys
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "연구", "텐서"))
import 프롤로그_미분 as 프  # noqa: E402


class 대수기하방어:
    # ── 전역상수 (default): 조립제법 도구 ──
    조 = 프.조립제법()

    # ① 비교 (비교자료형): 잔차 r = f(a) (조립제법 나머지, 정확)
    def 잔차(나, 계수, a):
        return 나.조.나누기([Fraction(c) for c in 계수], Fraction(a))[1]

    # ① 종속변수: a 가 영점인가 (= (x−a) | f)
    def 영점인가(나, 계수, a):
        return 나.잔차(계수, a) == 0

    # ② 종속변수: 차수 k 에서 자른 jet 결함의 계수들 [c_{k+1} … c_n] (a 둘레, 정확)
    def 절단결함계수(나, 계수, a, k):
        c = 나.조.테일러계수([Fraction(x) for x in 계수], Fraction(a))
        return c[k + 1:]

    # ② return: 결함을 점 x 에서 평가 (= f(x) − k차 테일러), 그리고 상계 Σ|c_j| h^j
    def 절단결함(나, 계수, a, k, x):
        a, x = Fraction(a), Fraction(x)
        c = 나.조.테일러계수([Fraction(v) for v in 계수], a)
        결함 = sum(c[j] * (x - a) ** j for j in range(k + 1, len(c)))
        상계 = sum(abs(c[j]) * abs(x - a) ** j for j in range(k + 1, len(c)))
        return {"결함": 결함, "상계": 상계, "정확": 나.조.호너값([Fraction(v) for v in 계수], x)[0]
                - sum(c[j] * (x - a) ** j for j in range(k + 1))}

    # ③ 종속변수: 작은 행렬의 행렬식·퍼머넌트 (정확한 유리수, 순열 합)
    @staticmethod
    def _순열식(A, 부호):
        import cmath
        n = len(A)
        return sum((Fraction(round(cmath.exp(1j * math.pi * sum(σ[i] > σ[j] for i in range(n) for j in range(i + 1, n))).real)) if 부호 else Fraction(1))
                   * math.prod((A[i][σ[i]] for i in range(n)), start=Fraction(1)) for σ in itertools.permutations(range(n)))

    def 행렬식(나, A):
        return 나._순열식([[Fraction(x) for x in 행] for 행 in A], True)

    def 퍼머넌트(나, A):
        return 나._순열식([[Fraction(x) for x in 행] for 행 in A], False)

    @staticmethod
    def 곱(A, B):
        n, m, p = len(A), len(B), len(B[0])
        return [[sum((Fraction(A[i][k]) * Fraction(B[k][j]) for k in range(m)), Fraction(0)) for j in range(p)] for i in range(n)]

    # ③ return: det 은 곱셈성(사상) 성립, perm 은 깨짐
    def 곱셈성(나, A, B):
        AB = 나.곱(A, B)
        return {"det곱": 나.행렬식(AB) == 나.행렬식(A) * 나.행렬식(B),
                "perm곱": 나.퍼머넌트(AB) == 나.퍼머넌트(A) * 나.퍼머넌트(B),
                "det(AB)": 나.행렬식(AB), "detA·detB": 나.행렬식(A) * 나.행렬식(B),
                "perm(AB)": 나.퍼머넌트(AB), "permA·permB": 나.퍼머넌트(A) * 나.퍼머넌트(B)}

    # ④ return: nCr 의 Spec ℤ divisor (소수점마다 값매김) — 프롤로그의 소인수분해 재사용
    def 약수(나, n, r):
        return 프.소인수분해().이항소인수(n, r)


# ═══ ⑤ 제어공학: 닫힌 고리의 극(특성다항식의 영점) 으로 안정성을 읽는다 (대수기하 개념이 로봇에) ═══
class 극배치:
    # ── 전역상수 (default) ──
    여유 = 1e-9

    # 종속변수: 특성다항식 det(xI − A) 의 계수 [1, a₁, …, a_n] (파데예프–르베리에, 정확한 유리수)
    def 특성다항식(나, A):
        n = len(A)
        A = [[Fraction(x) for x in 행] for 행 in A]
        M = [[Fraction(i == j) for j in range(n)] for i in range(n)]      # M₀ = I
        계수 = [Fraction(1)]
        for k in range(1, n + 1):
            AM = 대수기하방어.곱(A, M)
            a = -sum(AM[i][i] for i in range(n)) / k                      # a_k = −tr(A M_{k−1})/k
            계수.append(a)
            M = [[AM[i][j] + (a if i == j else 0) for j in range(n)] for i in range(n)]
        return 계수

    # 비교 (비교자료형): 극 = 특성다항식의 뿌리 (numpy, 정확 다항식의 수치 읽기)
    def 극(나, A):
        import numpy as np
        return list(np.roots([float(c) for c in 나.특성다항식(A)]))

    # return: 안정 (모든 극이 단위원 안) — 실패(불안정)는 단위원 밖 극이라는 정확한 데이터
    def 안정(나, A):
        극들 = 나.극(A)
        return max((abs(z) for z in 극들), default=0.0) <= 1 + 나.여유


# ═══ 실행: 다섯 절을 찍는다 (메인은 객체를 돌리기만) ═══
class 실행:
    def 돌리기(나):
        g = 대수기하방어()
        이차 = [15, -8, 1]                                            # (x−3)(x−5) = x² − 8x + 15
        print("[1] 인수정리 — 실패(근 아님)는 정확한 나머지 r 로 덮인다")
        for a in (3, 4, 5):
            print(f"    f(x)=(x−3)(x−5), a={a}: 나머지 r = f(a) = {g.잔차(이차, a)} → (x−{a})|f {g.영점인가(이차, a)}")
        x7 = [0, 0, 0, 0, 0, 0, 0, 1]
        d = g.절단결함(x7, Fraction(3, 2), 1, Fraction(2))
        print("[2] jet 절단 — 미분·유한요소의 대수기하 (x^7 둘레 a=3/2, 접선 k=1 에서 자름)")
        print(f"    결함 계수 [c₂…c₇] = {[str(c) for c in g.절단결함계수(x7, Fraction(3, 2), 1)]}  (= nCj·a^(7−j))")
        print(f"    x=2 에서 결함 {d['결함']} = f(x) − (c₀ + c₁(x−a)) {d['정확']}  ≤ 상계 {d['상계']}")
        A = [[1, 1], [0, 1]]
        B = [[1, 0], [1, 1]]
        m = g.곱셈성(A, B)
        print("[3] 행렬식의 곱셈성 — P vs NP 방어 (det 은 사상이라 P, perm 은 #P)")
        print(f"    det(AB)={m['det(AB)']} = detA·detB={m['detA·detB']} → 곱셈성 {m['det곱']}")
        print(f"    perm(AB)={m['perm(AB)']} ≠ permA·permB={m['permA·permB']} → 곱셈성 {m['perm곱']}")
        s = g.약수(20, 6)
        print("[4] Spec ℤ — nCr 의 소수점 divisor (값매김, 정확)")
        print(f"    20C6 = {s['값']} = " + " · ".join(f"{p}^{e}" for p, e in s['지수'].items()) + f"  맞음 {s['맞음']}")
        k = 극배치()
        안정A = [[0, 1], [Fraction(-1, 4), Fraction(1, 2)]]
        불안정A = [[0, 1], [-2, Fraction(5, 2)]]
        print("[5] 제어공학 — 닫힌 고리의 극(특성다항식의 영점)으로 안정성 (대수기하 개념이 로봇에)")
        print(f"    안정 A: 특성다항식 {[str(c) for c in k.특성다항식(안정A)]}, |극| 최대 {max(abs(z) for z in k.극(안정A)):.3f} → 안정 {k.안정(안정A)}")
        print(f"    불안정 A: 특성다항식 {[str(c) for c in k.특성다항식(불안정A)]}, |극| 최대 {max(abs(z) for z in k.극(불안정A)):.3f} → 안정 {k.안정(불안정A)} (단위원 밖 극 = 실패 데이터)")
        print("    실패한 데이터는 대수기하의 개념(영점·극·나머지)이고, 그래서 제어공학으로 로봇에 쓰인다 — 해석이지 증명이 아니다.")


if __name__ == "__main__":
    실행().돌리기()
