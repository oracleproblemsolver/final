"""양밀스 질량 간극 — 수치해석 · 선형대수 · 산술 텐서 기하 세 관점 검증기
실행: python3 yang_mills_gap.py   (numpy, scipy 필요 / mpmath 있으면 기준값을 30자리로)
출력: 화면 + 양밀스_질량간극_결과.txt

대상: 2D 격자 SU(2) 양밀스(정확해가 있는 경우)와 4D 운동량 초입방체의 특이점 구간.
"""
import numpy as np
from scipy.special import ive
from scipy.integrate import quad

LOG = []
def P(s=""):
    print(s); LOG.append(s)

def u_j(beta, j):            # 지표 계수 비 c_j/c_0 = I_{2j+1}(β)/I_1(β)
    return ive(2*j+1, beta)/ive(1, beta)

# ════════════════════════════════════════════════════════════════
P("■ 1. 수치해석 관점")
# ════════════════════════════════════════════════════════════════
P("\n[1-1] 수렴률과 간극: 전달행렬 거듭제곱의 오차비 = exp(-aΔ)")
beta, L = 8.0, 4
M, jmax = 400, 30
al = (np.arange(M)+0.5)*np.pi/M
w = (2/np.pi)*np.sin(al)**2*(np.pi/M)
js = np.arange(0, jmax+0.5, 0.5)
chi = np.array([np.sin((2*j+1)*al)/np.sin(al) for j in js])
lam = np.array([u_j(beta, j) for j in js])**L
S = np.sqrt(w)[:, None]*((chi.T*lam) @ chi)*np.sqrt(w)[None, :]
aD = -L*np.log(u_j(beta, 0.5))
v0 = np.linalg.eigh(S)[1][:, -1]; v0 *= np.sign(v0.sum())
v = np.random.default_rng(0).standard_normal(M); errs = []
for n in range(1, 26):
    v = S @ v; v /= np.linalg.norm(v); v *= np.sign(v @ v0); errs.append(np.linalg.norm(v-v0))
P(f"  β={beta}, L={L}: 정확 aΔ = {aD:.10f}, 기대 오차비 = {np.exp(-aD):.8f}")
for n in (5, 10, 15, 20, 25):
    P(f"  반복 {n:2d}: 오차 {errs[n-1]:.3e}, 오차비 {errs[n-1]/errs[n-2]:.8f}")
P("  → 수렴률이 0이 되는 것(오차비 1)은 간극 0을 뜻한다. 해가 없다는 뜻이 아니다.")

P("\n[1-2] 피보나치 세분 수열로 연속극한 (g²=1, ℓ=1, 정확값 Δ=3/8)")
fib = [3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377]
D = [N**2*(-np.log(u_j(4.0*N**2, 0.5))) for N in fib]
for k, (N, d) in enumerate(zip(fib, D)):
    p = "" if k == 0 else f"  차수 p={np.log(abs((D[k-1]-0.375)/(d-0.375)))/np.log(N/fib[k-1]):.4f}"
    P(f"  N={N:4d}  Δ={d:.14f}  오차 {d-0.375:+.3e}{p}")
R = (fib[-1]**2*D[-1]-fib[-2]**2*D[-2])/(fib[-1]**2-fib[-2]**2)
P(f"  리처드슨 외삽(a² 소거) Δ* = {R:.14f}, 오차 {R-0.375:+.1e};  N_k+1/N_k → φ: {fib[-1]/fib[-2]:.6f}")

P("\n[1-3] 4D 초입방체 적분 구간 분할과 특이점 구간")
P("  Z(m) = ∫_[-π,π]^4 d^4k/(2π)^4 · 1/(k̂²+m²),  k̂² = Σ 4sin²(k_μ/2)  (4D 격자 글루온 전파자)")
try:
    from mpmath import mp, quad as mq, besseli, exp as mexp, erf as merf, sqrt as msqrt, pi as mpi, inf as minf
    mp.dps = 30; br = [0, 1, 10, 100, 1e3, 1e4, 1e5, 1e6, minf]
    Zex = lambda m2: float(mq(lambda t: mexp(-m2*t)*(mexp(-2*t)*besseli(0, 2*t))**4, br))
    J = float(mq(lambda t: (msqrt(mpi)*merf(msqrt(t))/(2*msqrt(t)))**4, br))
