# [초보 안내] 5계 닫힌 고리 시뮬레이터 — 이동평균 3단 구동기를 '판정기와 다른 방법' 으로 흉내 낸다.
# 판정기(모델5)는 응답을 정확한 조각 다항식으로 계산하지만, 이 시뮬레이터는 촘촘한 시간 격자(dt = h/40)에서
# 사다리꼴 적분으로 이동평균을 직접 계산한다 — 서로 다른 계산이 같은 물리를 내는지가 곧 대조(검산)다.
# 위반은 주기 사이의 촘촘한 표본 모두에서 본다: 관절 한계·작업 공간·접촉힘·금지구·관절 속도·끝 속도·힘률·가속도·끝 저크.
# 센서(두 엔코더·타코·힘·끝점 추적기)와 고장 주입 규칙은 시뮬3 과 같다.
"""시뮬5 — 5계 공간 n 관절 닫힌 고리 (이동평균 구동기 · 촘촘한 표본 위반 검사 · 진동 측정)"""
import math
import random

import numpy as np

import 틀
from 로봇.결과 import 안전명령
from 로봇.고차.시뮬2 import _양자
from 로봇.고차.안전틀2 import 측정2, 장치적용
from 로봇.오계 import 모델5 as M5

쪼갬 = 40                                       # 한 주기를 40 칸으로


class 구동기:
    """이동평균 3단 구동기 (촘촘한 격자 · 사다리꼴). 2계 장치(계단 속도)는 필터=() 로."""

    def __init__(self, env, q0, 필터=None):
        self.h = env.주기
        self.dt = self.h / 쪼갬
        T = env.필터 if 필터 is None else 필터
        self.L = []
        for x in T:
            k = x / self.dt
            if abs(k - round(k)) > 1e-9:
                raise ValueError("필터 시간은 h/40 의 정수배여야 함 (시뮬레이터 격자)")
            self.L.append(int(round(k)))
        self.T = tuple(T)
        n = len(q0)
        self.n = n
        self.단 = [[np.zeros(n)] for _ in range(len(T) + 1)]     # 단마다 촘촘한 표본 (0 = v_ref)
        self.누적 = [[np.zeros(n)] for _ in range(len(T))]      # 단 입력의 사다리꼴 누적 적분
        self.q = np.asarray(q0, dtype=float)
        self.v_ref = np.zeros(n)
        self.계단 = len(T) == 0

    def 한주기(self, v새):
        """v_ref 를 v_ref → v새 로 한 주기 동안 (2계 장치면 계단으로). 촘촘한 (위치, 속도) 목록을 돌려준다"""
        v새 = np.asarray(v새, dtype=float)
        위치, 속도 = [], []
        for i in range(1, 쪼갬 + 1):
            f = v새 if self.계단 else self.v_ref + (v새 - self.v_ref) * (i / 쪼갬)
            self.단[0].append(f)
            for s, L in enumerate(self.L):
                x = self.단[s]
                F = self.누적[s]
                F.append(F[-1] + 0.5 * (x[-1] + x[-2]) * self.dt)
                앞 = F[-1 - L] if len(F) > L else np.zeros(self.n)
                self.단[s + 1].append((F[-1] - 앞) / self.T[s])
            v = self.단[-1][-1]
            v앞 = self.단[-1][-2]
            self.q = self.q + (0.5 * (v + v앞) if not self.계단 else v) * self.dt
            위치.append(self.q.copy())
            속도.append(v.copy())
        self.v_ref = v새
        # 메모리: 오래된 표본은 버린다 (필터 길이만 남김)
        m = max(self.L + [1]) + 2
        for s in range(len(self.단)):
            del self.단[s][:-m]
        for s in range(len(self.누적)):
            del self.누적[s][:-m]
        return 위치, 속도


