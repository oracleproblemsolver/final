/* [초보 안내] 5계(크래클까지) 안전 판단의 두 번째 계산 채널 — 파이썬 명세(로봇/오계/모델5.py)와 같은 식을
 * '다른 방법으로' 계산한다. 파이썬은 응답을 조각 다항식 표로 만들어 겹쳐 더하지만, 여기서는 표 없이 닫힌 식으로 바로 구한다:
 *
 *   v_ref(t) = Σ_j V_j · 모자(t − t_j)                       (명령 속도 표본을 선분으로 잇기)
 *   P_k(t)   = v_ref 를 k 번 적분한 것 = Σ_j V_j · 모자적분_k(t − t_j)
 *   이동평균 세 번 = (1/(T₁T₂T₃)) · Σ_{A ⊆ {T₁,T₂,T₃}} (−1)^{|A|} · (그 함수를 세 번 적분한 것)(t − ΣA)
 *   ⇒ q^{(m)}(t) = (1/(T₁T₂T₃)) · Σ_A (−1)^{|A|} · P_{4−m}(t − ΣA)       (m = 1..4)
 *      Δq(t)     = (1/(T₁T₂T₃)) · Σ_A (−1)^{|A|} · [P_4(t − ΣA) − P_4(−ΣA)]
 *
 * 두 계산은 반올림까지 같지는 않다(더하는 순서·방법이 다름). 그래서 이 채널은 '같은 비트' 대신
 * "파이썬이 보내려는 명령을 이 채널도 따로 인증하는가" 를 본다 (허용 tol: 반올림 몫만큼만 너그럽게).
 * 출처: [S57] 이동평균(FIR) 구동, [S58] 벨 다항식, [S59] 테일러 나머지·e 꼬리 — 출처.md
 * 빌드: 로봇/커널/커널5.py (플래그는 커널2·3 과 같음: -ffp-contract=off -fno-fast-math, 경고는 모두 오류)
 */
#include <math.h>
#include <stddef.h>

/* 최대 관절 수 · 최대 표본 수 · 최대 금지구 수 */
#define SK5_N 12
#define SK5_S 480
#define SK5_SPH 32
/* 제약 8개: 관절속도 · 끝속도 · 관절한계 · 작업공간 · 접촉힘 · 금지구 · 힘률 · 끝저크 */
#define SK5_C 8

/* 환경: 파이썬 커널5.환경배열 과 같은 순서로 받은 숫자를 이름 붙여 담는다 */
typedef struct {
    int n;
    double h, surf, k, fmax, vmax, emax;      /* 주기 · 표면높이 · 강성 · 최대힘 · 최대관절속도 · 최대끝속도 */
    double wlo[3], whi[3];                    /* 작업공간 하한·상한 */
    double E, svar, amax, abrk;               /* 추종오차 · 표면변동 · 최대가속 · 제동가속 */
    int kind[SK5_N];                          /* 0 회전 · 1 직동 */
    double axis[SK5_N][3], link[SK5_N][3], L[SK5_N], qlo[SK5_N], qhi[SK5_N];
    double T[3];                              /* 필터 시간 (긴 것부터) */
    double fdot, ejerk;                       /* 최대힘률 · 최대끝저크 */
} env5;

/* 큰 배열은 스택 대신 함수 밖에 둔다 (한 번에 한 판정 — 파이썬 쪽이 잠금으로 차례를 지킨다) */
static double g_V[SK5_S][SK5_N];

static double absd(double x) { return x < 0.0 ? -x : x; }
static double maxd(double a, double b) { return a > b ? a : b; }
static double mind(double a, double b) { return a < b ? a : b; }

