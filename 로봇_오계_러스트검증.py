# [초보 안내] 5계 안전 판단의 세 구현 — 파이썬 명세(모델5) · C 커널5 · Rust(로봇/실시간5) — 이 같은 판단을 내리는지 확인한다.
#   1. 황금 파일: 파이썬 명세로 만든 문제와 답(가능표·결정)을 로봇/실시간5/tests/golden5.txt 에 쓴다 (--황금 일 때만 다시 씀)
#   2. cargo test (단위 시험 + 황금 파일 비교) · clippy 경고 0
#   3. 세 채널 대조: 무작위 상태(6·7축·직동, 금지구)에서 가능표·결정이 셋 다 같은가
#   4. 변이 시험(cargo-mutants): --변이 일 때만 (시간이 걸림, 결과는 판정.db 로봇오계러스트변이)
# 출처: [S32] cargo-mutants, [S33] clippy, [S57]–[S59] — 출처.md
"""로봇_오계_러스트검증 — 5계 판단: 파이썬 ≡ C ≡ Rust"""
import json
import os
import random
import subprocess
import sys
import time

여기 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 여기)

from 보안 import 저장소  # noqa: E402
from 로봇.공간 import 모델3 as M3  # noqa: E402
from 로봇.커널 import 커널5  # noqa: E402
from 로봇.오계 import 구동5  # noqa: E402
from 로봇.오계 import 모델5 as M5  # noqa: E402

크레이트 = os.path.join(여기, "로봇", "실시간5")
황금 = os.path.join(크레이트, "tests", "golden5.txt")
결과 = []


def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


def 실행(명령, cwd=크레이트, **kw):
    return subprocess.run(명령, cwd=cwd, capture_output=True, text=True, **kw)


def _임의계획(rng, e, 길이):
    """율제한을 지키는 무작위 v_ref 표본 (test_로봇_오계 와 같은 규칙)"""
    n = len(e.L)
    v = [tuple(0.0 for _ in range(n))]
    for _ in range(길이):
        목표 = tuple(rng.uniform(-1.0, 1.0) for _ in range(n))
        v.append(M5.율제한(e, v[-1], 목표))
    return v


def 문제들(씨앗, 개수):
    """(env, q, 역사, v 또는 명령, 여유, 구들) 무작위 문제"""
    rng = random.Random(씨앗)
    envs = [M5.기본환경5(6), M5.기본환경5(7), M5.환경만들기5(M3.직동팔())]
    for k in range(개수):
        e = envs[k % 3]
        n = len(e.L)
        v = _임의계획(rng, e, rng.randint(3, 14))
        q = tuple(rng.uniform(-1.2, 1.2) if e.종류[i] == M3.회전 else rng.uniform(e.관절하한[i], e.관절상한[i]) for i in range(n))
        구들 = (M3.구(rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(0, .8), rng.uniform(0.05, 0.15)),) if k % 2 == 0 else ()
        명 = tuple(rng.uniform(-1, 1) for _ in range(n))
        yield e, q, v[:-1], v[-1], 명, 0.002, 구들


def 경계문제들(씨앗, 개수):
    """판단이 갈리는 문제: 작업 자세 근처 · 끝 가까운 금지구 · 낮은 힘률·끝저크 한계 · 표면 가까이 — 황금 파일과 대조에 섞는다"""
    rng = random.Random(씨앗)
    시작 = (0.0, -0.4, 0.9, 0.3, 0.2, 0.1)
    envs = [M5.기본환경5(6), M5.기본환경5(6, 최대끝저크=150.0), M5.기본환경5(6, 최대힘률=20.0), M5.기본환경5(7)]
    for k in range(개수):
        e = envs[k % len(envs)]
        n = len(e.L)
        기준 = 시작 if n == 6 else (0.0, 1.7, 0.0, -1.0, 0.0, 1.3, 0.0)
        q = tuple(x + rng.uniform(-0.25, 0.25) for x in 기준)
        if k % 5 == 2:                                     # 표면 가까이: 끝 높이를 표면 근처로 당긴다
            q = q[:2] + (q[2] + rng.uniform(0.3, 0.8),) + q[3:]
        v = _임의계획(rng, e, rng.randint(3, 10))
        v = [tuple(x * rng.uniform(0.1, 0.6) for x in r) for r in v]
        v = [v[0]] + [M5.율제한(e, a, b) for a, b in zip(v, v[1:])]
        p = M5.끝위치(e, q)
        구들 = (M3.구(p[0] + rng.uniform(-0.1, 0.1), p[1] + rng.uniform(-0.1, 0.1), p[2] + rng.uniform(-0.1, 0.1),
                    rng.uniform(0.01, 0.05)),) if k % 3 == 0 else ()
        if k % 7 == 3:                                     # 이미 금지구 안쪽 (지금 거리 < 반지름) — '더 나빠지지 않기' 갈래
            구들 = (M3.구(p[0] + 0.01, p[1], p[2], 0.05),)
        명 = tuple(rng.uniform(-1.5, 1.5) for _ in range(n))
        yield e, q, v[:-1], v[-1], 명, 0.002, 구들