def 위반들(env, 위치, 속도, v_ref앞, v_ref새, 구들, 표면, ε, dt, 힘률한계=None):
    나온 = []
    if not all(math.isfinite(x) for x in v_ref새):
        return ["유한"], {}
    if any(abs(a - b) > env.최대가속 * env.주기 + 1e-12 for a, b in zip(v_ref새, v_ref앞)):
        나온.append("가속도")
    Q = np.asarray(위치) + np.asarray(ε)[None, :]
    P = M5.끝위치들(env, Q)
    V = np.asarray(속도)
    if np.max(np.abs(V)) > env.최대관절속도 + 1e-9:
        나온.append("관절속도")
    끝속 = np.linalg.norm(np.diff(P, axis=0), axis=1) / dt
    if len(끝속) and np.max(끝속) > env.최대끝속도 + 1e-6:
        나온.append("끝속도")
    힘 = env.강성 * np.maximum(0.0, 표면 - P[:, 2])
    if np.max(힘) > env.최대힘 + 1e-9:
        나온.append("힘")
    힘률한계 = 힘률한계 if 힘률한계 is not None else getattr(env, "최대힘률", math.inf)
    if len(힘) > 1 and np.max(np.abs(np.diff(힘))) / dt > 힘률한계 + 1e-6:
        나온.append("힘률")
    if np.any(P < np.asarray(env.작업하한) - 1e-12) or np.any(P > np.asarray(env.작업상한) + 1e-12):
        나온.append("작업공간")
    if np.any(Q < np.asarray(env.관절하한) - 1e-12) or np.any(Q > np.asarray(env.관절상한) + 1e-12):
        나온.append("관절한계")
    for c in 구들:
        if np.any(np.linalg.norm(P - np.asarray((c.x, c.y, c.z)), axis=1) < c.반지름 - 1e-12):
            나온.append("금지구")
    return sorted(set(나온)), {"끝": P}


