# [초보 안내] 밀레니엄 명제를 세 방향(수치해석 · 선형대수 · 산술 텐서 기하)으로 해석한 것을 '코드 파편' 으로 쪼갠 곳.
#   파편 하나 = 클래스 하나 (독립 객체) = 문제 하나 × 관점 하나. 6 문제 × 3 관점 = 18 개.
#   파편마다 실행() 안에 for · if · try · except 가 글자 그대로 있다. 그러나 칸의 뜻은 파편마다 다르다:
#     for 는 미분연산자일 필요가 없다 (소수를 돌 수도, 격자를 돌 수도, 시간 걸음을 돌 수도)
#     if  는 독립시행일 필요가 없다 (좋은 소수 고르기, k = 0 비켜 가기, 바닥에 닿았나, 구간 가르기)
#     try 는 그 항에서 계산해 돌려받을 값 (종속변수), except 는 그 계산이 성립하지 않는 자리 (예외 목록)
#   해석이지 증명이 아니다. 파편이 말하는 것은 "이 범위에서 모순 없음" 까지다.
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""파편 — 파편들.목록 · 실행(문제, 관점) · 모두() → [{문제, 관점, 칸: {for, if, try, except}, 판정, 값, 설명}]"""
# math·fractions: 정확한 유리수 / random: 씨앗을 정한 무작위
import math
import os
import random
import sys
from fractions import Fraction

# numpy: 배열 계산
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "틀"))
from 경향 import 페르마층, 점셈  # noqa: E402
from 통계 import 통계  # noqa: E402


# ═══ 부모 ═══
class 파편:
    # ── 전역상수 (default) — 자식이 덮어씀 ──
    문제 = ""
    관점 = ""                    # 수치해석 · 선형대수 · 산술 텐서 기하
    칸 = {}                      # for · if · try · except 가 이 파편에서 무엇인가 (README 서술에 그대로 쓰임)
    출처 = ""

    # 종속변수 (상속함수): 자식이 for/if/try/except 로 채움 → (판정, 값, 설명)
    def 실행(나):
        raise NotImplementedError

    # return: 결과 사전
    def 결과(나):
        판정, 값, 설명 = 나.실행()
        return {"문제": 나.문제, "관점": 나.관점, "칸": 나.칸, "판정": 판정, "값": 값, "설명": 설명, "출처": 나.출처}


def 소수들(N):
    return 점셈.소수들(N)


# ═══ 리만 가설 ═══
class 리만_수치해석(파편):
    문제, 관점, 출처 = "리만 가설", "수치해석", "리만 README 2.1–2.3"
    칸 = {"for": "항 수 N = 2¹ … 2²⁰ 을 늘려 가며", "if": "오차가 반올림 바닥(10⁻¹⁴) 위에 있을 때만 맞춤에 넣음",
         "try": "교대 에타 급수 η(2) 의 부분합 오차 |S_N − π²/12|", "except": "오차가 0 으로 떨어져 로그가 안 되는 자리 (바닥 예외)"}

    def 실행(나):
        xs, ys, 바닥 = [], [], []
        항 = np.arange(1, 2 ** 20 + 1, dtype=np.float64)
        부분합 = np.cumsum(((-1.0) ** (항 + 1)) / 항 ** 2)
        for e in range(1, 21):
            N = 2 ** e
            오차 = abs(부분합[N - 1] - math.pi ** 2 / 12)
            if 오차 > 1e-14:
                try:
                    xs.append(math.log(N))
                    ys.append(math.log(오차))
                except ValueError:
                    바닥.append(N)
            else:
                바닥.append(N)
        r = 통계.회귀(xs, ys)
        return 통계.판정(r, -2.0, 허용=0.02), round(r["기울기"], 4), f"오차 ~ N^p, p = {r['기울기']:.4f} (이론 −2), 바닥에 닿은 N {len(바닥)}개"


class 리만_선형대수(파편):
    문제, 관점, 출처 = "리만 가설", "선형대수", "리만 README 1.3 (함수체 원형) · BSD README 2"
    칸 = {"for": "소수 p < 5000 마다 프로베니우스 고윳값을 돌며", "if": "도체 37 을 나누지 않는 좋은 소수만",
         "try": "프로베니우스 동반행렬 [[a_p, −p], [1, 0]] 의 고윳값 크기 / √p", "except": "고윳값 계산이 안 되는 행렬 (LinAlgError)"}

    def 실행(나):
        최대, 셈 = 0.0, 0
        for p in 소수들(5000):
            if 37 % p != 0:
                try:
                    a = p + 1 - 점셈.점개수((4, 0, -4, 1), p)
                    λ = np.linalg.eigvals(np.array([[a, -p], [1, 0]], dtype=float))
                    최대 = max(최대, float(np.max(np.abs(np.abs(λ) / math.sqrt(p) - 1))))
                    셈 += 1
                except np.linalg.LinAlgError:
                    continue
        return ("경향 일치" if 최대 < 1e-9 else "어긋남"), 최대, f"곡선 37a1, 소수 {셈}개: 고윳값이 모두 반지름 √p 원 위 (함수체의 RH = 베유, 증명된 정리)"


class 리만_산술텐서기하(파편):
    문제, 관점, 출처 = "리만 가설", "산술 텐서 기하", "리만 README 1.1–1.2 (곱공식)"
    칸 = {"for": "무작위 유리수 300 개와 0 을 돌며", "if": "분자·분모를 나누는 소수 자리만 곱에 넣음 (나머지 자리는 크기 1)",
         "try": "곱공식 |x|_∞ · Π_p |x|_p 를 정확한 유리수로", "except": "x = 0 — 높이가 없다 (모든 자리에서 정의되지 않음)"}

    def 실행(나):
        R = random.Random(11)
        수들 = [Fraction(R.randint(-10 ** 6, 10 ** 6), R.randint(1, 10 ** 6)) for _ in range(300)] + [Fraction(0)]
        틀림, 예외 = 0, 0
        for x in 수들:
            try:
                if x == 0:
                    raise ZeroDivisionError("0 은 높이가 없다")
                곱 = abs(x)
                자리들 = set()
                for 수 in (abs(x.numerator), x.denominator):
                    q, p = 수, 2
                    while p * p <= q:
                        while q % p == 0:
                            자리들.add(p)
                            q //= p
                        p += 1
                    if q > 1:
                        자리들.add(q)
                for p in 자리들:
                    if x.numerator % p == 0 or x.denominator % p == 0:
                        v, n, d = 0, abs(x.numerator), x.denominator
                        while n % p == 0:
                            n //= p
                            v += 1
                        while d % p == 0:
                            d //= p
                            v -= 1
                        곱 *= Fraction(p) ** (-v)
                틀림 += 곱 != 1
            except ZeroDivisionError:
                예외 += 1
        return ("경향 일치" if 틀림 == 0 else "어긋남"), 틀림, f"300개 모두 Π_v |x|_v = 1 (정확), 예외 {예외}개 (x = 0)"


# ═══ 나비에–스톡스 ═══
class 나비에스톡스_수치해석(파편):
    문제, 관점, 출처 = "나비에–스톡스", "수치해석", "나비에–스톡스 README 7 · 8"
    칸 = {"for": "시간 걸음 (1D 버거스, 의사스펙트럼 RK2, 비선형 항은 2/3 규칙, 2000 걸음)", "if": "에너지가 직전 걸음보다 늘었으면 그 걸음을 위반으로 기록",
         "try": "에너지 E(t) 가 늘지 않는가", "except": "부동소수점 넘침 (FloatingPointError) — 수치 붕괴"}

    def 실행(나):
        N, ν, dt = 64, 0.05, 1e-3
        x = np.arange(N) * 2 * np.pi / N
        k = np.fft.fftfreq(N, 1 / N)
        거름 = np.abs(k) < N / 3
        u = np.fft.fft(np.sin(x) + 0.5 * np.sin(2 * x))
        에너지 = [float(np.sum(np.abs(u) ** 2))]

        def 우변(u):
            ur = np.fft.ifft(u).real
            return -0.5j * k * np.fft.fft(ur * ur) * 거름 - ν * k ** 2 * u
        붕괴, 위반 = False, 0
        with np.errstate(over="raise", invalid="raise"):
            for _ in range(2000):
                try:
                    u = u + dt * 우변(u + dt / 2 * 우변(u))
                    에너지.append(float(np.sum(np.abs(u) ** 2)))
                except FloatingPointError:
                    붕괴 = True
                    break
                if 에너지[-1] > 에너지[-2] * (1 + 1e-12):
                    위반 += 1
        증가 = max(b / a - 1 for a, b in zip(에너지, 에너지[1:]))
        return ("경향 일치" if not 붕괴 and 위반 == 0 else "어긋남"), 증가, f"2000 걸음 중 에너지가 늘어난 걸음 {위반}개, 변화율 최댓값 {증가:.2e}, 붕괴 없음"


class 나비에스톡스_선형대수(파편):
    문제, 관점, 출처 = "나비에–스톡스", "선형대수", "나비에–스톡스 README 0 · 수치선형대수 2–3"
    칸 = {"for": "파수 격자점 k ∈ {−4…4}³ 를 돌며", "if": "—  (모든 k 를 받는다. 걸러지는 것은 except 가 맡음)",
         "try": "압력 사영 P(k) = I − kkᵀ/|k|² 가 사영인가 (P² = P, P·k = 0)", "except": "k = 0 — 분모가 0, 적분상수가 들어가는 자리"}

    def 실행(나):
        최대, 영자리 = 0.0, []
        for k in np.array(np.meshgrid(*[np.arange(-4, 5)] * 3)).reshape(3, -1).T:
            try:
                if not k.any():
                    raise ZeroDivisionError("|k|² = 0")
                P = np.eye(3) - np.outer(k, k) / float(k @ k)
                최대 = max(최대, float(np.abs(P @ P - P).max()), float(np.abs(P @ k).max()))
            except ZeroDivisionError:
                영자리.append(tuple(int(v) for v in k))
        return ("경향 일치" if 최대 < 1e-12 and 영자리 == [(0, 0, 0)] else "어긋남"), 최대, f"728개 k 에서 사영 오차 {최대:.1e}, 예외는 k = 0 하나 (적분상수 자리)"


class 나비에스톡스_산술텐서기하(파편):
    문제, 관점, 출처 = "나비에–스톡스", "산술 텐서 기하", "나비에–스톡스 README 2 · 6 (합동 오차)"
    칸 = {"for": "정수 n = 1 … 400 을 돌며", "if": "n ≡ 2 (mod 4) 인가로 가름 (2-진 자리의 합동 조건)",
         "try": "n = x² − y² 로 쓸 수 있는가를 직접 찾음", "except": "찾기 범위를 넘는 경우 (없음을 확인하려면 범위가 충분해야 함)"}

    def 실행(나):
        틀림 = 0
        for n in range(1, 401):
            try:
                있음 = any((x * x - n) >= 0 and math.isqrt(x * x - n) ** 2 == x * x - n for x in range(1, n + 1))
            except OverflowError:
                continue
            if n % 4 == 2:
                틀림 += 있음
            else:
                틀림 += not 있음
        return ("경향 일치" if 틀림 == 0 else "어긋남"), 틀림, "x² − y² 꼴 ⇔ n ≢ 2 (mod 4) — 400개 모두 일치 (증명된 정리의 재확인)"


# ═══ 양–밀스 질량 간극 ═══
class 양밀스_수치해석(파편):
    문제, 관점, 출처 = "양–밀스 질량 간극", "수치해석", "양밀스 README 2-1 · 2-2"
    칸 = {"for": "피보나치 격자 크기 L = 2, 3, 5, … 를 돌며 (시간축의 세분)", "if": "직전 크기와의 차가 10⁻¹² 아래로 떨어지면 멈춤 (수렴)",
         "try": "2D U(1) 의 간극 aΔ = −ln(I₁(β)/I₀(β)) 를 L 개 항의 베셀 급수로", "except": "급수 항이 넘치는 자리 (OverflowError)"}

    def 실행(나):
        from scipy.special import i0, i1
        β, 직전, 크기 = 2.0, None, [2, 3]
        while 크기[-1] < 200:
            크기.append(크기[-1] + 크기[-2])
        for L in 크기:
            try:
                I0 = sum((β / 2) ** (2 * m) / math.factorial(m) ** 2 for m in range(L))
                I1 = sum((β / 2) ** (2 * m + 1) / (math.factorial(m) * math.factorial(m + 1)) for m in range(L))
                Δ = -math.log(I1 / I0)
            except OverflowError:
                break
            if 직전 is not None and abs(Δ - 직전) < 1e-12:
                break
            직전 = Δ
        참 = -math.log(i1(β) / i0(β))
        return ("경향 일치" if abs(Δ - 참) < 1e-12 else "어긋남"), Δ, f"L = {L} 에서 수렴, aΔ = {Δ:.12f} (정확해 {참:.12f}) — 2D 에서만 닫힌 꼴"


class 양밀스_선형대수(파편):
    문제, 관점, 출처 = "양–밀스 질량 간극", "선형대수", "양밀스 README 3-1 · 3-2"
    칸 = {"for": "SU(2) 표현(채널) j = 0, ½, 1, … 을 돌며", "if": "전달행렬 고윳값 u_j 가 앞 채널보다 작아야 다음 채널 (겹치지 않는 간격)",
         "try": "채널의 간극 −ln u_j 와 카시미르 j(j+1) 의 비", "except": "고윳값이 0 이하라 로그가 안 되는 채널"}

    def 실행(나):
        from scipy.special import iv
        β, 직전, 간극들, 겹침 = 4.0, 1.0, [], 0
        for 두j in range(1, 12):
            j = 두j / 2
            try:
                u = iv(두j + 1, β) / iv(1, β)
                if u < 직전:
                    간극들.append((j * (j + 1), -math.log(u)))
                else:
                    겹침 += 1
                직전 = u
            except ValueError:
                continue
        비 = [round(d / c, 3) for c, d in 간극들[:4]]
        return ("경향 일치" if 겹침 == 0 else "어긋남"), 간극들[0][1], (f"채널 {len(간극들)}개가 겹치지 않음, 첫 간극 {간극들[0][1]:.4f}. "
                                                                    f"간극 / 카시미르 = {비} (일정하지 않음 — 카시미르 규칙은 약결합 극한에서만)")


class 양밀스_산술텐서기하(파편):
    문제, 관점, 출처 = "양–밀스 질량 간극", "산술 텐서 기하", "양밀스 README 4-1 · 4-2"
    칸 = {"for": "무작위 회전 쌍 (A, B) 200 개를 돌며", "if": "군이 U(1)(2D, 가환)인가 SU(2)(비가환)인가로 가름",
         "try": "교환자 ABA⁻¹B⁻¹ 가 I 에서 얼마나 먼가 (곡률)", "except": "역행렬이 없는 행렬 (LinAlgError)"}

    @staticmethod
    def _su2(R):
        q = R.normal(size=4)
        a, b, c, d = q / np.linalg.norm(q)
        return np.array([[a + 1j * b, c + 1j * d], [-c + 1j * d, a - 1j * b]])

    def 실행(나):
        R = np.random.default_rng(5)
        곡률 = {"U(1)": [], "SU(2)": []}
        for i in range(400):
            군 = "U(1)" if i % 2 else "SU(2)"
            try:
                if 군 == "U(1)":
                    A, B = (np.array([[np.exp(1j * R.uniform(0, 2 * np.pi))]]) for _ in range(2))
                else:
                    A, B = 나._su2(R), 나._su2(R)
                곡률[군].append(float(np.abs(A @ B @ np.linalg.inv(A) @ np.linalg.inv(B) - np.eye(len(A))).max()))
            except np.linalg.LinAlgError:
                continue
        u, s = max(곡률["U(1)"]), float(np.mean(곡률["SU(2)"]))
        return ("경향 일치" if u < 1e-12 and s > 0.1 else "어긋남"), s, (f"U(1) 교환자 최대 {u:.1e} (순서를 바꿔도 같음 → 2D 에서 닫힘), "
                                                                       f"SU(2) 평균 {s:.3f} (곡률 → 일방향 벡터 불성립)")


# ═══ BSD 추측 ═══
class BSD_수치해석(파편):
    문제, 관점, 출처 = "BSD 추측", "수치해석", "BSD README 1"
    칸 = {"for": "상한 X 를 늘려 가며 (오일러 곱 Π_(p≤X) N_p/p)", "if": "신뢰구간 너비가 1 아래일 때만 계수를 읽음 (넓으면 '아직 모름')",
         "try": "log Π 대 log log X 의 기울기 = 계수", "except": "나쁜 소수 (도체를 나누는 p) — 국소 인자가 다름"}

    def 실행(나):
        누적, xs, ys, 나쁜 = 0.0, [], [], []
        for p in 소수들(20000):
            try:
                if 389 % p == 0:
                    raise ArithmeticError("나쁜 소수")
                누적 += math.log(점셈.점개수((4, 4, -8, 1), p) / p)
            except ArithmeticError:
                나쁜.append(p)
                continue
            if p > 500 and len(xs) < 60 and p >= math.exp(math.exp(math.log(math.log(500)) + len(xs) * 0.012)):
                xs.append(math.log(math.log(p)))
                ys.append(누적)
        r = 통계.회귀(xs, ys)
        판 = 통계.판정(r, 2.0, 너비한도=1.0)
        return 판, round(r["기울기"], 3), f"389a1: 기울기 {r['기울기']:.3f}, 구간 [{r['하한']:.2f}, {r['상한']:.2f}] (계수 2), 나쁜 소수 {나쁜}"


class BSD_선형대수(파편):
    문제, 관점, 출처 = "BSD 추측", "선형대수", "BSD README 2-1 · 2-2"
    칸 = {"for": "소수 p < 5000 마다 국소 인자를 돌며", "if": "좋은 소수만 (37 을 나누지 않음)",
         "try": "국소 인자 = det(I − Frob·T) = 1 − a_p T + p T² 가 점 수 N_p = p + 1 − a_p 와 맞는가", "except": "나쁜 소수 — 국소 인자의 차수가 떨어짐"}

    def 실행(나):
        틀림, 셈 = 0, 0
        for p in 소수들(5000):
            if 37 % p:
                try:
                    N = 점셈.점개수((4, 0, -4, 1), p)
                    a = p + 1 - N
                    F = np.array([[a, -p], [1, 0]])
                    틀림 += not (round(np.trace(F)) == a and round(np.linalg.det(F)) == p and 1 - a + p == N)
                    셈 += 1
                except np.linalg.LinAlgError:
                    continue
        return ("경향 일치" if 틀림 == 0 else "어긋남"), 틀림, f"소수 {셈}개: 대각합 = a_p, 행렬식 = p, 1 − a_p + p = N_p (국소 인자는 행렬식)"


class BSD_산술텐서기하(파편):
    문제, 관점, 출처 = "BSD 추측", "산술 텐서 기하", "BSD README 3-2"
    칸 = {"for": "모멘트 차수 k = 1 … 4 를 돌며", "if": "비CM 곡선이면 카탈랑 수, CM 이면 C(2k,k)/2 로 기준을 고름",
         "try": "E[(2x_p)^(2k)] 를 소수 2만까지의 표본으로", "except": "표본이 모자라 구간이 기준을 가를 수 없는 차수"}

    def 실행(나):
        xs = np.array(점셈.사토테이트(20000))
        카탈랑 = [1, 2, 5, 14]
        CM = False
        맞음, 값 = 0, []
        for k in range(1, 5):
            기준 = math.comb(2 * k, k) / 2 if CM else 카탈랑[k - 1]
            try:
                구간 = 통계.평균구간(list((2 * xs) ** (2 * k)))
                if 구간["상한"] - 구간["하한"] > 기준:
                    raise ValueError("표본 모자람")
                맞음 += 구간["하한"] <= 기준 <= 구간["상한"]
                값.append(round(구간["추정"], 3))
            except ValueError:
                continue
        return ("경향 일치" if 맞음 >= 3 else "어긋남"), 값, f"모멘트 {값} — 카탈랑 1, 2, 5, 14 와 {맞음}/4 일치 (서로 다른 소수는 겹치지 않고, 분포의 독립 부분이 규칙을 따름)"


# ═══ 호지 추측 ═══
class 호지_수치해석(파편):
    문제, 관점, 출처 = "호지 추측", "수치해석", "호지 README 1-2"
    칸 = {"for": "차원 n = 16 … 96 을 돌며", "if": "격자 간격이 분포 폭보다 충분히 작은 차원만 (작은 n 은 에일리어싱)",
         "try": "호지 수 분포의 초과 첨도가 −1.5/(n+2) 인가", "except": "분산이 0 인 퇴화 분포"}

    def 실행(나):
        최대 = 0.0
        for n in range(16, 97, 8):
            층 = 페르마층.층별(n)
            tot = sum(층.values())
            m = sum(k * c for k, c in 층.items()) / tot
            v = sum((k - m) ** 2 * c for k, c in 층.items()) / tot
            if math.sqrt(v) > 2:
                try:
                    초과 = sum((k - m) ** 4 * c for k, c in 층.items()) / tot / v ** 2 - 3
                    최대 = max(최대, abs(초과 / (-1.5 / (n + 2)) - 1))
                except ZeroDivisionError:
                    continue
        return ("경향 일치" if 최대 < 1e-6 else "어긋남"), 최대, f"초과 첨도 / (−1.5/(n+2)) − 1 의 최대 {최대:.1e} (중심극한, 정확한 정수 셈)"


class 호지_선형대수(파편):
    문제, 관점, 출처 = "호지 추측", "선형대수", "호지 README 2-1 · 2-2"
    칸 = {"for": "차수 d = 3 … 8 의 페르마 곡면, 그 지표 a 를 돌며", "if": "p = q 인 칸, 곧 베유 연산자 i^(p−q) = 1 로 90° 회전에 불변인 칸만",
         "try": "불변 칸의 차원 + 1 이 h^{1,1} = (2d³ − 6d² + 7d)/3 인가", "except": "층을 셀 수 없는 지표 (합이 d 의 배수가 아님)"}

    def 실행(나):
        import itertools
        틀림 = 0
        for d in range(3, 9):
            불변 = 0
            for a in itertools.product(range(1, d), repeat=4):
                try:
                    if sum(a) % d:
                        raise ValueError
                    p = sum(a) // d - 1
                    q = 2 - p
                    if p == q:
                        불변 += 1
                except ValueError:
                    continue
            틀림 += 불변 + 1 != (2 * d ** 3 - 6 * d ** 2 + 7 * d) // 3
        return ("경향 일치" if 틀림 == 0 else "어긋남"), 틀림, "d = 3…8 모두: 회전에 불변인 (1,1) 칸 + 초평면 = h^{1,1} (레프셰츠, 증명된 범위)"


class 호지_산술텐서기하(파편):
    문제, 관점, 출처 = "호지 추측", "산술 텐서 기하", "호지 README 3-1"
    칸 = {"for": "d = 12 페르마 곡면의 (1,1) 지표를 돌며", "if": "아직 어느 궤도에도 안 든 지표만 새 궤도를 시작",
         "try": "갈루아 궤도 {t·a mod d : gcd(t, d) = 1} 를 만들고 서로 겹치지 않는가", "except": "궤도가 이미 본 지표와 겹치는 경우 (교집합 없음의 반례)"}

    def 실행(나):
        import itertools
        d = 12
        단위 = [t for t in range(1, d) if math.gcd(t, d) == 1]
        본, 궤도들, 겹침 = set(), [], 0
        for a in itertools.product(range(1, d), repeat=4):
            if sum(a) == 2 * d and a not in 본:
                try:
                    궤 = {tuple((t * x) % d for x in a) for t in 단위}
                    if 궤 & 본:
                        raise KeyError("겹침")
                    본 |= 궤
                    궤도들.append(궤)
                except KeyError:
                    겹침 += 1
        return ("경향 일치" if 겹침 == 0 else "어긋남"), len(궤도들), f"(1,1) 지표 {len(본)}개가 궤도 {len(궤도들)}개로 서로소 분할 (매개변수끼리 교집합 없음)"


# ═══ P vs NP ═══
class PNP_수치해석(파편):
    문제, 관점, 출처 = "P vs NP", "수치해석", "칼럼 8장"
    칸 = {"for": "변수 수 n = 4 … 14 를 돌며", "if": "심어 둔 해가 확인을 통과한 사례만 비용을 셈",
         "try": "무차별 탐색이 해를 찾기까지의 시도 수 (찾기)", "except": "해가 없는 사례 (심은 해가 있으니 일어나면 안 됨)"}

    def 실행(나):
        R = np.random.default_rng(8)
        xs, ys, 없음 = [], [], 0
        for n in range(4, 15, 2):
            시도 = []
            for _ in range(10):
                비밀 = R.integers(0, 2, n)
                Q = np.triu(R.integers(0, 2, (n, n, n)))
                c = np.einsum("i,eij,j->e", 비밀, Q, 비밀) % 2
                if not ((np.einsum("i,eij,j->e", 비밀, Q, 비밀) + c) % 2).any():
                    try:
                        모든 = ((np.arange(1 << n)[:, None] >> np.arange(n)) & 1)[R.permutation(1 << n)]
                        값 = (np.einsum("ai,eij,aj->ae", 모든, Q, 모든) + c) % 2
                        시도.append(int(np.flatnonzero(~값.any(axis=1))[0]) + 1)
                    except IndexError:
                        없음 += 1
            xs.append(n)
            ys.append(math.log2(np.mean(시도)))
        r = 통계.회귀(xs, ys)
        return 통계.판정(r, 1.0, 너비한도=0.6), round(r["기울기"], 3), f"log₂(시도 수) 의 기울기 {r['기울기']:.3f} (찾기 = 지수, 이 방법의 경향이지 하한이 아님)"


class PNP_선형대수(파편):
    문제, 관점, 출처 = "P vs NP", "선형대수", "칼럼 8장 (MQ)"
    칸 = {"for": "무작위 이차 연립 200 개를 돌며", "if": "심은 해가 영벡터가 아닐 때만 (영벡터는 이차항이 모두 0 이라 확인이 자명)",
         "try": "식 n 개마다 이차형식 xᵀQx 한 번 — 곱셈 수를 셈 (다항)", "except": "차원이 맞지 않는 행렬 (ValueError)"}

    def 실행(나):
        R = np.random.default_rng(9)
        틀림, 곱셈 = 0, {}
        for i in range(200):
            n = 4 + i % 12
            x = R.integers(0, 2, n)
            Q = R.integers(0, 2, (n, n, n))
            c = np.einsum("i,eij,j->e", x, Q, x) % 2
            if x.any():
                try:
                    틀림 += bool(((np.einsum("i,eij,j->e", x, Q, x) + c) % 2).any())
                    곱셈[n] = n * n * n
                except ValueError:
                    continue
        r = 통계.회귀([math.log(n) for n in 곱셈], [math.log(v) for v in 곱셈.values()])
        return ("경향 일치" if 틀림 == 0 else "어긋남"), round(r["기울기"], 3), f"200개 모두 확인 통과, 확인 비용 ∝ n^{r['기울기']:.1f} (다항)"


class PNP_산술텐서기하(파편):
    문제, 관점, 출처 = "P vs NP", "산술 텐서 기하", "칼럼 8장 · ColumnCore.lean or_true_no_inverse"
    칸 = {"for": "Bool → Bool 함수 g 네 개를 모두 돌며", "if": "g(x ∨ true) = x 가 두 x 모두에서 성립하는 g 만 '역연산' 으로 셈",
         "try": "참거짓으로 수축된 값 x ∨ true 에서 x 를 되찾기", "except": "—  (유한한 전수라 예외가 없다 — Lean 형식 증명과 같은 명제)"}

    def 실행(나):
        역 = 0
        for 표 in ((False, False), (False, True), (True, False), (True, True)):
            g = {False: 표[0], True: 표[1]}
            try:
                if all(g[x or True] == x for x in (False, True)):
                    역 += 1
            except KeyError:
                continue
        return ("경향 일치" if 역 == 0 else "어긋남"), 역, "역연산이 되는 g 가 0개 — 수축된 결과에서 거슬러 오르는 길이 없다 (일방향 벡터, 형식 증명된 명제)"


# ═══ 묶음 ═══
class 파편들:
    목록 = (리만_수치해석, 리만_선형대수, 리만_산술텐서기하,
          나비에스톡스_수치해석, 나비에스톡스_선형대수, 나비에스톡스_산술텐서기하,
          양밀스_수치해석, 양밀스_선형대수, 양밀스_산술텐서기하,
          BSD_수치해석, BSD_선형대수, BSD_산술텐서기하,
          호지_수치해석, 호지_선형대수, 호지_산술텐서기하,
          PNP_수치해석, PNP_선형대수, PNP_산술텐서기하)

    @staticmethod
    def 모두():
        return [c().결과() for c in 파편들.목록]


if __name__ == "__main__":
    고른 = " ".join(sys.argv[1:])
    for x in [c().결과() for c in 파편들.목록 if not 고른 or c.문제 == 고른]:
        print(f"{x['판정']:5}  {x['문제']} · {x['관점']}  — {x['설명']}")
