# [초보 안내] SMT 풀이기 z3 로 안전 계층 식의 핵심 성질을 '모든 실수 입력에 대해' 증명한다. 방법: 결론의 반대(부정)를 넣고 풀이기가 '불가능(unsat)'이라 하면 결론이 항상 참이다.
# 시험은 본 입력만 확인하지만 증명은 모든 입력을 덮는다. 단, 실수 위의 증명이라 부동소수점 반올림은 따로 시험으로 덮는다.
# 출처: [S30] z3 SMT 풀이기 (de Moura·Bjørner 2008). [S2] 오프라인 증명 ↔ 런타임 감시 (ModelPlex) — 출처.md
"""로봇_증명 — 2계 안전 계층의 핵심 성질을 SMT(z3)로 증명 (실수 위에서, 모든 입력에 대해) · DB 로봇증명

시험(퍼징·무작위)은 '본 입력' 만 확인한다. 여기서는 식 자체가 모든 실수 입력에서 성립함을 z3 로 보인다
(부정을 놓고 unsat 이면 증명). 증명 대상은 모델2.py 의 식이며, 같은 식을 C·Rust 가 비트 단위로 따른다는 것은
로봇_커널검증 · 로봇_실시간_궤적비교 · 로봇_실시간_틀비교 가 보인다.

  P1 비례 제동은 방향을 지킨다       제동(v) = k·v, 0 ≤ k < 1  (관절 공간 직선)
  P2 제동은 가속도 한계 안            ‖제동(v) − v‖∞ ≤ 제동가속·h ≤ 최대가속·h   (제동가속 ≤ 최대가속 일 때)
  P3 제동 사슬의 닫힌 꼴              i 번 제동한 속도 = (1 − i/m)·v  (i ≤ K, m = ‖v‖∞/(제동가속·h), 귀납: 바탕 + 걸음)
  P4 제동 거리의 닫힌 꼴              Σ_{i=1..K} (1 − i/m) = K − K(K+1)/(2m) = 제동시그마  (귀납)
  P5 제동 귀납 (핵심)                 σ끝(v) = 1 + σ(m) 이고  σ(m) = k·(1 + σ(m−1)):
                                      한 주기 걸은 뒤 제동 신호만 받아도 새 제동 경로는 앞 주기에 인증한 경로의 꼬리와 정확히 같다
  P6 섞은 속도도 가속도 한계 안        v(s) = 제동 + s·(율제한(명령) − 제동), 0 ≤ s ≤ 1 → ‖v(s) − v앞‖∞ ≤ 최대가속·h
  P7 율제한은 가속도 한계 안           ‖율제한(v앞, 명령) − v앞‖∞ ≤ 최대가속·h
  P8 명령 적분 구간이 참 관절을 덮는다  |q참 − 참조| ≤ δ참조 이고 |q측정 − q참| ≤ 잡음 이면 |q참 − q측정| ≤ 차참조 + δ참조
                                      (차참조 = |q측정 − 참조|) — 틀이 쓰는 여유 δ = max(…, 차참조 + δ참조) 가 참 상태를 덮음
  P11–P16 기구학 상자: |x″|,|y″| ≤ H · 상자의 끝점 성질 · 립시츠 · 기울기 불확실 · 면/원 멀어짐 (n = 3, 미적분 두 정리 전제)
  P10 기본 설정에서 누적잔차 검사는 값튐·명령적분에 포함된다 (닿지 않는 이중 방어 — 커버리지 예외의 근거)
  P9 엔코더·타코 교집합 여유           타코 구간 |q참 − 적분| ≤ δ적분, 차 = |q측정 − 적분| 이면 |q참 − q측정| ≤ 차 + δ적분

한계: 실수 위의 증명이다. 부동소수점 반올림과 삼각함수가 든 기구학 상자의 틈은 로봇_구간검증 이 답마다 유리수 구간으로 닫는다
(인증 여유의 1e−9 상대 축소·1e−12 허용과 무작위 시험이 그 틈을 덮는다). 접촉·기구학 상자(테일러 나머지)의
경계(P11–P16)는 삼각 값을 c² + s² = 1 인 실수로 두고 대수를 z3 로 증명하되, 평균값 정리·테일러 정리(라그랑주 나머지)
두 표준 정리는 전제로 둔다 — Lean+Mathlib 으로 기계화하려면 Mathlib 캐시 주소의 네트워크 허용이 필요하다.
"""
# os
import os
# sys
import sys
# time
import time