/* 환경 배열 읽기. 배열 길이가 맞지 않거나 값이 이상하면 −1 */
static int read_env(const double *a, int len, int n, env5 *e) {
    int i, j, p = 0;
    if (n < 1 || n > SK5_N || len != 16 + 10 * n + 5) return -1;
    e->n = n;
    e->h = a[p++]; e->surf = a[p++]; e->k = a[p++]; e->fmax = a[p++]; e->vmax = a[p++]; e->emax = a[p++];
    for (i = 0; i < 3; i++) e->wlo[i] = a[p++];
    for (i = 0; i < 3; i++) e->whi[i] = a[p++];
    e->E = a[p++]; e->svar = a[p++]; e->amax = a[p++]; e->abrk = a[p++];
    for (j = 0; j < n; j++) e->kind[j] = (int)a[p++];
    for (j = 0; j < n; j++) for (i = 0; i < 3; i++) e->axis[j][i] = a[p++];
    for (j = 0; j < n; j++) for (i = 0; i < 3; i++) e->link[j][i] = a[p++];
    for (j = 0; j < n; j++) e->L[j] = a[p++];
    for (j = 0; j < n; j++) e->qlo[j] = a[p++];
    for (j = 0; j < n; j++) e->qhi[j] = a[p++];
    for (i = 0; i < 3; i++) e->T[i] = a[p++];
    e->fdot = a[p++]; e->ejerk = a[p++];
    /* 필터를 긴 것부터 (작은 정렬) */
    for (i = 0; i < 2; i++) for (j = 0; j < 2 - i; j++)
        if (e->T[j] < e->T[j + 1]) { double t = e->T[j]; e->T[j] = e->T[j + 1]; e->T[j + 1] = t; }
    if (!(e->h > 0.0) || !(e->T[2] > 0.0) || !(e->abrk > 0.0)) return -1;
    for (j = 0; j < n; j++) if (e->kind[j] != 0 && e->kind[j] != 1) return -1;
    return 0;
}

/* 최대절대(v): 가장 큰 |v_i| */
static double maxabs(const double *v, int n) {
    double m = 0.0; int i;
    for (i = 0; i < n; i++) if (absd(v[i]) > m) m = absd(v[i]);
    return m;
}

/* 제동속도: 가장 빠른 관절이 a_b·h 만큼 줄도록 모두 같은 비율로 (한 번에 멈출 수 있으면 0) */
static void brake(const env5 *e, const double *v, double *out) {
    double m = maxabs(v, e->n), r; int i;
    if (m <= e->abrk * e->h) { for (i = 0; i < e->n; i++) out[i] = 0.0; return; }
    r = 1.0 - e->abrk * e->h / m;
    for (i = 0; i < e->n; i++) out[i] = v[i] * r;
}

/* 율제한: 한 주기 속도 변화를 ±a·h 로 자른다 */
static void ratelimit(const env5 *e, const double *v0, const double *cmd, double *out) {
    double a = e->amax * e->h, d; int i;
    for (i = 0; i < e->n; i++) {
        d = cmd[i] - v0[i];
        if (d > a) d = a;
        if (d < -a) d = -a;
        out[i] = v0[i] + d;
    }
}

/* 직동상한 B_j = max(|하한|, |상한|) + 1 */
static double pbound(const env5 *e, int j) { return maxd(absd(e->qlo[j]), absd(e->qhi[j])) + 1.0; }

/* 립시츠 상수 (각·변위 오차 ρ 가 끝을 옮기는 최대 거리 = 립·ρ) */
static double lipschitz(const env5 *e) {
    double s = 0.0; int j, c = 0;
    for (j = 0; j < e->n; j++) {
        if (e->kind[j] == 0) c++;
        else s += 1.0 + pbound(e, j) * (double)c;
        s += e->L[j] * (double)c;
    }
    return s;
}

/* 끝속도상한: Σ 링크 |r_j|·(앞 회전 속도 합) + 직동 몫 */
static double tipspeed(const env5 *e, const double *v) {
    double s = 0.0, sum = 0.0; int j;
    for (j = 0; j < e->n; j++) {
        if (e->kind[j] == 0) sum += absd(v[j]);
        else s += absd(v[j]) + pbound(e, j) * sum;
        s += e->L[j] * sum;
    }
    return s;
}

