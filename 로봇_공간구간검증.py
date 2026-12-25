# [초보 안내] 공간 팔에서 부동소수점으로 '인증' 된 결정마다, 실제 경로(한 걸음 + 제동 정지)가 정말 제약 안인지를
# 유리수 구간 산술(반올림을 늘 바깥으로 하는 계산)로 엄밀하게 확인한다. 결과는 증명 / 미결 / 반례 셋 중 하나.
# 회전 행렬도 같은 0계 점화식을 구간으로 그대로 계산한다 (sin·cos 는 나머지 사다리로 묶은 구간).
"""로봇_공간구간검증 — 인증된 공간 결정의 참 경로를 구간으로 (DB 로봇공간구간검증)

경로: 관절 직선 q + s·u, s ∈ [0, σ끝] (걸음 1 + 비례 제동 — 제동은 같은 직선 위를 간다), u = h·v
관: 참 관절각 = 추정 ± ρ (ρ = δ + 2E) — 상자 인증이 덮는 가장 넓은 불확실
조각마다 관절 구간 → 0계 점화식 R_j = R_(j−1)·Rot(축, Q_j) 을 구간으로 → 끝 구간 (x, y, z)
판정: 시작부터 지키던 제약(작업 공간 6 면 · 힘 면 · 금지구 · 관절 한계)이 조각 끝 구간에서 확실히 지켜지면 증명,
      확실히 어기면 반례, 걸치면 조각을 반으로 (깊이 상한 뒤 미결). 시작부터 걸친 제약은 '멀어짐' 으로 따로 인증(z3 T3·T5)
"""
# math
import math
# os
import os
# random
import random
# sys
import sys
# time
import time
# Fraction
from fractions import Fraction

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 구간 산술
from 로봇 import 구간 as I  # noqa: E402
# 공간 모델
from 로봇.공간 import 모델3 as M  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 단위 행렬 (구간)
_단위 = ((I.구간.수(1), I.구간.수(0), I.구간.수(0)), (I.구간.수(0), I.구간.수(1), I.구간.수(0)),
       (I.구간.수(0), I.구간.수(0), I.구간.수(1)))


# 끝구간(env, Q): 관절 구간 Q 에서 끝 위치 구간 (x, y, z) — 모델3.끝위치 와 같은 점화식을 구간으로
def 끝구간(env, Q):
    R = _단위
    p = [I.구간.수(0), I.구간.수(0), I.구간.수(0)]
    for j in range(len(env.축)):
        if env.종류[j] == M.회전:
            # 0계 점화식 (모델3._돌리기·회전행렬 은 +·−·× 만 쓰므로 구간에도 그대로 쓸 수 있다)
            R = M._돌리기(R, env.축[j], I.cos(Q[j]), I.sin(Q[j]))
        else:
            # 직동: 세계 축 방향으로 Q_j
            a = M._곱(R, env.축[j])
            p = [p[i] + Q[j] * a[i] for i in range(3)]
        w = M._곱(R, env.링크[j])
        p = [p[i] + w[i] for i in range(3)]
    return p


# 관절구간(env, q, u, ρ, s0, s1): 조각 [s0, s1] 의 관절 구간 (관 ρ 포함)
def 관절구간(q, u, ρ, s0, s1):
    Q = []
    for i in range(len(q)):
        a, b = Fraction(q[i]) + s0 * Fraction(u[i]), Fraction(q[i]) + s1 * Fraction(u[i])
        Q.append(I.구간.사이(min(a, b) - ρ, max(a, b) + ρ))
    return Q


# 제약판정(env, x, 구들, 이름): 끝 구간이 제약을 확실히 지키면 1, 확실히 어기면 −1, 걸치면 0
def 제약판정(env, x, 구들, 이름):
    힘한계 = Fraction(env.표면높이) + Fraction(env.표면변동) - Fraction(env.최대힘) / Fraction(env.강성)
    # 작업 공간 면 (좌표 k, 아래/위)
    if 이름.startswith("작업"):
        k, 아래쪽 = int(이름[2]), 이름[3] == "아"
        한 = Fraction((env.작업하한 if 아래쪽 else env.작업상한)[k])
        z = x[k]
        if (z.아래() >= 한) if 아래쪽 else (z.위() <= 한):
            return 1
        if (z.위() < 한) if 아래쪽 else (z.아래() > 한):
            return -1
        return 0
    # 힘 면 (z ≥ 힘한계)
    if 이름 == "힘":
        if x[2].아래() >= 힘한계:
            return 1
        return -1 if x[2].위() < 힘한계 else 0
    # 금지구 c (중심 거리 ≥ 반지름)
    c = 구들[int(이름[1:])]
    아래합 = 위합 = Fraction(0)
    for xi, ci in zip(x, (c.x, c.y, c.z)):
        d = xi - ci
        lo, hi = d.아래(), d.위()
        아래합 += Fraction(0) if lo <= 0 <= hi else min(lo * lo, hi * hi)
        위합 += max(lo * lo, hi * hi)
    r2 = Fraction(c.반지름) ** 2
    if 아래합 >= r2:
        return 1
    return -1 if 위합 < r2 else 0


# 관절판정(env, q, u, ρ, σ끝): 관절 한계 (선형이라 양 끝만 보면 정확)
def 관절판정(env, q, u, ρ, σ끝):
    for i in range(len(q)):
        for s in (Fraction(0), σ끝):
            a = Fraction(q[i]) + s * Fraction(u[i])
            if s == 0:
                시작안 = Fraction(env.관절하한[i]) <= a - ρ and a + ρ <= Fraction(env.관절상한[i])
            elif 시작안 and not (Fraction(env.관절하한[i]) - Fraction(1e-12) <= a - ρ
                                and a + ρ <= Fraction(env.관절상한[i]) + Fraction(1e-12)):
                return -1
    return 1