# z3: SMT 풀이기
import z3

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# DB
from 보안 import 저장소  # noqa: E402

# 증명 결과 목록
결과 = []


# 증명(이름, 가정, 결론): 가정 아래 결론이 항상 참인지 z3 로 확인
def 증명(이름, 가정, 결론, 시간=60):
    # 풀이기
    s = z3.Solver()
    # 시간 제한
    s.set("timeout", 시간 * 1000)
    # 가정 넣기
    s.add(*가정)
    # 가정끼리 모순이면 아무거나 증명되므로 먼저 확인
    if s.check() != z3.sat:                      # 가정이 모순이면 무엇이든 '증명' 되므로 먼저 가정이 성립할 수 있는지 본다
        # 기록
        결과.append((이름, False, "가정 모순", 0.0))
        # 출력
        print(f"[실패] {이름} (가정이 모순 — 빈 증명)")
        # 실패
        return False
    # 결론의 부정 넣기
    s.add(z3.Not(결론))
    # 시작
    t = time.perf_counter()
    # 풀기
    r = s.check()
    # unsat (반례 없음) 이면 증명
    ok = r == z3.unsat
    # 기록
    결과.append((이름, ok, str(r), round(time.perf_counter() - t, 3)))
    # 출력
    print(f"[{'증명' if ok else '실패'}] {이름} ({r}, {결과[-1][3]}s)")
    # 결과
    return ok


# 실수 변수 만들기
R = z3.Real
# 정수 변수 만들기
I = z3.Int


# zabs(x): z3 식의 절댓값
def zabs(x):
    return z3.If(x >= 0, x, -x)