def 진단(e, q, 역사, v, 여유, 구들):
    """파이썬 명세의 진단 수치 27 개 (rt_check5::DIAG 와 같은 순서·같은 뜻)"""
    import math
    import numpy as np
    표, d = M5.가능표(e, q, 역사, v, 여유, 구들, 자세히=True)
    n = len(e.L)
    L, τ, Φ, ρ, 중심, dd, V = d["칸"], d["τ"], d["Φ"], d["ρ"], d["중심"], d["d"], d["V"]
    C = d["C"]
    ω = np.abs(dd[1]) + sum(np.abs(dd[m]) * τ ** (m - 1) / math.factorial(m - 1) for m in range(2, 5)) + (C * τ ** 4 / 24.0)[None, :]
    ωr = M5._회전반경(e, ω)
    mg = 여유 + 2.0 * e.추종오차
    Qp = np.asarray(q)[None, :] + dd[0]
    lo, hi = np.asarray(e.관절하한), np.asarray(e.관절상한)
    jmin = float(min(np.min((Qp - Φ - mg) - lo), np.min(hi - (Qp + Φ + mg))))
    wmin = float(min(min(np.min((중심[:, k] - ρ) - e.작업하한[k]), np.min(e.작업상한[k] - (중심[:, k] + ρ))) for k in range(3)))
    fl = e.표면높이 + e.표면변동 - e.최대힘 / e.강성
    fmin = float(np.min((중심[:, 2] - ρ) - fl))
    c0 = np.asarray(M5.끝위치들(e, [q])[0])
    ρ0 = M5.립(e) * mg
    smin = math.inf
    for c in 구들:
        cc = np.asarray((c.x, c.y, c.z))
        d0 = float(np.linalg.norm(c0 - cc)) - ρ0
        smin = min(smin, float(np.min(np.linalg.norm(중심 - cc, axis=1) - ρ - min(c.반지름, d0))))
    닿음 = (중심[:, 2] - ρ) < e.표면높이 + e.표면변동
    rmax = float(np.max(e.강성 * ωr[닿음])) if np.any(닿음) else 0.0
    K = M5.역사길이(e)
    vmax = np.max(np.abs(V), axis=0)
    지난max = np.max(np.abs(V[:K + 1]), axis=0)
    T = M5._필터(e)
    지난기울기 = np.max(np.abs(np.diff(V[:K + 1], axis=0)), axis=0) / e.주기
    지난끝 = M5.끝미분상한(e, [[지난max[i]] + list(구동5.미분상한(float(지난기울기[i]), T)) for i in range(n)])
    기울기 = np.max(np.abs(np.diff(V, axis=0)), axis=0) / e.주기
    return 표, [L, d["점"], float(Φ.max()), float(ρ.max()), *map(float, 중심.sum(axis=0)), float(ωr.max()), *map(float, d["끝미분"]),
               float(지난끝[2]), M5.립(e), M5.끝속도상한(e, tuple(vmax)), M5.끝속도상한(e, tuple(지난max)), float(np.abs(dd[0]).sum()),
               jmin, wmin, fmin, smin, rmax, *map(float, c0), float(기울기.max()),
               float(np.abs(dd[2]).max()), float(np.abs(dd[3]).max()), float(np.abs(dd[4]).max()),
               float(np.sum(lo - (np.asarray(q) - mg))), float(np.sum((np.asarray(q) + mg) - hi)),
               float(sum(e.작업하한[k] - (c0[k] - ρ0) for k in range(3))), float(sum((c0[k] + ρ0) - e.작업상한[k] for k in range(3))),
               float(fl - (c0[2] - ρ0)),
               float(sum(min(c.반지름, float(np.linalg.norm(c0 - np.asarray((c.x, c.y, c.z)))) - ρ0) for c in 구들))]