except ImportError:
    from scipy.special import erf
    def qi(f):
        e = [0]+[10.0**k for k in range(-3, 9)]
        return sum(quad(f, e[i], e[i+1], limit=400, epsrel=1e-13)[0] for i in range(len(e)-1))+quad(f, e[-1], np.inf)[0]
    Zex = lambda m2: qi(lambda t: np.exp(-m2*t)*ive(0, 2*t)**4)
    J = qi(lambda t: (np.sqrt(np.pi)*erf(np.sqrt(t))/(2*np.sqrt(t)))**4 if t > 0 else 1.0)
Z0 = Zex(0.0)
P(f"  기준값 Z(0) = {Z0:.15f},  J = ∫_[0,1]^4 du/u² = {J:.15f}")

def cube_integral(n, m2, G=4):
    x, wg = np.polynomial.legendre.leggauss(G); x = (x+1)/2; wg = wg/2
    h = np.pi/n
    k = ((np.arange(n)[:, None]+x[None, :])*h).ravel(); wk = np.tile(wg*h, n)
    s = 4*np.sin(k/2)**2; q = k**2; Mx = len(k); orig = np.arange(Mx) < G
    S3 = s[:, None, None]+s[None, :, None]+s[None, None, :]
    Q3 = q[:, None, None]+q[None, :, None]+q[None, None, :]
    W3 = wk[:, None, None]*wk[None, :, None]*wk[None, None, :]
    O3 = orig[:, None, None] & orig[None, :, None] & orig[None, None, :]
    A = Asing = C = 0.0
    for a in range(Mx):
        f = W3*wk[a]/(S3+s[a]+m2)
        A += f.sum()
        if orig[a]: Asing += f[O3].sum()
        if m2 == 0: C += (W3*wk[a]*(1/(S3+s[a])-1/(Q3+q[a]))).sum()
    nrm = 16/(2*np.pi)**4
    return nrm*A, nrm*Asing, nrm*(np.pi**2*J+C), h

P("   n     a:그대로 오차   b:특이칸 부등식 구간 - Z0              c:특이점 빼기 오차")
prev = None
for n in [3, 5, 8, 13, 21]:
    Za, As, Zc, h = cube_integral(n, 0.0)
    nrm = 16/(2*np.pi)**4
    lo, hi = Za-As+nrm*h*h*J, Za-As+nrm*h*h*J/(1-h*h/12)
    tag = ""
    if prev:
        tag = f"  p_a={np.log(abs(prev[1]/(Za-Z0)))/np.log(n/prev[0]):.3f} p_c={np.log(abs(prev[2]/(Zc-Z0)))/np.log(n/prev[0]):.3f}"
    P(f"  {n:3d}   {Za-Z0:+.3e}     [{lo-Z0:+.3e}, {hi-Z0:+.3e}] 포함={lo<=Z0<=hi}   {Zc-Z0:+.3e}{tag}")
    prev = (n, Za-Z0, Zc-Z0)
P("  간극 m>0 이면 특이점 구간이 사라진다 (n=13, 특이 처리 없음):")
for m2 in [1.0, 0.1, 0.01, 0.001]:
    P(f"   m²={m2:<6g} Z(m)={Zex(m2):.12f}  분할 적분 오차 {cube_integral(13, m2)[0]-Zex(m2):+.2e}")
P("  m→0 비해석성: (Z(m)-Z(0))/m² 의 ln m² 기울기 (이론 1/16π² = %.6f)" % (1/(16*np.pi**2)))
vals = [(m2, (Zex(m2)-Z0)/m2) for m2 in [1e-2, 1e-3, 1e-4, 1e-5]]
for (m1, r1), (m2, r2) in zip(vals, vals[1:]):
    P(f"   m² {m1:g}→{m2:g}: 기울기 {(r1-r2)/np.log(m1/m2):.6f}")

