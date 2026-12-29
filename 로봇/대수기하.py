# [초보 안내] 대수기하의 로봇 활용(제어공학) — 닫힌 고리 x[k+1] = A x[k] 의 안정성을
#   특성다항식 det(xI − A) 의 극(= 대수기하의 영점)이 단위원 안에 있는가로 읽는다.
#   개념(인수정리·jet·행렬식 곱셈성·Spec ℤ)은 연구/텐서/대수기하.py 에 있고, 여기는 그 관점의 로봇 활용만 둔다.
#
#   극 = 특성다항식의 영점. 단위원 안이면 안정, 밖이면 발산 — 발산은 공백이 아니라 단위원 밖 극이라는 정확한 대수 대상이다.
#   실기 오차는 인증 상계(로봇/모델.py)로 정확히 가둔다. 로봇 안전은 등식이 아니라 이 상계로 선다.
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""대수기하 로봇 활용 — 극배치(특성다항식의 극으로 닫힌 고리 안정성). 개념은 연구/텐서/대수기하.py."""
from fractions import Fraction


# ═══ 제어공학: 닫힌 고리의 극(특성다항식의 영점) 으로 안정성을 읽는다 (대수기하 관점의 로봇 활용) ═══
class 극배치:
    # ── 전역상수 (default) ──
    여유 = 1e-9

    # 미분연산자: 2×2 이상 행렬 곱 (정확한 유리수) — 파데예프–르베리에에 쓰는 도구
    @staticmethod
    def 곱(A, B):
        n, m, p = len(A), len(B), len(B[0])
        return [[sum((Fraction(A[i][k]) * Fraction(B[k][j]) for k in range(m)), Fraction(0)) for j in range(p)] for i in range(n)]

    # 종속변수: 특성다항식 det(xI − A) 의 계수 [1, a₁, …, a_n] (파데예프–르베리에, 정확한 유리수)
    def 특성다항식(나, A):
        n = len(A)
        A = [[Fraction(x) for x in 행] for 행 in A]
        M = [[Fraction(i == j) for j in range(n)] for i in range(n)]      # M₀ = I
        계수 = [Fraction(1)]
        for k in range(1, n + 1):
            AM = 나.곱(A, M)
            a = -sum(AM[i][i] for i in range(n)) / k                      # a_k = −tr(A M_{k−1})/k
            계수.append(a)
            M = [[AM[i][j] + (a if i == j else 0) for j in range(n)] for i in range(n)]
        return 계수

    # 비교 (비교자료형): 극 = 특성다항식의 뿌리 (numpy, 정확 다항식의 수치 읽기)
    def 극(나, A):
        import numpy as np
        return list(np.roots([float(c) for c in 나.특성다항식(A)]))

    # return: 안정 (모든 극이 단위원 안) — 불안정은 단위원 밖 극이라는 정확한 대수 대상
    def 안정(나, A):
        극들 = 나.극(A)
        return max((abs(z) for z in 극들), default=0.0) <= 1 + 나.여유


# ═══ 실행: 제어공학 절을 찍는다 (메인은 객체를 돌리기만) ═══
class 실행:
    def 돌리기(나):
        k = 극배치()
        안정A = [[0, 1], [Fraction(-1, 4), Fraction(1, 2)]]
        불안정A = [[0, 1], [-2, Fraction(5, 2)]]
        print("[제어공학] 닫힌 고리의 극(특성다항식의 영점)으로 안정성 (대수기하 관점의 로봇 활용)")
        print(f"    안정 A: 특성다항식 {[str(c) for c in k.특성다항식(안정A)]}, |극| 최대 {max(abs(z) for z in k.극(안정A)):.3f} → 안정 {k.안정(안정A)}")
        print(f"    불안정 A: 특성다항식 {[str(c) for c in k.특성다항식(불안정A)]}, |극| 최대 {max(abs(z) for z in k.극(불안정A)):.3f} → 안정 {k.안정(불안정A)} (단위원 밖 극)")
        print("    극은 대수기하의 개념(영점)이고, 그 관점을 제어공학으로 로봇에 쓴다 — 해석이지 증명이 아니다.")


if __name__ == "__main__":
    실행().돌리기()