# main
def main():
    # 주기, 제동 가속, 최대 가속
    h, ab, amax = R("h"), R("ab"), R("amax")
    # 기본 가정
    바탕 = [h > 0, ab > 0, amax >= ab]

    # P1·P2 용 2 성분 속도
    # ── P1·P2: 2 성분 벡터 (최대 성분이 x 인 경우와 y 인 경우를 모두) ──
    # x, y
    x, y = R("x"), R("y")
    # 최대 성분 크기
    m = z3.If(zabs(x) >= zabs(y), zabs(x), zabs(y))
    # 제동 배율 k
    k = z3.If(m <= ab * h, 0, 1 - ab * h / m)
    # 제동 뒤 속도
    bx, by = k * x, k * y
    # P1: 0 ≤ k < 1
    증명("P1 제동은 v 의 음 아닌 1 미만 배 (방향 유지)", 바탕, z3.And(k >= 0, k < 1))
    # P2: 제동 변화가 가속도 한계 안
    증명("P2 제동 변화 ≤ 제동가속·h ≤ 최대가속·h", 바탕,
         z3.And(zabs(bx - x) <= ab * h, zabs(by - y) <= ab * h, ab * h <= amax * h))
    # n 성분: 각 성분 |k v_j − v_j| = (1−k)|v_j| ≤ (1−k)‖v‖ = ab·h (m > ab h 일 때)
    # n 성분 일반화
    vj, mm = R("vj"), R("mm")
    # P2'
    증명("P2' n 관절: 성분마다 |제동−v| ≤ 제동가속·h", 바탕 + [mm > ab * h, zabs(vj) <= mm],
         zabs((1 - ab * h / mm) * vj - vj) <= ab * h)

    # P3: 여러 번 제동한 속도의 닫힌 꼴
    # ── P3: i 번 제동 = (1 − i/m)·v  (m = ‖v‖/(ab h) 단위, 귀납) ──
    # m, i
    mr, i = R("m"), I("i")
    # 걸음: i 번 뒤 배율 f_i = 1 − i/m, 그때의 m_i = m·f_i = m − i > 1 이면 한 번 더 제동하면 f_i·(1 − 1/m_i) = 1 − (i+1)/m
    # i 번 뒤 배율
    f = 1 - z3.ToReal(i) / mr
    # 그때의 m
    mi = mr - z3.ToReal(i)
    # 속도 크기
    vv = R("vv")
    # P3 바탕
    증명("P3 바탕: 한 번 제동 = (1 − 1/m)·v  (‖v‖ = m·제동가속·h > 제동가속·h)", 바탕 + [mr > 1, vv == mr * ab * h],
         1 - ab * h / vv == 1 - 1 / mr)
    # P3 걸음 (귀납)
    증명("P3 걸음: f_i·(1 − 1/(m−i)) = 1 − (i+1)/m  (m − i > 1)", [mr > 1, i >= 0, mi > 1],
         f * (1 - 1 / mi) == 1 - z3.ToReal(i + 1) / mr)
    # P3 끝
    증명("P3 끝: m − K ≤ 1 이면 다음 제동은 0 (K = ⌈m⌉−1)", [mr > 1, i >= 0, z3.ToReal(i) < mr, mr <= z3.ToReal(i) + 1],
         mr - z3.ToReal(i) <= 1)

    # P4: 제동 거리 합의 닫힌 꼴
    # ── P4: Σ_{i=1..K}(1 − i/m) = K − K(K+1)/(2m)  (귀납) ──
    # K
    K = I("K")
    # S(K) 함수
    S = lambda kk: z3.ToReal(kk) - z3.ToReal(kk) * (z3.ToReal(kk) + 1) / (2 * mr)  # noqa: E731
    # 바탕
    증명("P4 바탕: K = 0 이면 합 0", [mr > 0], S(z3.IntVal(0)) == 0)
    # 걸음
    증명("P4 걸음: S(K+1) = S(K) + (1 − (K+1)/m)", [mr > 0, K >= 0], S(K + 1) == S(K) + (1 - z3.ToReal(K + 1) / mr))

    # P5: 제동 귀납
    # ── P5: 제동 귀납 σ(m) = k·(1 + σ(m−1)), K(m−1) = K(m) − 1 ──
    # σ(m)
    σ_m = z3.ToReal(K) - z3.ToReal(K) * (z3.ToReal(K) + 1) / (2 * mr)
    # K−1
    K2 = K - 1
    # σ(m−1)
    σ_m1 = z3.ToReal(K2) - z3.ToReal(K2) * (z3.ToReal(K2) + 1) / (2 * (mr - 1))
    # 가정
    가정5 = [K >= 1, z3.ToReal(K) < mr, mr <= z3.ToReal(K) + 1]           # K = ⌈m⌉ − 1, m > 1
    # K 관계
    증명("P5 m−1 의 K 는 K−1 (⌈m−1⌉−1 = K−1)", 가정5, z3.And(z3.ToReal(K2) < mr - 1, mr - 1 <= z3.ToReal(K2) + 1))
    # 귀납 식
    증명("P5 제동 귀납: σ(m) = (1 − 1/m)·(1 + σ(m−1))", 가정5, σ_m == (1 - 1 / mr) * (1 + σ_m1))
    # 범위
    증명("P5'' 제동 거리 음 아님: 0 ≤ σ(m) ≤ K", 가정5, z3.And(σ_m >= 0, σ_m <= z3.ToReal(K)))

    # P6·P7: 율제한과 섞기
    # ── P6·P7: 율제한과 섞기 ──
    # 변수
    vp, c, s = R("vp"), R("c"), R("s")
    # 한 주기 최대 변화
    a = amax * h
    # 명령 − 앞 속도
    d = c - vp
    # 율제한 식
    rl = vp + z3.If(d > a, a, z3.If(d < -a, -a, d))
    # P7
    증명("P7 율제한: |율제한 − v앞| ≤ 최대가속·h", 바탕, zabs(rl - vp) <= a)
    # 제동 속도
    br = R("br")
    # P6
    증명("P6 섞기: |제동 + s(율제한 − 제동) − v앞| ≤ 최대가속·h  (0 ≤ s ≤ 1)",
         바탕 + [s >= 0, s <= 1, zabs(br - vp) <= a], zabs(br + s * (rl - br) - vp) <= a)

    # P8·P9: 위치 여유 구간
    # ── P8·P9: 여유 구간 ──
    # 변수들
    qt, qm, ref, dref, noise, integ, dint = R("q참"), R("q측정"), R("참조"), R("δ참조"), R("잡음"), R("적분"), R("δ적분")
    # P8
    증명("P8 명령 적분: |q참 − q측정| ≤ |q측정 − 참조| + δ참조", [zabs(qt - ref) <= dref],
         zabs(qt - qm) <= zabs(qm - ref) + dref)
    # P8'
    증명("P8' 정상이면 검사 통과: |q측정 − 참조| ≤ δ참조 + 잡음", [zabs(qt - ref) <= dref, zabs(qm - qt) <= noise],
         zabs(qm - ref) <= dref + noise)
    # P9
    증명("P9 타코 구간: |q참 − q측정| ≤ |q측정 − 적분| + δ적분", [zabs(qt - integ) <= dint],
         zabs(qt - qm) <= zabs(qm - integ) + dint)

    # P10: 누적 잔차 검사가 다른 검사에 포함됨
    # ── P10: 기본 설정에서 누적잔차 검사는 값튐·명령적분 검사에 포함된다 (그래서 커버리지에서 닿지 않음) ──
    # e = q측정 − 참조 (명령적분 통과면 |e| ≤ B = δ참조 + 잡음), 잔차 r_k = e_k − e_{k−1}, 누적 c_k = a·c_{k−1} + r_k,
    # g_k = c_k − e_k 라 두면 g_k = a·g_{k−1} − (1−a)·e_{k−1}.  불변식 |g| ≤ B (귀납), 그리고 값튐 통과 |r| ≤ J 이면
    # |c_k| ≤ a·(|g_{k−1}| + |e_{k−1}|) + J ≤ 2aB + J.  기본값 a = 0.9, B = 0.0005 + 2·0.0005 + 0.0005 = 0.002, J = 0.02 → 0.0236 < 0.03
    # 변수들
    a_, B_, g0, e0, e1, r1, c0 = R("a"), R("B"), R("g0"), R("e0"), R("e1"), R("r1"), R("c0")
    # 바탕
    증명("P10 바탕: 첫 주기 누적 0 이면 |g| = |e| ≤ B", [B_ > 0, zabs(e0) <= B_], zabs(0 - e0) <= B_)
    # 걸음
    증명("P10 걸음: |g| ≤ B, |e| ≤ B, 0<a<1 → |a·g − (1−a)·e| ≤ B", [B_ > 0, a_ > 0, a_ < 1, zabs(g0) <= B_, zabs(e0) <= B_],
         zabs(a_ * g0 - (1 - a_) * e0) <= B_)
    # J
    J_ = R("J")
    # 묶음
    증명("P10 묶음: |c_k| ≤ 2aB + J", [B_ > 0, a_ > 0, a_ < 1, J_ > 0, zabs(g0) <= B_, zabs(e0) <= B_, c0 == g0 + e0, zabs(r1) <= J_],
         zabs(a_ * c0 + r1) <= 2 * a_ * B_ + J_)
    # 기본값 확인
    증명("P10 기본값: 2·0.9·0.002 + 0.02 < 누적잔차한계 0.03 — 검사는 닿지 않는 이중 방어", [],
         2 * z3.RealVal("0.9") * z3.RealVal("0.002") + z3.RealVal("0.02") < z3.RealVal("0.03"))

    # P11–P16: 기구학 상자 (관절 3 개, 삼각 값을 c² + s² = 1 인 실수로)
    # ── P11–P16: 기구학 상자 (n = 3, 모든 실수 입력). 미적분 사실 두 개만 전제로 둔다 (표준 정리, 여기서 기계화하지 않음):
    #   (평균값) |sin a − sin b| ≤ |a − b|, |cos a − cos b| ≤ |a − b|, 단위벡터 |u(a) − u(b)| ≤ |a − b|
    #   (테일러) f(s) = f(0) + s·f′(0) + ½ s²·f″(ξ), 0 ≤ ξ ≤ s
    # 나머지(삼각 값을 c² + s² = 1 인 실수로 둔 대수)는 z3 가 모든 입력에서 증명한다.
    # 길이
    L = [R(f"L{j}") for j in range(3)]
    # 각속도
    w = [R(f"w{j}") for j in range(3)]
    # cos 값
    c = [R(f"c{j}") for j in range(3)]
    # sin 값
    sn = [R(f"s{j}") for j in range(3)]
    # 단위 원 조건
    단위 = [c[j] * c[j] + sn[j] * sn[j] == 1 for j in range(3)] + [L[j] >= 0 for j in range(3)]
    # H
    Hs = sum(L[j] * w[j] * w[j] for j in range(3))
    # P11 은 세 걸음으로 (z3 가 한 번에 풀기엔 비선형이 큼): |c| ≤ 1 → 항마다 |L c w²| ≤ L w² → 합의 삼각부등식
    # 변수
    cc, ss_, Lj, wj = R("c"), R("s"), R("Lj"), R("wj")
    # P11a
    증명("P11a c² + s² = 1 → |c| ≤ 1", [cc * cc + ss_ * ss_ == 1], zabs(cc) <= 1)
    # P11b
    증명("P11b |c| ≤ 1, L ≥ 0 → |L·c·w²| ≤ L·w²", [zabs(cc) <= 1, Lj >= 0], zabs(Lj * cc * wj * wj) <= Lj * wj * wj)
    # 항 t
    t = [R(f"t{j}") for j in range(3)]
    # 상한 T
    T = [R(f"T{j}") for j in range(3)]
    # P11c
    증명("P11c 항마다 |t_j| ≤ T_j 이면 |Σ t_j| ≤ Σ T_j  → |x″|, |y″| ≤ H", [zabs(t[j]) <= T[j] for j in range(3)],
         zabs(sum(t)) <= sum(T))
    # P12 상자 (가): 테일러 전개가 x0 + s·g ± ½ s²·H 안이면 [0, σ] 의 모든 s 에서 상자 [min(x0, x0+σg−½σ²H), max(x0, x0+σg+½σ²H)] 안
    # 변수
    x0, g, Hh, sg, sq = R("x0"), R("g"), R("H"), R("σ"), R("s")
    # P12 (아래 끝점)
    증명("P12 상자: 0 ≤ s ≤ σ 에서 s·g − ½s²H ≥ min(0, σg − ½σ²H) (오목 → 끝점)", [Hh >= 0, sg >= 0, sq >= 0, sq <= sg],
         sq * g - sq * sq * Hh / 2 >= z3.If(0 <= sg * g - sg * sg * Hh / 2, 0, sg * g - sg * sg * Hh / 2))
    # P12′ (위 끝점)
    증명("P12′ 상자: s·g + ½s²H ≤ max(0, σg + ½σ²H) (볼록 → 끝점)", [Hh >= 0, sg >= 0, sq >= 0, sq <= sg],
         sq * g + sq * sq * Hh / 2 <= z3.If(0 >= sg * g + sg * sg * Hh / 2, 0, sg * g + sg * sg * Hh / 2))
    # P13 립시츠: 관절 오차 |e_i| ≤ ρ → 끝 위치 차 ≤ Σ L_j |Δθ_j| ≤ Σ L_j (j+1) ρ = 립·ρ
    # 관절 오차
    e = [R(f"e{i}") for i in range(3)]
    # ρ
    ρ = R("ρ")
    # 누적 각 오차
    Δθ = [sum(e[:j + 1]) for j in range(3)]
    # 단위벡터 차
    Δu = [R(f"du{j}") for j in range(3)]               # |u(θ*) − u(θ)| (평균값 정리로 ≤ |Δθ|)
    # P13 립시츠
    증명("P13 립시츠: Σ L_j |Δu_j| ≤ (Σ L_j (j+1))·ρ", [L[j] >= 0 for j in range(3)] + [zabs(e[i]) <= ρ for i in range(3)]
         + [Δu[j] >= 0 for j in range(3)] + [Δu[j] <= zabs(Δθ[j]) for j in range(3)],
         sum(L[j] * Δu[j] for j in range(3)) <= sum(L[j] * (j + 1) for j in range(3)) * ρ)
    # P15 기울기 불확실: |g* − g| ≤ Σ_j L_j |w_j| |Δθ_j| ≤ Σ_i |h v_i| Σ_(j≥i) L_j (j+1) ρ  (w_j = Σ_(i≤j) h v_i)
    # h·v
    hv = [R(f"hv{i}") for i in range(3)]
    # w_j
    ww = [sum(hv[:j + 1]) for j in range(3)]
    # 불확실 크기
    unc = sum(zabs(hv[i]) * sum(L[j] * (j + 1) for j in range(i, 3)) for i in range(3)) * ρ
    # A_i
    A = [R(f"A{i}") for i in range(3)]                # A_i = |h v_i|
    # P15a
    증명("P15a |w_j| = |Σ_(i≤j) h v_i| ≤ Σ_(i≤j) A_i", [A[i] == zabs(hv[i]) for i in range(3)],
         z3.And(*[zabs(ww[j]) <= sum(A[:j + 1]) for j in range(3)]))
    # W, D
    W, D_ = [R(f"W{j}") for j in range(3)], [R(f"D{j}") for j in range(3)]
    # P15b
    증명("P15b 항마다 L_j·|w_j|·|Δθ_j| ≤ L_j·(Σ_(i≤j) A_i)·(j+1)ρ", [Lj >= 0, W[0] >= 0, D_[0] >= 0, W[0] <= R("Wb"), D_[0] <= R("Db")],
         Lj * W[0] * D_[0] <= Lj * R("Wb") * R("Db"))
    # P15c
    증명("P15c 합의 자리 바꿈: Σ_j L_j (Σ_(i≤j) A_i)(j+1)ρ = Σ_i A_i Σ_(j≥i) L_j (j+1) ρ = unc", [],
         sum(L[j] * sum(A[:j + 1]) * (j + 1) * ρ for j in range(3)) == sum(A[i] * sum(L[j] * (j + 1) for j in range(i, 3)) for i in range(3)) * ρ)
    # P14 면 (나): 참 기울기 g* ≥ g − unc, 테일러 x*(s) ≥ x*(0) + s g* − ½ s² H, σ ≤ 2(g − unc)/H → 0 ≤ s ≤ σ 에서 x*(s) ≥ x*(0)
    # 변수
    gs, uc, xs0, xss = R("g*"), R("unc"), R("x*0"), R("x*s")
    # P14
    증명("P14 면 멀어짐: x*(s) ≥ x*(0)  (0 ≤ s ≤ σ ≤ 2(g−unc)/H)",
         [Hh > 0, uc >= 0, g - uc > 0, gs >= g - uc, sq >= 0, sq <= sg, sg * Hh <= 2 * (g - uc), xss >= xs0 + sq * gs - sq * sq * Hh / 2],
         xss >= xs0)
    # P16 원 (나), 세 걸음: (a+Δ)² − a² = 2a·Δ + |Δ|² ≥ 2a·Δ · 코시–슈바르츠 a·r ≥ −|a||r| · 남은 일차·이차 부등식
    # 변수
    ax, ay, rx, ry = R("ax"), R("ay"), R("rx"), R("ry")
    # P16a
    증명("P16a 라그랑주 항등식: |a|²|r|² − (a·r)² = (ax·ry − ay·rx)² ≥ 0 (코시–슈바르츠)", [],
         (ax * ax + ay * ay) * (rx * rx + ry * ry) - (ax * rx + ay * ry) ** 2 == (ax * ry - ay * rx) ** 2)
    # 변수
    ar, Na, Nr = R("a·r"), R("|a|"), R("|r|")
    # P16b
    증명("P16b (a·r)² ≤ |a|²|r|², |a|,|r| ≥ 0 → a·r ≥ −|a||r|", [Na >= 0, Nr >= 0, ar * ar <= Na * Na * Nr * Nr], ar >= -Na * Nr)
    # 변수
    ag, 여분, da, ee, Hv = R("a·g*"), R("여분"), R("da"), R("e"), R("H√2")
    # P16c
    증명("P16c a·Δ = s·(a·g*) + a·r ≥ s·여분 − (da+e)·½s²·H√2 ≥ 0  (s ≤ 2·여분/((da+e)·H√2))",
         [sq >= 0, 여분 > 0, ag >= 여분, Na >= 0, Na <= da + ee, da >= 0, ee >= 0, Hv > 0, Nr >= 0, Nr <= sq * sq * Hv / 2,
          ar >= -Na * Nr, sq * (da + ee) * Hv <= 2 * 여분],
         sq * ag + ar >= 0)
    # 변수
    Dx, Dy, aD = R("Δx"), R("Δy"), R("a·Δ")
    # P16d
    증명("P16d (a+Δ)² − a² = 2a·Δ + |Δ|² ≥ 0  (a·Δ ≥ 0)", [aD == ax * Dx + ay * Dy, aD >= 0],
         (ax + Dx) ** 2 + (ay + Dy) ** 2 >= ax * ax + ay * ay)

    # 증명 수
    통과 = sum(ok for _, ok, _, _ in 결과)
    # DB 저장
    저장소.기록("로봇증명", [(f"증명.{i:02d}", {"이름": n, "통과": ok, "z3": r, "초": t}) for i, (n, ok, r, t) in enumerate(결과)]
              + [("요약", {"증명": 통과, "전체": len(결과), "z3": z3.get_version_string()})])
    # 출력
    print(f"\n{통과}/{len(결과)} 증명 (z3 {z3.get_version_string()})")
    # 모두 증명되면 성공
    return 통과 == len(결과)


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