# 경로판정(env, q, v, δ, 구들, 깊이): 1 증명 · 0 미결 · −1 반례, 그리고 '멀어짐' 으로 뺀 제약 수
def 경로판정(env, q, v, δ, 구들, 깊이=9):
    σ끝 = Fraction(1.0 + M.제동시그마(env, v))
    ρ = Fraction(δ) + 2 * Fraction(env.추종오차)
    u = [env.주기 * x for x in v]
    # 관절 한계
    if 관절판정(env, q, u, ρ, σ끝) == -1:
        return -1, "관절", 0
    # 확인할 제약: 시작 관(s = 0)에서 확실히 지키는 것만 (걸친 것은 멀어짐 인증 몫)
    이름들 = [f"작업{k}아" for k in range(3)] + [f"작업{k}위" for k in range(3)] + ["힘"] + [f"구{i}" for i in range(len(구들))]
    x0 = 끝구간(env, 관절구간(q, u, ρ, Fraction(0), Fraction(0)))
    대상 = [n for n in 이름들 if 제약판정(env, x0, 구들, n) == 1]
    멀어짐 = len(이름들) - len(대상)
    할일 = [(Fraction(0), σ끝, 0, tuple(대상))]
    미결 = 0
    while 할일:
        a, b, d, 남은 = 할일.pop()
        x = 끝구간(env, 관절구간(q, u, ρ, a, b))
        걸침 = []
        for n in 남은:
            p = 제약판정(env, x, 구들, n)
            if p == -1:
                return -1, n, 멀어짐
            if p == 0:
                걸침.append(n)
        if 걸침:
            if d >= 깊이:
                미결 += 1
                continue
            m = (a + b) / 2
            할일 += [(a, m, d + 1, tuple(걸침)), (m, b, d + 1, tuple(걸침))]
    return (0 if 미결 else 1), ("미결조각" if 미결 else ""), 멀어짐


# 안쪽자세(rng, env): 끝이 작업 공간 안쪽인 무작위 자세
def 안쪽자세(rng, env):
    for _ in range(5000):
        q = tuple(rng.uniform(max(lo, -2.0), min(hi, 2.0)) for lo, hi in zip(env.관절하한, env.관절상한))
        p = M.끝위치(env, q)
        if all(env.작업하한[i] + 0.005 < p[i] < env.작업상한[i] - 0.005 for i in range(3)) and p[2] > env.표면높이:
            return q
    return None


# 결정검사(개수): 무작위 인증 결정의 참 경로를 구간으로
def 결정검사(개수=3000, 씨앗=20261211):
    rng = random.Random(씨앗)
    세기 = {"증명": 0, "미결": 0, "반례": 0, "인증아님": 0, "제동만": 0, "멀어짐제약": 0}
    반례들 = []
    for i in range(개수):
        # 6축 · 7축 · 직동 팔 (직동 관절 둘 + 비스듬한 회전 축)
        env = (M.기본환경3(6), M.기본환경3(7), M.직동팔())[i % 3]
        n = len(env.L)
        q = 안쪽자세(rng, env)
        if q is None:
            continue
        p = M.끝위치(env, q)
        구들 = ()
        if i % 2:
            r = rng.uniform(0.02, 0.05)
            dvec = [rng.gauss(0, 1) for _ in range(3)]
            k = (r + rng.uniform(0.004, 0.03)) / math.hypot(*dvec)
            구들 = (M.구(p[0] + k * dvec[0], p[1] + k * dvec[1], p[2] + k * dvec[2], r),)
        v앞 = tuple(rng.uniform(-1, 1) * env.최대관절속도 * rng.random() * 0.5 for _ in range(n))
        명령 = tuple(rng.uniform(-3, 3) for _ in range(n))
        δ = rng.uniform(0.0025, 0.006)
        s, v, 표, 인증 = M.결정(env, q, v앞, 명령, δ, 구들)
        if not 인증:
            세기["인증아님"] += 1
            continue
        if s == 0.0:
            세기["제동만"] += 1
            continue
        판, 왜, 멀 = 경로판정(env, q, v, δ, 구들)
        # 미결이면 더 깊게 다시
        if 판 == 0:
            판, 왜, 멀 = 경로판정(env, q, v, δ, 구들, 깊이=14)
        세기["멀어짐제약"] += 멀
        세기[{1: "증명", 0: "미결", -1: "반례"}[판]] += 1
        if 판 == -1:
            반례들.append({"n": n, "q": q, "v": v, "δ": δ, "구": 구들, "왜": 왜})
    return {**세기, "반례예": 반례들[:3], "통과": 세기["반례"] == 0 and 세기["증명"] >= 500}


# main
def main():
    t = time.perf_counter()
    d = 결정검사()
    print(f"[{'증명' if d['통과'] else '실패'}] 인증된 공간 결정(6·7축·직동 팔)의 참 경로 (유리수 구간, 관 δ+2E): 증명 {d['증명']} · 미결 "
          f"{d['미결']} · 반례 {d['반례']} · 인증 아님 {d['인증아님']} · 제동만 {d['제동만']} "
          f"— 시작부터 걸쳐 '멀어짐' 으로 맡긴 제약 {d['멀어짐제약']}")
    for x in d["반례예"]:
        print("     반례:", x)
    저장소.기록("로봇공간구간검증", [("결정", d), ("요약", {"통과": d["통과"], "초": round(time.perf_counter() - t, 1)})])
    print(f"공간 구간 검증: {'통과' if d['통과'] else '실패'} / {time.perf_counter() - t:.1f}초")
    return d["통과"]


# 직접 실행하면
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
