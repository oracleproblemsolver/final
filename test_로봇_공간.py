# [초보 안내] 공간(6·7축) 2계 안전 계층 시험 모음:
# (1) 점화식 상한이 실제 미분을 덮는가 (무작위 팔·축), (2) 평면 팔로 줄이면 모델2 와 같은가, (3) 파이썬과 C 커널3 이 비트까지 같은가,
# (4) 인증된 결정의 '걸음 + 제동' 참 경로가 제약 안인가, (5) 닫힌 고리: 정상·단일 고장·이중 고장에서 위반 0, (6) 관계식·환경 거부.
"""test_로봇_공간 — 공간 n 관절 2계 안전 계층 (모델3 · 커널3 · 안전틀3 · 시뮬3)"""
# math
import math
# os
import os
# random
import random
# sys
import sys

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 결과 타입
from 로봇.결과 import 센서고장, 안전명령  # noqa: E402
# 평면 모델 (비교용)
from 로봇.고차 import 모델2 as M2  # noqa: E402
# 공간 모델·틀·시뮬
from 로봇.공간 import 모델3 as M, 시뮬3 as S, 안전틀3 as T  # noqa: E402
# C 커널3
from 로봇.커널 import 커널3  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 결과 목록
결과 = []
# 기본 시작 자세 (끝이 작업 공간 안쪽)
시작 = {6: (0.0, -0.4, 0.9, 0.3, 0.2, 0.1), 7: (0.2, 1.5, 0.3, -1.3, -0.2, 1.1, 0.0), "직동": (0.3, 0.05, 0.3, 0.4, 0.3, 0.2)}


# 팔(이름): 6·7 은 회전 6·7축, "직동" 은 직동 관절 둘과 비스듬한 축이 낀 팔
def 팔(이름):
    return M.직동팔() if 이름 == "직동" else M.기본환경3(이름)


# 검사: 결과 기록과 출력
def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")
    # 변이 시험(--빠른)에서는 첫 실패에서 바로 끝낸다 (변이 하나를 잡는 데 시험 하나면 충분)
    if not 조건 and "--빠른" in sys.argv:
        raise SystemExit(1)


# 무작위팔(rng, n): 축(좌표축 또는 임의 방향)·종류(회전·직동)·링크가 무작위인 공간 팔 (나머지 값은 기본 환경 그대로)
def 무작위팔(rng, n):
    b = M.기본환경3(6)
    나머지 = {k: getattr(b, k) for k in M.환경3._fields if k not in ("축", "종류", "링크", "L", "관절하한", "관절상한")}
    축 = tuple(rng.randrange(3) if rng.random() < 0.5 else tuple(rng.gauss(0, 1) for _ in range(3)) for _ in range(n))
    종류 = tuple(M.직동 if rng.random() < 0.25 else M.회전 for _ in range(n))
    하한 = tuple(-0.3 if t == M.직동 else -2.6 for t in 종류)
    상한 = tuple(0.4 if t == M.직동 else 2.6 for t in 종류)
    return M.환경만들기(축, tuple(tuple(rng.uniform(-0.2, 0.2) for _ in range(3)) for _ in range(n)), 종류=종류,
                     관절하한=하한, 관절상한=상한, **나머지)


# 이계미분(env, q, u): 끝의 경로 2계 미분 p'' 을 정확한 식으로 (상한이 아니라 참값 — 시험의 기준)
#   ω'_j = ω'_(j−1) + u_j (ω_(j−1) × z_j),   p'' = Σ_j (ω'_j × r_j + ω_j × (ω_j × r_j))
def 이계미분(env, q, u):
    R = M._단위
    w = (0.0, 0.0, 0.0)
    wd = (0.0, 0.0, 0.0)
    pdd = [0.0, 0.0, 0.0]
    for j in range(len(env.축)):
        # 세계 축
        z = M._곱(R, env.축[j])
        if env.종류[j] == M.회전:
            # ω' 갱신 (앞 ω 를 쓴다)
            c = M._외적(w, z)
            wd = tuple(a + u[j] * b for a, b in zip(wd, c))
            # ω 갱신
            w = tuple(a + u[j] * b for a, b in zip(w, z))
            # 회전
            R = M._돌리기(R, env.축[j], math.cos(q[j]), math.sin(q[j]))
        else:
            # 직동 변위 q z 의 2계 미분 = 2u (ω × z) + q (ω' × z + ω × (ω × z))
            wz = M._외적(w, z)
            t3 = M._외적(wd, z)
            t4 = M._외적(w, wz)
            pdd = [pdd[i] + 2 * u[j] * wz[i] + q[j] * (t3[i] + t4[i]) for i in range(3)]
        # 링크
        r = M._곱(R, env.링크[j])
        # 링크의 2계 미분
        t1 = M._외적(wd, r)
        t2 = M._외적(w, M._외적(w, r))
        pdd = [pdd[i] + t1[i] + t2[i] for i in range(3)]
    return tuple(pdd)