# ════════════════════════════════════════════════════════════════
P("\n■ 2. 선형대수 관점")
# ════════════════════════════════════════════════════════════════
P("\n[2-1] 지표(character)는 서로 직교하는 고유벡터 — 구적으로 확인")
G = np.array([[np.sum(w*chi[a]*chi[b]) for b in range(5)] for a in range(5)])
P("  ⟨χ_a, χ_b⟩ (j=0..2) 하르 측도 내적 행렬:")
for row in G: P("   " + "  ".join(f"{x:+.2e}" if abs(x) < 0.5 else f"{x:+.6f}" for x in row))
P("\n[2-2] 독립 채널(지표 j)들의 간극이 따르는 규칙: 카시미르 j(j+1)")
P("  연속극한에서 Δ_j = g²ℓ·j(j+1)/2.  비 Δ_j/Δ_1/2 의 기대값 = j(j+1)/(3/4) = 1, 8/3, 5, 8")
for N in [13, 89, 377]:
    b = 4.0*N**2
    r = [N**2*(-np.log(u_j(b, j))) for j in (0.5, 1.0, 1.5, 2.0)]
    P(f"  N={N:3d}: " + ", ".join(f"{x/r[0]:.6f}" for x in r))
P("\n[2-3] 매개변수끼리 교집합 없음: aΔ(β, L) = L · σ(β) 로 분리된다")
for b in [4.0, 8.0]:
    row = [-Lx*np.log(u_j(b, 0.5)) for Lx in (2, 4, 8)]
    P(f"  β={b}: L=2,4,8 → aΔ = " + ", ".join(f"{x:.8f}" for x in row) + f"  (비 {row[1]/row[0]:.6f}, {row[2]/row[1]:.6f})")
P("  ∂²ln(aΔ)/∂lnL∂β = 0  → β 와 L 은 서로 겹치지 않는 일방향 매개변수")

# ════════════════════════════════════════════════════════════════
P("\n■ 3. 산술 텐서 기하 관점")
# ════════════════════════════════════════════════════════════════
P("\n[3-1] 곡률 = 교환자: 비가환 링크의 플라켓은 순서를 바꾸면 달라진다")
rng = np.random.default_rng(1)
def su2():
    q = rng.standard_normal(4); q /= np.linalg.norm(q)
    return np.array([[q[0]+1j*q[3], q[2]+1j*q[1]], [-q[2]+1j*q[1], q[0]-1j*q[3]]])
A_, B_ = su2(), su2()
comm = A_@B_ - B_@A_
P(f"  SU(2) 두 링크: ‖AB−BA‖ = {np.linalg.norm(comm):.6f}  (U(1) 이면 항상 0)")
P("\n[3-2] 하르 측도의 독립 부분이 갖는 규칙: (2cosθ)^{2k} 의 모멘트 = 카탈랑 수")
P("  (BSD 의 사토-테이트 분포와 정확히 같은 측도 — 두 문제가 공유하는 대상)")
cat = [1, 1, 2, 5, 14, 42]
for kk in range(1, 6):
    mom = quad(lambda t: (2*np.cos(t))**(2*kk)*(2/np.pi)*np.sin(t)**2, 0, np.pi)[0]
    P(f"  k={kk}: 모멘트 {mom:.10f}   카탈랑 C_k = {cat[kk]}")
P("  β>0 이면 플라켓 측도에 e^{β cosθ} 가중이 붙어 규칙이 기울어진다:")
for b in [0.0, 1.0, 4.0]:
    Zb = quad(lambda t: np.exp(b*np.cos(t))*np.sin(t)**2, 0, np.pi)[0]
    m2 = quad(lambda t: (2*np.cos(t))**2*np.exp(b*np.cos(t))*np.sin(t)**2, 0, np.pi)[0]/Zb
    P(f"   β={b}: 2차 모멘트 {m2:.6f}")

