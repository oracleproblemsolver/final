# [초보 안내] 공간 팔의 점화식 상한이 '모든 실수 입력에서' 성립함을 SMT 풀이기 z3 로 증명한다.
# 방법: 결론의 부정을 넣고 풀이기가 '불가능(unsat)' 이라고 하면 결론은 늘 참. 가정이 서로 모순이면 아무것이나 증명되므로 먼저 확인한다.
# 미분에 관한 표준 사실 두 개(회전 행렬의 미분 Ṙ = [ω]×R, 회전의 현 ≤ 호)는 전제로 두고, 나머지 대수는 모두 z3 가 증명한다.
# 출처: [S30] z3 SMT 풀이기 (de Moura·Bjørner 2008). [S2] 오프라인 증명 ↔ 런타임 감시 (ModelPlex) — 출처.md
"""로봇_공간증명 — 공간 팔 2계 모델(모델3)의 점화식 상한을 z3 로 증명 (DB 로봇공간증명)

  V1–V5  3차원 벡터의 기본: 라그랑주 항등식 · 코시–슈바르츠 · 외적 크기 · 삼각 부등식
  O1–O3  코드의 0계 점화식(_돌리기)이 x·y·z 축 모두에서 정규직교를 보존 (c² + s² = 1 이면)
  W      1계 점화식  |ω_(j−1) + u z_j| ≤ W_(j−1) + |u|
  A      2계 점화식  |ω'_(j−1) + u (ω_(j−1) × z_j)| ≤ A_(j−1) + |u|·W_(j−1)
  R      링크의 2계 미분  |ω'×r + ω×(ω×r)| ≤ |r|(A + W²),  합의 걸음  |S + t| ≤ B + T
  L      립시츠 걸음 (회전 사슬의 오차가 관절마다 ρ|r| 씩만 는다)
  G      기울기 불확실: ω*×r* − ω×r = Δω×r* + ω×Δr (항등식) 과 그 크기
  T      테일러 상자와 면·구 '멀어짐' (3차원, H 는 크기 상한이라 √2 없음)
전제(표준 정리): ① Ṙ = [ω]×R 이므로 z'_j = ω_(j−1) × z_j, (R r)' = ω × R r  ② |Rot(θ+d)y − Rot(θ)y| ≤ |d|·|y| (현 ≤ 호), 회전은 길이를 보존
"""
# os
import os
# sys
import sys
# time
import time

# z3
import z3

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# DB
from 보안 import 저장소  # noqa: E402

# 결과 목록
결과 = []
# 실수 변수
R = z3.Real


# 증명(이름, 가정, 결론): 가정이 모순이 아님을 먼저 확인하고, 결론의 부정이 unsat 이면 증명
def 증명(이름, 가정, 결론, 시간=60):
    s = z3.Solver()
    s.set("timeout", 시간 * 1000)
    s.add(*가정)
    if s.check() != z3.sat:
        결과.append((이름, False, "가정 모순", 0.0))
        print(f"[실패] {이름} (가정이 모순 — 빈 증명)")
        return False
    s.add(z3.Not(결론))
    t = time.perf_counter()
    r = s.check()
    ok = r == z3.unsat
    결과.append((이름, ok, str(r), round(time.perf_counter() - t, 3)))
    print(f"[{'증명' if ok else '실패'}] {이름} ({r}, {결과[-1][3]}s)")
    return ok


# 벡터(이름): 실수 세 개
def 벡터(이름):
    return tuple(R(f"{이름}{k}") for k in "xyz")


