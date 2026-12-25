# [초보 안내] 5계 공간 팔 안전 모델 — 위치·속도·가속도에 더해 저크(3계)·스냅(4계)·크래클(5계)까지 쓴다.
# 2계 모델(모델3)은 '속도가 주기마다 계단처럼 바뀌고, 제동은 바로 a_b 로' 라고 보았다. 실제 드라이브는 속도 지령을 걸러
# 부드럽게 따라가므로(구동5: 이동평균 3단) 멈추는 데 필터 지연만큼 더 간다 — 2계 인증이 짧게 잡던 빈틈.
# 이 모델은 앞으로 갈 관절 궤적(지난 지령 + 이번 지령 + 그 뒤 제동)을 정확한 5차 조각 다항식으로 구하고,
# 그 궤적을 시간 구간 τ 로 쪼개 칸마다 '4차 테일러 + 5계 나머지(e 사다리 구간)' 로 관절 범위를 덮은 뒤,
# 회전은 거리를 바꾸지 않는다는 성질(오일러: |e^{φK} − I| ≤ |φ|)로 끝점 상자를 만든다.
# 새 물리 기능: ① 필터 지연까지 넣은 정지 경로 ② 접촉힘 증가율(힘률) 상한 ③ 끝점 저크 상한(벨 점화식) ④ 진동 억제(구동5)
# [설계 리뷰 — README「설계 리뷰」] 1~3차원 공간과 1차원 시간이라는 현실적인 범위 안에서 중복을 덜어낸 간결한 설계:
#   1차원 점화식과 유한요소 미분이라는 기본 단위를 오일러 항등식 분해(변수분리)로 엮어 3차원까지 확장하고,
#   전역 상수(nCr)와 오일러 패턴을 뼈대로 표 대신 짧은 점화식으로 연산을 이어 가며, 유리수 계산과 구간 부등식 비교로 판정한다.
#   (코드와의 대응·차이는 README 표: 실시간 판단은 부동소수점 + 구간 부등식, 유리수는 사다리·벨 계수 확인에 쓴다)
"""모델5 — 5계 공간 n 관절 팔: 이동평균 구동 · 정확한 조각 다항 궤적 · 테일러 + e 사다리 구간 · 벨 점화식

칼럼 1장: b^k 의 계수 = k 계 미분 / k!.  2계 층은 b² (제동 거리 v²/2a) 까지, 이 층은 b⁵ 까지 쓴다.
    미분 점화식 ①  구동: q'' ≤ s → q''' ≤ 2s/T₁ → q⁗ ≤ 4s/(T₁T₂) → q⁽⁵⁾ ≤ 8s/(T₁T₂T₃)       (상자필터이득 2/T)
    미분 점화식 ②  관절 사슬: x_m^{(j)} = x_m^{(j−1)} + [회전] D_{j,m}                       (모델3 의 W_j·A_j 와 같은 꼴)
    미분 점화식 ③  벨: Y_{n+1} = Σ C(n,m)·Y_{n−m}·x_{m+1}   →  |p^{(k)}| ≤ Σ_j |r_j|·Y_k(x^{(j)}) (+ 직동 라이프니츠 항)
    미분 점화식 ④  제동 표본: v_{k+1} = 제동속도(v_k)  (비례 제동 — 2계와 같은 장치 규칙)

적분 부등식 구간 (오일러 항등식 분해 기하 요소)
    e  칸 [t_p, t_p + τ] 의 관절 범위  Φ_i ≤ Σ_{m=1}^{4} |Δq_i^{(m)}(t_p)|·τ^m/m! + C_i·τ⁵/5!   (5계 나머지 ⊂ 사다리 폭 1/(4!·4))
       τ = h/L, L = 사다리칸(C, h): 나머지가 허용 아래가 될 때까지 반씩 쪼갬 (구간 쪼개기)
    i·π  회전 e^{φK} 는 점을 |φ|·|r| 보다 멀리 옮기지 않는다 → 끝 반경 ρ = Σ_j |r_j|·Σ_{i≤j,R} Φ_i + Σ_(P)(Φ_j + B_j Σ_{i<j,R} Φ_i)
    스칼라 노름·상수 부등식  + 립·(δ + 2E) (측정 불확실·추종 오차)

제약 (2계의 여섯 + 새 둘)
    관절속도 · 끝속도 · 관절한계 · 작업공간 · 접촉힘 · 금지구 · 힘률(강성·|ż| ≤ 최대힘률, 표면에 닿을 수 있는 칸) · 끝저크(벨 Y₃)
귀납: 받아들인 지령마다 '이번 걸음 + 그 뒤 제동 + 필터가 다 빠질 때까지' 를 인증 → 다음에 무슨 일이 있어도 제동은 이미 인증된 경로.
"""
import math
from collections import namedtuple