# ════════════════════════════════════════════════════════════════
P("\n■ 4. 가우시안 프로세스 관점")
# ════════════════════════════════════════════════════════════════
P("\n[4-1] 간극 = GP 공분산의 지수 감쇠율 (1D 격자 GP = 이산 오른슈타인-울렌벡 과정)")
P("  공분산 C(t) = (−Δ_lat + m²)^{-1}(t),  정확해 C(t) = e^{−μ|t|}/(2 sinh μ),  cosh μ = 1 + m²/2")
for m in [1.0, 0.3, 0.1]:
    Nn = 4096; kk = 2*np.pi*np.fft.fftfreq(Nn)
    Ct = np.real(np.fft.ifft(1/(4*np.sin(kk/2)**2 + m*m)))
    mu = np.arccosh(1 + m*m/2)
    rate = -np.log(Ct[11]/Ct[10])
    P(f"  m={m}: FFT 로 구한 감쇠율 {rate:.10f}, 정확 μ {mu:.10f}, 연속 m {m}   (μ/m = {mu/m:.6f})")
P("  → 공분산이 e^{−Δ|t|} 로 줄어드는 비율이 곧 간극. 간극 0 이면 감쇠가 거듭제곱으로 바뀐다.")

P("\n[4-2] 4D 전파자 Z(m) = 4D 격자 GP 한 점의 분산")
for m2 in [1.0, 0.1]:
    Ls = 16; kk = 2*np.pi*np.fft.fftfreq(Ls)
    kh = sum(np.meshgrid(*([4*np.sin(kk/2)**2]*4), indexing='ij'))
    spec = 1/(kh + m2)
    var_fv = spec.mean()                                  # 유한 부피 정확 분산
    rng4 = np.random.default_rng(int(m2*1000)+7); samp = []
    for _ in range(128):
        wn = np.fft.fftn(rng4.standard_normal((Ls,)*4))
        phi = np.real(np.fft.ifftn(wn*np.sqrt(spec)))
        samp.append(np.mean(phi**2))   # 평균을 빼지 않은 이차 모멘트
    P(f"  m²={m2}: 무한부피 Z(m) {Zex(m2):.6f},  16⁴ 유한부피 분산 {var_fv:.6f},  표본 분산(128회) {np.mean(samp):.6f} ± {np.std(samp)/np.sqrt(128):.6f}")
P("  → 1-3 의 특이점 구간 실험은 '간극 없는 가우시안 장의 한 점 분산'을 계산한 것과 같다.")

P("\n[4-3] GP 회귀로 연속극한 외삽 (불확실성 포함): 거친 격자 N=3..21 만 사용")
xs = np.array([1/N**2 for N in fib[:5]]); ys = np.array(D[:5])
def kern(a, b, th):
    s2, ell, c = np.exp(th)
    return s2*np.exp(-(a[:, None]-b[None, :])**2/(2*ell**2)) + c*a[:, None]*b[None, :]
def nlml(th):
    K = kern(xs, xs, th) + 1e-14*np.eye(len(xs))
    try: Lc = np.linalg.cholesky(K)
    except np.linalg.LinAlgError: return 1e10
    al_ = np.linalg.solve(Lc.T, np.linalg.solve(Lc, ys-ys.mean()))
    return 0.5*(ys-ys.mean())@al_ + np.log(np.diag(Lc)).sum()
from scipy.optimize import minimize
best = min((minimize(nlml, np.log(t0), method='Nelder-Mead', options={'maxiter': 4000}) for t0 in
            [(1e-6, 0.05, 1e-2), (1e-4, 0.2, 1.0), (1e-8, 0.01, 1e-1)]), key=lambda r: r.fun)
K = kern(xs, xs, best.x) + 1e-14*np.eye(len(xs)); k0 = kern(np.array([0.0]), xs, best.x)
mean0 = ys.mean() + (k0 @ np.linalg.solve(K, ys-ys.mean()))[0]
var0 = kern(np.array([0.0]), np.array([0.0]), best.x)[0, 0] - (k0 @ np.linalg.solve(K, k0.T))[0, 0]
sd0 = np.sqrt(max(var0, 0))
R2 = (21**2*D[4]-13**2*D[3])/(21**2-13**2)
P(f"  GP 예측 Δ(a→0) = {mean0:.10f} ± {sd0:.1e},  참값 3/8 과 차이 {mean0-0.375:+.2e} ({abs(mean0-0.375)/sd0 if sd0>0 else float('inf'):.2f}σ)")
P(f"  같은 자료의 리처드슨(N=13,21) = {R2:.10f}, 차이 {R2-0.375:+.2e} (불확실성 없음)")

