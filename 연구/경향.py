# [초보 안내] 각 연구 문서의 수치 명제에 '통계적 경향성' 을 붙이는 곳.
#   원래 문서는 측정값 하나(예: p = −1.000004)를 적었다. 여기서는 같은 양을 다시 재서 신뢰구간과 판정을 붙인다.
#   검사 하나 = 클래스 하나 (독립 객체). 모두 경향검사를 상속하고, 각자 '측정' 칸만 채운다.
#   클래스 안의 순서: 전역상수(default · 미분연산자: 명제·이론·출처와 쓰는 연산자 통계.회귀 등) → 매개변수(초기조건: 표본 크기·씨앗)
#                     → 비교(비교자료형: 구간이 이론값을 품는가) → 종속변수(상속함수: 자식의 측정) → return
#   경향은 추측의 근거이지 증명이 아니다. 판정 셋은 틀/통계.py 에 있다.
#   웹에서는 가둠 안에서 돈다 (연구 화면의 '통계적 경향' 단추).  명령줄:  python 경향.py [주제 | all] [--json]
"""연구.경향 — 주제(리만·BSD·호지·양밀스·나비에스톡스·PNP·칼럼) → [{명제, 지위, 추정, 하한, 상한, 이론, 판정, 표본, 출처, 설명}]"""
# json: --json 출력 (시험·웹이 읽음)
import json
# math: 로그·제곱근
import math
# os·sys: 같은 폴더(가둠 안) 또는 ../틀 에서 통계.py 찾기
import os
import sys
# time: 주제마다 걸린 시간 (print 로 보여 줌)
import time

# numpy: 체(sieve)·점 세기·몬테카를로를 배열로 빠르게
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "틀"))
from 통계 import 통계  # noqa: E402


# ═══ 부모: 모든 검사가 상속하는 틀 ═══
class 경향검사:
    # ── 전역상수 (default · 미분연산자) — 자식이 덮어씀 ──
    명제 = ""
    출처 = ""
    이론 = None                   # 비교할 이론값 (없으면 기술 통계)
    지위 = "통계적 경향"          # 또는 '정리 확인' (증명된 정리를 다시 재 봄)
    # ── 매개변수 (초기조건) ──
    너비한도 = None               # 구간이 이보다 넓으면 '아직 모름'
    허용 = 0.0                    # 난수 없는 수열의 고차 보정 허용
    씨앗 = 1

    # 종속변수 (상속함수) — 측정: 자식이 채우는 칸 → (구간 사전, 설명 글)
    def 측정(나):
        raise NotImplementedError

    # 비교 (비교자료형): 구간과 이론값 → 판정 한 단어
    def 비교(나, 구간):
        if 나.지위 == "정리 확인":
            return "경향 일치" if 구간["추정"] <= 구간.get("한계", 구간["추정"]) else "어긋남"
        if 나.이론 is None:
            return "기술 통계"
        return 통계.판정(구간, 나.이론, 나.너비한도, 나.허용)

    # return — 실행: 측정(상속함수) → 비교(비교자료형) → 결과 사전
    def 실행(나):
        구간, 설명 = 나.측정()
        return {"명제": 나.명제, "지위": 나.지위, "추정": 구간.get("기울기", 구간.get("추정")), "하한": 구간.get("하한"),
                "상한": 구간.get("상한"), "이론": 나.이론, "판정": 나.비교(구간), "표본": 구간.get("표본"), "출처": 나.출처, "설명": 설명}


# 체(N): 에라토스테네스의 체 → 참/거짓 배열 (여러 검사가 같이 씀)
class 체:
    @staticmethod
    def 만들기(N):
        s = np.ones(N + 1, dtype=bool)
        s[:2] = False
        for i in range(2, int(N ** 0.5) + 1):
            if s[i]:
                s[i * i::i] = False
        return s