import numpy as np

from 로봇.공간 import 모델3 as M3
from 로봇.공간.모델3 import (구, 금지형, 끝속도상한, 끝위치, 립, 섞기, 야코비, 역기구학속도, 율제한, 제동속도, 직동상한,  # noqa: F401
                         참힘, 최대절대, 회전, 직동, 차원)
from 로봇.오계 import 구동5, 오일러

환경5 = namedtuple("환경5", M3.환경3._fields + ("필터", "최대힘률", "최대끝저크"))
환경형 = 환경5
제약이름 = ("관절속도", "끝속도", "관절한계", "작업공간", "접촉힘", "금지구", "힘률", "끝저크")
_사다리허용 = 1e-7                          # 5계 나머지 허용 (rad) — 사다리칸이 칸 수를 정한다


def 환경만들기5(env3, 필터=(0.02, 0.01, 0.005), 최대힘률=400.0, 최대끝저크=5000.0):
    return 환경5(*env3, 필터=tuple(float(x) for x in 필터), 최대힘률=float(최대힘률), 최대끝저크=float(최대끝저크))


def 기본환경5(n=6, **kw):
    return 환경만들기5(M3.기본환경3(n), **kw)


def 환경검사(e):
    if not isinstance(e, 환경5):
        return False
    e3 = M3.환경3(*e[:len(M3.환경3._fields)])
    if not M3.환경검사(e3):
        return False
    T = e.필터
    if not (isinstance(T, tuple) and len(T) == 3 and all(isinstance(x, float) and math.isfinite(x) and 1e-3 <= x <= 0.2 for x in T)):
        return False
    return all(isinstance(x, float) and math.isfinite(x) and x > 0 for x in (e.최대힘률, e.최대끝저크))


def _필터(e):
    return tuple(sorted(e.필터, reverse=True))


def 역사길이(e):
    """판정에 필요한 지난 표본 수: 2 + ⌈ΣT/h⌉ (그보다 오래된 표본의 응답은 이미 다 지나감)"""
    return 2 + int(math.ceil(sum(e.필터) / e.주기))


def 칸수(e, 기울기=None):
    s = e.최대가속 if 기울기 is None else 기울기
    return 오일러.사다리칸(구동5.미분상한(s, _필터(e))[-1], e.주기, 4, _사다리허용, 최소=2)


# ═══ 계획: 지난 표본 + 이번 지령 + 제동 사슬 ═══
def 계획(e, 역사, v1):
    """(표본시각 κ, 표본값 (S, n), 끝 시각) — 역사는 지금(κ=0)까지의 v_ref 표본 (마지막이 지금)"""
    K = 역사길이(e)
    n = len(e.L)
    지난 = list(역사)[-(K + 1):]
    지난 = [tuple(0.0 for _ in range(n))] * (K + 1 - len(지난)) + [tuple(x) for x in 지난]
    표본 = 지난 + [tuple(v1)]
    v = tuple(v1)
    while 최대절대(v) > 0.0 and len(표본) < K + 2 + 400:
        v = 제동속도(e, v)
        표본.append(v)
    κ = list(range(-K, len(표본) - K))
    끝 = (κ[-1] + 1) * e.주기 + sum(e.필터)                    # 마지막 표본 뒤 필터가 다 빠질 때까지
    return κ, np.asarray(표본, dtype=float), 끝