# ════════════════════════════════════════════════════════════════
P("\n■ 5. 정상 구간(가우시안 프로세스)과 특이점 구간(바이어슈트라스) — 유클리드 거리 r 위의 이지선다")
# ════════════════════════════════════════════════════════════════
from scipy.optimize import brentq
P("  공통 자: 구조함수 D(r) = E|φ(x+r) − φ(x)|²  (r = 유클리드 거리, 시간축도 유클리드 축 하나)")
P("  간극 m 인 장: D(r) = (1 − e^{−m r})/m.  국소 기울기 s(r) = d ln D / d ln r")
P("   s → 1 (= 2H, H=1/2): 자기유사, 길이 눈금 없음 → 특이점 구간 (바이어슈트라스형)")
P("   s → 0              : 포화, 상관 e^{−m r} 로 소멸   → 정상 구간 (GP 지수 감쇠)")
x_star = brentq(lambda x: x/np.expm1(x) - 0.5, 0.1, 5)
P(f"  두 구간의 경계 s = 1/2 는 m·r* = {x_star:.10f} 에서 생긴다 → 간극 = {x_star:.6f} / r*")

P("\n[5-1] 표본 경로(정확 AR(1) 이산화)에서 r* 를 재고 간극을 거꾸로 읽기")
for m in [1.0, 0.1, 0.01]:
    dt = 0.02/m; n = 2_000_000; rgs = np.random.default_rng(int(1/m))
    rho = np.exp(-m*dt); C0 = 1/(2*m)
    z = rgs.standard_normal(n)*np.sqrt(C0*(1-rho**2))
    from scipy.signal import lfilter
    path = lfilter([1.0], [1.0, -rho], z)
    lags = np.unique(np.round(np.logspace(0, np.log10(400), 60)).astype(int))
    Dm = np.array([np.mean((path[l:]-path[:-l])**2) for l in lags]); rr = lags*dt
    sl = np.gradient(np.log(Dm), np.log(rr))
    i = np.where(sl < 0.5)[0][0]
    t_ = (0.5-sl[i-1])/(sl[i]-sl[i-1]); rstar = np.exp(np.log(rr[i-1]) + t_*(np.log(rr[i])-np.log(rr[i-1])))
    P(f"  참 간극 m={m:<5}: 경계 거리 r* = {rstar:9.4f} (이론 {x_star/m:9.4f}) → 읽은 간극 {x_star/rstar:.4f}")
    P(f"     r ≪ r* 에서 기울기 {sl[1]:.3f} (특이점 구간, 이론 1),  r ≫ r* 에서 기울기 {sl[-1]:.3f} (정상 구간, 이론 0)")

P("\n[5-2] 특이점 구간 = 바이어슈트라스–만델브로 합 (주파수 k_n = b^n 의 기하수열)")
P("  D_W(r) = Σ_n A_n² (1 − cos(b^n r)),   A_n² = (2/π) ∫_{b^{n−1/2}}^{b^{n+1/2}} dk/(k²+m²)")
P("  m = 0 이면 A_n² ∝ b^{−n} 이 되어 D_W 는 정확히 H=1/2 의 바이어슈트라스–만델브로 함수: D_W(b·r) = b·D_W(r)")
def A2(n, b, m):
    lo, hi = b**(n-0.5), b**(n+0.5)
    return (2/np.pi)*((hi-lo)/(lo*hi) if m == 0 else (np.arctan(hi/m)-np.arctan(lo/m))/m)
def DW(r, b, m, nmin=-80, nmax=80):
    ns = np.arange(nmin, nmax+1); a = np.array([A2(k, b, m) for k in ns])
    return np.sum(a[:, None]*(1-np.cos(np.outer(b**ns.astype(float), np.atleast_1d(r)))), axis=0)
