# [초보 안내] 5계 구동기 모델 — 실제 드라이브처럼 속도 지령을 '이동평균 필터 3단' 으로 부드럽게 만든다 (FIR 저크·스냅·크래클 제한).
#   1) 기준 속도 v_ref: 제어 주기마다 받은 목표값 사이를 직선으로 잇는다 (기울기 ≤ 최대가속 — 율제한·비례 제동 그대로)
#   2) 이동평균 T1·T2·T3: 한 단마다 미분 차수가 하나 올라가고, 상한은 상자필터이득 2/T 로 생긴다 (오일러.상자필터이득)
#        |q''| ≤ s,  |q'''| ≤ 2s/T₁,  |q⁗| ≤ 4s/(T₁T₂),  |q⁽⁵⁾| ≤ 8s/(T₁T₂T₃)      (s = v_ref 기울기의 최댓값)
#      → 가정이 아니라 만든 방식에서 나오는 상한. 그리고 주기가 T 인 진동(1/T Hz)을 지운다 (입력 성형 — 진동 억제)
#   3) 관절 위치 = 걸러진 속도의 적분 — 5차 조각 다항식 (5계)
# 선형이라 표본 하나(삼각 모자 함수)의 위치 응답 Ψ 하나만 정확히 구해 두면, 어떤 계획이든 Ψ 를 옮겨 더한 것이다 (중첩).
# 이 파일은 numpy 다항식으로 Ψ 를 '정확한' 조각 다항식으로 만든다 (수치 적분 아님).
# [설계 리뷰 — README「설계 리뷰」] 1~3차원 공간과 1차원 시간이라는 현실적인 범위 안에서 중복을 덜어낸 간결한 설계:
#   1차원 점화식과 유한요소 미분이라는 기본 단위를 오일러 항등식 분해(변수분리)로 엮어 3차원까지 확장하고,
#   전역 상수(nCr)와 오일러 패턴을 뼈대로 표 대신 짧은 점화식으로 연산을 이어 가며, 유리수 계산과 구간 부등식 비교로 판정한다.
#   (코드와의 대응·차이는 README 표: 실시간 판단은 부동소수점 + 구간 부등식, 유리수는 사다리·벨 계수 확인에 쓴다)
"""구동5 — 이동평균 3단(FIR) 구동기의 정확한 조각 다항식 응답

    모자(h)            v_ref 표본 하나의 기여: 1 + t/h (−h..0), 1 − t/h (0..h)
    응답(h, T들)       Ψ(t) = ∫ MA_T₃ MA_T₂ MA_T₁ 모자   (위치 응답, C⁴ · 5차 조각 다항식, t ≥ h + ΣT 이면 h)
    응답표(h, T들, L)  Ψ^{(m)}(o·τ), τ = h/L, m = 0..5  (계획 평가는 표에서 꺼내 곱하기만)
    미분들(…)          Δq^{(m)}(t_p) = Σ_k v_k·(Ψ^{(m)}(t_p − t_k) − [m=0]·Ψ(−t_k))   — 관절마다, 점마다, m = 0..4
    미분상한(s, T들)    (s, 2s/T₁, 4s/(T₁T₂), 8s/(T₁T₂T₃))  — T 는 큰 것부터 (미분을 긴 필터에 먼저 쓰면 상한이 작다)
출처: [S57] Biagiotti & Melchiorri 2012 (FIR 필터로 저크·고차 제한 궤적), [S20] 오일러 분해 요소는 오일러.py — 출처.md
"""
import math
from functools import lru_cache

import numpy as np
from numpy.polynomial import Polynomial as 다항

from 로봇.오계 import 오일러