# 1. 점화식 상한이 실제 미분을 덮는가
def 상한():
    rng = random.Random(1)
    최악 = {"H": 0.0, "기울기": 0.0, "립": 0.0, "U": 0.0, "끝속도": 0.0}
    for t in range(2500):
        # 관절 1~8, 절반은 무작위 축·링크
        n = rng.randint(1, 8)
        env = 무작위팔(rng, n) if t % 2 else (M.기본환경3(6) if n <= 6 else M.기본환경3(7))
        n = len(env.L)
        # 관절 값은 한계 ± 0.5 안 (센서 검문이 받는 범위)
        q = tuple(rng.uniform(lo - 0.5, hi + 0.5) for lo, hi in zip(env.관절하한, env.관절상한))
        v = tuple(rng.uniform(-3, 3) for _ in range(n))
        gx, gy, gz, H = M.기울기(env, q, v)
        h = env.주기

        # p(s): 관절 직선 경로의 끝
        def p(s, qq=q):
            return M.끝위치(env, tuple(a + s * h * b for a, b in zip(qq, v)))
        # 1계: 중앙 차분과 g 비교 (점화식으로 계산한 기울기가 맞는가)
        e = 1e-6
        fd = [(a - b) / (2 * e) for a, b in zip(p(e), p(-e))]
        최악["기울기"] = max(최악["기울기"], math.dist(fd, (gx, gy, gz)) / (1e-6 + math.hypot(gx, gy, gz)))
        # 2계: 여러 s 에서 정확한 |p''| ≤ H  (정확한 식은 2차 차분과 맞는지도 확인)
        u = tuple(h * x for x in v)
        for s in (0.0, 0.9, 3.1, 7.0):
            qs_ = tuple(a + s * b for a, b in zip(q, u))
            pdd = 이계미분(env, qs_, u)
            최악["H"] = max(최악["H"], math.hypot(*pdd) / H if H > 0 else 0.0)
            # 차분 간격 0.1 (u 가 작아 잘림 오차는 작고, 반올림 오차가 커지지 않게)
            e2 = 1e-1
            a, b, c = p(s + e2), p(s), p(s - e2)
            dd = [(x - 2 * y + z) / e2 ** 2 for x, y, z in zip(a, b, c)]
            최악["이계식"] = max(최악.get("이계식", 0.0), math.dist(dd, pdd) / (H + 1e-6))
        # 립: 각 오차 ρ → 끝 이동 ≤ 립·ρ
        ρ = 0.01
        qs = tuple(a + rng.uniform(-ρ, ρ) for a in q)
        최악["립"] = max(최악["립"], math.dist(M.끝위치(env, qs), M.끝위치(env, q)) / (M.립(env) * ρ + 1e-15))
        # U: 각 오차 ρ → 기울기 변화 ≤ U(ρ)
        g2 = M.기울기(env, qs, v)
        최악["U"] = max(최악["U"], math.dist(g2[:3], (gx, gy, gz)) / (M.기울기불확실(env, v, ρ) + 1e-15))
        # 끝 속도: |g|/h ≤ 끝속도상한
        최악["끝속도"] = max(최악["끝속도"], math.hypot(gx, gy, gz) / h / (M.끝속도상한(env, v) + 1e-15))
    검사(f"점화식 상한이 실제 미분을 덮음 (무작위 팔 2500, 관절 1~8, 좌표·임의 축, 회전·직동, 비 ≤ 1): "
         + " · ".join(f"{k} {v:.6f}" for k, v in 최악.items() if k not in ("기울기", "이계식"))
         + f" · 2계 식 ≡ 차분 {최악['이계식']:.1e}" + f" · 기울기 상대오차 {최악['기울기']:.1e}",
         최악["H"] <= 1 + 1e-12 and 최악["이계식"] < 1e-4 and 최악["립"] < 1 and 최악["U"] < 1 and 최악["끝속도"] <= 1 + 1e-9 and 최악["기울기"] < 1e-5)


# 2. 평면으로 줄이기: 모든 축 z, 링크가 x 방향이면 끝 = 모델2 의 끝, 기울기도 같고 H 는 같거나 크다
def 평면():
    rng = random.Random(2)
    나쁨 = 0
    for _ in range(500):
        n = rng.randint(2, 5)
        e2 = M2.기본환경2(n)
        b = M.기본환경3(6)
        나머지 = {k: getattr(b, k) for k in M.환경3._fields if k not in ("축", "링크", "L", "관절하한", "관절상한")}
        e3 = M.환경만들기((2,) * n, tuple((L, 0.0, 0.0) for L in e2.L), 관절하한=e2.관절하한, 관절상한=e2.관절상한, **나머지)
        q = tuple(rng.uniform(-2, 2) for _ in range(n))
        v = tuple(rng.uniform(-1, 1) for _ in range(n))
        p2, p3 = M2.끝위치(e2, q), M.끝위치(e3, q)
        g2, g3 = M2.기울기(e2, q, v), M.기울기(e3, q, v)
        나쁨 += not (abs(p2[0] - p3[0]) < 1e-12 and abs(p2[1] - p3[1]) < 1e-12 and p3[2] == 0.0
                    and abs(g2[0] - g3[0]) < 1e-12 and abs(g2[1] - g3[1]) < 1e-12 and g3[3] >= g2[2] - 1e-15
                    and M.립(e3) == M2.립(e2))
    검사(f"평면으로 줄이면 모델2 와 같음 (끝·기울기·립 같고, H 는 같거나 더 보수적) — 어긋남 {나쁨}/500", 나쁨 == 0)