/* 순기구학: 회전은 오일러 꼴 e^{θK} = I + sinθ·K + (1 − cosθ)·K²  (K = [a]×) */
static void fk(const env5 *e, const double *q, double *p) {
    double R[3][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}}, G[3][3], N[3][3], K[3][3], K2[3][3];
    int j, r, c, m;
    p[0] = p[1] = p[2] = 0.0;
    for (j = 0; j < e->n; j++) {
        const double *a = e->axis[j];
        if (e->kind[j] == 0) {
            double s = sin(q[j]), c1 = 1.0 - cos(q[j]);
            K[0][0] = 0; K[0][1] = -a[2]; K[0][2] = a[1];
            K[1][0] = a[2]; K[1][1] = 0; K[1][2] = -a[0];
            K[2][0] = -a[1]; K[2][1] = a[0]; K[2][2] = 0;
            for (r = 0; r < 3; r++) for (c = 0; c < 3; c++) {
                K2[r][c] = 0.0;
                for (m = 0; m < 3; m++) K2[r][c] += K[r][m] * K[m][c];
            }
            for (r = 0; r < 3; r++) for (c = 0; c < 3; c++) G[r][c] = (r == c ? 1.0 : 0.0) + s * K[r][c] + c1 * K2[r][c];
            for (r = 0; r < 3; r++) for (c = 0; c < 3; c++) {
                N[r][c] = 0.0;
                for (m = 0; m < 3; m++) N[r][c] += R[r][m] * G[m][c];
            }
            for (r = 0; r < 3; r++) for (c = 0; c < 3; c++) R[r][c] = N[r][c];
        } else {
            for (r = 0; r < 3; r++) p[r] += q[j] * (R[r][0] * a[0] + R[r][1] * a[1] + R[r][2] * a[2]);
        }
        for (r = 0; r < 3; r++) p[r] += R[r][0] * e->link[j][0] + R[r][1] * e->link[j][1] + R[r][2] * e->link[j][2];
    }
}

/* 회전반경: 칸마다 관절 범위 Φ → 끝 반경 (회전은 거리 보존 |e^{φK} − I| ≤ |φ|) */
static double rot_radius(const env5 *e, const double *phi) {
    double sum = 0.0, rho = 0.0; int j;
    for (j = 0; j < e->n; j++) {
        if (e->kind[j] == 0) sum += phi[j];
        else rho += phi[j] + pbound(e, j) * sum;
        rho += e->L[j] * sum;
    }
    return rho;
}

/* 이항계수 (작은 수만) */
static double binom(int n, int k) {
    double r = 1.0; int i;
    for (i = 1; i <= k; i++) r = r * (double)(n - k + i) / (double)i;
    return r;
}

/* 벨 점화식 Y_{n+1} = Σ_m C(n,m) Y_{n−m} x_{m+1}  (x[0..4] = 1..5 계, Y[0..5]) */
static void bell(const double *x, double *Y) {
    int n, m;
    Y[0] = 1.0;
    for (n = 0; n < 5; n++) {
        Y[n + 1] = 0.0;
        for (m = 0; m <= n; m++) Y[n + 1] += binom(n, m) * Y[n - m] * x[m];
    }
}

/* 끝미분상한: D[j][0..4] 관절 1..5 계 상한 → out[0..4] 끝점 1..5 계 상한 (직동은 라이프니츠) */
static void tipderiv(const env5 *e, double D[][5], double *out) {
    double x[5] = {0, 0, 0, 0, 0}, Y[6], qd[6];
    int j, k, m;
    for (k = 0; k < 5; k++) out[k] = 0.0;
    for (j = 0; j < e->n; j++) {
        if (e->kind[j] == 0) {
            for (m = 0; m < 5; m++) x[m] += D[j][m];
        } else {
            bell(x, Y);
            qd[0] = pbound(e, j);
            for (m = 0; m < 5; m++) qd[m + 1] = D[j][m];
            for (k = 1; k <= 5; k++)
                for (m = 0; m <= k; m++) out[k - 1] += binom(k, m) * qd[m] * Y[k - m];
        }
        bell(x, Y);
        for (k = 0; k < 5; k++) out[k] += e->L[j] * Y[k + 1];
    }
}