def 최대기울기문제들(씨앗, 개수):
    """명령 속도를 한 주기마다 ±a·h 로 끝까지 흔든 계획 — 칸 수 L 이 8·16 까지 올라가는 경우"""
    rng = random.Random(씨앗)
    시작 = (0.0, -0.4, 0.9, 0.3, 0.2, 0.1)
    for k in range(개수):
        e = M5.기본환경5(6)
        n = 6
        a = e.최대가속 * e.주기
        v = [tuple(0.0 for _ in range(n))]
        for i in range(rng.randint(3, 8)):
            부호 = 1.0 if i % 2 == 0 else -1.0
            v.append(tuple(max(-0.3, min(0.3, x + 부호 * a * (1.0 if j % 2 == 0 else -1.0))) for j, x in enumerate(v[-1])))
        q = tuple(x + rng.uniform(-0.1, 0.1) for x in 시작)
        yield e, q, v[:-1], v[-1], tuple(rng.uniform(-1, 1) for _ in range(n)), 0.002, ()


def 앞길문제들(씨앗, 개수):
    """움직이는 길 '앞쪽' 에 걸리는 것: 끝이 가는 방향에 금지구 · 관절 한계 바로 앞 · 지금 이미 한계 밖 · 표면에 빠르게 닿음
    — 첫 점은 괜찮고 뒤 점에서 걸리는 경우 (이분법의 '일찍 멈추기' 와 끝까지 계산이 갈리는 곳)"""
    import numpy as np
    rng = random.Random(씨앗)
    시작 = (0.0, -0.4, 0.9, 0.3, 0.2, 0.1)
    for k in range(개수):
        e = M5.기본환경5(6, 최대힘률=50.0) if k % 4 == 3 else M5.기본환경5(6)
        n = 6
        q = list(x + rng.uniform(-0.1, 0.1) for x in 시작)
        v상 = tuple(rng.uniform(-0.6, 0.6) for _ in range(n))
        역사 = [tuple(x * min(1.0, (i + 1) * 0.15) for x in v상) for i in range(12)]
        역사 = [역사[0]] + [M5.율제한(e, a, b) for a, b in zip(역사, 역사[1:])]
        v1 = 역사[-1]
        구들 = ()
        if k % 4 == 0:                                       # 끝이 가는 방향으로 0.02 m 앞에 반지름 0.01 금지구
            p0 = np.asarray(M5.끝위치(e, tuple(q)))
            p1 = np.asarray(M5.끝위치(e, tuple(a + 0.05 * b for a, b in zip(q, v1))))
            d = (p1 - p0) / (np.linalg.norm(p1 - p0) + 1e-12)
            c = p0 + d * rng.uniform(0.02, 0.06)
            구들 = (M3.구(*map(float, c), 0.01),)
        elif k % 4 == 1:                                     # 관절 0 이 한계 바로 앞에서 한계 쪽으로
            q[0] = e.관절상한[0] - rng.uniform(0.003, 0.02)
            v1 = (abs(v1[0]) + 0.2,) + tuple(v1[1:])
            역사 = 역사[:-1] + [M5.율제한(e, 역사[-2], v1)]
            v1 = 역사[-1]
        elif k % 4 == 2:                                     # 지금 이미 관절 한계 밖 (더 나빠지지 않기) — 아래·위 번갈아
            q[1] = e.관절상한[1] + 0.01 if (k // 4) % 2 else e.관절하한[1] - 0.01
        else:                                                # 표면 가까이에서 아래로 (힘률)
            q[2] = q[2] + 0.6
        yield e, tuple(q), 역사[:-1], 역사[-1], tuple(rng.uniform(-1.5, 1.5) for _ in range(n)), 0.002, 구들


def 줄(모드, e, q, 역사, v, 여유, 구들, 끝값):
    """Rust 프로그램이 읽는 한 줄"""
    ea = 커널5.환경배열(e)
    n = len(e.L)
    수 = [n, len(ea), *ea, *q, len(역사), *[x for r in 역사 for x in r], *v, 여유, len(구들),
         *[x for c in 구들 for x in (c.x, c.y, c.z, c.반지름)], 끝값]
    return 모드 + " " + " ".join(repr(float(x)) for x in 수)


def 황금만들기(개수=60):
    """파이썬 명세의 답을 황금 파일로 (줄: 문제 ␉ 기대 답)"""
    os.makedirs(os.path.dirname(황금), exist_ok=True)
    with open(황금, "w") as f:
        f.write("# 파이썬 모델5 로 만든 황금 답 — python 로봇_오계_러스트검증.py --황금 으로 다시 만든다\n")
        import itertools
        for e, q, 역사, v, 명, 여유, 구들 in itertools.chain(문제들(101, 개수 // 3), 경계문제들(303, 개수), 최대기울기문제들(505, 8), 앞길문제들(606, 32)):
            표, 진 = 진단(e, q, 역사, v, 여유, 구들)
            f.write(줄("T", e, q, 역사, v, 여유, 구들, 0.0) + "\t" + " ".join("1" if x else "0" for x in 표) + " "
                    + " ".join(repr(float(x)) for x in 진) + "\n")
            # 허용(tol) 이 있는 가능표: 기대 가능표는 C 커널5 (같은 허용) 가 낸 것 — 경계 가까운 상태에서 허용 덕에 참이 되는 칸이 생긴다
            tol = 2e-3
            c표 = 커널5.가능표(e, q, 역사, v, 여유, 구들, tol)[0]
            f.write(줄("T", e, q, 역사, v, 여유, 구들, tol) + "\t" + " ".join("1" if x else "0" for x in c표) + " "
                    + " ".join(repr(float(x)) for x in 진) + "\n")
            s, vv, 표d, ok = M5.결정(e, q, 역사, 명, 여유, 구들)
            f.write(줄("D", e, q, 역사, 명, 여유, 구들, 10) + "\t" + f"{int(ok)} {s!r} " + " ".join("1" if x else "0" for x in 표d) + "\n")


class 러스트:
    """빌드한 Rust 프로그램을 한 번 띄워 놓고 줄마다 묻는다"""

    def __init__(self):
        exe = os.path.join(크레이트, "target", "release", "rt_check5")
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def 묻기(self, 한줄):
        self.p.stdin.write(한줄 + "\n")
        self.p.stdin.flush()
        return self.p.stdout.readline().split()

    def 닫기(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)


def 대조(개수=180):
    """세 채널(파이썬 · C · Rust)의 가능표·결정이 같은가"""
    r = 러스트()
    표다름 = 결다름 = 0
    시간 = {"Python": 0.0, "C": 0.0, "Rust": 0.0}
    import itertools
    for e, q, 역사, v, 명, 여유, 구들 in itertools.chain(문제들(202, 개수 // 2), 경계문제들(404, 개수 - 개수 // 2), 앞길문제들(707, 40)):
        a = tuple(bool(x) for x in M5.가능표(e, q, 역사, v, 여유, 구들))
        b = 커널5.가능표(e, q, 역사, v, 여유, 구들, 0.0)[0]
        c = tuple(x == "1" for x in r.묻기(줄("T", e, q, 역사, v, 여유, 구들, 0.0))[:8])
        표다름 += not (a == b == c)
        t0 = time.perf_counter()
        s, _, _, ok = M5.결정(e, q, 역사, 명, 여유, 구들)
        t1 = time.perf_counter()
        cc = 커널5.결정(e, q, 역사, 명, 여유, 구들)
        t2 = time.perf_counter()
        rr = r.묻기(줄("D", e, q, 역사, 명, 여유, 구들, 10))
        t3 = time.perf_counter()
        시간["Python"] += t1 - t0
        시간["C"] += t2 - t1
        시간["Rust"] += t3 - t2
        결다름 += not ((ok, s) == (bool(cc[3]), cc[0]) == (rr[0] == "1", float(rr[1])))
    r.닫기()
    평균 = {k: round(v / 개수 * 1000, 2) for k, v in 시간.items()}
    검사(f"세 채널 대조: 무작위 {개수} 상태(6·7축·직동, 금지구)에서 가능표가 다른 경우 {표다름} · 결정(s·인증)이 다른 경우 {결다름} "
         f"(결정 평균 ms {평균})", 표다름 == 0 and 결다름 == 0)
    return {"상태": 개수, "표다름": 표다름, "결정다름": 결다름, "결정ms": 평균}


# 검토한 등가 변이: (줄 번호를 뺀 이름 조각) → 왜 살아남아도 되는지 — 결과가 같거나(대수적으로) 도달할 수 없는 입력에서만 갈린다
등가변이 = {
    "replace >= with > in hatint": "",
    "replace > with >= in hatint": "u = h 에서 두 식(짝수 항만 / 원래 식)이 같은 값 — 경계 동점",
    "replace > with >= in Plan::pk": "ja = S − 1 이면 S − 1 로 바꿔도 같음 (자르기 동점)",
    "replace - with / in Plan::pk": "직접 더하는 창이 한 칸 아래로 옮겨도 남는 칸(4 칸 중 1 칸 여유)이 꼬리를 덮음 — 값 같음, 셈만 다름",
    "replace != with == in Plan::ma3": "부분집합 A 대신 여집합을 고르면 같은 8 항을 다른 순서로 더함 (부호도 같음) — 대수적으로 같음",
    "replace < with <= in cells": "L = 64 에서 한 번 더 쪼개려면 기울기가 1.6e7 rad/s² 넘어야 — 율제한(최대가속) 때문에 도달 불가",
    "replace > with >= in cells": "나머지가 정확히 1e−7 인 동점",
}


# 줄 글자로 고르는 등가 (줄 번호는 고칠 때마다 바뀌므로): (줄에 든 조각, 이름에 든 조각) → 근거
줄등가 = {
    ("+ 1e-12", "replace + with -"): "'+ 1e−12' 의 부호 — 1e−12 만큼의 동점 여유 (판단은 1e−12 안쪽에서만 갈림)",
    ("keep - 1e-12", "replace - with +"): "위와 같음 (금지구 거리의 1e−12 동점 여유)",
    ("if near < 0.0 {", "with <="): "표면까지 남은 높이가 정확히 0 인 동점",
    ("if near < -tol &&", "with <="): "남은 높이가 정확히 −허용 인 동점",
    ("if early && !(okv && oke) {", "replace && with ||"): "early 갈래의 '둘 다 참' 조건 — 바꾸면 덜 일찍 멈출 뿐 '모두 참인가' 결과는 같음 (속도만)",
    ("if early && !(okj && okw && okf && oks && okr) {", "replace && with ||", 25):
        "괄호 안(제약끼리)의 && — 바꾸면 덜 일찍 멈출 뿐 거짓이 된 칸은 그대로라 '모두 참인가' 결과는 같음 (속도만). "
        "바깥 'early &&' (칸 18) 는 해당 없음",
    ("if near < -tol &&", "delete -"): "허용(tol) 갈래의 부호 — Rust 채널의 결정은 언제나 허용 0 (−0 = +0) 으로 판단한다. 허용이 있는 가능표는 시험용 CLI 에서만",
}


def 등가(이름):
    """이름 = 'src/lib.rs:줄 src/lib.rs:줄:칸: replace …' — 이름 조각 표, 그다음 그 줄의 글자로 고르는 표"""
    v = next((v or "동점" for k, v in 등가변이.items() if k in 이름), None)
    if v is not None:
        return v
    try:
        파일, 줄 = 이름.split()[0].rsplit(":", 1)
        글 = open(os.path.join(크레이트, 파일), encoding="utf-8").read().split("\n")[int(줄) - 1]
    except (ValueError, OSError, IndexError):
        return None
    try:
        칸 = int(이름.split()[1].split(":")[2])
    except (IndexError, ValueError):
        칸 = 0
    for 열쇠, 근거 in 줄등가.items():
        조각, 이름조각 = 열쇠[0], 열쇠[1]
        최소칸 = 열쇠[2] if len(열쇠) > 2 else 0
        if 조각 in 글 and 이름조각 in 이름 and 칸 >= 최소칸:
            return 근거
    return None


def 변이():
    """cargo-mutants: 살아남은 변이 수를 잰다 (황금 파일 + 단위 시험이 잡아야)"""
    t = time.time()
    # 대상은 판단 코드 src/lib.rs — src/main.rs(줄 읽고 쓰는 CLI)는 세 채널 대조가 매번 지나가므로(깨지면 대조가 실패) 변이 대상에서 뺀다
    if "--다시셈" in sys.argv:                                # 이미 돈 결과(mutants.out)를 지금의 등가 목록으로 다시 센다
        r = subprocess.CompletedProcess([], 0)
    else:
        r = 실행(["cargo", "mutants", "--no-shuffle", "-j", "2", "--timeout", "60", "-f", "src/lib.rs", "--", "--release"], timeout=7200)
    요약 = {}
    out = os.path.join(크레이트, "mutants.out", "outcomes.json")
    if os.path.exists(out):
        with open(out) as f:
            o = json.load(f)
        요약 = {k: o.get(k) for k in ("total_mutants", "caught", "missed", "timeout", "unviable")}
        살아남은 = [x["scenario"]["Mutant"] for x in o.get("outcomes", []) if x.get("summary") == "MissedMutant" and isinstance(x.get("scenario"), dict)]
        요약["살아남은"] = [f"{m.get('file')}:{m.get('span', {}).get('start', {}).get('line')} {m.get('name') or m.get('replacement')}" for m in 살아남은][:200]
        요약["검토필요"] = [x for x in 요약["살아남은"] if 등가(x) is None]
    요약["초"] = round(time.time() - t)
    요약["반환"] = r.returncode
    저장소.기록("로봇오계러스트변이", [("요약", 요약)])
    print(json.dumps({k: v for k, v in 요약.items() if k != "살아남은"}, ensure_ascii=False))
    for x in 요약.get("살아남은", []):
        print("   살아남음:", x, "‖ 등가:", 등가(x) or "검토 필요")
    return 요약


def main():
    if "--황금" in sys.argv or not os.path.exists(황금):
        황금만들기()
    검사(f"C 커널5 빌드 ({커널5._상태['오류'] or '정상'})", 커널5.가능())
    t = 실행(["cargo", "test", "--release"], timeout=1800)
    줄들 = [x for x in t.stdout.splitlines() if x.startswith("test result")]
    검사(f"cargo test (단위 시험 + 파이썬 황금 답 비교): {' / '.join(줄들) or t.stderr[-300:]}", t.returncode == 0)
    c = 실행(["cargo", "clippy", "--release", "--all-targets", "--", "-D", "warnings"], timeout=1800)
    검사("clippy 경고 0", c.returncode == 0)
    b = 실행(["cargo", "build", "--release"], timeout=1800)
    대조값 = 대조() if b.returncode == 0 and 커널5.가능() else {}
    변이값 = 변이() if ("--변이" in sys.argv or "--다시셈" in sys.argv) else None
    if 변이값 is not None:
        검토 = 변이값.get("검토필요", [])
        검사(f"변이 시험: {변이값.get('caught')}/{변이값.get('total_mutants')} 잡음 · 살아남음 {변이값.get('missed')} "
             f"(검토한 등가 {변이값.get('missed', 0) - len(검토)} · 검토 필요 {len(검토)})", 변이값.get("missed") is not None and not 검토)
    통과 = sum(ok for _, ok in 결과)
    저장소.기록("로봇오계러스트검증", [("요약", {"통과": 통과 == len(결과), "시험": len(결과), "대조": 대조값})])
    print(f"{통과}/{len(결과)} 통과")
    return 통과 == len(결과)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