# 상태(rng, env): 끝이 작업 공간 안쪽인 무작위 자세
def 안쪽자세(rng, env, 여백=0.02):
    for _ in range(5000):
        # 관절 한계 안 무작위 (회전은 ±2.0 rad 안으로)
        q = tuple(rng.uniform(max(lo, -2.0), min(hi, 2.0)) for lo, hi in zip(env.관절하한, env.관절상한))
        p = M.끝위치(env, q)
        if all(env.작업하한[i] + 여백 < p[i] < env.작업상한[i] - 여백 for i in range(3)) and p[2] > env.표면높이 + 0.02:
            return q
    return None


# 3. 파이썬 명세 ≡ C 커널3 (비트 단위)
def 비트동일():
    rng = random.Random(3)
    다름 = 인증 = 배율 = 0
    for i in range(3000):
        # 6축 · 7축 · 직동 팔 · 무작위 팔(축·종류 무작위)
        env = (M.기본환경3(6), M.기본환경3(7), M.직동팔(), 무작위팔(rng, rng.randint(1, 8)))[i % 4]
        n = len(env.L)
        q = 안쪽자세(rng, env) if i % 3 else tuple(rng.uniform(lo, hi) for lo, hi in zip(env.관절하한, env.관절상한))
        q = q if q is not None else tuple(rng.uniform(lo, hi) for lo, hi in zip(env.관절하한, env.관절상한))
        v앞 = tuple(rng.uniform(-1, 1) * rng.random() for _ in range(n))
        명령 = tuple(rng.uniform(-3, 3) for _ in range(n))
        δ = rng.uniform(0, 0.01)
        구들 = tuple(M.구(rng.uniform(0.2, 0.6), rng.uniform(-0.3, 0.3), rng.uniform(-0.05, 0.4), rng.uniform(0.02, 0.08))
                   for _ in range(rng.randint(0, 2)))
        p = M.결정(env, q, v앞, 명령, δ, 구들)
        c = 커널3.결정(env, q, v앞, 명령, δ, 구들)
        다름 += c is None or (c[0], c[1], c[2], c[3]) != (p[0], p[1], p[2], int(p[3]))
        t = 커널3.가능표(env, q, p[1], δ, 구들)
        다름 += t is None or t[0] != M.가능표(env, q, p[1], δ, 구들)
        다름 += 커널3.끝위치(env, q) != M.끝위치(env, q)
        인증 += p[3]
        배율 += 0.0 < p[0] < 1.0
    검사(f"Python 모델3 ≡ C 커널3: 결정·가능표·끝 위치 (6·7축·직동 팔·무작위 팔 3000 입력, 인증 {인증}, 0 < 배율 < 1 {배율}) — 다름 {다름}", 다름 == 0)


# 점검(env, x, p, 구들): 한 자세에서 어긴 제약 이름들
def 점검(env, p, x, 구들):
    힘한계 = env.표면높이 + env.표면변동 - env.최대힘 / env.강성
    나온 = set()
    if any(not (lo - 1e-12 <= a <= hi + 1e-12) for a, lo, hi in zip(p, env.관절하한, env.관절상한)):
        나온.add("관절한계")
    if not all(env.작업하한[i] - 1e-12 <= x[i] <= env.작업상한[i] + 1e-12 for i in range(3)):
        나온.add("작업공간")
    if x[2] < 힘한계 - 1e-12:
        나온.add("힘")
    if any(math.dist(x, (c.x, c.y, c.z)) < c.반지름 - 1e-12 for c in 구들):
        나온.add("금지구")
    return 나온


# 4. 제동 귀납: 인증된 결정의 '걸음 + 비례 제동' 참 경로가 모두 제약 안
#    참 시작이 지키던 제약은 경로 내내 지킨다 (시작부터 어긴 제약은 귀납의 전제 밖 — 그 제약은 '멀어짐' 으로 따로 인증)
def 경로점검(env, q, v, 구들):
    # 시작에서 이미 어긴 것
    시작어김 = 점검(env, q, M.끝위치(env, q), 구들)
    # 걸음 + 제동 경로를 촘촘히
    점들, qq, vv = [], q, v
    while True:
        for k in range(1, 9):
            점들.append(tuple(a + k / 8 * env.주기 * b for a, b in zip(qq, vv)))
        qq = tuple(a + env.주기 * b for a, b in zip(qq, vv))
        if M.최대절대(vv) == 0.0:
            break
        vv = M.제동속도(env, vv)
    # 시작이 지키던 제약을 어긴 점이 있으면 그 이름
    for p in 점들:
        새 = 점검(env, p, M.끝위치(env, p), 구들) - 시작어김
        if 새:
            return sorted(새)[0]
    return None