/* 미분 점화식 ①: s → (s, 2s/T₁, 4s/(T₁T₂), 8s/(T₁T₂T₃)) */
static void dbounds(double s, const double *T, double *b) {
    b[0] = s;
    b[1] = 2.0 * b[0] / T[0];
    b[2] = 2.0 * b[1] / T[1];
    b[3] = 2.0 * b[2] / T[2];
}

/* 모자적분_k(u): 모자 함수(높이 1, 반폭 h)를 k 번 적분한 값.
 *   = [(u+h)₊^{k+1} − 2u₊^{k+1} + (u−h)₊^{k+1}] / ((k+1)!·h)
 *   u ≥ h 이면 같은 식을 짝수 항만 남긴 꼴 2Σ_{i 짝수 ≥ 2} C(k+1,i) u^{k+1−i} h^i / ((k+1)!·h) 로 (큰 수끼리 빼지 않게) */
static double hatint(int k, double u, double h) {
    int n = k + 1, i;
    double f = 1.0, r = 0.0;
    for (i = 2; i <= n; i++) f *= (double)i;
    if (u <= -h) return 0.0;
    if (u >= h) {
        for (i = 2; i <= n; i += 2) r += 2.0 * binom(n, i) * pow(u, (double)(n - i)) * pow(h, (double)i);
        return r / (f * h);
    }
    r = pow(u + h, (double)n);
    if (u > 0.0) r -= 2.0 * pow(u, (double)n);
    return r / (f * h);
}

/* 모멘트 누적합 g_M[r][j][i] = Σ_{l<j} V_l·t_l^r (r = 0..3) — 모자 꼬리(u ≥ h)를 한꺼번에 더할 때 쓴다 */
static double g_M[4][SK5_S + 1][SK5_N];
static int g_K;

static void moments(int S, const double *tj, int n) {
    int r, j, i;
    for (i = 0; i < n; i++) for (r = 0; r < 4; r++) g_M[r][0][i] = 0.0;
    for (j = 0; j < S; j++)
        for (i = 0; i < n; i++) {
            double w = g_V[j][i];
            for (r = 0; r < 4; r++) { g_M[r][j + 1][i] = g_M[r][j][i] + w; w *= tj[j]; }
        }
}

/* P_k(t) 관절 i: Σ_j V_j · 모자적분_k(t − t_j).
 *   t − t_j ≥ 2h 인 표본(j ≤ jA)은 모자 꼬리가 다항식이라 모멘트 누적합으로 한 번에:
 *     k=1: h·ΣV   k=2: h·Σ V u   k=3: Σ V (u²h/2 + h³/12)   k=4: Σ V (u³h/6 + u h³/12)   (u = t − t_j)
 *   그 다음 네 표본만 모자적분_k 로 직접, 그 뒤는 아직 시작 전이라 0 */
static double Pk(int k, double t, int S, const double *tj, int i, double h) {
    double s = 0.0, M0, M1, M2, M3;
    int jA = (int)floor(t / h) + g_K - 2, j, c;
    if (jA > S - 1) jA = S - 1;
    if (jA >= 0 && k >= 1) {
        c = jA + 1;
        M0 = g_M[0][c][i]; M1 = g_M[1][c][i]; M2 = g_M[2][c][i]; M3 = g_M[3][c][i];
        if (k == 1) s = h * M0;
        else if (k == 2) s = h * (t * M0 - M1);
        else if (k == 3) s = h / 2.0 * (t * t * M0 - 2.0 * t * M1 + M2) + h * h * h / 12.0 * M0;
        else s = h / 6.0 * (t * t * t * M0 - 3.0 * t * t * M1 + 3.0 * t * M2 - M3) + h * h * h / 12.0 * (t * M0 - M1);
    }
    for (j = jA + 1 < 0 ? 0 : jA + 1; j < S && j <= jA + 4; j++) s += g_V[j][i] * hatint(k, t - tj[j], h);
    return s;
}