rs = np.logspace(-2, 2, 400)
for b in [2.0, 1.2]:
    ratio = DW(rs, b, 0)/rs                       # 정확해 D(r)=r 대비
    selfsim = np.max(np.abs(DW(b*rs[:100], b, 0) - b*DW(rs[:100], b, 0))/(b*DW(rs[:100], b, 0)))
    P(f"  b={b}: m=0 에서 D_W(r)/r 의 로그주기 물결 범위 [{ratio.min():.5f}, {ratio.max():.5f}],  자기유사 오차 max|D_W(br)−bD_W(r)|/bD_W = {selfsim:.1e}")
P("  간극이 생기면 자기유사가 r ~ 1/m 에서 끊긴다 (b=1.2, m=1):")
for r_ in [0.01, 0.1, 1.0, 10.0, 100.0]:
    dw = DW(np.array([r_]), 1.2, 1.0)[0]; de = (1-np.exp(-r_))/1.0
    P(f"   r={r_:7.2f}: D_W {dw:.5f},  정확 GP {de:.5f},  비 {dw/de:.4f}")

P("  → r ≲ 1/m 에서는 1% 안팎으로 맞지만 r ≫ 1/m 에서는 띠 이산화 때문에 약 5% 모자란다:")
P("    바이어슈트라스 표현은 특이점 구간에 맞고, 정상 구간은 GP 공분산으로 쓰는 편이 정확하다.")
P("\n[5-3] 특이점 구간의 근원: 저주파(IR) 쪽 무한 꼬리 — 간극이 있으면 합이 닫힌다")
P("  한 점 분산 C(0) = ½ Σ_{n ≥ n_min} A_n² 의 부분합 (b=2)")
for nmin in [-5, -10, -20, -40]:
    c_gap = 0.5*sum(A2(k, 2.0, 1.0) for k in range(nmin, 81))
    c_nog = 0.5*sum(A2(k, 2.0, 0) for k in range(nmin, 81))
    P(f"   n_min={nmin:4d}: 간극 m=1 → {c_gap:.10f} (정확 0.5),  간극 0 → {c_nog:.4e} (발산)")

P("\n[5-4] 시간축 이지선다: 스펙트럼 표현 C(t) = Σ w_n e^{−E_n t} 의 유효 질량 m_eff(t) = −d ln C/dt")
P("  간극 없음: E_n = b^{−n} → 0 으로 기하 누적 (바이어슈트라스형 라플라스 합, w_n = b^{−n/2})")
P("  간극 있음: E_n = Δ + b^{−n},  Δ = 0.7975 (2D 양밀스의 aΔ)")
ns_ = np.arange(0, 200); bb = 2.0
for t_ in [1.0, 10.0, 100.0, 1000.0, 10000.0]:
    out_ = []
    for Dl in [0.0, aD]:
        E = Dl + bb**(-ns_.astype(float)); wv = bb**(-ns_/2)
        ex = np.exp(-(E-E.min())*t_)              # 공통 인자 e^{-E_min t} 를 빼서 언더플로 방지
        out_.append(np.sum(E*wv*ex)/np.sum(wv*ex))
    P(f"   t={t_:8.0f}: m_eff(간극 없음) = {out_[0]:.6f}  (≈ H/t = {0.5/t_:.6f}),   m_eff(간극 있음) = {out_[1]:.6f}")
P("  → 유클리드 시간 거리 t → ∞ 에서 m_eff → 0 이면 '간극 없음', m_eff → Δ > 0 이면 '간극 있음'")

# ════════════════════════════════════════════════════════════════
P("\n■ 6. 물리 단위로 옮기기 (ħc = 197.3269804 MeV·fm)")
# ════════════════════════════════════════════════════════════════
HBARC = 197.3269804
P("\n[6-1] 4D SU(3) 순수 게이지 이론: 가장 가벼운 0⁺⁺ 글루볼 = 간극")
P("  간극 Δ → 상관길이 ξ = ħc/Δ → 두 구간의 경계 r* = 1.2564·ξ → 경계 운동량 ħc/r*")
for lab, D_MeV in [("√σ=440 MeV × 3.405", 440*3.405), ("r0=0.472 fm 기준 1.65 GeV", 1650.0), ("Morningstar–Peardon 1.73 GeV", 1730.0)]:
    xi = HBARC/D_MeV; rs_ = x_star*xi
    P(f"  {lab:30s}: Δ={D_MeV:7.1f} MeV  ξ={xi:.4f} fm  r*={rs_:.4f} fm  ħc/r*={HBARC/rs_:7.1f} MeV")