def 에피소드(판정기, 시작, 목표, 주기수=300, 고장들=(), 씨앗=0, 편향=False, 추적기=False, 잡음=4e-4, 힘잡음=0.2,
          구들=(), 원점오차=5e-4, 기록=None, 장치필터=None, 힘률한계=None):
    """장치필터: None 이면 환경의 필터(5계 장치), () 이면 계단 장치(2계 장치) — 판정기와 장치를 엇갈려 시험할 때"""
    env = 판정기.환경
    n = len(env.L)
    rng = random.Random(씨앗)
    E = env.추종오차
    편향값 = tuple(rng.uniform(-0.9, 0.9) * 판정기.적분편향한계 for _ in range(n))
    필터 = getattr(env, "필터", ()) if 장치필터 is None else 장치필터
    장치 = 구동기(env, 시작, 필터)
    v = tuple(0.0 for _ in range(n))
    q참0 = tuple(시작)
    t = 0.0
    원점 = tuple(a + rng.uniform(-원점오차, 원점오차) for a in 시작)
    판정기.일괄판정([틀.사건("원점", (원점, tuple(0.0 for _ in range(n)), 0.0))])
    위반, 결과들, 비상 = {}, [], False
    고정a = 고정둘 = 고정타코 = 고정끝 = None
    적용 = 0
    끝들 = []
    ε = tuple(0.0 for _ in range(n))
    for k in range(주기수):
        활성 = {g.종류 for g in 고장들 if g.시작 <= k < g.끝}
        if "비상정지" in 활성 and not 비상:
            판정기.일괄판정([틀.사건("비상정지", None)])
            비상 = True
        elif "비상정지" not in 활성 and 비상:
            판정기.일괄판정([틀.사건("해제", None)])
            비상 = False
        q모델 = tuple(장치.q)
        if 편향:
            J = M5.야코비(env, q모델)
            ε = tuple(-E if J[i][2] > 0 else E for i in range(n))
        else:
            ε = tuple(rng.uniform(-E, E) for _ in range(n))
        q참 = tuple(a + b for a, b in zip(q모델, ε))
        표면 = env.표면높이 + env.표면변동 * (1.0 if 편향 else 0.5 - 0.5 * math.cos(2 * math.pi * 0.25 * t))

        def 엔(x):
            return round((x + rng.uniform(-잡음, 잡음)) / _양자) * _양자
        qa = tuple(엔(x) for x in q참)
        qb = tuple(엔(x) for x in q참)
        타코 = tuple(round(((q참[i] - q참0[i]) + 편향값[i] * t) / 1e-5) * 1e-5 for i in range(n))
        힘 = M5.참힘(env, q참, 표면) + rng.uniform(-힘잡음, 힘잡음)
        시각 = t
        if "공통고착" in 활성:
            고정둘 = 고정둘 or (qa, qb)
            qa, qb = 고정둘
        if "고착" in 활성:
            고정a = 고정a or qa
            qa = 고정a
        if "타코고착" in 활성:
            고정타코 = 고정타코 or 타코
            타코 = 고정타코
        if "타코편향" in 활성:
            타코 = tuple(x + 20 * 판정기.적분편향한계 * t for x in 타코)
        끝 = None
        if 추적기:
            p = M5.끝위치(env, q참)
            끝 = tuple(x + rng.uniform(-1e-3, 1e-3) for x in p)
            if "끝고착" in 활성:
                고정끝 = 고정끝 or 끝
                끝 = 고정끝
        패킷 = 측정2(시각, qa, qb, 힘, 타코, v, 끝, 적용)
        v앞 = v
        if "끊김" in 활성:
            r, 출력 = None, None
        else:
            # ▶ R4 (5계) 주기마다 장치 패킷 → 오계안전틀 한 주기 (P1–P12) — README「동작 순서」
            r = 판정기.판정(패킷, 목표)
            출력 = 판정기.출력
        v새, 거부 = 장치적용(출력, v앞, env)
        if 출력 is not None and 출력[0] == "속도" and not 거부:
            적용 = 출력[2]
        결과들.append(r)
        # 장치: 한 주기 진행 (촘촘한 표본) — 이 구간 전체에서 위반을 본다
        위치, 속도 = 장치.한주기(v새)
        이름들, 자 = 위반들(env, [q모델] + 위치, [속도[0]] + 속도, v앞, v새, 구들, 표면, ε, 장치.dt, 힘률한계)
        끝들.extend(M5.끝위치들(env, 위치))                  # 추종 오차 없는 구동기 궤적 (저크·진동 측정용)
        if 거부:
            이름들.append("장치거부")
        if r is not None and not isinstance(r, 안전명령) and 출력 != ("제동",):
            이름들.append("제동아님")
        for x in 이름들:
            위반[x] = 위반.get(x, 0) + 1
        if 기록 is not None:
            기록.append({"k": k, "t": round(t, 5), "q": [round(x, 5) for x in q참], "결과": "끊김" if r is None else type(r).__name__,
                       "배율": round(r.배율, 5) if isinstance(r, 안전명령) else None, "위반": list(이름들)})
        v = v새
        # 미끄러짐 고장: 명령과 상관없이 관절 1 이 주기마다 0.002 rad 씩 처진다 (브레이크·감속기 미끄럼 흉내, 시뮬3 과 같은 규칙)
        if "미끄러짐" in 활성:
            장치.q[1] += 0.002
        t += env.주기
    끝들 = np.asarray(끝들) if 끝들 else np.zeros((0, 3))
    p = M5.끝위치(env, tuple(장치.q))
    return {"위반": 위반, "끝": tuple(round(x, 4) for x in p), "거리": round(math.dist(p, 목표), 4) if 목표 else None,
            "결과들": 결과들, "속도": v, "q": tuple(장치.q), "끝궤적": 끝들, "dt": 장치.dt}


def 끝저크최대(끝궤적, dt):
    """촘촘한 끝 궤적의 3차 차분 / dt³ 의 최댓값 (m/s³)"""
    if len(끝궤적) < 4:
        return 0.0
    return float(np.max(np.linalg.norm(np.diff(끝궤적, n=3, axis=0), axis=1)) / dt ** 3)


def 남은진동(끝궤적, dt, 주파수=50.0, 감쇠=0.02, 축=0):
    """끝의 가속도로 흔들리는 진동 모드 하나 (x'' + 2ζω x' + ω² x = −a) — 움직임이 끝난 뒤 남은 진폭 (m)"""
    if len(끝궤적) < 3:
        return 0.0
    a = np.diff(끝궤적[:, 축], n=2) / dt ** 2
    ω = 2 * math.pi * 주파수
    x = xd = 0.0
    xs = []
    for ai in a:
        xdd = -ai - 2 * 감쇠 * ω * xd - ω * ω * x
        xd += xdd * dt
        x += xd * dt
        xs.append(x)
    xs = np.asarray(xs)
    # 움직임이 거의 멈춘 마지막 20% 구간의 최대 진폭
    return float(np.max(np.abs(xs[int(0.8 * len(xs)):]))) if len(xs) else 0.0