/* 이동평균 세 번을 닫힌 식으로: (1/ΠT) Σ_A (−1)^{|A|} P_k(t − ΣA) */
static double ma3(int k, double t, int S, const double *tj, int i, const env5 *e) {
    double s = 0.0; int A;
    for (A = 0; A < 8; A++) {
        double sh = 0.0; int sg = 1, b;
        for (b = 0; b < 3; b++) if (A & (1 << b)) { sh += e->T[b]; sg = -sg; }
        s += (double)sg * Pk(k, t - sh, S, tj, i, e->h);
    }
    return s / (e->T[0] * e->T[1] * e->T[2]);
}

/* 계획: 지난 표본(앞을 0 으로 채워 K+1 개) + v1 + 제동 사슬. 표본 수를 돌려준다 (넘치면 −1) */
static int plan(const env5 *e, const double *hist, int H, const double *v1, int K) {
    int S = 0, i, r;
    double v[SK5_N], w[SK5_N];
    for (r = 0; r < K + 1; r++) {
        int src = H - (K + 1) + r;
        for (i = 0; i < e->n; i++) g_V[S][i] = src >= 0 ? hist[src * e->n + i] : 0.0;
        S++;
    }
    for (i = 0; i < e->n; i++) { g_V[S][i] = v1[i]; v[i] = v1[i]; }
    S++;
    while (maxabs(v, e->n) > 0.0 && S < K + 2 + 400) {
        if (S >= SK5_S) return -1;
        brake(e, v, w);
        for (i = 0; i < e->n; i++) { v[i] = w[i]; g_V[S][i] = w[i]; }
        S++;
    }
    return S;
}

/* 허용 비교: x ≤ lim (+ tol·(1 + |lim|)) */
static int le_tol(double x, double lim, double tol) { return x <= lim + tol * (1.0 + absd(lim)); }