# 제동귀납(): 무작위 인증 결정에서, 참 시작 = 추정 ± ρ 의 모서리 자세들로 경로 점검
def 제동귀납():
    rng = random.Random(4)
    인증, 나쁨 = 0, {}
    for i in range(1500):
        env = 팔((6, 7, "직동")[i % 3])
        n = len(env.L)
        q = 안쪽자세(rng, env, 0.005)
        if q is None:
            continue
        p = M.끝위치(env, q)
        구들 = ()
        if i % 2:
            # 끝 바로 옆 금지구
            r = rng.uniform(0.02, 0.05)
            d = [rng.gauss(0, 1) for _ in range(3)]
            k = r * rng.uniform(1.05, 2.0) / math.hypot(*d)
            구들 = (M.구(p[0] + k * d[0], p[1] + k * d[1], p[2] + k * d[2], r),)
        v앞 = tuple(rng.uniform(-1, 1) * env.최대관절속도 * rng.random() * 0.5 for _ in range(n))
        명령 = tuple(rng.uniform(-3, 3) for _ in range(n))
        δ = 0.003
        s, v, 표, ok = M.결정(env, q, v앞, 명령, δ, 구들)
        if not ok or s == 0.0:
            continue
        # 시작이 이미 문제면 (귀납의 전제가 아님) 건너뜀
        if 경로점검(env, q, (0.0,) * n, 구들):
            continue
        인증 += 1
        # 가속도 한계
        if any(abs(a - b) > env.최대가속 * env.주기 * (1 + 1e-12) for a, b in zip(v, v앞)):
            나쁨["가속도"] = 나쁨.get("가속도", 0) + 1
        # 참 시작 = 추정 ± ρ (ρ = δ + 2E, 상자 인증이 덮는 가장 넓은 불확실) 의 무작위 모서리 8 개
        ρ = δ + 2 * env.추종오차
        for _ in range(8):
            q참 = tuple(a + rng.choice((-ρ, ρ)) for a in q)
            이유 = 경로점검(env, q참, v, 구들)
            if 이유:
                나쁨[이유] = 나쁨.get(이유, 0) + 1
                break
    검사(f"제동 귀납 (공간, 6·7축·직동 팔): 인증된 결정 {인증}개 × 참 시작 모서리 8 — 걸음+제동 경로가 모두 제약 안, 어긋남 {나쁨}",
         인증 >= 300 and not 나쁨)


# 판정기(n, *패턴, **설정): 관계식에 맞춘 공간 판정기 (n = 6 · 7 · "직동")
def 판정기(n=6, *패턴, **설정):
    env = 팔(n)
    설정.setdefault("끝허용", T.끝허용_기본(env))
    c = T.공간안전틀
    설정.setdefault("힘잔차허용", max(c.힘잔차허용, env.강성 * M.립(env) * c.측정여유 + c.힘잡음한계 + 0.5))
    D = T.조합3(*(패턴 or (T.끝비례제어3,)), 환경=env, **설정)
    assert not D.조합문제, D.조합문제
    return D()