def 지난이동(e, 역사, 걸음=1):
    """지난 '걸음' 주기(t = −걸음·h … 0) 동안 관절이 옮겨 간 양 — 판정틀의 값튐·명령 적분 참조에 쓴다 (2계의 h·Σv 대신)"""
    K = 역사길이(e)
    n = len(e.L)
    지난 = list(역사)[-(K + 1 + 걸음):]
    지난 = [tuple(0.0 for _ in range(n))] * (K + 1 + 걸음 - len(지난)) + [tuple(x) for x in 지난]
    κ = list(range(-K - 걸음, 1))
    L = 칸수(e)
    # t = −걸음·h 를 점 0 으로 두려고 표본 시각을 '걸음' 칸 민다
    d = 구동5.미분들(e.주기, _필터(e), L, [k + 걸음 for k in κ], np.asarray(지난), L * 걸음 + 1)
    return tuple(float(x) for x in d[0][L * 걸음])


# ═══ 끝점: 묶음 순기구학 (오일러 공식의 회전을 점마다) ═══
def 끝위치들(e, Q):
    Q = np.asarray(Q, dtype=float)
    P = Q.shape[0]
    R = np.broadcast_to(np.eye(3), (P, 3, 3)).copy()
    p = np.zeros((P, 3))
    for j in range(len(e.축)):
        a = np.asarray(e.축[j])
        if e.종류[j] == 회전:
            K = np.asarray(오일러.i축(e.축[j]))
            K2 = K @ K
            s, c1 = np.sin(Q[:, j]), 1.0 - np.cos(Q[:, j])
            G = np.eye(3)[None] + s[:, None, None] * K[None] + c1[:, None, None] * K2[None]   # e^{θK}
            R = R @ G
        else:
            p = p + Q[:, j:j + 1] * (R @ a)
        p = p + R @ np.asarray(e.링크[j])
    return p


def _회전반경(e, Φ):
    """Φ: (P, n) 관절 범위 → (P,) 끝 반경 (회전은 거리 보존 — 오일러.회전변위상한)"""
    P = Φ.shape[0]
    합 = np.zeros(P)
    ρ = np.zeros(P)
    for j in range(len(e.L)):
        if e.종류[j] == 회전:
            합 = 합 + Φ[:, j]
        else:
            ρ = ρ + Φ[:, j] + 직동상한(e, j) * 합
        ρ = ρ + e.L[j] * 합
    return ρ


# ═══ 벨 점화식: 끝점 k 계 미분 상한 ═══
def 끝미분상한(e, D):
    """D: (n, 5) 관절 미분 상한 (1..5 계) → (Y₁..Y₅ 를 쓴 |p^{(k)}| 상한, k = 1..5)"""
    n = len(e.L)
    x = [0.0] * 5
    나온 = [0.0] * 5
    for j in range(n):
        if e.종류[j] == 회전:
            x = [x[m] + D[j][m] for m in range(5)]
            Y = 오일러.벨(x)
            for k in range(5):
                나온[k] += e.L[j] * Y[k + 1]
        else:
            # 직동: d^k (q·z) = Σ C(k,m) q^{(m)} z^{(k−m)},  |z^{(i)}| ≤ Y_i(앞 관절까지),  |q| ≤ B
            Yz = 오일러.벨(x)
            B = 직동상한(e, j)
            q = (B,) + tuple(D[j][m] for m in range(5))
            for k in range(1, 6):
                나온[k - 1] += sum(math.comb(k, m) * q[m] * Yz[k - m] for m in range(k + 1))
            Y = 오일러.벨(x)
            for k in range(5):
                나온[k] += e.L[j] * Y[k + 1]
    return tuple(나온)