/* table_impl: early = 1 이면 제약 하나라도 거짓이 되는 순간 멈춘다 (결정의 이분법은 '모두 참인가' 만 알면 되므로) */
static int table_impl(const double *ea, int elen, int n, const double *q, const double *hist, int H, const double *v1,
                      double margin, const double *sph, int ns, double tol, int early, int *flags, int *info) {
    env5 e;
    int K, S, i, j, c, P, p, L, m, touch_any = 0;
    double sT, slope[SK5_N], bnd[SK5_N][4], smax = 0.0, Cl, tau, endt, tj[SK5_S];
    double vmx[SK5_N], pmx[SK5_N], lip, mg, c0[3], rho0, lo, hi, fl;
    double d[5][SK5_N], phi[SK5_N], om[SK5_N], qp[SK5_N], ctr[3], rho, srad;
    double base[SK5_N], D[SK5_N][5], Dp[SK5_N][5], tdn[5], tdp[5], pb[4], pslope;
    int okv, oke, okj = 1, okw = 1, okf = 1, oks = 1, okr = 1, okj3;
    if (read_env(ea, elen, n, &e) != 0 || ns < 0 || ns > SK5_SPH || H < 0) return -1;
    sT = e.T[0] + e.T[1] + e.T[2];
    K = 2 + (int)ceil(sT / e.h);
    S = plan(&e, hist, H, v1, K);
    if (S < 0) return -1;
    for (j = 0; j < S; j++) tj[j] = (double)(j - K) * e.h;
    g_K = K;
    moments(S, tj, n);
    /* 관절마다 v_ref 기울기 → 미분 점화식 ① */
    for (i = 0; i < n; i++) {
        slope[i] = 0.0;
        for (j = 1; j < S; j++) slope[i] = maxd(slope[i], absd(g_V[j][i] - g_V[j - 1][i]));
        slope[i] /= e.h;
        dbounds(slope[i], e.T, bnd[i]);
        smax = maxd(smax, slope[i]);
    }
    /* e 사다리: 5계 나머지 C·τ⁵/5! ≤ 1e−7 이 될 때까지 칸을 반으로 (2 … 64) */
    dbounds(maxd(smax, 1e-12), e.T, pb);
    Cl = pb[3];
    L = 2;
    while (L < 64 && Cl * pow(e.h / (double)L, 5.0) / 120.0 > 1e-7) L *= 2;
    tau = e.h / (double)L;
    endt = (double)(S - K) * e.h + sT;          /* (마지막 κ + 1)·h + ΣT */
    P = (int)ceil(endt / tau - 1e-9) + 1;       /* 정수 근처에서 세 채널이 같은 점 수를 고르게 */
    info[0] = L; info[1] = P;
    /* 관절속도·끝속도 (이미 보낸 지령보다 나빠지지 않으면 됨) */
    for (i = 0; i < n; i++) {
        vmx[i] = 0.0; pmx[i] = 0.0;
        for (j = 0; j < S; j++) vmx[i] = maxd(vmx[i], absd(g_V[j][i]));
        for (j = 0; j <= K; j++) pmx[i] = maxd(pmx[i], absd(g_V[j][i]));
    }
    okv = le_tol(maxabs(vmx, n), maxd(e.vmax, maxabs(pmx, n)), tol);
    oke = le_tol(tipspeed(&e, vmx), maxd(e.emax, tipspeed(&e, pmx)), tol);
    if (early && !(okv && oke)) {
        for (i = 0; i < SK5_C; i++) flags[i] = 0;
        flags[0] = okv; flags[1] = oke;
        return 0;
    }
    lip = lipschitz(&e);
    mg = margin + 2.0 * e.E;
    fk(&e, q, c0);
    rho0 = lip * mg;
    fl = e.surf + e.svar - e.fmax / e.k;          /* 접촉힘 한계 높이 */
    for (i = 0; i < n; i++) base[i] = ma3(4, 0.0, S, tj, i, &e);
    for (p = 0; p < P; p++) {
        double t = (double)p * tau;
        for (i = 0; i < n; i++) {
            /* 미분 점화식: q^{(m)} = 이동평균 세 번 의 닫힌 식 */
            d[0][i] = ma3(4, t, S, tj, i, &e) - base[i];
            for (m = 1; m <= 4; m++) d[m][i] = ma3(4 - m, t, S, tj, i, &e);
            /* e: 칸 관절 범위 Σ|q^{(m)}|τ^m/m! + C τ⁵/5!,  ω: 속도 범위 */
            phi[i] = absd(d[1][i]) * tau + absd(d[2][i]) * tau * tau / 2.0 + absd(d[3][i]) * pow(tau, 3.0) / 6.0
                     + absd(d[4][i]) * pow(tau, 4.0) / 24.0 + bnd[i][3] * pow(tau, 5.0) / 120.0;
            om[i] = absd(d[1][i]) + absd(d[2][i]) * tau + absd(d[3][i]) * tau * tau / 2.0 + absd(d[4][i]) * pow(tau, 3.0) / 6.0
                    + bnd[i][3] * pow(tau, 4.0) / 24.0;
            qp[i] = q[i] + d[0][i];
        }
        fk(&e, qp, ctr);
        rho = rot_radius(&e, phi) + lip * mg;
        /* 관절한계 (지금 넘쳐 있으면 더 나빠지지 않기) */
        for (i = 0; i < n; i++) {
            lo = qp[i] - phi[i] - mg; hi = qp[i] + phi[i] + mg;
            if (!le_tol(e.qlo[i] - lo, maxd(0.0, e.qlo[i] - (q[i] - mg)) + 1e-12, tol)) okj = 0;
            if (!le_tol(hi - e.qhi[i], maxd(0.0, (q[i] + mg) - e.qhi[i]) + 1e-12, tol)) okj = 0;
        }
        /* 작업공간 6면 */
        for (c = 0; c < 3; c++) {
            if (!le_tol(e.wlo[c] - (ctr[c] - rho), maxd(0.0, e.wlo[c] - (c0[c] - rho0)) + 1e-12, tol)) okw = 0;
            if (!le_tol((ctr[c] + rho) - e.whi[c], maxd(0.0, (c0[c] + rho0) - e.whi[c]) + 1e-12, tol)) okw = 0;
        }
        /* 접촉힘 */
        if (!le_tol(fl - (ctr[2] - rho), maxd(0.0, fl - (c0[2] - rho0)) + 1e-12, tol)) okf = 0;
        /* 금지구 */
        for (c = 0; c < ns; c++) {
            const double *b = sph + 4 * c;
            double dx = ctr[0] - b[0], dy = ctr[1] - b[1], dz = ctr[2] - b[2];
            double dist = sqrt(dx * dx + dy * dy + dz * dz) - rho;
            double ex = c0[0] - b[0], ey = c0[1] - b[1], ez = c0[2] - b[2];
            double dist0 = sqrt(ex * ex + ey * ey + ez * ez) - rho0;
            if (!le_tol(mind(b[3], dist0) - 1e-12, dist, tol)) oks = 0;
        }
        /* 힘률: 표면에 닿을 수 있는 칸에서 강성·|ż| ≤ 최대힘률 (경계는 너그럽게: tol 만큼 덜 닿는 것으로) */
        if ((ctr[2] - rho) < e.surf + e.svar - tol) {
            touch_any = 1;
            srad = rot_radius(&e, om);
            if (!le_tol(e.k * srad, e.fdot, tol)) okr = 0;
        }
        if (early && !(okj && okw && okf && oks && okr)) break;
    }
    (void)touch_any;
    /* 끝저크: 벨 Y₃ */
    for (i = 0; i < n; i++) {
        D[i][0] = vmx[i];
        for (m = 0; m < 4; m++) D[i][m + 1] = bnd[i][m];
        pslope = 0.0;
        for (j = 1; j <= K; j++) pslope = maxd(pslope, absd(g_V[j][i] - g_V[j - 1][i]));
        dbounds(pslope / e.h, e.T, pb);
        Dp[i][0] = pmx[i];
        for (m = 0; m < 4; m++) Dp[i][m + 1] = pb[m];
    }
    tipderiv(&e, D, tdn);
    tipderiv(&e, Dp, tdp);
    okj3 = le_tol(tdn[2], maxd(e.ejerk, tdp[2]), tol);
    flags[0] = okv; flags[1] = oke; flags[2] = okj; flags[3] = okw;
    flags[4] = okf; flags[5] = oks; flags[6] = okr; flags[7] = okj3;
    return 0;
}

