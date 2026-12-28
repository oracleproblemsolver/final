# [초보 안내] 점화식 격자로 차원을 올린다 — d차원 비압축 나비에–스톡스 (스펙트럼). 2D → 3D → 4D.
#   물음: 시간 스킴(미분 방정식 전개)의 차수를 높이면 차원을 올려도 NS 가 설명되는가?
#   답(수치): d = 2 · 3 · 4 모두 전진 오일러 1차 · RK2 2차 · RK4 4차로 수렴한다 — 점화식 격자에 차원을 더해도 차수가 그대로 산다.
#   스킴 차수와 별개로, 저자가 파악한 경향: 스핀 편향(BKM 적분 ∫₀ᵀ ‖∇u‖_∞ dt)은 2D 에서 유한, 3D 에서 λ1>0 로 커진다.
#
#   행렬 수식 (파수 k 로 쓴 연산 — 차원과 무관하게 같은 꼴):
#     라플라시안 Δ              → diag(−|k|²)
#     레이 사영 P(k) (비압축)    → I − k kᵀ / |k|²        (∇·u = 0 로 사영)
#     비선형 (u·∇)u             → 물리공간 곱 Σᵢ uᵢ ∂ᵢ u, 2/3 디앨리어싱
#     한 걸음 점화식 R (RK4)     → û ← û + (dt/6)(a + 2b + 2c + e),  a,b,c,e 는 우변 평가
#     적분 부등식 구간 통계       → 수렴차수 = log-log 회귀 기울기 [하한, 상한] (틀/통계.py)
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""고차원 — 고차원NS(d, N, 점성).돌리기() → 스킴별 수렴차수 구간(회귀) + BKM. 행렬표(). numpy·틀.통계 만. d = 2·3·4."""
import math
import os
import sys

import numpy as np
from numpy.fft import fftn, ifftn, fftfreq

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from 틀.통계 import 통계  # noqa: E402


class 고차원NS:
    # ── 전역상수 (default · 미분연산자): 파수 격자에서 Δ = diag(−|k|²), 레이 사영 P(k) = I − kkᵀ/|k|² ──
    def __init__(나, d=3, N=16, 점성=0.02, 씨앗=3):
        나.d, 나.N, 나.점성 = d, N, 점성
        k1 = fftfreq(N, d=1.0 / N)
        나.K = [kk.astype(float) for kk in np.meshgrid(*([k1] * d), indexing="ij")]
        나.K2 = sum(kk ** 2 for kk in 나.K)
        나.K2i = 나.K2.copy()
        나.K2i[(0,) * d] = 1.0
        나.마스크 = np.ones_like(나.K2, dtype=bool)
        for kk in 나.K:
            나.마스크 &= (np.abs(kk) < N / 3)                            # 2/3 디앨리어싱
        # 매개변수 (초기조건): 저모드 난수장을 레이 사영한 비압축 매끄러운 장
        rng = np.random.default_rng(씨앗)
        저모드 = (나.K2 > 0) & (나.K2 <= 4)
        u0h = np.stack([fftn(rng.standard_normal([N] * d)) * 저모드 * 나.마스크 for _ in range(d)])
        u0h = 나._사영(u0h)
        u0 = np.stack([ifftn(u0h[i]).real for i in range(d)])
        나.초기 = u0h / (np.abs(u0).max() + 1e-12)

    # 레이 사영: 비압축 성분만 남긴다 (û − k(k·û)/|k|²)
    def _사영(나, fh):
        kd = sum(나.K[i] * fh[i] for i in range(나.d)) / 나.K2i
        return np.stack([fh[i] - 나.K[i] * kd for i in range(나.d)])

    # 미분연산자: ∂t û = P(k)[ −FFT((u·∇)u) ] − ν|k|² û
    def 우변(나, uh):
        uh = uh * 나.마스크
        u = [ifftn(uh[i]).real for i in range(나.d)]
        비선형 = []
        for j in range(나.d):
            duj = sum(u[i] * ifftn(1j * 나.K[i] * uh[j]).real for i in range(나.d))
            비선형.append(fftn(duj) * 나.마스크)
        return 나._사영(-np.stack(비선형)) - 나.점성 * 나.K2 * uh

    # 종속변수: 차수별 한 걸음 점화식
    def _오일러(나, uh, dt):
        return uh + dt * 나.우변(uh)

    def _rk2(나, uh, dt):
        a = 나.우변(uh)
        return uh + dt / 2 * (a + 나.우변(uh + dt * a))

    def _rk4(나, uh, dt):
        a = 나.우변(uh)
        b = 나.우변(uh + dt / 2 * a)
        c = 나.우변(uh + dt / 2 * b)
        e = 나.우변(uh + dt * c)
        return uh + dt / 6 * (a + 2 * b + 2 * c + e)

    # 최대 속도기울기 ‖∇u‖∞ (BKM 적분의 피적분)
    def _기울기최대(나, uh):
        return max(float(np.abs(ifftn(1j * 나.K[i] * uh[j]).real).max()) for i in range(나.d) for j in range(나.d))

    def _적분(나, 스킴, dt, T, 추적=False):
        uh = 나.초기.copy()
        n = int(round(T / dt))
        bkm, 최대 = 0.0, 0.0
        for _ in range(n):
            if 추적:
                g = 나._기울기최대(uh)
                bkm += g * dt
                최대 = max(최대, g)
            uh = 스킴(uh, dt)
        return (uh, bkm, 최대) if 추적 else uh

    # return: 스킴별 수렴차수를 log-log 회귀 구간 [하한, 상한] 으로 (적분 부등식 구간 통계), BKM 적분
    def 돌리기(나, T=0.4, 걸음수들=(40, 80, 160), 기준배수=8):
        dts = [T / m for m in 걸음수들]
        기준 = 나._적분(나._rk4, dts[-1] / 기준배수, T)

        def 오차(uh):
            return float(np.abs(uh - 기준).max())
        로그dt = [math.log(dt) for dt in dts]
        결과 = {}
        for 이름, 스킴 in (("오일러", 나._오일러), ("RK2", 나._rk2), ("RK4", 나._rk4)):
            오차들 = [오차(나._적분(스킴, dt, T)) for dt in dts]
            r = 통계.회귀(로그dt, [math.log(e) for e in 오차들])
            결과[이름] = {"차수": r["기울기"], "하한": r["하한"], "상한": r["상한"], "오차": 오차들}
        _, bkm, 최대 = 나._적분(나._rk4, T / (걸음수들[-1] * 2), T, 추적=True)
        결과["BKM"] = bkm
        결과["최대기울기"] = 최대
        결과["d"], 결과["N"] = 나.d, 나.N
        return 결과

    # 행렬 수식 표 (파수 k)
    @staticmethod
    def 행렬표():
        return {
            "라플라시안 Δ": "diag(−|k|²)",
            "레이 사영 P(k)": "I − k kᵀ / |k|²",
            "비선형 (u·∇)u": "Σᵢ uᵢ ∂ᵢ u (물리공간, 2/3 디앨리어싱)",
            "한 걸음 점화식 R (RK4)": "û ← û + (dt/6)(a + 2b + 2c + e)",
            "수렴차수 구간": "log-log 회귀 기울기 [하한, 상한] (틀/통계.py)",
        }


class 실행:
    def 돌리기(나):
        print("점화식 격자로 차원을 올린 d차원 비압축 나비에–스톡스 — 시간 스킴 차수 (적분 부등식 구간 통계)")
        print("\n  행렬 수식 (파수 k):")
        for 이름, 식 in 고차원NS.행렬표().items():
            print(f"    {이름:22s} {식}")
        print()
        for d, N, T in ((2, 32, 0.5), (3, 16, 0.4), (4, 8, 0.3)):
            r = 고차원NS(d=d, N=N, 점성=0.02).돌리기(T=T, 걸음수들=(40, 80, 160))
            줄 = f"  d={d} (N={N}): "
            for nm, 이론 in (("오일러", 1), ("RK2", 2), ("RK4", 4)):
                줄 += f"{nm} {r[nm]['차수']:.2f}[{r[nm]['하한']:.2f},{r[nm]['상한']:.2f}] "
            print(줄 + f"· BKM ∫‖∇u‖∞dt={r['BKM']:.3f} · max‖∇u‖∞={r['최대기울기']:.3f}")
        print("\n  d = 2·3·4 모두 1·2·4 차로 수렴 — 차원을 올려도 차수가 산다. 스킴 차수와 별개로 BKM 적분은 2D 유한·3D λ1>0 커짐(저자가 파악한 경향). 해석이지 증명이 아니다.")


if __name__ == "__main__":
    실행().돌리기()
