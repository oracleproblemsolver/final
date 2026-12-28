# [초보 안내] 프롤로그 — 미분의 알맹이는 조합론이다 (자연수 nCr · 정수 조립제법 · 실수 유한요소 구간).
#   에필로그가 무한차원에서 끝난다면, 프롤로그는 그 시작인 미분으로 돌아간다. 1장 미분의 원본(연구/칼럼/README.md 1장)을 코드로 다시 세운다.
#
#   ① 자연수 ℕ — 미분의 알맹이는 극한이 아니라 이항계수다.  기준점 a 에서 간격 b 만큼:
#        (a + b)^n = Σ_{r=0}^{n} nCr · a^{n−r} · b^r         (1·1 / 1·2·1 / 1·3·3·1 … 파스칼 삼각형)
#        변화율 [(a + b)^n − a^n] / b = Σ_{r=1}^{n} nCr a^{n−r} b^{r−1}
#        b → 0 이면 b^1 의 계수 nC1·a^{n−1} = n·a^{n−1} 만 남는다 — (x^n)′ 의 알맹이. 차수 k 는 미분 방정식의 시간 스킴(전진 오일러 1 · RK2 2 · RK3 3 · RK4 4, 기본 8차).  고차항 nCr b^{r−1} 은 유한요소가 가두는 나머지다.
#
#   ② 정수 ℤ — 조립제법(호너)은 그 계수를 일괄연산으로 되찾는다.  다항식을 (x − a) 로 거듭 나누면(루피니–호너 표)
#        나머지들이 a 둘레의 테일러 계수 c_k = f^{(k)}(a)/k! 가 된다.  f = x^n 이면 c_k = nCk·a^{n−k} — ①의 이항계수 그대로.
#        값 하나는 호너로 n 번 곱셈(일괄연산), 나눗셈 몫·나머지도 한 번에. 나머지 = f(a) (인수정리).  — 느린 경로를 없애는 최적화.
#
#   ③ 정수 ℕ — 소인수분해는 그 계수를 소수의 조합으로 일괄로 센다.  nCr 의 소수 p 지수는 르장드르 꼴
#        e_p = Σ_i ⌊n/p^i⌋ − ⌊r/p^i⌋ − ⌊(n−r)/p^i⌋   (= p 진법으로 r + (n−r) 를 더할 때의 받아올림 수, 쿠머 정리).  nCr = Π_p p^{e_p}.
#
#   ④ 실수 ℝ — 유한요소. 편미분방정식은 오일러 항등식 e^{i(kx−ωt)}=e^{ikx}·e^{−iωt} 로 변수분리되어 (공간 1D)×(시간 1D) 가 된다:
#      시간은 시간 스킴(전진 오일러·RK), 공간은 중심 차분(2계 ≈ 계수 1·−2·1 = 이항). 양쪽 다 nCr. 상수계수 선형까지 닫히고 비선형은 한계.
#      b 를 0 으로 보내지 않고 유한한 간격으로 두면 고차항 nCr b^{r−1} 이 남고, 그 크기를 양쪽에서 가두는 것이 구간이다.
#        에필로그의 유한요소 쪼개기(보안/과부하.py)와 같은 자리다. ℕ 의 nCr 이 ℝ 의 구간 폭을 정한다.
#
#   한 줄: 미분 = 조합론(ℕ nCr) → 조립제법·소인수분해로 일괄연산(ℤ) → 유한요소 구간(ℝ).  해석이지 증명이 아니다.
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""프롤로그_미분 — 이항미분 · 조립제법 · 소인수분해 — 1장 미분을 자연수·정수·실수의 조합론으로 다시 세운다."""
import math
import os
from fractions import Fraction


# ═══ ① 자연수 ℕ: 미분의 알맹이는 이항계수 nCr ═══
class 이항미분:
    # ── 전역상수 (default · 미분연산자): 이항계수 nCr (순수 조합론, 극한 아님) ──
    @staticmethod
    def nCr(n, r):
        return math.comb(n, r)

    # 매개변수 (초기조건): 기준점 a, 차수 n, 간격 b — 모두 정확한 유리수
    # 종속변수: 변화율 [(a + b)^n − a^n] / b
    def 변화율(나, a, n, b):
        a, b = Fraction(a), Fraction(b)
        return ((a + b) ** n - a ** n) / b

    # 종속변수: 차수별 전개 (a+b)^n = Σ nCr a^{n−r} b^r 를 (계수, a지수, b지수) 목록과 1a+1b 꼴 문자열로
    def 차수별전개(나, n):
        윗첨 = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
        항들 = [(나.nCr(n, r), n - r, r) for r in range(n + 1)]

        def 조각(c, i, j):
            a부 = "" if i == 0 else ("a" if i == 1 else "a" + str(i).translate(윗첨))
            b부 = "" if j == 0 else ("b" if j == 1 else "b" + str(j).translate(윗첨))
            return f"{c}{a부}{b부}"
        return 항들, " + ".join(조각(*t) for t in 항들)

    # 종속변수: b → 0 에서 남는 계수 nC1·a^{n−1} = n·a^{n−1}
    def 극한계수(나, a, n):
        return 나.nCr(n, 1) * Fraction(a) ** (n - 1)

    # 편미분(공간) 쪽: 중심 이계차분 계수 = 부호교대 이항 (−1)^i·C(2,i) = 1, −2, 1 → ∂²/∂x² 근사
    def 이계차분계수(나):
        return [(-1) ** i * 나.nCr(2, i) for i in range(3)]

    # 종속변수: (1·f(a+h) − 2·f(a) + 1·f(a−h)) / h² ≈ f''(a) (오차 O(h²))
    def 이계차분(나, f, a, h):
        a, h = Fraction(a), Fraction(h)
        c = 나.이계차분계수()
        return (c[0] * f(a + h) + c[1] * f(a) + c[2] * f(a - h)) / (h * h)

    # 종속변수: 남은 고차항 Σ_{r≥2} nCr a^{n−r} b^{r−1} (유한요소가 가두는 나머지)
    def 남은고차(나, a, n, b):
        a, b = Fraction(a), Fraction(b)
        return sum(나.nCr(n, r) * a ** (n - r) * b ** (r - 1) for r in range(2, n + 1))

    # return: b 를 10배씩 줄일 때 (변화율 − 극한계수) 가 줄어드는 비 → 10 에 붙는다 (b¹ 계수만 남음)
    def 비율수렴(나, a, n, 깊이=5):
        극한 = 나.극한계수(a, n)
        diffs = [나.변화율(a, n, Fraction(1, 10 ** e)) - 극한 for e in range(1, 깊이 + 1)]
        return [float(diffs[i] / diffs[i + 1]) for i in range(len(diffs) - 1)]


# ═══ ② 정수 ℤ: 조립제법(호너) — 계수를 일괄연산으로 ═══
class 조립제법:
    # ── 전역상수 (default): 곱셈 수를 세는 통 ──
    # 계수는 오름차순 리스트 c[k] = x^k 의 계수

    # 종속변수: 호너값 f(a) 와 곱셈 횟수 (n 번 — 일괄연산)
    def 호너값(나, 계수, a):
        a = Fraction(a)
        값, 곱 = Fraction(0), 0
        for c in reversed(계수):
            값 = 값 * a + c
            곱 += 1
        return 값, 곱 - 1

    # 비교 (비교자료형): (x − a) 로 나눈 몫(오름차순)과 나머지 — 나머지 = f(a) (인수정리)
    def 나누기(나, 계수, a):
        a = Fraction(a)
        내림 = list(reversed(계수))                               # 조립제법은 높은 차수부터
        몫 = [Fraction(내림[0])]
        for c in 내림[1:]:
            몫.append(c + a * 몫[-1])
        나머지 = 몫.pop()
        return list(reversed(몫)), 나머지

    # return: (x − a) 로 거듭 나눈 나머지 = a 둘레 테일러 계수 c_k = f^{(k)}(a)/k!
    def 테일러계수(나, 계수, a):
        남은, 계수들 = [Fraction(c) for c in 계수], []
        while 남은:
            남은, r = 나.나누기(남은, a)
            계수들.append(r)
        return 계수들


# ═══ ③ 소인수분해: nCr 을 소수의 조합으로 일괄로 센다 (르장드르·쿠머) ═══
class 소인수분해:
    # ── 전역상수 (default) ──
    @staticmethod
    def 소수들(상한):
        체 = [True] * (상한 + 1)
        for i in range(2, int(상한 ** 0.5) + 1):
            if 체[i]:
                체[i * i::i] = [False] * len(체[i * i::i])
        return [p for p in range(2, 상한 + 1) if 체[p]]

    # 매개변수: 르장드르 지수 — n! 안의 소수 p 지수 Σ_i ⌊n/p^i⌋
    def 르장드르(나, n, p):
        e, pk = 0, p
        while pk <= n:
            e += n // pk
            pk *= p
        return e

    # 종속변수: nCr 의 소수 p 지수 (= p 진법 받아올림 수, 쿠머)
    def 이항지수(나, n, r, p):
        return 나.르장드르(n, p) - 나.르장드르(r, p) - 나.르장드르(n - r, p)

    # return: nCr 을 소인수의 곱으로 되세운 값과 math.comb 의 일치
    def 이항소인수(나, n, r):
        곱 = 1
        지수 = {}
        for p in 나.소수들(n):
            e = 나.이항지수(n, r, p)
            if e:
                지수[p] = e
                곱 *= p ** e
        return {"값": 곱, "맞음": 곱 == math.comb(n, r), "지수": 지수}


# ═══ 실행: 네 절을 찍는다 (메인은 객체를 돌리기만) ═══
class 실행:
    def 돌리기(나):
        b = 이항미분()
        print("[1] 자연수 ℕ — 미분의 알맹이는 이항계수 nCr (극한 아님). 차수 = 미분 방정식의 시간 스킴, 물리적 차수까지:")
        스킴 = {1: "전진 오일러", 2: "RK2", 3: "RK3", 4: "RK4"}
        for n in range(1, 5):
            print(f"    (a+b)^{n} = {b.차수별전개(n)[1]}  → {스킴[n]}({n}차), b→0 이면 b¹ 계수 nC1·a^(n−1) = {n}·a^{n - 1}")
        print("    저장소 기본은 8차 (안정한 차수 가운데 허수축 구간이 가장 넓음)")
        print(f"    a=3/2, n=7: (변화율 − 극한) 이 줄어드는 비 {[round(x, 3) for x in b.비율수렴(Fraction(3, 2), 7)]} → 10 (b¹ 계수만 남음)")
        조 = 조립제법()
        계수 = [0, 0, 0, 0, 0, 0, 0, 1]                           # x^7
        값, 곱 = 조.호너값(계수, Fraction(3, 2))
        테 = 조.테일러계수(계수, Fraction(3, 2))
        print("[2] 정수 ℤ — 조립제법(호너)이 그 계수를 일괄연산으로 되찾는다")
        print(f"    x^7 을 (x−3/2) 로 거듭 나눈 나머지 = 테일러 계수 {[str(c) for c in 테]}")
        print(f"    = nCk·a^(7−k) {[str(math.comb(7, k) * Fraction(3, 2) ** (7 - k)) for k in range(8)]}  (①의 이항계수 그대로) · 호너 곱셈 {곱}번")
        print(f"    나머지 = f(3/2) = {값} (인수정리)")
        소 = 소인수분해()
        print("[3] 소인수분해 — nCr 을 소수의 조합으로 일괄로 센다 (르장드르·쿠머)")
        for n, r in ((7, 3), (10, 4), (20, 6)):
            s = 소.이항소인수(n, r)
            print(f"    {n}C{r} = {s['값']} = " + " · ".join(f"{p}^{e}" for p, e in s['지수'].items()) + f"  맞음 {s['맞음']}")
        네제곱 = lambda x: x ** 4
        print("[4] 실수 ℝ — 유한요소: b 를 0 으로 안 보내면 고차항 nCr b^(r−1) 이 남고, 그 크기를 구간이 가둔다 (에필로그의 유한요소와 같은 자리).")
        print(f"    편미분방정식은 변수분리로 (공간 1D)×(시간 1D): 공간 2계 미분 ≈ 중심 이계차분, 계수 {b.이계차분계수()} = 이항(부호교대). "
              f"f=x⁴, a=1, h=1/10 → f''(a) 근사 {float(b.이계차분(네제곱, 1, Fraction(1, 10))):.2f} (참 12, 오차 O(h²)). 비선형 항은 한계.")


if __name__ == "__main__":
    실행().돌리기()