/* sk5_table: 가능표 (제약 8개, 끝까지 계산). 돌려줌: 0 계산함 · −1 입력 오류.  info[0] = 칸 수 L, info[1] = 점 수 */
int sk5_table(const double *ea, int elen, int n, const double *q, const double *hist, int H, const double *v1,
              double margin, const double *sph, int ns, double tol, int *flags, int *info);
int sk5_table(const double *ea, int elen, int n, const double *q, const double *hist, int H, const double *v1,
              double margin, const double *sph, int ns, double tol, int *flags, int *info) {
    return table_impl(ea, elen, n, q, hist, H, v1, margin, sph, ns, tol, 0, flags, info);
}

/* sk5_decide: 이분법 결정 (파이썬 모델5.결정 과 같은 순서, tol = 0). 돌려줌: 1 인증 · 0 제동 · −1 입력 오류 */
int sk5_decide(const double *ea, int elen, int n, const double *q, const double *hist, int H, const double *cmd,
               double margin, const double *sph, int ns, int iters, double *s_out, double *v_out, int *flags);
int sk5_decide(const double *ea, int elen, int n, const double *q, const double *hist, int H, const double *cmd,
               double margin, const double *sph, int ns, int iters, double *s_out, double *v_out, int *flags) {
    env5 e;
    double v0[SK5_N], br[SK5_N], rl[SK5_N], mix[SK5_N], lo = 0.0, hi = 1.0, mid;
    int i, it, f[SK5_C], info[2], all;
    if (read_env(ea, elen, n, &e) != 0 || H < 1) return -1;
    for (i = 0; i < n; i++) v0[i] = hist[(H - 1) * n + i];
    brake(&e, v0, br);
    ratelimit(&e, v0, cmd, rl);
    if (table_impl(ea, elen, n, q, hist, H, rl, margin, sph, ns, 0.0, 1, f, info) != 0) return -1;
    all = 1;
    for (i = 0; i < SK5_C; i++) all = all && f[i];
    if (all) {
        *s_out = 1.0;
        for (i = 0; i < n; i++) v_out[i] = rl[i];
        for (i = 0; i < SK5_C; i++) flags[i] = f[i];
        return 1;
    }
    for (it = 0; it < iters; it++) {
        mid = 0.5 * (lo + hi);
        for (i = 0; i < n; i++) mix[i] = br[i] + mid * (rl[i] - br[i]);
        if (table_impl(ea, elen, n, q, hist, H, mix, margin, sph, ns, 0.0, 1, f, info) != 0) return -1;
        all = 1;
        for (i = 0; i < SK5_C; i++) all = all && f[i];
        if (all) lo = mid; else hi = mid;
    }
    for (i = 0; i < n; i++) v_out[i] = br[i] + lo * (rl[i] - br[i]);
    if (sk5_table(ea, elen, n, q, hist, H, v_out, margin, sph, ns, 0.0, f, info) != 0) return -1;
    all = 1;
    for (i = 0; i < SK5_C; i++) { flags[i] = f[i]; all = all && f[i]; }
    *s_out = lo;
    return all;
}