class 조각다항:
    """b_0 < … < b_n 위의 조각 다항식. 조각 i 는 '그 조각의 시작점에서 잰' u = t − b_i 의 다항식 (지역 좌표 — 전역 t 로 쓰면
    이동평균에서 큰 계수끼리 빼며 높은 차수 계수가 무너진다). b_0 왼쪽은 0, b_n 오른쪽은 꼬리 (u = t − b_n)."""

    def __init__(self, 끊는점, 조각들, 꼬리):
        self.b = list(끊는점)
        self.p = list(조각들)              # len = len(b) − 1
        self.꼬리 = 꼬리

    def _지역(self, i, 새시작):
        """조각 i 를 새시작에서 잰 지역 좌표로 (없는 왼쪽은 0)"""
        if i < 0:
            return 다항([0.0])
        if i >= len(self.p):
            return self.꼬리(다항([새시작 - self.b[-1], 1.0]))
        return self.p[i](다항([새시작 - self.b[i], 1.0]))

    def 값(self, t, m=0):
        """t 에서의 m 계 미분 (배열 가능)"""
        t = np.asarray(t, dtype=float)
        i = np.searchsorted(self.b, t, side="right") - 1
        나온 = np.zeros_like(t)
        for k in np.unique(i):
            k = int(k)
            if k < 0:
                continue
            p, 시작 = (self.꼬리, self.b[-1]) if k >= len(self.p) else (self.p[k], self.b[k])
            p = p.deriv(m) if m else p
            mask = i == k
            나온[mask] = p(t[mask] - 시작)
        return 나온

    def 적분(self):
        """F(t) = ∫_{−∞}^{t} f  (이어 붙여 연속)"""
        조각, c = [], 0.0
        for i, p in enumerate(self.p):
            q = p.integ() + c                       # 지역 좌표: q(0) = 앞까지의 넓이
            조각.append(q)
            c = q(self.b[i + 1] - self.b[i])
        return 조각다항(self.b, 조각, self.꼬리.integ() + c)

    def 옮김(self, T):
        """f(t − T): 끊는점만 옮기면 된다 (지역 좌표라 조각은 그대로)"""
        return 조각다항([x + T for x in self.b], self.p, self.꼬리)

    def _합침(self, 다른, a, b):
        점 = sorted(set(self.b) | set(다른.b))
        조각 = []
        for i in range(len(점) - 1):
            m = 0.5 * (점[i] + 점[i + 1])
            ia = int(np.searchsorted(self.b, m, side="right") - 1)
            ib = int(np.searchsorted(다른.b, m, side="right") - 1)
            조각.append(a * self._지역(ia, 점[i]) + b * 다른._지역(ib, 점[i]))
        끝 = 점[-1]
        return 조각다항(점, 조각, a * self._지역(len(self.p), 끝) + b * 다른._지역(len(다른.p), 끝))

    def 이동평균(self, T):
        """(1/T)∫_{t−T}^{t} f = (F(t) − F(t−T))/T"""
        F = self.적분()
        return F._합침(F.옮김(T), 1.0 / T, -1.0 / T)


def 모자(h):
    # 지역 좌표: [−h, 0] 에서 u/h (u = t + h), [0, h] 에서 1 − u/h (u = t)
    return 조각다항([-h, 0.0, h], [다항([0.0, 1.0 / h]), 다항([1.0, -1.0 / h])], 다항([0.0]))


# 응답(h, T들): 표본 하나의 위치 응답 Ψ
@lru_cache(maxsize=16)
def 응답(h, T들):
    f = 모자(h)
    for T in T들:
        f = f.이동평균(T)
    return f.적분()


# 응답표(h, T들, L): Ψ^{(m)}(o·τ) 표. 범위 o = −L .. 끝 (끝 뒤는 Ψ = h, 미분 0)
@lru_cache(maxsize=16)
def 응답표(h, T들, L):
    τ = h / L
    끝 = int(math.ceil((h + sum(T들)) / τ)) + 1
    o = np.arange(-L, 끝 + 1)
    Ψ = 응답(h, T들)
    표 = np.stack([Ψ.값(o * τ, m) for m in range(5)])         # (5, len(o))
    return 표, -L, 끝


def 미분들(h, T들, L, 표본시각, 표본값, 점수):
    """표본시각: 정수 κ (t_k = κ·h, 지금 = 0), 표본값: (S, n) 배열, 점: p = 0..점수−1 (t_p = p·τ)
    → (5, 점수, n): Δq^{(m)}(t_p), m = 0..4.  Δq 는 지금(t = 0) 위치에서 옮겨 간 양"""
    표, o시작, o끝 = 응답표(h, T들, L)
    κ = np.asarray(표본시각)
    p = np.arange(점수)
    o = p[:, None] - L * κ[None, :]                              # (P, S)
    안 = np.clip(o, o시작, o끝) - o시작
    값 = 표[:, 안]                                               # (5, P, S)
    # 범위 밖: 왼쪽(o < 시작)은 0, 오른쪽(o > 끝)은 Ψ = h · 미분 0
    왼 = o < o시작
    오른 = o > o끝
    값[:, 왼] = 0.0
    값[0][오른] = h
    값[1:, 오른] = 0.0
    # 위치는 t = 0 의 값을 뺀다
    o0 = -L * κ
    안0 = np.clip(o0, o시작, o끝) - o시작
    기준 = np.where(o0 < o시작, 0.0, np.where(o0 > o끝, h, 표[0][안0]))     # (S,)
    값[0] = 값[0] - 기준[None, :]
    return np.einsum("mps,sn->mpn", 값, np.asarray(표본값, dtype=float))


def 미분상한(s, T들):
    """v_ref 기울기 상한 s → (|q''|, |q'''|, |q⁗|, |q⁽⁵⁾|) 상한 (상자필터이득을 긴 필터부터)"""
    나온, d = [s], s
    for T in sorted(T들, reverse=True):
        d = 오일러.상자필터이득(d, T)
        나온.append(d)
    return tuple(나온)