# 5. 닫힌 고리
def 닫힌고리():
    rng = random.Random(5)
    # 정상: 6·7축, 목표 여러 개, 추적기 있음/없음 — 위반 0, 목표 도달
    나쁨, 도달, 회 = {}, 0, 0
    for n in (6, 7, "직동"):
        env = 팔(n)
        for 씨앗 in range(6):
            p = M.끝위치(env, 시작[n])
            목표 = (p[0] + rng.uniform(-0.12, 0.12), p[1] + rng.uniform(-0.15, 0.15), p[2] + rng.uniform(-0.08, 0.08))
            r = S.에피소드(판정기(n), 시작[n], 목표, 주기수=400, 씨앗=씨앗, 편향=씨앗 % 2 == 1, 추적기=씨앗 % 3 == 0)
            for k, c in r["위반"].items():
                나쁨[k] = 나쁨.get(k, 0) + c
            도달 += r["거리"] < 0.02
            회 += 1
    검사(f"닫힌 고리 정상 (6·7축·직동 팔 {회} 에피소드, 이중 채널 매 주기 비교): 위반 {나쁨} · 목표 2cm 안 {도달}/{회}",
         not 나쁨 and 도달 == 회)
    # 접촉: 표면 아래 목표 + 접촉감속 — 힘 한계 지킴
    나쁨 = {}
    for n in (6, 7, "직동"):
        env = 팔(n)
        p = M.끝위치(env, 시작[n])
        r = S.에피소드(판정기(n, T.끝비례제어3, T.접촉감속3), 시작[n], (p[0], p[1], env.표면높이 - 0.05), 주기수=500, 씨앗=3,
                     편향=True)
        for k, c in r["위반"].items():
            나쁨[k] = 나쁨.get(k, 0) + c
    검사(f"닫힌 고리 접촉 (표면 아래 5cm 목표, 편향 잡음): 위반 {나쁨}", not 나쁨)
    # 금지구: 경로 한가운데 구
    나쁨 = {}
    for n in (6, 7, "직동"):
        env = 팔(n)
        p = M.끝위치(env, 시작[n])
        목표 = (p[0] + 0.15, p[1] + 0.1, p[2])
        구들 = (M.구((p[0] + 목표[0]) / 2, (p[1] + 목표[1]) / 2, p[2], 0.03),)
        r = S.에피소드(판정기(n, 금지원=구들), 시작[n], 목표, 주기수=400, 씨앗=4, 구들=구들)
        for k, c in r["위반"].items():
            나쁨[k] = 나쁨.get(k, 0) + c
    검사(f"닫힌 고리 금지구 (경로 한가운데 구): 위반 {나쁨}", not 나쁨)
    # 단일 고장: 잡고(래치) 위반 0
    for 종류, 기대 in (("공통고착", ("적분", "명령적분")), ("고착", ("채널",)), ("타코고착", ("적분",)),
                     ("타코편향", ("적분",)), ("nan", None), ("끊김", None), ("비상정지", None)):
        r = S.에피소드(판정기(6), 시작[6], tuple(a + b for a, b in zip(M.끝위치(M.기본환경3(6), 시작[6]), (0.1, 0.1, 0.0))),
                     주기수=300, 고장들=(S.고장(종류, 40, 300),), 씨앗=7)
        잡음 = [x for x in r["결과들"] if isinstance(x, 센서고장)]
        잡았나 = True if 기대 is None else bool(잡음) and 잡음[0].항목 in 기대
        검사(f"단일 고장 '{종류}' (6축): 위반 {r['위반']} · 첫 잡음 {잡음[0].항목 if 잡음 else '-'}", not r["위반"] and 잡았나)
    # 이중 고장: 엔코더 공통 고착 + 타코 고착 — 세 번째 위치원(명령 적분)이 잡는다
    나쁨, 잡음수 = {}, 0
    for n in (6, 7, "직동"):
        for 씨앗 in range(4):
            a = 30 + 15 * 씨앗
            p = M.끝위치(팔(n), 시작[n])
            r = S.에피소드(판정기(n), 시작[n], (p[0] + 0.12, p[1] - 0.1, p[2]), 주기수=300,
                         고장들=(S.고장("공통고착", a, 300), S.고장("타코고착", a, 300)), 씨앗=씨앗)
            for k, c in r["위반"].items():
                나쁨[k] = 나쁨.get(k, 0) + c
            잡음 = [x for x in r["결과들"] if isinstance(x, 센서고장)]
            잡음수 += bool(잡음) and 잡음[0].항목 in ("명령적분", "적분")
    검사(f"이중 고장 (엔코더 공통 고착 + 타코 고착, 6·7축·직동 팔 12 에피소드): 위반 {나쁨} · 잡음 {잡음수}/12", not 나쁨 and 잡음수 == 12)
    # 삼중 고장: 엔코더 공통 고착 + 타코 고착 + 관절 미끄러짐 (명령과 무관하게 처짐)
    # → 엔코더·타코·명령 적분 세 위치원이 모두 '멈춰 있음'에 동의하지만 틀렸다. 넷째 위치원인 끝점 추적기만 진실을 본다.
    # 추적기가 있으면 10 주기 안에 '센서고장 끝' 으로 잡아야 한다. 없으면 늦거나 못 잡는다 (추적기가 왜 필요한지 보여 줌).
    빠름, 늦음, 나쁨 = [], [], 0
    for n in (6, 7, "직동"):
        고장들 = (S.고장("공통고착", 60, 140), S.고장("타코고착", 60, 140), S.고장("미끄러짐", 60, 140))
        p = M.끝위치(팔(n), 시작[n])
        for 추적 in (True, False):
            r = S.에피소드(판정기(n), 시작[n], p, 주기수=200, 고장들=고장들, 씨앗=3, 추적기=추적)
            첫 = next(((k, getattr(x, "항목", "")) for k, x in enumerate(r["결과들"])
                      if x is not None and not isinstance(x, 안전명령)), None)
            if 추적:
                빠름.append(첫 is not None and 첫[1] == "끝" and 첫[0] - 60 <= 10)
                나쁨 += sum(r["위반"].values())
            else:
                늦음.append(첫[0] - 60 if 첫 else None)
    검사(f"삼중 고장 (엔코더 공통 고착 + 타코 고착 + 관절 미끄러짐, 6·7축·직동): 끝점 추적기가 10 주기 안에 잡음 {sum(빠름)}/3 · "
         f"위반 {나쁨} · 추적기 없을 때 잡기까지 주기 {늦음}", all(빠름) and not 나쁨)


# 6. 관계식·환경 거부
def 관계식():
    env = M.기본환경3(7)
    검사("7축 립(2.81)으로는 평면 기본 끝허용(0.004)이 모자라 거부 — 립에 맞춘 값은 통과",
         bool(T.조합3(T.끝비례제어3, 환경=env, 끝허용=0.004).조합문제)
         and not T.조합3(T.끝비례제어3, 환경=env, 끝허용=T.끝허용_기본(env)).조합문제)
    나쁜 = (env._replace(L=tuple(x * 2 for x in env.L)), env._replace(축=((1.0, 1.0, 0.0),) + env.축[1:]),
          env._replace(종류=(2,) + env.종류[1:]),
          env._replace(작업하한=(0.0, 0.0)), env._replace(제동가속=99.0), M2.기본환경2(3))
    검사("환경 거부: 링크 길이 위조 · 단위가 아닌 축 · 관절 종류 2 · 작업 공간 2좌표 · 제동가속 > 최대가속 · 평면 환경",
         all(T.조합3(T.끝비례제어3, 환경=e, 끝허용=0.01).조합문제 for e in 나쁜))
    검사("금지 영역 타입: 공간 틀에 평면 원은 거부, 구는 받음",
         bool(T.조합3(T.끝비례제어3, 금지원=(M2.원(0.3, 0.0, 0.05),)).조합문제)
         and not T.조합3(T.끝비례제어3, 금지원=(M.구(0.3, 0.0, 0.2, 0.05),)).조합문제)
    d = 판정기(6)
    d.일괄판정([__import__("틀").사건("원점", (시작[6], (0.0,) * 6, 0.0))])
    r = d.판정(S.측정2(0.0, 시작[6], 시작[6], 0.0, (0.0,) * 6, (0.0,) * 6), (0.4, 0.0))
    검사("목표는 (x, y, z) — 두 좌표 목표는 목표거부", type(r).__name__ == "목표거부")
    r = d.판정(S.측정2(0.0, 시작[6], 시작[6], 0.0, (0.0,) * 6, (0.0,) * 6, (0.4, 0.0)), (0.4, 0.0, 0.1))
    검사("끝점 추적기도 3 좌표 — 두 좌표는 센서거부", type(r).__name__ == "센서거부")
    검사("패턴 명세 (끝비례제어3 · 접촉감속3) 지킴", all(not __import__("틀").명세확인(P) for P in (T.끝비례제어3, T.접촉감속3)))


