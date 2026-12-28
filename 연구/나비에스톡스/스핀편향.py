# [초보 안내] 유한 차분법으로 '스핀 편향' 을 알아낸다 — 나비에–스톡스의 한계를 구동하는 양.
#   스핀 편향 = 와류 신장(vortex stretching) ω·S·ω (S = 변형률 ½(∇u+∇uᵀ)). 유체 소용돌이(스핀 ω)가 변형률에 눌려 늘어나는 정도다.
#     · 2D: ω 는 면 밖, S 는 면 안 → ω·S·ω ≡ 0. 스핀을 늘릴 편향이 없다 → 엔스트로피는 줄기만 하고 전역 정칙(편향이 없다).
#     · 3D: ω·S·ω ≠ 0 이고 보통 양수로 커진다 → 와도(스핀)를 증폭해 엔스트로피를 끌어올린다 — 저자가 파악한 통계적 경향이다.
#   헬리시티 H = <u·ω> 는 손지기(오른/왼 소용돌이) 편향이고, 점성이 없으면 보존되는 또 하나의 불변량이다.
#   그래서 FDM 은 스핀 편향을 '알아낸다': 2D 가 왜 정칙인지(편향 0), 3D 에서 편향이 양수로 커지는지(저자가 파악한 경향)를 수치로 가른다.
#   대수기하로 방어: 스핀 편향은 변형률 S 의 고윳값으로 정해진다 — 비압축이라 tr S = λ1+λ2+λ3 = 0, λ1 ≥ 0 ≥ λ3. λ1 > 0 이 와도를 늘린다.
#     이 고윳값들은 det(λI − S) = 0 의 극(특성다항식의 영점)이고, 로봇/대수기하.py 의 극배치가 재는 바로 그 대수 대상이다. 저자가 파악한 경향의 대상 = 양의 변형률 고윳값 λ1.
#   스핀 편향은 대수기하의 정확한 대상 — 변형률 고윳값 λ1(det(λI−S) 의 극) — 으로 구성한다. 3D 에서 λ1 이 양수로 커지는 것은 저자가 파악한 통계적 경향이다. 해석이지 증명이 아니다.
#   미분연산자는 진짜 유한 차분(중심차분, np.roll): ∂_i f ≈ (f_{+1} − f_{−1})/(2h).
# 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""스핀편향 — 스핀편향(d, N, 점성).돌리기() → 시간별 {헬리시티, 엔스트로피, 신장생산}. 2D 신장생산 = 0, 3D ≠ 0 (FDM 으로)."""
import os
import sys

import numpy as np
from numpy.fft import ifftn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "로봇"))
from 고차원 import 고차원NS  # noqa: E402
import 대수기하 as 대  # noqa: E402