# ═══ 가능표 ═══
def 가능표(e, q, 역사, v1, 여유, 구들=(), 자세히=False):
    n = len(e.L)
    T = _필터(e)
    κ, V, 끝 = 계획(e, 역사, v1)
    # 관절마다 v_ref 기울기 s_i (율제한·제동 사슬이라 ≤ 최대가속) → 미분 점화식 ① 로 관절마다 3·4·5계 상한
    기울기 = np.max(np.abs(np.diff(V, axis=0)), axis=0) / e.주기 if len(V) > 1 else np.zeros(n)
    상한 = np.array([구동5.미분상한(float(si), T) for si in 기울기])        # (n, 4): 2·3·4·5계 상한
    C = 상한[:, 3]
    L = 칸수(e, max(float(기울기.max()), 1e-12))
    τ = e.주기 / L
    점수 = int(math.ceil(끝 / τ - 1e-9)) + 1          # 끝/τ 가 정수에 아주 가까울 때 세 채널이 같은 점 수를 고르게 (반올림 몫 1e−9 를 뺌)
    d = 구동5.미분들(e.주기, T, L, κ, V, 점수)                  # (5, P, n)
    # e: 칸마다 관절 범위 (4차 테일러 + 5계 나머지 — 사다리 구간)
    Φ = sum(np.abs(d[m]) * τ ** m / math.factorial(m) for m in range(1, 5)) + 오일러.테일러나머지(C, τ, 4)[None, :]
    # 속도 범위 (힘률용): |q'(t_p)| + Σ_{m=2}^{4} |q^{(m)}| τ^{m−1}/(m−1)! + C τ^4/4!
    ω = np.abs(d[1]) + sum(np.abs(d[m]) * τ ** (m - 1) / math.factorial(m - 1) for m in range(2, 5)) + (C * τ ** 4 / 24.0)[None, :]
    여 = 여유 + 2.0 * e.추종오차
    립값 = 립(e)
    Qp = np.asarray(q)[None, :] + d[0]
    중심 = 끝위치들(e, Qp)
    ρ = _회전반경(e, Φ) + 립값 * 여
    중심0 = np.asarray(끝위치(e, q))
    ρ0 = 립값 * 여
    # 관절속도·끝속도: 걸러진 속도 ≤ 표본의 최댓값 (이동평균은 최댓값을 넘지 않음)
    #   이미 보낸 지령(지난 표본)이 정한 몫은 바꿀 수 없으므로 '넘지 않거나, 이미 정해진 것보다 나빠지지 않거나' (2계의 면 규칙과 같은 뜻)
    K = 역사길이(e)
    vmax = np.max(np.abs(V), axis=0)
    지난max = np.max(np.abs(V[:K + 1]), axis=0)
    관절속도 = float(np.max(vmax)) <= max(e.최대관절속도, float(np.max(지난max)))
    끝속도 = 끝속도상한(e, tuple(vmax)) <= max(e.최대끝속도, 끝속도상한(e, tuple(지난max)))

    def 안넘음(위반, 위반0):
        return bool(np.all(위반 <= max(0.0, 위반0) + 1e-12))
    # 관절한계
    관절 = True
    for i in range(n):
        lo, hi = Qp[:, i] - Φ[:, i] - 여, Qp[:, i] + Φ[:, i] + 여
        if not (안넘음(e.관절하한[i] - lo, e.관절하한[i] - (q[i] - 여)) and 안넘음(hi - e.관절상한[i], (q[i] + 여) - e.관절상한[i])):
            관절 = False
    # 작업공간 6면
    작 = True
    for k in range(3):
        if not (안넘음(e.작업하한[k] - (중심[:, k] - ρ), e.작업하한[k] - (중심0[k] - ρ0))
                and 안넘음((중심[:, k] + ρ) - e.작업상한[k], (중심0[k] + ρ0) - e.작업상한[k])):
            작 = False
    # 접촉힘 (z 아래 면)
    힘한계 = e.표면높이 + e.표면변동 - e.최대힘 / e.강성
    접촉 = 안넘음(힘한계 - (중심[:, 2] - ρ), 힘한계 - (중심0[2] - ρ0))
    # 금지구
    구ok = True
    for c in 구들:
        cc = np.asarray((c.x, c.y, c.z))
        거리 = np.linalg.norm(중심 - cc, axis=1) - ρ
        거리0 = float(np.linalg.norm(중심0 - cc)) - ρ0
        if not np.all(거리 >= min(c.반지름, 거리0) - 1e-12):
            구ok = False
    # 힘률: 표면에 닿을 수 있는 칸에서 강성·|ż| ≤ 최대힘률  (|ż| ≤ 끝 속도 반경)
    닿음 = (중심[:, 2] - ρ) < e.표면높이 + e.표면변동
    속도반경 = _회전반경(e, ω)
    힘률 = bool(np.all(e.강성 * 속도반경[닿음] <= e.최대힘률)) if np.any(닿음) else True
    # 끝저크: 벨 Y₃ 로 |p'''| 상한
    D = [[vmax[i], 상한[i][0], 상한[i][1], 상한[i][2], 상한[i][3]] for i in range(n)]
    끝미분 = 끝미분상한(e, D)
    지난기울기 = np.max(np.abs(np.diff(V[:K + 1], axis=0)), axis=0) / e.주기
    지난상한 = [구동5.미분상한(float(si), T) for si in 지난기울기]
    지난끝미분 = 끝미분상한(e, [[지난max[i]] + list(지난상한[i][:4]) for i in range(n)])
    끝저크 = 끝미분[2] <= max(e.최대끝저크, 지난끝미분[2])
    표 = (관절속도, 끝속도, 관절, 작, 접촉, 구ok, 힘률, 끝저크)
    if 자세히:
        return 표, {"칸": L, "τ": τ, "점": 점수, "끝시각": 끝, "C": C, "상한": 상한, "끝미분": 끝미분, "Φ최대": float(Φ.max()),
                   "ρ최대": float(ρ.max()), "중심": 중심, "ρ": ρ, "Φ": Φ, "d": d, "κ": κ, "V": V}
    return 표