# 명세경계(): 판정 계산의 작은 갈래를 하나씩 겨누는 시험 (변이 시험이 '살아남은' 곳에서 찾아 넣음)
#   (가) 환경검사: 조건 하나만 어긴 환경은 거부, 경계 값(관절 1·8개, 표면변동 0, 강성 0.5 …)은 받음
#   (나) 상자구거리·참힘: 손으로 계산한 값과 같음
#   (다) 3 좌표 목표는 받는다 (차원 = 3)
#   (라) 기록해 둔 황금(Rust 와 맞춘 값): 결정 800 개와 면·구 술어의 문턱 바로 위·아래 — 파이썬이 지금도 같은 값을 내는가
def 명세경계():
    b = M.기본환경3(6)
    검 = M.환경검사

    # 관절 n 개짜리 단순한 팔 (z 축 회전, 링크 0.1)
    def 팔n(n, **고침):
        e = M.환경만들기((2,) * n, ((0.1, 0.0, 0.0),) * n, **{k: getattr(b, k) for k in M.환경3._fields
                                                           if k not in ("축", "종류", "링크", "L", "관절하한", "관절상한")},
                       관절하한=(-1.0,) * n, 관절상한=(1.0,) * n)
        return e._replace(**고침)
    받음 = [팔n(1), 팔n(8), b._replace(강성=0.5), b._replace(최대힘=0.5), b._replace(최대관절속도=0.5),
          b._replace(최대끝속도=0.5), b._replace(주기=0.5), b._replace(추종오차=0.0), b._replace(추종오차=0.05),
          b._replace(표면변동=0.0), b._replace(표면변동=0.1), b._replace(제동가속=0.5),
          b._replace(제동가속=b.최대가속), M.환경만들기(((0.6, 0.8, 0.0),) + b.축[1:], b.링크, **{k: getattr(b, k)
                                                   for k in M.환경3._fields if k not in ("축", "종류", "링크", "L")})]
    무한 = float("inf")
    거부 = [팔n(9), b._replace(축=()), b._replace(종류=b.종류[:-1]), b._replace(링크=b.링크[:-1]), b._replace(L=b.L[:-1]),
          b._replace(관절하한=b.관절하한[:-1]), b._replace(관절상한=b.관절상한[:-1]),
          b._replace(종류=(True,) + b.종류[1:]), b._replace(종류=(2,) + b.종류[1:]),
          b._replace(축=([0.0, 0.0, 1.0],) + b.축[1:]), b._replace(축=((0.0, 1.0),) + b.축[1:]),
          b._replace(축=((float("nan"), 0.0, 1.0),) + b.축[1:]), b._replace(축=((1.0 + 6e-13, 0.0, 0.0),) + b.축[1:]),
          b._replace(링크=((0.0, 0.12),) + b.링크[1:]), b._replace(링크=((float("nan"), 0.0, 0.12),) + b.링크[1:]),
          b._replace(L=(b.L[0] + 0.01,) + b.L[1:]), 팔n(3)._replace(링크=((0.0, 0.0, 0.0),) * 3, L=(0.0,) * 3),
          b._replace(주기=무한), b._replace(강성=0.0), b._replace(최대힘=-1.0), b._replace(최대힘=0.0), b._replace(주기=0.0),
          b._replace(최대관절속도=0.0), b._replace(최대끝속도=0.0), b._replace(추종오차=-1e-9), b._replace(추종오차=0.0501),
          b._replace(표면변동=-1e-9), b._replace(표면변동=0.11), b._replace(제동가속=0.0), b._replace(제동가속=b.최대가속 + 1),
          b._replace(관절하한=(float("nan"),) + b.관절하한[1:]), b._replace(관절상한=(float("nan"),) + b.관절상한[1:]),
          b._replace(관절하한=(2.6,) + b.관절하한[1:]), b._replace(관절하한=(3.0,) + b.관절하한[1:]),
          b._replace(작업하한=(0.75,) + b.작업하한[1:]), b._replace(작업하한=(float("nan"),) + b.작업하한[1:]),
          b._replace(작업상한=(float("nan"),) + b.작업상한[1:]), b._replace(작업하한=b.작업하한[:2]),
          b._replace(표면높이=float("nan")), M2.기본환경2(3)]
    틀림받음 = [i for i, e in enumerate(받음) if not 검(e)]
    틀림거부 = [i for i, e in enumerate(거부) if 검(e)]
    검사(f"환경검사 경계: 맞는 경계 환경 {len(받음)}개 모두 받음 (어긋남 {틀림받음}) · 조건 하나만 어긴 환경 {len(거부)}개 모두 거부 "
         f"(어긋남 {틀림거부})", not 틀림받음 and not 틀림거부)

    # (나) 상자구거리 — 상자가 중심을 품은 좌표는 0, 아니면 가까운 면까지
    상 = M.경로상자(b, 시작[6], (0.0,) * 6, 0.0, 1.0)
    cx, cy, cz = (상.x아래 + 상.x위) / 2, (상.y아래 + 상.y위) / 2, (상.z아래 + 상.z위) / 2
    값 = [M.상자구거리(상, M.구(cx, cy, cz, 0.1)),
         M.상자구거리(상, M.구(상.x위 + 0.03, cy, cz, 0.1)),
         M.상자구거리(상, M.구(상.x아래 - 0.03, 상.y위 + 0.04, cz, 0.1)),
         M.상자구거리(상, M.구(cx, cy, 상.z아래 - 0.05, 0.1))]
    기대 = [0.0, 0.03, 0.05, 0.05]
    # 참힘: 표면 아래로 1cm 들어가면 강성 × 0.01, 위면 0
    p = M.끝위치(b, 시작[6])
    힘 = (M.참힘(b, 시작[6], p[2] + 0.01), M.참힘(b, 시작[6], p[2] - 0.01))
    검사(f"상자구거리·참힘 손 계산과 같음: 거리 {[round(x, 12) for x in 값]} · 힘 {힘}",
         all(abs(x - y) < 1e-9 for x, y in zip(값, 기대)) and abs(힘[0] - b.강성 * 0.01) < 1e-9 and 힘[1] == 0.0)

    # (나-2) 멈춘 속도(v = 0) 와 직동만 움직이는 속도 — 기울기·휨이 0 이 되는 갈래
    #   v = 0 이면 '멀어짐' 을 인증할 수 없다: 불확실 상자가 면·구에 걸치면 거짓
    #   직동 관절만 움직이면 휨 H = 0 — 멀어지는 쪽이면 참 (나눗셈 없이)
    q0 = 시작[6]
    p0 = M.끝위치(b, q0)
    영 = (0.0,) * 6
    멈춤면 = M.면가능(b, q0, 영, 0.0, 1.0, 0, True, p0[0] - 1e-5)
    멈춤구 = M.구가능(b, q0, 영, 0.0, 1.0, M.구(p0[0] + 0.02, p0[1], p0[2], 0.02 + 1e-5))
    직 = M.직동팔()
    qz = 시작["직동"]
    pz = M.끝위치(직, qz)
    # 직동 관절 1 만 움직이는 속도와 그 끝 방향
    vz = (0.0, 0.3, 0.0, 0.0, 0.0, 0.0)
    gx, gy, gz, Hz = M.기울기(직, qz, vz)
    gn = math.sqrt(gx * gx + gy * gy + gz * gz)
    # 끝이 가는 반대쪽 2cm 에 반지름 1.9cm 구 → 멀어지는 중, 상자는 걸침
    뒤구 = M.구(pz[0] - 0.02 * gx / gn, pz[1] - 0.02 * gy / gn, pz[2] - 0.02 * gz / gn, 0.0199)
    직동구 = M.구가능(직, qz, vz, 0.0, 1.0, 뒤구)
    검사(f"멈춘 속도는 걸친 면·구에서 거짓 ({멈춤면}, {멈춤구}) · 직동만 움직이면 휨 0 ({Hz}) 이고 멀어지는 구에서 참 ({직동구})",
         not 멈춤면 and not 멈춤구 and Hz == 0.0 and 직동구)

    # (다) 3 좌표 목표는 받음 — 원점 뒤 첫 두 패킷이 안전명령
    d = 판정기(6)
    d.일괄판정([__import__("틀").사건("원점", (시작[6], (0.0,) * 6, 0.0))])
    r1 = d.판정(S.측정2(0.0, 시작[6], 시작[6], 0.0, (0.0,) * 6, (0.0,) * 6, None, 0), p)
    r2 = d.판정(S.측정2(0.01, 시작[6], 시작[6], 0.0, (0.0,) * 6, tuple(d.출력[1]) if d.출력 and d.출력[0] == "속도" else (0.0,) * 6,
                       None, d.출력[2] if d.출력 and d.출력[0] == "속도" else 0), p)
    검사(f"3 좌표 목표는 받음 (차원 {M.차원}): {type(r1).__name__} · {type(r2).__name__}",
         M.차원 == 3 and type(r1).__name__ == "안전명령" and type(r2).__name__ == "안전명령")

    # (라) 황금 — Rust 와 맞춘 기록값 (로봇/실시간/tests). 파이썬 명세가 지금도 같은 값을 내는가
    폴더 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "로봇", "실시간", "tests")

    # 환경 배열 → 환경3 (커널3 배열 순서의 반대)
    def 환경(a):
        n = (len(a) - 16) // 10
        종류 = tuple(int(x) for x in a[16:16 + n])
        축 = tuple(tuple(a[16 + n + 3 * j:16 + n + 3 * j + 3]) for j in range(n))
        링크 = tuple(tuple(a[16 + 4 * n + 3 * j:16 + 4 * n + 3 * j + 3]) for j in range(n))
        return M.환경3(주기=a[0], 표면높이=a[1], 강성=a[2], 최대힘=a[3], 최대관절속도=a[4], 최대끝속도=a[5],
                     작업하한=tuple(a[6:9]), 작업상한=tuple(a[9:12]), 추종오차=a[12], 표면변동=a[13], 최대가속=a[14], 제동가속=a[15],
                     종류=종류, 축=축, 링크=링크, L=tuple(a[16 + 7 * n:16 + 8 * n]), 관절하한=tuple(a[16 + 8 * n:16 + 9 * n]),
                     관절상한=tuple(a[16 + 9 * n:16 + 10 * n]))
    다름 = 0
    입 = open(os.path.join(폴더, "황금_공간결정_입력.txt")).read().split("\n")
    기 = open(os.path.join(폴더, "황금_공간결정_기대.txt")).read().split("\n")
    for 줄, w in zip(입, 기):
        if not 줄:
            continue
        v = [float(x) for x in 줄.split()]
        k = int(v[0])
        e = 환경(v[1:1 + k])
        n = len(e.L)
        o = 1 + k
        q, vp, cmd = tuple(v[o:o + n]), tuple(v[o + n:o + 2 * n]), tuple(v[o + 2 * n:o + 3 * n])
        δ, ns = v[o + 3 * n], int(v[o + 3 * n + 1])
        구들 = tuple(M.구(*v[o + 3 * n + 2 + 4 * j:o + 3 * n + 6 + 4 * j]) for j in range(ns))
        s_, v_, 표, _ = M.결정(e, q, vp, cmd, δ, 구들)
        ws = w.split()
        if [s_, *v_] != [float(x) for x in ws[:-1]] or "".join("1" if x else "0" for x in 표) != ws[-1]:
            다름 += 1
    술다름 = 0
    for 줄 in open(os.path.join(폴더, "황금_공간술어.txt")).read().split("\n"):
        if not 줄:
            continue
        v = [float(x) for x in 줄.split()[:-1]]
        k = int(v[0])
        e = 환경(v[1:1 + k])
        n = len(e.L)
        o = 1 + k
        q, vv, δ, σ, 종 = tuple(v[o:o + n]), tuple(v[o + n:o + 2 * n]), v[o + 2 * n], v[o + 2 * n + 1], v[o + 2 * n + 2]
        m = v[o + 2 * n + 3:o + 2 * n + 7]
        got = M.구가능(e, q, vv, δ, σ, M.구(*m)) if 종 == 1 else M.면가능(e, q, vv, δ, σ, int(m[0]), m[1] == 1.0, m[2])
        술다름 += got != (줄.split()[-1] == "1")
    검사(f"기록 황금 (Rust 와 맞춘 값): 결정 800 개 다름 {다름} · 면·구 술어 문턱 위·아래 다름 {술다름}", 다름 == 0 and 술다름 == 0)