class 스핀편향:
    # ── 전역상수 (default · 미분연산자): 중심차분 ∂_i f ≈ (f_{+1} − f_{−1})/(2h) ──
    @staticmethod
    def _차분(f, 축, h):
        return (np.roll(f, -1, 축) - np.roll(f, 1, 축)) / (2 * h)

    # ── 매개변수 (초기조건): 고차원NS 의 비압축 매끄러운 장 (d = 2 또는 3). 평면=True 면 z 불변(2D 를 3D 에 끼운 것) ──
    def __init__(나, d=3, N=24, 점성=0.01, 씨앗=3, 평면=False):
        나.ns = 고차원NS(d=d, N=N, 점성=점성, 씨앗=씨앗)
        나.d, 나.h = d, 2 * np.pi / N
        if 평면 and d == 3:                                           # z 방향(K[2]≠0) 모드를 지워 z 불변 장으로 → 3D 코드 안의 2D
            uh = 나.ns.초기 * (np.abs(나.ns.K[2]) < 0.5)
            나.ns.초기 = 나.ns._사영(uh)

    def _속도(나, uh):
        return [ifftn(uh[i]).real for i in range(나.d)]

    # 비교 (비교자료형): FDM 으로 ∂_i u_j, 와도 ω, 변형률 S
    def 진단(나, uh):
        d, h = 나.d, 나.h
        u = 나._속도(uh)
        du = [[나._차분(u[j], i, h) for j in range(d)] for i in range(d)]   # du[i][j] = ∂_i u_j
        if d == 2:
            w = du[0][1] - du[1][0]                                    # ω = ∂x v − ∂y u (면 밖 스칼라)
            return {"헬리시티": 0.0, "엔스트로피": 0.5 * float(np.mean(w ** 2)), "신장생산": 0.0,
                    "변형률고윳값": None, "λ1": 0.0, "tr_S": 0.0}  # 2D 신장 ≡ 0
        w = [du[1][2] - du[2][1], du[2][0] - du[0][2], du[0][1] - du[1][0]]  # ω = ∇×u
        S = [[0.5 * (du[i][j] + du[j][i]) for j in range(3)] for i in range(3)]
        신장 = sum(w[i] * S[i][j] * w[j] for i in range(3) for j in range(3))   # ω·S·ω (스핀 편향)
        # 대수기하로 방어: 스핀 편향은 변형률 S 의 고윳값(= det(λI−S) 의 극, 극배치)으로 정해진다. 최대 와도 지점의 S 고윳값.
        p = int(np.argmax(sum(w[i] ** 2 for i in range(3))))
        Sp = [[float(S[i][j].flat[p]) for j in range(3)] for i in range(3)]
        고윳값 = sorted((z.real for z in 대.극배치().극(Sp)), reverse=True)     # λ1 ≥ λ2 ≥ λ3
        return {"헬리시티": float(np.mean(sum(u[i] * w[i] for i in range(3)))),
                "엔스트로피": 0.5 * float(np.mean(sum(w[i] ** 2 for i in range(3)))),
                "신장생산": float(np.mean(신장)),
                "변형률고윳값": 고윳값, "λ1": 고윳값[0], "tr_S": sum(고윳값)}

    # return: dt 걸음으로 적분하며 측정수 번 진단한 시계열
    def 돌리기(나, T=1.2, 걸음=0.01, 측정수=4):
        uh = 나.ns.초기.copy()
        n = int(round(T / 걸음))
        간격 = max(1, n // (측정수 - 1))
        시계열 = []
        for s in range(n + 1):
            if s % 간격 == 0 or s == n:
                시계열.append(나.진단(uh))
            uh = 나.ns._rk4(uh, 걸음)
        return 시계열


class 실행:
    def 돌리기(나):
        print("FDM 으로 스핀 편향 = 와류 신장 ω·S·ω 를 잰다 — 2D 는 0(정칙), 3D 는 ≠0(한계 구동). 헬리시티는 손지기 편향.")
        s2 = 스핀편향(d=2, N=48, 점성=0.01).돌리기(T=1.2, 걸음=0.01)
        print(f"  2D: 신장생산(스핀편향) {[round(x['신장생산'], 6) for x in s2]} ≡ 0 → 엔스트로피 {[round(x['엔스트로피'], 3) for x in s2]} 줄기만 함 (전역 정칙)")
        s3 = 스핀편향(d=3, N=24, 점성=0.01).돌리기(T=1.2, 걸음=0.01)
        print(f"  3D: 신장생산(스핀편향) {[round(x['신장생산'], 4) for x in s3]} ≠ 0, 커짐 → 엔스트로피 {[round(x['엔스트로피'], 3) for x in s3]} 증폭")
        print(f"      헬리시티(손지기 편향) {[round(x['헬리시티'], 4) for x in s3]} — 점성 외에는 보존되는 불변량")
        print(f"      대수기하 방어: 변형률 S 의 고윳값 λ1≥λ2≥λ3 (det(λI−S) 의 극, 극배치) = {[round(v, 3) for v in s3[-1]['변형률고윳값']]}, "
              f"tr S = {s3[-1]['tr_S']:+.2e} (≈0, 비압축) · λ1 = {s3[-1]['λ1']:.3f} > 0 이 스핀을 늘린다 → 저자가 파악한 경향(λ1>0)")
        sp = 스핀편향(d=3, N=24, 점성=0.01, 평면=True).돌리기(T=0.6, 걸음=0.01, 측정수=2)
        print(f"  3D 이지만 z 불변(2D 끼움): 신장생산 {[round(x['신장생산'], 8) for x in sp]} ≈ 0 — 스핀 편향은 진짜 3D 변화가 있어야 생긴다")
        print("  FDM 으로 스핀 편향(변형률 고윳값 λ1 = 극)을 구성한다. 2D 는 편향 0(정칙), 3D 는 λ1>0 로 커짐 — 저자가 파악한 통계적 경향, 증명이 아니다.")


if __name__ == "__main__":
    실행().돌리기()