/* sk5_derivs: 시험용 — 점 p 의 Δq^{(m)} (m = 0..4) 를 out[m*n + i] 에 (가능표와 같은 식) */
int sk5_derivs(const double *ea, int elen, int n, const double *hist, int H, const double *v1, int p, double *out);
int sk5_derivs(const double *ea, int elen, int n, const double *hist, int H, const double *v1, int p, double *out) {
    env5 e;
    int K, S, i, j, m, L;
    double sT, tj[SK5_S], smax = 0.0, pb[4], tau, t, sl;
    if (read_env(ea, elen, n, &e) != 0 || H < 0 || p < 0) return -1;
    sT = e.T[0] + e.T[1] + e.T[2];
    K = 2 + (int)ceil(sT / e.h);
    S = plan(&e, hist, H, v1, K);
    if (S < 0) return -1;
    for (j = 0; j < S; j++) tj[j] = (double)(j - K) * e.h;
    g_K = K;
    moments(S, tj, n);
    for (i = 0; i < n; i++) {
        sl = 0.0;
        for (j = 1; j < S; j++) sl = maxd(sl, absd(g_V[j][i] - g_V[j - 1][i]));
        smax = maxd(smax, sl / e.h);
    }
    dbounds(maxd(smax, 1e-12), e.T, pb);
    L = 2;
    while (L < 64 && pb[3] * pow(e.h / (double)L, 5.0) / 120.0 > 1e-7) L *= 2;
    tau = e.h / (double)L;
    t = (double)p * tau;
    for (i = 0; i < n; i++) {
        out[i] = ma3(4, t, S, tj, i, &e) - ma3(4, 0.0, S, tj, i, &e);
        for (m = 1; m <= 4; m++) out[m * n + i] = ma3(4 - m, t, S, tj, i, &e);
    }
    return L;
}