P("  → r < 약 0.15 fm 가 특이점 구간(바이어슈트라스형), r > 약 0.15 fm 가 정상 구간(GP 지수 감쇠)")

P("\n[6-2] 2D 계산을 물리 단위로: 간극 = 끈 장력 × 고리 둘레 (원을 감은 색 플럭스관의 에너지)")
sig_lat = -np.log(u_j(8.0, 0.5)); sqrt_sigma = 440.0
a_fm = np.sqrt(sig_lat)*HBARC/sqrt_sigma; ell = 4*a_fm
D_phys = aD/a_fm*HBARC
P(f"  β=8, L=4, √σ=440 MeV 로 눈금: a = {a_fm:.4f} fm, 둘레 ℓ = {ell:.4f} fm")
P(f"  Δ = aΔ/a = {D_phys:.1f} MeV,   σ·ℓ = {sqrt_sigma**2*ell/HBARC:.1f} MeV  (같은 값)")

P("\n[6-3] 특이점 구간의 무게에 물리 눈금 Λ 를 넣기: 1-loop 달리는 결합 α_s(k) = 4π/(β₀ ln(k²/Λ²)), SU(3) 순수 게이지 β₀ = 11")
LAM = 250.0                                            # MeV (Λ_MSbar 순수 게이지 ≈ 244–256 MeV)
def alpha_s(k_MeV): return 4*np.pi/(11*np.log(k_MeV**2/LAM**2))
P(f"  Λ = {LAM} MeV.  운동량 → α_s:  " + ", ".join(f"{k/1000:.1f} GeV→{alpha_s(k):.3f}" for k in [1500, 3000, 10000, 100000]))
P("  바이어슈트라스 띠 무게 A_n² ∝ α_s(k_n)/k_n² (k_n = b^n·1.5 GeV, b=1.2) 로 바꾸면 D(r) 의 국소 기울기:")
bW = 1.2; ns = np.arange(0, 140); kn = 1500.0*bW**ns.astype(float)         # MeV, 특이점 구간(고운동량)만
w_run = alpha_s(kn)/kn**2*kn*(bW**0.5-bW**-0.5); w_fix = alpha_s(1500.0)/kn**2*kn*(bW**0.5-bW**-0.5)
def Dsum(r_fm, w): return np.sum(w*(1-np.cos(kn*r_fm/HBARC)))
for r_fm in [0.001, 0.003, 0.01, 0.03]:
    h_ = np.sqrt(bW)                                   # 로그주기 한 주기(b)에 걸친 기울기 → 물결 상쇄
    s_run = np.log(Dsum(r_fm*h_, w_run)/Dsum(r_fm/h_, w_run))/np.log(h_**2)
    s_fix = np.log(Dsum(r_fm*h_, w_fix)/Dsum(r_fm/h_, w_fix))/np.log(h_**2)
    ratio_ = (Dsum(r_fm, w_run)/Dsum(r_fm, w_fix))/(alpha_s(HBARC/r_fm)/alpha_s(1500.0))
    pred = 2/np.log((HBARC/r_fm)**2/LAM**2)
    P(f"   r={r_fm:6.3f} fm (ħc/r={HBARC/r_fm/1000:6.1f} GeV): 고정 무게 기울기 {s_fix:.4f},  달리는 무게 기울기 {s_run:.4f},  차이 {s_run-s_fix:.4f} (예측 2/ln(μ²/Λ²) = {pred:.4f}),  [D_run/D_fix]÷[α_s(ħc/r)/α_s(1.5 GeV)] = {ratio_:.4f}")
P("  → 물리 눈금을 넣으면 특이점 구간은 '거의' 자기유사: 기울기가 1 에서 로그로 천천히 벗어나고 r→0 에서 1 로 돌아간다 (점근적 자유성)")

open("양밀스_질량간극_결과.txt", "w", encoding="utf-8").write("\n".join(LOG)+"\n")
