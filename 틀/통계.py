# [초보 안내] 통계적 경향성을 재는 공용 도구. 연구(연구/경향.py)와 보안(웹/경향감시.py)이 같은 클래스를 쓴다.
# 표준 라이브러리만 쓴다 — 가둠 안에서도, 웹 서버 안에서도 똑같이 돈다.
# 판정은 셋: '경향 일치'(구간이 이론값을 품음) · '어긋남'(품지 않음) · '아직 모름'(표본이 모자라 구간이 너무 넓음)
# 경향은 증명이 아니다. 유한한 표본이 말할 수 있는 것은 "모순 없음" 까지다.
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""통계 — 회귀 · 평균구간 · 부트스트랩 · 판정 · 호에프딩 · 필요표본 · 로버스트z"""
# math: 제곱근·로그
import math
# random: 부트스트랩의 다시 뽑기 (씨앗을 정해 늘 같은 결과)
import random
# statistics: 평균·중앙값·표준편차
import statistics


# 통계: 함수끼리 클래스로 모은 독립 객체. 상태가 없으므로 모두 staticmethod.
class 통계:
    # ── 전역상수 (default · 미분연산자) ──
    # 양쪽 95% t 분위수 (자유도 1..30). 30 을 넘으면 정규 근사 1.96
    T95 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
           2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)
    정규95 = 1.96
    MAD배수 = 1.4826                                  # 정규분포에서 MAD × 1.4826 = 표준편차
    판정들 = ("경향 일치", "어긋남", "아직 모름", "기술 통계")

    # t95(자유도): 신뢰구간의 폭을 정하는 배수
    @staticmethod
    def t95(자유도):
        # 비교: 표에 있는 자유도인가
        if 1 <= 자유도 <= len(통계.T95):
            return 통계.T95[자유도 - 1]
        return 통계.정규95

    # 회귀(xs, ys): 최소제곱 y = a + b·x → 기울기와 그 95% 신뢰구간
    @staticmethod
    def 회귀(xs, ys):
        # 매개변수 (초기조건): 점의 수
        n = len(xs)
        # 비교 (비교자료형): 직선 하나를 맞추고 잔차를 재려면 점이 3개 이상
        if n < 3 or n != len(ys):
            raise ValueError("점이 3개 이상이어야 함")
        # 종속변수: 평균 → 제곱합 → 기울기·절편 → 잔차 → 표준오차
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        syy = sum((y - my) ** 2 for y in ys)
        b = sxy / sxx
        a = my - b * mx
        잔차 = sum((y - a - b * x) ** 2 for x, y in zip(xs, ys))
        se = math.sqrt(잔차 / (n - 2) / sxx)
        t = 통계.t95(n - 2)
        return {"기울기": b, "절편": a, "표준오차": se, "하한": b - t * se, "상한": b + t * se,
                "결정계수": 1 - 잔차 / syy if syy else 1.0, "표본": n}

    # 평균구간(값들): 평균과 95% 신뢰구간 (중심극한)
    @staticmethod
    def 평균구간(값들):
        n = len(값들)
        if n < 2:
            raise ValueError("값이 2개 이상이어야 함")
        m = statistics.fmean(값들)
        se = statistics.stdev(값들) / math.sqrt(n)
        t = 통계.t95(n - 1)
        return {"추정": m, "표준오차": se, "하한": m - t * se, "상한": m + t * se, "표본": n}

    # 부트스트랩(값들, 통계량): 다시 뽑기로 통계량의 95% 구간 (분포 가정 없이)
    @staticmethod
    def 부트스트랩(값들, 통계량, 횟수=400, 씨앗=1):
        R = random.Random(씨앗)
        n = len(값들)
        표 = sorted(통계량([값들[R.randrange(n)] for _ in range(n)]) for _ in range(횟수))
        return {"추정": 통계량(값들), "하한": 표[int(0.025 * 횟수)], "상한": 표[int(0.975 * 횟수) - 1], "표본": n}

    # 판정(구간, 이론, 너비한도, 허용): 구간이 이론값을 품는가
    #   너비한도: 구간이 이보다 넓으면 판단을 미룬다 / 허용: 난수 없는 수열은 구간이 아주 좁아 고차 보정만큼 넓혀 본다
    @staticmethod
    def 판정(구간, 이론, 너비한도=None, 허용=0.0):
        if 너비한도 is not None and 구간["상한"] - 구간["하한"] > 너비한도:
            return "아직 모름"
        if 구간["하한"] - 허용 <= 이론 <= 구간["상한"] + 허용:
            return "경향 일치"
        return "어긋남"

    # 호에프딩(n, 신뢰): [0,1] 값 n 개의 평균이 참값에서 벗어날 수 있는 폭 (분포를 몰라도 성립) — 칼럼 12장 · 부록 I
    @staticmethod
    def 호에프딩(n, 신뢰=0.99):
        return math.sqrt(math.log(2 / (1 - 신뢰)) / (2 * n))

    # 필요표본(폭, 신뢰): 평균을 ±폭 안으로 묶는 데 필요한 표본 수 (호에프딩을 거꾸로)
    @staticmethod
    def 필요표본(폭, 신뢰=0.99):
        return math.ceil(math.log(2 / (1 - 신뢰)) / (2 * 폭 ** 2))

    # 로버스트z(값, 기록): 중앙값과 MAD 로 잰 이탈 정도
    #   평균·표준편차와 달리 공격 몇 번에 기준이 끌려가지 않는다. +1: 기록이 모두 같아도(MAD = 0) 나누기가 터지지 않게
    @staticmethod
    def 로버스트z(값, 기록):
        if not 기록:
            return 0.0
        m = statistics.median(기록)
        mad = statistics.median(abs(x - m) for x in 기록)
        return (값 - m) / (통계.MAD배수 * mad + 1.0)