# ═══ 리만 ═══
class 삼각형비용차수(경향검사):
    명제 = "삼각형 공유 비용 c(n) = 3·ln n / ln⌈3n²/4⌉ 의 오차 차수 p = −1"
    출처 = "리만 README 1.2"
    이론 = -1.0
    허용 = 1e-3
    지수들 = [2 ** k for k in range(10, 21)]          # n = 2^1024 … 2^1048576

    def 측정(나):
        xs, ys = [], []
        for e in 나.지수들:
            n = 1 << e
            c = 3 * math.log(n) / math.log((3 * n * n + 3) // 4)     # 정수의 높이(bit_length)로 오버플로 없이
            xs.append(math.log(math.log(n)))
            ys.append(math.log(c - 1.5))
        return 통계.회귀(xs, ys), "ln n ≈ 7×10² … 7×10⁵. 난수 없는 수열이라 고차 보정 허용 0.001"


class 소수셈쇤펠트(경향검사):
    명제 = "π(x) − Li(x) 가 리만 가설 아래의 쇤펠트 한계 √x·ln x / 8π 안에 있다 (x ≤ 2×10⁷)"
    출처 = "리만 README 1.3 · 1.5 (v1 소수체)"
    지위 = "정리 확인"
    N = 20_000_000

    def 측정(나):
        from scipy.special import expi
        누적 = np.cumsum(체.만들기(나.N))
        점들 = np.geomspace(3000, 나.N, 40).astype(int)
        비율 = [abs(누적[x] - (expi(math.log(x)) - expi(math.log(2)))) / (math.sqrt(x) * math.log(x) / (8 * math.pi)) for x in 점들]
        return {"추정": max(비율), "한계": 1.0, "표본": len(점들)}, (
            f"한계 대비 최대 {max(비율):.3f}. RH 를 가정한 한계라 '정리' 가 아니라 'RH 와 모순 없음' 이다")


class 소수셈오차성장(경향검사):
    명제 = "Li(x) − π(x) 의 크기 차수 (RH 는 x^(1/2+ε) 을 예측)"
    출처 = "리만 README 1.3"
    N = 20_000_000

    def 측정(나):
        from scipy.special import expi
        누적 = np.cumsum(체.만들기(나.N))
        점들 = np.geomspace(1e4, 나.N, 30).astype(int)
        xs = [math.log(x) for x in 점들]
        ys = [math.log((expi(math.log(x)) - expi(math.log(2)) - 누적[x]) * math.log(x)) for x in 점들]
        return 통계.회귀(xs, ys), "이 범위에서는 하위 항 때문에 0.5 아래로 나온다. 판정이 아니라 기술 통계"


# ═══ BSD ═══
class 점셈:
    # 점개수(계수, p): Y² = c3·x³ + c2·x² + c1·x + c0 (mod p) 의 사영 점 수 (p 는 홀수 소수)
    @staticmethod
    def 점개수(계수, p):
        x = np.arange(p, dtype=np.int64)
        c3, c2, c1, c0 = (c % p for c in 계수)
        v = (((c3 * x + c2) % p * x + c1) % p * x + c0) % p
        제곱 = np.zeros(p, dtype=bool)
        제곱[(x * x) % p] = True
        return 1 + int(np.count_nonzero(v == 0)) + 2 * int(np.count_nonzero(제곱[v] & (v != 0)))

    @staticmethod
    def 소수들(N):
        return [int(p) for p in np.flatnonzero(체.만들기(N)) if p > 2]

    # 사토테이트(): y² = x³ − x + 1 (CM 아님, 나쁜 소수 23) 의 x_p = a_p / 2√p
    @staticmethod
    def 사토테이트(N=20000):
        return [(p + 1 - 점셈.점개수((1, 0, -1, 1), p)) / (2 * math.sqrt(p)) for p in 점셈.소수들(N) if p != 23]


class 하세한계(경향검사):
    명제 = "하세 한계 |a_p| ≤ 2√p (증명된 정리의 재확인)"
    출처 = "BSD README 2-1"
    지위 = "정리 확인"

    def 측정(나):
        xs = 점셈.사토테이트()
        return {"추정": max(map(abs, xs)), "한계": 1.0, "표본": len(xs)}, "y² = x³ − x + 1, p ≤ 2만"


class 사토테이트모멘트(경향검사):
    명제 = "사토–테이트 2차 모멘트 E[x²] = 1/4"
    출처 = "BSD README 3-2 · 리만 README 1.3"
    이론 = 0.25

    def 측정(나):
        return 통계.평균구간([x * x for x in 점셈.사토테이트()]), "y² = x³ − x + 1, p ≤ 2만"


class 사토테이트분포(경향검사):
    명제 = "a_p 의 각도 분포가 사토–테이트 (2/π)sin²θ 를 따른다 (적합도 검정)"
    출처 = "BSD README 3-2"
    이론 = 0.01                 # p값이 이보다 크면 분포와 모순 없음

    def 측정(나):
        from scipy import stats
        xs = 점셈.사토테이트()

        def 누적분포(t):
            θ = np.arccos(np.clip(t, -1, 1))
            return 1 - (θ - np.sin(θ) * np.cos(θ)) / np.pi
        ks = stats.kstest(xs, 누적분포)
        return {"추정": float(ks.pvalue), "표본": len(xs)}, f"콜모고로프–스미르노프 D = {ks.statistic:.4f}, p값 = {ks.pvalue:.3f}"

    def 비교(나, 구간):
        return "경향 일치" if 구간["추정"] > 나.이론 else "어긋남"


class 오일러곱계수(경향검사):
    출처 = "BSD README 1 (문서의 방법: 오일러 곱의 성장률로 계수를 읽는다)"
    너비한도 = 1.0
    이름 = ""
    계수 = ()                   # Y² = 4f(x) + a₃² (원본과 같은 크레모나 최소 모형 y² + a₃y = f(x) 를 완전제곱한 꼴)
    나쁜 = 0

    @property
    def 명제(나):
        return f"{나.이름}: Π_(p≤X) N_p/p ~ C·(log X)^r 의 성장률 = 계수 {int(나.이론)}"

    def 측정(나):
        소수 = 점셈.소수들(20000)
        다음 = sorted(set(np.geomspace(500, 소수[-1], 14).astype(int)))
        누적, xs, ys = 0.0, [], []
        for p in 소수:
            if p != 나.나쁜:
                누적 += math.log(점셈.점개수(나.계수, p) / p)
            while 다음 and p >= 다음[0]:
                xs.append(math.log(math.log(p)))
                ys.append(누적)
                다음.pop(0)
        return 통계.회귀(xs, ys), ("p ≤ 2만 (원본은 2×10⁵ 까지 점 하나로 적고 흔들림 0.1~0.3 을 말로 적었다 — 여기서는 그 흔들림을 구간으로). "
                                 "수렴이 log log x 속도라 느리다. 구간이 1 보다 넓으면 판단을 미룬다")


class 계수0곡선(오일러곱계수):
    이름, 계수, 나쁜, 이론 = "11a1 (계수 0)", (4, -4, -40, -79), 11, 0.0


class 계수1곡선(오일러곱계수):
    이름, 계수, 나쁜, 이론 = "37a1 (계수 1)", (4, 0, -4, 1), 37, 1.0


class 계수2곡선(오일러곱계수):
    이름, 계수, 나쁜, 이론 = "389a1 (계수 2)", (4, 4, -8, 1), 389, 2.0


class 계수3곡선(오일러곱계수):
    이름, 계수, 나쁜, 이론 = "5077a1 (계수 3)", (4, 0, -28, 25), 5077, 3.0


# ═══ 호지 ═══
class 페르마층:
    차수 = 4

    # 층별(n): 차수 d 페르마 초곡면(차원 n)의 원시 호지 수 — a_i ∈ 1..d−1 (n+2 개), Σa ≡ 0 (mod d) 를 층 Σa/d 로 센다
    @staticmethod
    def 층별(n, d=차수):
        다항 = [1]
        for _ in range(n + 2):                       # (x + x² + … + x^(d−1))^(n+2) 를 정확한 정수로
            새 = [0] * (len(다항) + d - 1)
            for i, c in enumerate(다항):
                for a in range(1, d):
                    새[i + a] += c
            다항 = 새
        return {s // d: c for s, c in enumerate(다항) if c and s % d == 0}


class 페르마곡면h11(경향검사):
    명제 = "페르마 곡면의 h^{1,1} = (2d³ − 6d² + 7d)/3, d = 3…8 (레프셰츠 (1,1), 증명된 범위)"
    출처 = "호지 README 1-1"
    지위 = "정리 확인"

    def 측정(나):
        틀림 = sum(페르마층.층별(2, d).get(2, 0) + 1 != (2 * d ** 3 - 6 * d ** 2 + 7 * d) // 3 for d in range(3, 9))
        return {"추정": 틀림, "한계": 0, "표본": 6}, "원시 (1,1) 칸 + 초평면 1"


class 호지중심극한(경향검사):
    명제 = "호지 수 분포의 초과 첨도 ∝ (n+2)^(−1) (n+2 개 독립 균등변수 합의 중심극한)"
    출처 = "호지 README 1-2"
    이론 = -1.0
    허용 = 1e-3
    차원들 = range(16, 97, 8)

    def 측정(나):
        xs, ys = [], []
        for n in 나.차원들:
            층 = 페르마층.층별(n)
            tot = sum(층.values())
            m = sum(k * c for k, c in 층.items()) / tot
            v = sum((k - m) ** 2 * c for k, c in 층.items()) / tot
            k4 = sum((k - m) ** 4 * c for k, c in 층.items()) / tot
            xs.append(math.log(n + 2))
            ys.append(math.log(abs(k4 / v ** 2 - 3)))
        return 통계.회귀(xs, ys), ("d = 4, 차원 16…96, 정확한 정수 셈. 초과 첨도 = −1.5/(n+2) 와 일치. "
                                 "n = 8 은 격자 간격이 분포 폭에 견줘 커서(에일리어싱) 벗어나므로 뺐다")


# ═══ 양밀스 ═══
class 윌슨고리(경향검사):
    명제 = "2D U(1) 격자: 윌슨 고리 ⟨W(A)⟩ ∝ e^(−σA), 몬테카를로 기울기 = −σ (정확해)"
    출처 = "양밀스 README 2-4 · 증명된 것과 남은 것"
    β, 배치, 넓이, 다시뽑기 = 2.0, 120_000, 7, 200
    씨앗 = 7

    @property
    def 이론(나):
        from scipy.special import i0, i1
        return math.log(i1(나.β) / i0(나.β))                          # −σ, σ = −ln(I₁(β)/I₀(β))

    def 측정(나):
        R = np.random.default_rng(나.씨앗)
        뽑 = np.empty(0)
        while 뽑.size < 나.배치 * 나.넓이:                  # 판 각의 밀도 ∝ exp(β cosθ) 를 기각 표집 (축 게이지에서 판끼리 독립)
            θ = R.uniform(-np.pi, np.pi, 나.배치 * 나.넓이)
            뽑 = np.concatenate([뽑, θ[R.random(θ.size) < np.exp(나.β * (np.cos(θ) - 1))]])
        W = np.cos(np.cumsum(뽑[:나.배치 * 나.넓이].reshape(나.배치, 나.넓이), axis=1))   # 넓이 A 의 고리 = exp(i Σθ)

        def 기울기(행들):
            return 통계.회귀(list(range(1, 나.넓이 + 1)), [math.log(max(x, 1e-12)) for x in W[행들].mean(axis=0)])["기울기"]
        표 = sorted(기울기(R.integers(0, 나.배치, 나.배치)) for _ in range(나.다시뽑기))
        구간 = {"추정": 기울기(np.arange(나.배치)), "하한": 표[int(0.025 * 나.다시뽑기)], "상한": 표[int(0.975 * 나.다시뽑기) - 1], "표본": 나.배치}
        return 구간, f"β = {나.β}, 배치 {나.배치:,}개, 부트스트랩 {나.다시뽑기}회. 2D 정확해 — 4D 간극의 근거가 아니라 측정법의 검산"


class 간극읽기(경향검사):
    명제 = "구조함수 D(r) 의 기울기가 1/2 이 되는 경계 r* 에서 읽은 간극 1.2564/r* = 참 간극 (경로 여러 개)"
    출처 = "양밀스 README 6-2 · 6-6 (스크립트 5-1 은 경로 하나)"
    이론 = 1.0                                       # 참 간극 m = 1
    dt, 길이, 경로수 = 0.02, 200_000, 20
    씨앗 = 61

    def 측정(나):
        from scipy.optimize import brentq
        from scipy.signal import lfilter
        x별 = brentq(lambda x: x / np.expm1(x) - 0.5, 0.1, 5)          # 1.2564… (정확한 상수)
        R = np.random.default_rng(나.씨앗)
        ρ = math.exp(-나.dt)
        지연 = np.unique(np.round(np.logspace(0, np.log10(400), 60)).astype(int))
        읽은 = []
        for _ in range(나.경로수):
            경로 = lfilter([1.0], [1.0, -ρ], R.standard_normal(나.길이) * math.sqrt(0.5 * (1 - ρ * ρ)))   # 정확한 AR(1) 이산화
            D = np.array([np.mean((경로[l:] - 경로[:-l]) ** 2) for l in 지연])
            r = 지연 * 나.dt
            기울기 = np.gradient(np.log(D), np.log(r))
            i = int(np.where(기울기 < 0.5)[0][0])
            t = (0.5 - 기울기[i - 1]) / (기울기[i] - 기울기[i - 1])
            읽은.append(x별 / math.exp(math.log(r[i - 1]) + t * (math.log(r[i]) - math.log(r[i - 1]))))
        return 통계.평균구간(읽은), f"참 간극 m = 1, 경로 {나.경로수}개 × {나.길이:,}걸음. 상수 1.2564 는 x/(eˣ−1) = 1/2 의 근이라 오차가 없다"


class 바이어슈트라스구간(경향검사):
    명제 = "if 분기: 특이 구간(r ≪ 1/Δ)의 바이어슈트라스–만델브로 합은 기울기 1, 정상 구간(r ≫ 1/Δ)은 기울기 0"
    출처 = "양밀스 README 6-3 · 6-4 (스크립트 [5-2])"
    이론 = 1.0
    허용 = 0.01                                     # 띠 이산화(b = 1.2)의 로그주기 물결만큼
    b, 간극 = 1.2, 1.0

    # A2(n): 주파수 띠 [b^(n−½), b^(n+½)] 의 무게 — 간극이 있으면 저주파 꼬리가 닫힌다
    def A2(나, n):
        lo, hi = 나.b ** (n - 0.5), 나.b ** (n + 0.5)
        return (2 / np.pi) * (np.arctan(hi / 나.간극) - np.arctan(lo / 나.간극)) / 나.간극

    def D(나, r):
        n = np.arange(-80, 81)
        a = np.array([나.A2(k) for k in n])
        return np.sum(a[:, None] * (1 - np.cos(np.outer(나.b ** n.astype(float), r))), axis=0)

    def 측정(나):
        특 = np.geomspace(1e-3, 3e-2, 25)
        정 = np.geomspace(30, 300, 25)
        r특 = 통계.회귀(np.log(특).tolist(), np.log(나.D(특)).tolist())
        r정 = 통계.회귀(np.log(정).tolist(), np.log(나.D(정)).tolist())
        # 비교: 두 구간이 서로 다른 규칙인가 (if 의 두 갈래) — 정상 구간이 0 근처가 아니면 특이 구간 판정도 무효
        if abs(r정["기울기"]) > 0.05:
            r특 = dict(r특, 하한=float("nan"), 상한=float("nan"))
        return r특, (f"b = {나.b}, 간극 1. 특이 구간 기울기 {r특['기울기']:.4f}, 정상 구간 기울기 {r정['기울기']:.4f} (이론 1 · 0). "
                    "바이어슈트라스는 특이 구간의 모형으로 if 칸에만 쓴다")


# ═══ 나비에–스톡스 ═══
class 테일러그린:
    N, dt, T = 24, 0.01, 4.0

    # 실행(ν): 3D 테일러–그린 소용돌이 의사스펙트럼 (2/3 규칙, RK2) → (E0, 끝 E, 소산 적분, 최대 엔스트로피, 최대 E)
    @staticmethod
    def 실행(ν, N=N, dt=dt, T=T):
        k1 = np.fft.fftfreq(N, 1 / N)
        K = np.meshgrid(k1, k1, k1, indexing="ij")
        k2 = K[0] ** 2 + K[1] ** 2 + K[2] ** 2
        k2[0, 0, 0] = 1
        거름 = (np.abs(K[0]) < N / 3) & (np.abs(K[1]) < N / 3) & (np.abs(K[2]) < N / 3)
        x = np.arange(N) * 2 * np.pi / N
        X, Y, Z = np.meshgrid(x, x, x, indexing="ij")
        u = [np.fft.fftn(np.sin(X) * np.cos(Y) * np.cos(Z)), np.fft.fftn(-np.cos(X) * np.sin(Y) * np.cos(Z)), np.zeros((N, N, N), complex)]

        def 우변(u):
            ur = [np.fft.ifftn(c).real for c in u]
            w = [np.fft.ifftn(1j * (K[(i + 1) % 3] * u[(i + 2) % 3] - K[(i + 2) % 3] * u[(i + 1) % 3])).real for i in range(3)]
            n = [np.fft.fftn(ur[(i + 1) % 3] * w[(i + 2) % 3] - ur[(i + 2) % 3] * w[(i + 1) % 3]) * 거름 for i in range(3)]
            사영 = sum(K[i] * n[i] for i in range(3)) / k2                    # 압력 = 분수꼴 사영 P(k) = I − kkᵀ/|k|² (README 0)
            return [n[i] - K[i] * 사영 - ν * k2 * u[i] for i in range(3)]

        def 양(u):
            return (sum((np.abs(c) ** 2).sum() for c in u) / N ** 6 / 2, sum((k2 * np.abs(c) ** 2).sum() for c in u) / N ** 6 / 2)
        E0, Z0 = 양(u)
        소산, 최대Z, 최대E, E = 0.0, Z0, E0, E0
        for _ in range(int(T / dt)):
            a = 우변(u)
            b = 우변([u[i] + dt / 2 * a[i] for i in range(3)])
            u = [u[i] + dt * b[i] for i in range(3)]
            E, z = 양(u)
            소산 += 2 * ν * z * dt
            최대Z, 최대E = max(최대Z, z), max(최대E, E)
        return E0, E, 소산, 최대Z, 최대E


class 에너지부등식(경향검사):
    명제 = "에너지 부등식 E(t) + 2ν∫Ω dt ≤ E(0) (갈레르킨 절단에서 성립하는 정리)"
    출처 = "나비에–스톡스 README 7 · 8"
    지위 = "정리 확인"
    레이놀즈들 = (25, 50, 100)

    def 측정(나):
        초과 = 0.0
        for Re in 나.레이놀즈들:
            E0, E, 소산, _, 최대E = 테일러그린.실행(1 / Re)
            초과 = max(초과, 최대E / E0 - 1, (E + 소산) / E0 - 1.02)      # 시간 이산화 오차 2% 허용
        return {"추정": 초과, "한계": 1e-9, "표본": len(나.레이놀즈들)}, "테일러–그린, 24³, Re = 25·50·100"


class 엔스트로피성장(경향검사):
    명제 = "최대 엔스트로피의 레이놀즈 수 지수 γ (Ω_max ∝ Re^γ)"
    출처 = "나비에–스톡스 README 9"
    레이놀즈들 = (25, 50, 100)

    def 측정(나):
        ys = [math.log(테일러그린.실행(1 / Re)[3]) for Re in 나.레이놀즈들]
        return 통계.회귀([math.log(r) for r in 나.레이놀즈들], ys), (
            "이론값이 없는 측정이다. 정칙성 문제는 Re → ∞ 에서 이 성장이 묶이는지를 묻고, 세 점으로는 답할 수 없다")


# ═══ P≠NP ═══
class 이차연립탐색(경향검사):
    명제 = "GF(2) 이차 연립(MQ)의 무차별 탐색: log₂(시도 수) 는 n 에 기울기 1 로 자란다 (찾기 = 지수)"
    출처 = "칼럼 8장"
    이론 = 1.0
    너비한도 = 0.5
    크기들, 반복 = range(6, 19, 2), 12
    씨앗 = 3

    def 측정(나):
        R = np.random.default_rng(나.씨앗)
        xs, ys = [], []
        for n in 나.크기들:
            모든 = ((np.arange(1 << n)[:, None] >> np.arange(n)) & 1).astype(np.int64)
            횟수 = []
            for _ in range(나.반복):
                비밀 = R.integers(0, 2, n)
                Q = np.triu(R.integers(0, 2, (n, n, n)), 0)
                b = R.integers(0, 2, (n, n))
                c = (np.einsum("i,eij,j->e", 비밀, Q, 비밀) + b @ 비밀) % 2     # 심은 비밀이 해가 되게 상수항을 맞춤
                값 = (np.einsum("ai,eij,aj->ae", 모든, Q, 모든) + 모든 @ b.T + c) % 2
                해 = np.flatnonzero(~값.any(axis=1))
                자리 = np.empty(1 << n, dtype=np.int64)
                자리[R.permutation(1 << n)] = np.arange(1 << n)
                횟수.append(int(자리[해].min()) + 1)
            xs.append(n)
            ys.append(math.log2(np.mean(횟수)))
        return 통계.회귀(xs, ys), (f"해를 심은 무작위 사례, n 마다 {나.반복}회. 해 하나의 확인은 식 n 개 × O(n²) 항 = 다항. "
                                 "'이 방법이' 지수라는 경향이지 '모든 방법이' 지수라는 하한이 아니다 — P≠NP 는 저자의 입장")


# ═══ 칼럼 12장 ═══
class 연관불균형감쇠(경향검사):
    명제 = "연관불균형의 감쇠율 ln ρ = ln(1 − r) — 유한 집단의 표류 속에서도"
    출처 = "칼럼 12장 T4 · T6"
    r, 개체, 세대, 반복, 다시뽑기 = 0.05, 5000, 40, 40, 300
    씨앗 = 12

    @property
    def 이론(나):
        return math.log((1 - 나.r) * (1 - 1 / (2 * 나.개체)))           # 표류 보정 (1 − 1/2N) 포함

    def 측정(나):
        R = np.random.default_rng(나.씨앗)
        궤적 = []
        for _ in range(나.반복):
            f = np.array([0.5, 0.0, 0.0, 0.5])                          # AB, Ab, aB, ab — D₀ = 1/4
            Ds = []
            for _ in range(나.세대):
                D = f[0] * f[3] - f[1] * f[2]
                Ds.append(D)
                g = f + 나.r * D * np.array([-1, 1, 1, -1])              # 재조합: D' = (1 − r)D
                f = R.multinomial(2 * 나.개체, g / g.sum()) / (2 * 나.개체)
            궤적.append(Ds)
        궤적 = np.array(궤적)

        def 기울기(행):
            return 통계.회귀(list(range(나.세대)), [math.log(max(x, 1e-12)) for x in 궤적[행].mean(axis=0)])["기울기"]
        표 = sorted(기울기(R.integers(0, 나.반복, 나.반복)) for _ in range(나.다시뽑기))
        구간 = {"추정": 기울기(np.arange(나.반복)), "하한": 표[int(0.025 * 나.다시뽑기)], "상한": 표[int(0.975 * 나.다시뽑기) - 1], "표본": 나.반복}
        return 구간, f"라이트–피셔, 개체 {나.개체:,}, r = {나.r}, {나.반복}회 반복, 부트스트랩 {나.다시뽑기}회"


# ═══ 실행: 주제 → 검사 클래스들 ═══
class 경향실행:
    주제들 = {
        "리만": (삼각형비용차수, 소수셈쇤펠트, 소수셈오차성장),
        "BSD": (하세한계, 사토테이트모멘트, 사토테이트분포, 계수0곡선, 계수1곡선, 계수2곡선, 계수3곡선),
        "호지": (페르마곡면h11, 호지중심극한),
        "양밀스": (윌슨고리, 간극읽기, 바이어슈트라스구간),
        "나비에스톡스": (에너지부등식, 엔스트로피성장),
        "PNP": (이차연립탐색,),
        "칼럼": (연관불균형감쇠,),
    }

    def 돌리기(나, 키):
        if 키 not in 나.주제들:
            raise SystemExit(f"모르는 주제: {키} ({', '.join(나.주제들)})")
        return [검사().실행() for 검사 in 나.주제들[키]]

    # 보이기: print 로 남김 (전체 맥락을 기억하기 쉽게)
    def 보이기(나, 키, 줄들, 초):
        print(f"\n[{키}] 통계적 경향 — {초:.1f}초")
        for x in 줄들:
            구 = f" [{x['하한']:.6g}, {x['상한']:.6g}]" if x["하한"] is not None else ""
            이 = f" · 이론 {x['이론']:.6g}" if x["이론"] is not None else ""
            print(f"  {x['판정']:5}  {x['명제']}\n         추정 {x['추정']:.6g}{구}{이} · 표본 {x['표본']} · {x['지위']} · {x['출처']}")
            print(f"         {x['설명']}")

    def main(나, 인자):
        키들 = [a for a in 인자 if not a.startswith("--")] or ["all"]
        모두 = {}
        for 키 in (list(나.주제들) if 키들 == ["all"] else 키들):
            t = time.perf_counter()
            모두[키] = 나.돌리기(키)
            if "--json" not in 인자:
                나.보이기(키, 모두[키], time.perf_counter() - t)
        if "--json" in 인자:
            print(json.dumps(모두, ensure_ascii=False, default=float))
        return 모두


if __name__ == "__main__":
    경향실행().main(sys.argv[1:])