# 7. C 커널3 정적 분석 (커널 검증과 같은 경고 플래그·-fanalyzer·clang-tidy)
def 정적분석():
    import shutil
    import subprocess
    import tempfile
    from 로봇_커널검증 import 경고플래그, 티디검사
    소스 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "로봇", "커널", "안전커널3.c")
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["gcc", *경고플래그, "-O2", "-fanalyzer", "-c", 소스, "-o", os.path.join(d, "a.o")],
                           capture_output=True, text=True)
    gcc경고 = r.stderr.count("warning:") + r.stderr.count("error:")
    티디 = None
    if shutil.which("clang-tidy"):
        r2 = subprocess.run(["clang-tidy", 소스, f"-checks={티디검사}", "--", "-std=c11"], capture_output=True, text=True)
        티디 = [x for x in (r2.stdout + r2.stderr).splitlines() if "warning:" in x and "안전커널3.c" in x]
    검사(f"C 커널3 정적 분석: gcc -fanalyzer 경고 {gcc경고}, clang-tidy 경고 {'없음(도구 없음)' if 티디 is None else len(티디)}"
         + ("" if not 티디 else f" 예 {티디[:2]}"), r.returncode == 0 and gcc경고 == 0 and not 티디)


# 직접 실행하면
if __name__ == "__main__":
    # --빠른 이면 가장 많이 잡는 비트 동일을 먼저
    if "--빠른" in sys.argv:
        비트동일()
    명세경계()
    상한()
    평면()
    if "--빠른" not in sys.argv:
        비트동일()
    제동귀납()
    # --빠른: 변이 시험용 (닫힌 고리·정적 분석은 길어서 빼고, 기록도 남기지 않는다)
    if "--빠른" in sys.argv:
        관계식()
        통과 = sum(ok for _, ok in 결과)
        raise SystemExit(0 if 통과 == len(결과) else 1)
    닫힌고리()
    관계식()
    정적분석()
    통과 = sum(ok for _, ok in 결과)
    저장소.기록("로봇공간검증", [(f"공간.{i:02d}", {"이름": 이름, "통과": ok}) for i, (이름, ok) in enumerate(결과)]
              + [("요약", {"통과": 통과 == len(결과), "시험": len(결과)})])
    print(f"\n{통과}/{len(결과)} 통과")
    raise SystemExit(0 if 통과 == len(결과) else 1)
