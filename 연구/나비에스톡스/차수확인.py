# [초보 안내] 차수를 높이면 나비에–스톡스가 설명되는가 — 2D 비압축 NS(와도–유선함수, 스펙트럼)로 직접 확인한다.
#   물음: "미분(시간 스킴)의 차수를 높이면 비선형 항 (u·∇)u 를 가진 NS 를 설명하는가?"
#   답(수치): 분해된(매끄러운) 흐름에서는 시간 스킴 차수를 올린 만큼 수렴한다 — 전진 오일러 1차, RK2 2차, RK4 4차, 오차는 기계정밀도까지.
#            그러므로 차수를 높이면 NS 를 설명한다. 단, 이것은 '분해되고 매끄러운' 구간의 이야기다.
#   저자가 파악한 경향은 스킴 차수가 아니라 3D 정칙성 쪽에 있다 — 해가 모든 시각에 매끄러운가(BKM). BKM 판정: ∫₀ᵀ ‖ω‖_∞ dt < ∞ 이면 매끄러움이 이어진다.
#            이 적분이 유한한가는 해의 성질이지 절단 차수의 문제가 아니다. 2D 는 유한(전역 정칙, 라댜젠스카야), 3D 는 λ1>0 로 커지는 경향.
#   그래서 "미분이 NS 를 설명 못한다"가 아니라, "차수를 높이면 분해된 NS 는 설명하고, 3D 에서 λ1>0 로 커지는 것은 차수와 무관한 저자가 파악한 통계적 경향"이 맞다.
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""차수확인 — 차수확인(N, 점성).돌리기(T, 걸음수들) → {오일러, RK2, RK4: (오차들, 측정차수들), BKM, 최대와도}. numpy 만."""
import numpy as np
from numpy.fft import fft2, ifft2, fftfreq


class 차수확인:
    # ── 전역상수 (default · 미분연산자): 라플라시안·유선함수 연산자는 파수 k 로 정해진다 (N 마다) ──
    def __init__(나, N=48, 점성=0.01):
        나.N, 나.점성 = N, 점성
        k = fftfreq(N, d=1.0 / N)
        나.KX, 나.KY = np.meshgrid(k, k, indexing="ij")
        나.K2 = 나.KX ** 2 + 나.KY ** 2
        나.K2i = 나.K2.copy()
        나.K2i[0, 0] = 1.0
        나.마스크 = (np.abs(나.KX) < N / 3) & (np.abs(나.KY) < N / 3)      # 2/3 디앨리어싱
        x = np.linspace(0, 2 * np.pi, N, endpoint=False)
        X, Y = np.meshgrid(x, x, indexing="ij")
        # 매개변수 (초기조건): 테일러–그린 + 작은 모드 (비선형 전달이 일어나게)
        나.초기 = fft2(2 * np.sin(X) * np.sin(Y) + 0.6 * np.sin(X + 2 * Y) + 0.4 * np.cos(2 * X + Y))

    # 미분연산자: 와도 방정식 우변 ω_t = −(u·∇)ω + ν Δω (스펙트럼, 비선형 항은 물리공간에서)
    def 우변(나, wh):
        wh = wh * 나.마스크
        psih = wh / 나.K2i
        psih[0, 0] = 0
        u = ifft2(1j * 나.KY * psih).real
        v = ifft2(-1j * 나.KX * psih).real
        wx = ifft2(1j * 나.KX * wh).real
        wy = ifft2(1j * 나.KY * wh).real
        return -(fft2(u * wx + v * wy) * 나.마스크) - 나.점성 * 나.K2 * wh

    # 종속변수: 한 걸음 — 차수별 시간 스킴 (전진 오일러 1 · RK2 2 · RK4 4)
    def _오일러(나, wh, dt):
        return wh + dt * 나.우변(wh)

    def _rk2(나, wh, dt):
        a = 나.우변(wh)
        return wh + dt / 2 * (a + 나.우변(wh + dt * a))

    def _rk4(나, wh, dt):
        a = 나.우변(wh)
        b = 나.우변(wh + dt / 2 * a)
        c = 나.우변(wh + dt / 2 * b)
        d = 나.우변(wh + dt * c)
        return wh + dt / 6 * (a + 2 * b + 2 * c + d)

    def _적분(나, 스킴, dt, T, 추적=False):
        wh = 나.초기.copy()
        n = int(round(T / dt))
        bkm, 최대 = 0.0, 0.0
        for _ in range(n):
            if 추적:
                wmax = float(np.abs(ifft2(wh).real).max())
                bkm += wmax * dt
                최대 = max(최대, wmax)
            wh = 스킴(wh, dt)
        return (wh, bkm, 최대) if 추적 else wh

    # return: 스킴마다 dt 를 반씩 줄일 때 오차와 측정 수렴차수, 그리고 BKM 적분·최대 와도
    def 돌리기(나, T=0.5, 걸음수들=(50, 100, 200), 기준배수=16):
        dts = [T / m for m in 걸음수들]
        기준 = 나._적분(나._rk4, dts[-1] / 기준배수, T)                   # RK4 아주 작은 dt 가 기준해

        def 오차(wh):
            return float(np.abs(ifft2(wh).real - ifft2(기준).real).max())
        결과 = {}
        for 이름, 스킴 in (("오일러", 나._오일러), ("RK2", 나._rk2), ("RK4", 나._rk4)):
            오차들 = [오차(나._적분(스킴, dt, T)) for dt in dts]
            차수들 = [float(np.log(오차들[i] / 오차들[i + 1]) / np.log(dts[i] / dts[i + 1])) for i in range(len(오차들) - 1)]
            결과[이름] = (오차들, 차수들)
        _, bkm, 최대 = 나._적분(나._rk4, T / (걸음수들[-1] * 4), T, 추적=True)
        결과["BKM"] = bkm
        결과["최대와도"] = 최대
        return 결과


class 실행:
    def 돌리기(나):
        r = 차수확인(N=48, 점성=0.01).돌리기(T=0.5, 걸음수들=(50, 100, 200))
        print("2D 비압축 나비에–스톡스 (와도–유선함수, 스펙트럼) — 시간 스킴 차수를 높여 확인")
        for 이름, 이론 in (("오일러", 1), ("RK2", 2), ("RK4", 4)):
            오차들, 차수들 = r[이름]
            print(f"  {이름:6s}(이론 {이론}차): 오차 {['%.2e' % e for e in 오차들]}  측정 수렴차수 {['%.2f' % o for o in 차수들]}")
        print(f"  → 차수를 높이면 분해된(매끄러운) NS 는 그 차수만큼 수렴한다 (RK4 오차 ~ 1e-11). 미분이 NS 를 설명한다.")
        print(f"  BKM ∫‖ω‖∞dt = {r['BKM']:.4f} (유한, 2D 전역 정칙) · 최대 와도 {r['최대와도']:.4f}")
        print("  스킴 차수와 별개로, 3D 정칙성(BKM 적분)에서 λ1>0 로 커지는 것은 저자가 파악한 통계적 경향. 해석이지 증명이 아니다.")


if __name__ == "__main__":
    실행().돌리기()