# 내적
def 내(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


# 외적
def 외(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


# 합
def 합(a, b):
    return tuple(x + y for x, y in zip(a, b))


# 차
def 차(a, b):
    return tuple(x - y for x, y in zip(a, b))


# 절댓값
def zabs(x):
    return z3.If(x >= 0, x, -x)


# 크기(이름, v): v 의 크기를 나타내는 음 아닌 변수 N 과 N² = |v|² 가정
def 크기(이름, v):
    N = R(이름)
    return N, [N >= 0, N * N == 내(v, v)]


# main
def main():
    a, b = 벡터("a"), 벡터("b")
    # ── V: 3차원 벡터의 기본 ──
    증명("V1 라그랑주 항등식 (3차원): |a|²|b|² − (a·b)² = |a×b|²", [],
         내(a, a) * 내(b, b) - 내(a, b) ** 2 == 내(외(a, b), 외(a, b)))
    증명("V2 코시–슈바르츠 (제곱): (a·b)² ≤ |a|²|b|²", [], 내(a, b) ** 2 <= 내(a, a) * 내(b, b))
    x, y = R("x"), R("y")
    증명("V3 제곱근 단조: x² ≤ y², y ≥ 0 → x ≤ y", [x * x <= y * y, y >= 0], x <= y)
    Na, ca = 크기("Na", a)
    Nb, cb = 크기("Nb", b)
    # 큰 식을 한 번에 풀기 어려워 스칼라 걸음으로 나눈다 (P = |a|², Q = |b|², D = a·b, C = |a×b|²)
    P, Q, D, C, Nc = R("P"), R("Q"), R("D"), R("C"), R("Nc")
    증명("V4a 외적 크기 (제곱): C = PQ − D² (V1), Na² = P, Nb² = Q, Nc² = C → Nc² ≤ (Na·Nb)²",
         [C == P * Q - D * D, Na * Na == P, Nb * Nb == Q, Nc * Nc == C], Nc * Nc <= (Na * Nb) * (Na * Nb))
    증명("V4b 외적 크기: |a×b| ≤ |a||b|  (V4a + V3)", [Nc >= 0, Na >= 0, Nb >= 0, Nc * Nc <= (Na * Nb) * (Na * Nb)],
         Nc <= Na * Nb)
    증명("V5a1 내적 (제곱): D² ≤ PQ (V2), Na² = P, Nb² = Q → D² ≤ (Na·Nb)²", [D * D <= P * Q, Na * Na == P, Nb * Nb == Q],
         D * D <= (Na * Nb) * (Na * Nb))
    증명("V5a2 내적 위 한계: D² ≤ (Na·Nb)², Na·Nb ≥ 0 → a·b ≤ |a||b|  (V3)", [Na >= 0, Nb >= 0, D * D <= (Na * Nb) * (Na * Nb)],
         D <= Na * Nb)
    Ns, cs = 크기("Ns", 합(a, b))
    ab = R("ab")
    증명("V5b 삼각 부등식 (제곱): |a+b|² ≤ (|a|+|b|)²  (V5a 를 전제로)", ca + cb + cs + [ab == 내(a, b), ab <= Na * Nb],
         Ns * Ns <= (Na + Nb) * (Na + Nb))
    증명("V5c 삼각 부등식: |a+b| ≤ |a| + |b|  (V5b + V3)", [Ns >= 0, Na >= 0, Nb >= 0, Ns * Ns <= (Na + Nb) * (Na + Nb)],
         Ns <= Na + Nb)

    # ── O: 0계 점화식(코드의 _돌리기 = R·Rot(a, θ), 로드리게스 회전)이 정규직교를 보존 ──
    c, s = R("c"), R("s")
    ax, ay, az = R("ax"), R("ay"), R("az")
    t = 1 - c
    # 모델3.회전행렬 과 같은 식 (대각 a_m² + (1 − a_m²)c)
    G = ((ax * ax + (1 - ax * ax) * c, t * ax * ay - s * az, t * ax * az + s * ay),
         (t * ax * ay + s * az, ay * ay + (1 - ay * ay) * c, t * ay * az - s * ax),
         (t * ax * az - s * ay, t * ay * az + s * ax, az * az + (1 - az * az) * c))
    단위축 = [ax * ax + ay * ay + az * az == 1, c * c + s * s == 1]
    # 한 칸씩 따로 (한꺼번에 넣으면 풀이기가 오래 걸린다)
    for i in range(3):
        for j in range(i, 3):
            증명(f"O1 회전행렬(임의 단위 축): |a| = 1, c² + s² = 1 → 열 {i}·열 {j} = {1 if i == j else 0}", 단위축,
                 sum(G[k][i] * G[k][j] for k in range(3)) == (1 if i == j else 0))
    for i in range(3):
        증명(f"O2 회전행렬은 자기 축을 남긴다: (G·a)_{'xyz'[i]} = a_{'xyz'[i]}  (z_j = R_(j−1) a_j 가 자기 회전에 바뀌지 않음)",
             단위축, sum(G[i][k] * (ax, ay, az)[k] for k in range(3)) == (ax, ay, az)[i])
    열 = (벡터("p"), 벡터("q"), 벡터("r"))
    g = [[R(f"g{i}{j}") for j in range(3)] for i in range(3)]
    새 = [tuple(sum(열[m][x] * g[m][k] for m in range(3)) for x in range(3)) for k in range(3)]
    증명("O3 _돌리기 항등식: 새 열 k = Σ_m 옛 열 m·G[m][k] 이면 새 열 i·새 열 j = Σ G[m][i]G[l][j](옛 열 m·옛 열 l)  (9 개)", [],
         z3.And(*[내(새[i], 새[j]) == sum(g[m][i] * g[l][j] * 내(열[m], 열[l]) for m in range(3) for l in range(3))
                  for i in range(3) for j in range(i, 3)]))
    dd = [[R(f"d{m}{l}") for l in range(3)] for m in range(3)]
    증명("O4 옛 열 정규직교 + G 열 정규직교(O1) → 새 열 정규직교  (곱 R·G 도 회전)",
         [dd[m][l] == (1 if m == l else 0) for m in range(3) for l in range(3)]
         + [sum(g[k][i] * g[k][j] for k in range(3)) == (1 if i == j else 0) for i in range(3) for j in range(3)],
         z3.And(*[sum(g[m][i] * g[l][j] * dd[m][l] for m in range(3) for l in range(3)) == (1 if i == j else 0)
                  for i in range(3) for j in range(3)]))
    for 축, 이름 in ((0, "x"), (1, "y"), (2, "z")):
        e_ = [1 if k == 축 else 0 for k in range(3)]
        증명(f"O5{이름} 좌표축 {이름} 에서 회전행렬의 대각 a_m² + (1 − a_m²)c 는 정확히 1 또는 c (부동소수점에서도 0·1 곱만)", [c * c + s * s == 1],
             z3.And(*[z3.substitute(G[m][m], (ax, z3.RealVal(e_[0])), (ay, z3.RealVal(e_[1])), (az, z3.RealVal(e_[2])))
                      == (1 if m == 축 else c) for m in range(3)]))

    # ── W·A·R: 미분 차수마다의 점화식 ──
    W, A, u, L = R("W"), R("A"), R("u"), R("L")
    Nw, Nz, Nuz, Nsum = R("Nw"), R("Nz"), R("Nuz"), R("Nsum")
    증명("W 1계 점화식: |ω_(j−1)| ≤ W, |z_j| = 1, |u z| = |u|, |ω + u z| ≤ |ω| + |u z| (V5c) → |ω_j| ≤ W + |u|",
         [Nw >= 0, Nw <= W, Nuz == zabs(u), Nsum <= Nw + Nuz], Nsum <= W + zabs(u))
    Nwd, Ncr, Nt, Nwd2 = R("Nwd"), R("Ncr"), R("Nt"), R("Nwd2")
    증명("A 2계 점화식: |ω'_(j−1)| ≤ A, |ω×z| ≤ |ω||z| ≤ W (V4b), |u(ω×z)| = |u||ω×z|, 삼각 (V5c) → |ω'_j| ≤ A + |u|W",
         [Nwd >= 0, Nwd <= A, Nw >= 0, Nw <= W, Ncr >= 0, Ncr <= Nw * 1, Nt == zabs(u) * Ncr, Nwd2 <= Nwd + Nt],
         Nwd2 <= A + zabs(u) * W)
    N1, N2, N3, Nww = R("N1"), R("N2"), R("N3"), R("Nww")
    증명("R1 링크 2계 미분: |ω'×r| ≤ A·L, |ω×r| ≤ W·L, |ω×(ω×r)| ≤ W·|ω×r| (V4b), 삼각 → |r''| ≤ L(A + W²)",
         [L >= 0, Nwd >= 0, Nwd <= A, Nw >= 0, Nw <= W, N1 <= Nwd * L, Nww >= 0, Nww <= Nw * L, N2 <= Nw * Nww,
          N3 <= N1 + N2], N3 <= L * (A + W * W))
    B, T, Nst, NS, Ntt = R("B"), R("T"), R("Nst"), R("NS"), R("Ntt")
    증명("R2 합의 걸음 (귀납): |S| ≤ B, |t| ≤ T, |S + t| ≤ |S| + |t| → |S + t| ≤ B + T  (H = Σ L_j(A_j + W_j²))",
         [NS <= B, Ntt <= T, Nst <= NS + Ntt], Nst <= B + T)
    E, d, Ny, Nx2, P1, P2, ρ, k = R("E"), R("d"), R("Ny"), R("Nx2"), R("P1"), R("P2"), R("ρ"), z3.Int("k")
    증명("L1 립시츠 걸음: |M'X' − MX| ≤ |M'(X'−X)| + |(M'−M)X| (V5c), 첫 항 = |X'−X| ≤ E (길이 보존),"
         " 둘째 ≤ |d||X| (현 ≤ 호), |X| = |r| → ≤ E + |d||r|",
         [E >= 0, Ny >= 0, P1 >= 0, P1 <= E, P2 >= 0, P2 <= zabs(d) * Ny, Nx2 <= P1 + P2], Nx2 <= E + zabs(d) * Ny)
    증명("L2 립시츠 귀납: E_k ≤ k·ρ|r|, |d| ≤ ρ → E_(k+1) ≤ (k+1)·ρ|r|  (관절 j 의 링크는 회전 j+1 개 → (j+1)ρ|r|)",
         [k >= 0, ρ >= 0, Ny >= 0, E <= z3.ToReal(k) * ρ * Ny, zabs(d) <= ρ, Nx2 <= E + zabs(d) * Ny],
         Nx2 <= z3.ToReal(k + 1) * ρ * Ny)
    # G: 기울기 불확실
    w1, w2, r1, r2 = 벡터("w"), 벡터("v"), 벡터("s"), 벡터("t")
    증명("G1 항등식: ω*×r* − ω×r = (ω*−ω)×r* + ω×(r*−r)", [],
         z3.And(*[p == q for p, q in zip(차(외(w2, r2), 외(w1, r1)), 합(외(차(w2, w1), r2), 외(w1, 차(r2, r1))))]))
    Dw, Dr, Lr, Nt1, Nt2, Ng = R("Dw"), R("Dr"), R("Lr"), R("Nt1"), R("Nt2"), R("Ng")
    증명("G2 크기: |Δω| ≤ Dw, |ω| ≤ W, |r*| = |r| = L, |Δr| ≤ Dr, V4b·V5c → |Δg_j| ≤ Dw·L + W·Dr",
         [Dw >= 0, Dr >= 0, L >= 0, Nw >= 0, Nw <= W, Nt1 <= Dw * L, Nt2 <= Nw * Dr, Ng <= Nt1 + Nt2], Ng <= Dw * L + W * Dr)

    # ── P: 직동 관절 (변위 q_j 를 세계 축 z_j 방향으로) ──
    Bq, q_, Nq1, Nq2, Nq3, Nzz = R("Bq"), R("q_"), R("Nq1"), R("Nq2"), R("Nq3"), R("Nzz")
    증명("P1 직동의 2계 미분: (q z)'' = 2u(ω×z) + q(ω'×z + ω×(ω×z)), |ω×z| ≤ W, |ω'×z| ≤ A, |ω×(ω×z)| ≤ W², |q| ≤ B"
         " → ≤ 2|u|W + B(A + W²)",
         [Bq >= 0, zabs(q_) <= Bq, Nw >= 0, Nw <= W, Nwd >= 0, Nwd <= A, Nq1 <= 2 * zabs(u) * Nw, Nzz >= 0, Nzz <= Nwd + Nw * Nw,
          Nq2 <= zabs(q_) * Nzz, Nq3 <= Nq1 + Nq2], Nq3 <= 2 * zabs(u) * W + Bq * (A + W * W))
    Dq, Dz, cc_ = R("Dq"), R("Dz"), R("cc_")
    증명("P2 직동 립시츠: q*z* − qz = (q*−q)z* + q(z*−z), |q*−q| ≤ ρ, |z*| = 1, |z*−z| ≤ c·ρ (앞 회전 c 개), |q| ≤ B"
         " → ≤ ρ(1 + B·c)",
         [ρ >= 0, Bq >= 0, cc_ >= 0, zabs(q_) <= Bq, Dq <= ρ, Dz <= cc_ * ρ, Nq3 <= Dq + zabs(q_) * Dz], Nq3 <= ρ * (1 + Bq * cc_))
    Sp = R("Sp")
    증명("P3 직동 기울기 불확실: Δ(u z) ≤ |u|cρ, Δ(q ω×z) ≤ ρW + B(|Δω| + W|Δz|) ≤ ρW + Bρ(S + Wc)"
         " → 합 ≤ ρ(|u|c + W + B(S + Wc))",
         [ρ >= 0, Bq >= 0, cc_ >= 0, Sp >= 0, W >= 0, zabs(q_) <= Bq, Nq1 <= zabs(u) * cc_ * ρ, Dw >= 0, Dw <= Sp * ρ,
          Nq2 <= ρ * W + zabs(q_) * (Dw + W * cc_ * ρ), Nq3 <= Nq1 + Nq2],
         Nq3 <= ρ * (zabs(u) * cc_ + W + Bq * (Sp + W * cc_)))

    # ── T: 상자와 멀어짐 (3차원) ──
    Hh, sg, sq, g, z0 = R("H"), R("σ"), R("sq"), R("g"), R("z0")
    증명("T1 상자 (아래 끝): 0 ≤ s ≤ σ 에서 s·g − ½s²H ≥ min(0, σg − ½σ²H) (오목 → 끝점, 좌표마다 |p_c''| ≤ |p''| ≤ H)",
         [Hh >= 0, sg >= 0, sq >= 0, sq <= sg],
         sq * g - sq * sq * Hh / 2 >= z3.If(0 <= sg * g - sg * sg * Hh / 2, 0, sg * g - sg * sg * Hh / 2))
    증명("T2 상자 (위 끝): s·g + ½s²H ≤ max(0, σg + ½σ²H)", [Hh >= 0, sg >= 0, sq >= 0, sq <= sg],
         sq * g + sq * sq * Hh / 2 <= z3.If(0 >= sg * g + sg * sg * Hh / 2, 0, sg * g + sg * sg * Hh / 2))
    gs, uc, xs0, xss = R("gs"), R("uc"), R("xs0"), R("xss")
    증명("T3 면 멀어짐: g* ≥ g − U, x*(s) ≥ x*(0) + s g* − ½s²H, s ≤ σ ≤ 2(g−U)/H → x*(s) ≥ x*(0)",
         [Hh > 0, uc >= 0, g - uc > 0, gs >= g - uc, sq >= 0, sq <= sg, sg * Hh <= 2 * (g - uc), xss >= xs0 + sq * gs - sq * sq * Hh / 2],
         xss >= xs0)
    av, Dv = 벡터("a"), 벡터("D")
    aD = R("aD")
    증명("T4 구 (3차원): |a+Δ|² − |a|² = 2a·Δ + |Δ|² ≥ 0 (a·Δ ≥ 0 이면)", [aD == 내(av, Dv), aD >= 0],
         내(합(av, Dv), 합(av, Dv)) >= 내(av, av))
    ag, 여분, da, ee, ar, Na2, Nr = R("ag"), R("여분"), R("da"), R("ee"), R("ar"), R("Na2"), R("Nr")
    증명("T5 구 멀어짐: a·Δ = s(a·g*) + a·r ≥ s·여분 − (da+e)·½s²H ≥ 0  (s ≤ 2·여분/((da+e)H), H 는 크기 상한 — √2 없음)",
         [sq >= 0, 여분 > 0, ag >= 여분, Na2 >= 0, Na2 <= da + ee, da >= 0, ee >= 0, Hh > 0, Nr >= 0,
          Nr <= sq * sq * Hh / 2, ar >= -Na2 * Nr, sq * (da + ee) * Hh <= 2 * 여분],
         sq * ag + ar >= 0)
    gv, Gv, gn, t1, t2, t3, Nea, Neg = R("gv"), R("Gv"), R("gn"), R("t1"), R("t2"), R("t3"), R("Nea"), R("Neg")
    증명("T6 a*·g* 아래 한계: a*·g* = a·g + a·Δg + Δa·g + Δa·Δg, 각 항 ≥ −(크기 곱) (V5a), |Δa| ≤ e, |Δg| ≤ U"
         " → a*·g* ≥ a·g − da·U − e·gn − e·U",
         [ee >= 0, Gv >= 0, gn >= 0, da >= 0, Nea >= 0, Nea <= ee, Neg >= 0, Neg <= Gv,
          t1 >= -da * Neg, t2 >= -Nea * gn, t3 >= -Nea * Neg, gv == ag + t1 + t2 + t3],
         gv >= ag - da * Gv - ee * gn - ee * Gv)

    통과 = sum(ok for _, ok, _, _ in 결과)
    저장소.기록("로봇공간증명", [(f"증명.{i:02d}", {"이름": n, "통과": ok, "z3": r, "초": t}) for i, (n, ok, r, t) in enumerate(결과)]
              + [("요약", {"증명": 통과, "전체": len(결과), "z3": z3.get_version_string()})])
    print(f"\n{통과}/{len(결과)} 증명 (z3 {z3.get_version_string()})")
    return 통과 == len(결과)


# 직접 실행하면
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