def 결정(e, q, 역사, 명령, 여유, 구들=(), 반복=10):
    """(배율 s, 다음 표본 v1, 가능표, 인증됨). v1(s) = 제동 + s·(율제한(명령) − 제동) — 2계와 같은 꼴, 인증은 5계 궤적으로"""
    v0 = tuple(역사[-1])
    제 = 제동속도(e, v0)
    율 = 율제한(e, v0, 명령)
    표1 = 가능표(e, q, 역사, 율, 여유, 구들)
    if all(표1):
        return 1.0, 율, 표1, True
    lo, hi = 0.0, 1.0
    for _ in range(반복):
        mid = 0.5 * (lo + hi)
        if all(가능표(e, q, 역사, 섞기(제, 율, mid), 여유, 구들)):
            lo = mid
        else:
            hi = mid
    v = 섞기(제, 율, lo)
    표 = 가능표(e, q, 역사, v, 여유, 구들)
    return lo, v, 표, all(표)


# ═══ 정지 거리 비교 (2계 가정 vs 5계 구동) ═══
def 정지거리(e, v0, 역사=None):
    """관절 공간 정지 거리: (2계가 보는 것, 5계 구동이 실제로 가는 것) — 지금 v0 에서 제동만 할 때"""
    n = len(e.L)
    역사 = list(역사) if 역사 else [tuple(v0)] * (역사길이(e) + 1)
    κ, V, 끝 = 계획(e, 역사, 제동속도(e, tuple(v0)))
    L = 칸수(e)
    점수 = int(math.ceil(끝 / (e.주기 / L))) + 1
    d = 구동5.미분들(e.주기, _필터(e), L, κ, V, 점수)
    실제 = np.abs(d[0][-1])
    # 2계: 계단 속도 — 이번 주기 h·v1 + 제동 사슬 h·Σ v_k
    v = 제동속도(e, tuple(v0))
    이계 = np.zeros(n)
    while 최대절대(v) > 0:
        이계 += e.주기 * np.abs(np.asarray(v))
        v = 제동속도(e, v)
    return tuple(이계), tuple(float(x) for x in 실제)
