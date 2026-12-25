// [초보 안내] 공간(3차원) n 관절 팔의 2계 안전 결정을 C 로 다시 짠 '두 번째 계산 채널'.
// 명세는 로봇/공간/모델3.py 이고, 같은 식을 같은 연산 순서로 계산해 파이썬과 비트까지 같아야 한다.
// 마이크로컨트롤러로 옮길 수 있게: 동적 메모리·재귀·전역 가변 상태 없음, 반복 횟수는 모두 정해진 상한 안.
/*
 * 안전커널3 — 2계·공간 n 관절 안전 결정. 기구학의 미분을 관절마다 쌓는 점화식 (명세: 로봇/공간/모델3.py)
 *   0계  R_j = R_(j-1)·Rot(a_j, q_j)
 *   1계  ω_j = ω_(j-1) + u_j z_j,   W_j = W_(j-1) + |u_j|
 *   2계  A_j = A_(j-1) + |u_j| W_(j-1),   H = Σ |r_j| (A_j + W_j²)
 */
// math.h: sin·cos·sqrt·fabs·ceil·isfinite
#include <math.h>
// stddef.h
#include <stddef.h>

// 관절 수 상한
#define SK3_MAXJ 8
// 금지구 수 상한
#define SK3_MAXS 8
// 이분법 횟수
#define SK3_ITERS 32
// 가능표 칸 수
#define SK3_NFLAG 6
// 파이썬 min 과 같은 선택 (둘째가 더 작을 때만 둘째)
#define PYMIN(a, b) (((b) < (a)) ? (b) : (a))
// 파이썬 max 와 같은 선택 (둘째가 더 클 때만 둘째)
#define PYMAX(a, b) (((b) > (a)) ? (b) : (a))

// 상수들 (파이썬 명세와 같은 값)
static const double SK3_HALF = 0.5;
static const double SK3_TWO = 2.0;
static const double SK3_EPS_JOINT = 1e-12;
static const double SK3_SHRINK = 1.0 - 1e-9;

// 관절 값 묶음
typedef struct { double v[SK3_MAXJ]; } sk3_vec;
// 3차원 벡터
typedef struct { double x, y, z; } sk3_v3;
// 회전 행렬 (열 세 개)
typedef struct { sk3_v3 c[3]; } sk3_rot;
// 기울기와 b² 의 계수 H
typedef struct { double gx, gy, gz, H; } sk3_slope;
// 3차원 상자 (좌표마다 아래·위)
typedef struct { double lo[3], hi[3]; } sk3_box;
// 금지구
typedef struct { double x, y, z, r; } sk3_sphere;
// cos·sin 한 쌍 (회전 한 칸의 값)
typedef struct { double c, s; } sk3_cs;
// 경로 범위: 측정 여유 d 와 경로 길이 sig (서로 바꿔 넣지 못하게 이름 붙인 묶음)
typedef struct { double d, sig; } sk3_span;
// 면: 좌표(0·1·2), 아래 면인가, 한계
typedef struct { int c, lower; double lim; } sk3_facespec;
// 가능표 칸 번호
enum { SK3_F_JSPEED, SK3_F_TSPEED, SK3_F_JOINT, SK3_F_WORK, SK3_F_FORCE, SK3_F_SPHERE };
// 환경 배열에서 관절마다 쓰는 칸 수 (종류 1 + 축 3 + 링크 3 + 길이 1 + 하한 1 + 상한 1), 성분 수, 구 한 개의 칸 수
enum { SK3_PER_JOINT = 10, SK3_DIM = 3, SK3_SPH_STRIDE = 4 };
// 관절 묶음의 시작 칸 (× n): 종류 0, 축 1, 링크 4, 길이 7, 하한 8, 상한 9
enum { SK3_OFF_AXIS = 1, SK3_OFF_LINK = 4, SK3_OFF_L = 7, SK3_OFF_QLO = 8, SK3_OFF_QHI = 9 };
// 관절 종류
enum { SK3_REV = 0, SK3_PRI = 1 };
// 직동 변위 상한의 여유 (센서 검문 0.5 + 관 0.5)
static const double SK3_PRI_MARGIN = 1.0;
// 축 크기 허용 (|a|² − 1)
static const double SK3_UNIT_TOL = 1e-12;

// 환경
typedef struct {
    // 관절 수
    int n;
    // 주기·표면·강성·최대힘·관절속도·끝속도·작업 공간·추종오차·표면변동·최대가속·제동가속
    double h, surf, k, fmax, wmax, vmax, wlo[3], whi[3], E, surfvar, amax, ab;
    // 관절마다: 축(0·1·2), 링크 벡터, 링크 길이, 한계
    int kind[SK3_MAXJ];
    sk3_v3 axis[SK3_MAXJ];
    sk3_v3 link[SK3_MAXJ];
    double L[SK3_MAXJ], qlo[SK3_MAXJ], qhi[SK3_MAXJ];
} sk3_env;

// 한 번의 판정에 같이 넘기는 값
typedef struct {
    const sk3_env *env;
    const sk3_vec *q;
    double delta;
    const sk3_sphere *sph;
    int ns;
} sk3_ctx;

// 회전 행렬 Rot(a, θ) 의 9 칸 [행][열] (파이썬 회전행렬 과 같은 식·순서)
typedef struct { double m[3][3]; } sk3_m33;
static sk3_m33 sk3_rotm(sk3_v3 a, sk3_cs cs)
{
    const double c = cs.c;
    const double s = cs.s;
    const double x = a.x;
    const double y = a.y;
    const double z = a.z;
    const double t = 1.0 - c;
    sk3_m33 G;
    G.m[0][0] = x * x + (1.0 - x * x) * c;
    G.m[0][1] = t * x * y - s * z;
    G.m[0][2] = t * x * z + s * y;
    G.m[1][0] = t * x * y + s * z;
    G.m[1][1] = y * y + (1.0 - y * y) * c;
    G.m[1][2] = t * y * z - s * x;
    G.m[2][0] = t * x * z - s * y;
    G.m[2][1] = t * y * z + s * x;
    G.m[2][2] = z * z + (1.0 - z * z) * c;
    return G;
}

// 0계 점화식 한 칸: R ← R·Rot(a, θ)  (새 열 k = Σ_m 열m·Rot[m][k])
static sk3_rot sk3_turn(sk3_rot R, sk3_v3 axis, sk3_cs cs)
{
    const sk3_m33 G = sk3_rotm(axis, cs);
    sk3_rot o;
    int k;
    for (k = 0; k < SK3_DIM; ++k) {
        o.c[k].x = R.c[0].x * G.m[0][k] + R.c[1].x * G.m[1][k] + R.c[2].x * G.m[2][k];
        o.c[k].y = R.c[0].y * G.m[0][k] + R.c[1].y * G.m[1][k] + R.c[2].y * G.m[2][k];
        o.c[k].z = R.c[0].z * G.m[0][k] + R.c[1].z * G.m[1][k] + R.c[2].z * G.m[2][k];
    }
    return o;
}

// 각 a 의 cos·sin
static sk3_cs sk3_cs_of(double a)
{
    sk3_cs r;
    r.c = cos(a);
    r.s = sin(a);
    return r;
}

// R·r (r.x·열0 + r.y·열1 + r.z·열2)
static sk3_v3 sk3_apply(const sk3_rot *R, const sk3_v3 *r)
{
    sk3_v3 o;
    o.x = r->x * R->c[0].x + r->y * R->c[1].x + r->z * R->c[2].x;
    o.y = r->x * R->c[0].y + r->y * R->c[1].y + r->z * R->c[2].y;
    o.z = r->x * R->c[0].z + r->y * R->c[1].z + r->z * R->c[2].z;
    return o;
}

// a × b
static sk3_v3 sk3_cross(sk3_v3 a, sk3_v3 b)
{
    sk3_v3 o;
    o.x = a.y * b.z - a.z * b.y;
    o.y = a.z * b.x - a.x * b.z;
    o.z = a.x * b.y - a.y * b.x;
    return o;
}

// 단위 행렬
static sk3_rot sk3_eye(void)
{
    sk3_rot R;
    R.c[0].x = 1.0; R.c[0].y = 0.0; R.c[0].z = 0.0;
    R.c[1].x = 0.0; R.c[1].y = 1.0; R.c[1].z = 0.0;
    R.c[2].x = 0.0; R.c[2].y = 0.0; R.c[2].z = 1.0;
    return R;
}

// 직동 변위 크기 상한 B_j = max(|하한|, |상한|) + 여유
static double sk3_bound(const sk3_env *e, int j)
{
    return PYMAX(fabs(e->qlo[j]), fabs(e->qhi[j])) + SK3_PRI_MARGIN;
}

// 끝 위치 (0계 점화식)
static sk3_v3 sk3_tip(const sk3_env *e, const sk3_vec *q)
{
    sk3_rot R = sk3_eye();
    sk3_v3 p = {0.0, 0.0, 0.0};
    int j;
    for (j = 0; j < e->n; ++j) {
        sk3_v3 w;
        if (e->kind[j] == SK3_REV) {
            // R_j = R_(j-1)·Rot
            R = sk3_turn(R, e->axis[j], sk3_cs_of(q->v[j]));
        } else {
            // 직동: 세계 축 방향으로 q_j
            const sk3_v3 a = sk3_apply(&R, &e->axis[j]);
            p.x = p.x + q->v[j] * a.x;
            p.y = p.y + q->v[j] * a.y;
            p.z = p.z + q->v[j] * a.z;
        }
        w = sk3_apply(&R, &e->link[j]);
        p.x = p.x + w.x;
        p.y = p.y + w.y;
        p.z = p.z + w.z;
    }
    return p;
}

// 기울기 g (1계 점화식) 와 H (2계 상한 점화식)
static sk3_slope sk3_slope_of(const sk3_env *e, const sk3_vec *q, const sk3_vec *v)
{
    sk3_slope g = {0.0, 0.0, 0.0, 0.0};
    sk3_rot R = sk3_eye();
    sk3_v3 w = {0.0, 0.0, 0.0};
    double W = 0.0;
    double A = 0.0;
    int j;
    for (j = 0; j < e->n; ++j) {
        // 세계 축 z_j = R_(j-1) a_j
        const sk3_v3 a = sk3_apply(&R, &e->axis[j]);
        const double u = e->h * v->v[j];
        sk3_v3 r;
        sk3_v3 c;
        if (e->kind[j] == SK3_REV) {
            // ω_j = ω_(j-1) + u z_j
            w.x = w.x + u * a.x;
            w.y = w.y + u * a.y;
            w.z = w.z + u * a.z;
            // A_j = A_(j-1) + |u| W_(j-1)
            A = A + fabs(u) * W;
            // W_j = W_(j-1) + |u|
            W = W + fabs(u);
            // R_j
            R = sk3_turn(R, e->axis[j], sk3_cs_of(q->v[j]));
        } else {
            // 직동: g += u z + q (ω × z),  H += 2|u|W + B (A + W²)
            const sk3_v3 cz = sk3_cross(w, a);
            g.gx = g.gx + u * a.x + q->v[j] * cz.x;
            g.gy = g.gy + u * a.y + q->v[j] * cz.y;
            g.gz = g.gz + u * a.z + q->v[j] * cz.z;
            g.H = g.H + SK3_TWO * fabs(u) * W + sk3_bound(e, j) * (A + W * W);
        }
        // 세계 링크
        r = sk3_apply(&R, &e->link[j]);
        // g += ω × r
        c = sk3_cross(w, r);
        g.gx = g.gx + c.x;
        g.gy = g.gy + c.y;
        g.gz = g.gz + c.z;
        // H += |r_j| (A + W²)
        g.H = g.H + e->L[j] * (A + W * W);
    }
    return g;
}

// 립시츠 상수 Σ |r_j| c_j + Σ_P (1 + B_j c_(j-1))
static double sk3_lip(const sk3_env *e)
{
    double s = 0.0;
    int c = 0;
    int j;
    for (j = 0; j < e->n; ++j) {
        if (e->kind[j] == SK3_REV) {
            c = c + 1;
        } else {
            s = s + (1.0 + sk3_bound(e, j) * (double)c);
        }
        s = s + e->L[j] * (double)c;
    }
    return s;
}

// 기울기 불확실 U(d)
static double sk3_unc(const sk3_env *e, const sk3_vec *v, double d)
{
    double S = 0.0;
    double W = 0.0;
    double t = 0.0;
    int c = 0;
    int j;
    for (j = 0; j < e->n; ++j) {
        const double u = fabs(e->h * v->v[j]);
        if (e->kind[j] == SK3_REV) {
            S = S + u * (double)c;
            W = W + u;
            c = c + 1;
        } else {
            t = t + (u * (double)c + W + sk3_bound(e, j) * (S + W * (double)c));
        }
        t = t + e->L[j] * (S + W * (double)c);
    }
    return t * d;
}

// 끝 속도 상한
static double sk3_tipspeed(const sk3_env *e, const sk3_vec *v)
{
    double s = 0.0;
    double sum = 0.0;
    int j;
    for (j = 0; j < e->n; ++j) {
        if (e->kind[j] == SK3_REV) {
            sum = sum + fabs(v->v[j]);
        } else {
            s = s + (fabs(v->v[j]) + sk3_bound(e, j) * sum);
        }
        s = s + e->L[j] * sum;
    }
    return s;
}

// 가장 큰 절댓값
static double sk3_maxabs(const sk3_env *e, const sk3_vec *v)
{
    double m = 0.0;
    int j;
    for (j = 0; j < e->n; ++j) {
        if (fabs(v->v[j]) > m) {
            m = fabs(v->v[j]);
        }
    }
    return m;
}

// 제동 정지 경로 길이 (모델2 와 같음)
static double sk3_brake_sigma(const sk3_env *e, const sk3_vec *v)
{
    const double m = sk3_maxabs(e, v) / (e->ab * e->h);
    double K;
    if (m <= 1.0) {
        return 0.0;
    }
    K = ceil(m) - 1.0;
    return K - K * (K + 1.0) / (SK3_TWO * m);
}

// 한 주기 비례 제동 (모델2 와 같음)
static sk3_vec sk3_brake(const sk3_env *e, const sk3_vec *v)
{
    sk3_vec o;
    const double m = sk3_maxabs(e, v);
    int j;
    if (m <= e->ab * e->h) {
        for (j = 0; j < SK3_MAXJ; ++j) {
            o.v[j] = 0.0;
        }
        return o;
    }
    {
        const double k = 1.0 - e->ab * e->h / m;
        for (j = 0; j < SK3_MAXJ; ++j) {
            o.v[j] = (j < e->n) ? v->v[j] * k : 0.0;
        }
    }
    return o;
}

// 율제한 (모델2 와 같음)
static sk3_vec sk3_ratelimit(const sk3_env *e, const sk3_vec *vp, const sk3_vec *cmd)
{
    sk3_vec o;
    const double a = e->amax * e->h;
    int j;
    for (j = 0; j < SK3_MAXJ; ++j) {
        if (j < e->n) {
            double d = cmd->v[j] - vp->v[j];
            if (d > a) {
                d = a;
            }
            if (d < -a) {
                d = -a;
            }
            o.v[j] = vp->v[j] + d;
        } else {
            o.v[j] = 0.0;
        }
    }
    return o;
}

// 경로 상자 (좌표마다 오목·볼록 끝점 + 립 여유)
static sk3_box sk3_pathbox(const sk3_env *e, const sk3_vec *q, const sk3_vec *v, sk3_span sp)
{
    const double d = sp.d;
    const double sig = sp.sig;
    const sk3_v3 p = sk3_tip(e, q);
    const sk3_slope g = sk3_slope_of(e, q, v);
    const double ee = sk3_lip(e) * (d + SK3_TWO * e->E);
    const double half = SK3_HALF * sig * sig * g.H;
    sk3_box b;
    b.lo[0] = PYMIN(p.x, p.x + sig * g.gx - half) - ee;
    b.hi[0] = PYMAX(p.x, p.x + sig * g.gx + half) + ee;
    b.lo[1] = PYMIN(p.y, p.y + sig * g.gy - half) - ee;
    b.hi[1] = PYMAX(p.y, p.y + sig * g.gy + half) + ee;
    b.lo[2] = PYMIN(p.z, p.z + sig * g.gz - half) - ee;
    b.hi[2] = PYMAX(p.z, p.z + sig * g.gz + half) + ee;
    return b;
}

// 면 가능 (lower=1 이면 아래 면: 좌표 ≥ 한계)
static int sk3_face(const sk3_env *e, const sk3_vec *q, const sk3_vec *v, sk3_span sp, sk3_facespec fs)
{
    const double d = sp.d;
    const double sig = sp.sig;
    const int c = fs.c;
    const int lower = fs.lower;
    const double lim = fs.lim;
    const sk3_box b = sk3_pathbox(e, q, v, sp);
    sk3_slope g;
    double gg;
    double margin;
    // (가) 상자
    if (lower != 0) {
        if (b.lo[c] >= lim) {
            return 1;
        }
    } else if (b.hi[c] <= lim) {
        return 1;
    }
    // (나) 멀어짐
    g = sk3_slope_of(e, q, v);
    gg = (c == 0) ? g.gx : ((c == 1) ? g.gy : g.gz);
    if (lower == 0) {
        gg = -gg;
    }
    margin = gg - sk3_unc(e, v, d + e->E);
    if (margin <= 0.0) {
        return 0;
    }
    if (g.H <= 0.0) {
        return 1;
    }
    return (sig <= SK3_TWO * margin / g.H * SK3_SHRINK) ? 1 : 0;
}

// 상자와 구 중심의 최소 거리 (파이썬 max(a, 0, b) 와 같은 순서)
static double sk3_boxdist(const sk3_box *b, const sk3_sphere *s)
{
    const double ctr[3] = {s->x, s->y, s->z};
    double d2 = 0.0;
    double dd[3];
    int i;
    for (i = 0; i < 3; ++i) {
        double t = b->lo[i] - ctr[i];
        if (0.0 > t) {
            t = 0.0;
        }
        if (ctr[i] - b->hi[i] > t) {
            t = ctr[i] - b->hi[i];
        }
        dd[i] = t;
    }
    d2 = dd[0] * dd[0] + dd[1] * dd[1] + dd[2] * dd[2];
    return sqrt(d2);
}

// 금지구 가능
static int sk3_sphere_ok(const sk3_env *e, const sk3_vec *q, const sk3_vec *v, sk3_span sp, const sk3_sphere *s)
{
    const double d = sp.d;
    const double sig = sp.sig;
    const sk3_box b = sk3_pathbox(e, q, v, sp);
    sk3_v3 p;
    sk3_slope g;
    double ax;
    double ay;
    double az;
    double da;
    double gn;
    double ee;
    double Gv;
    double margin;
    double curv;
    // (가)
    if (sk3_boxdist(&b, s) >= s->r) {
        return 1;
    }
    // (나)
    p = sk3_tip(e, q);
    g = sk3_slope_of(e, q, v);
    ax = p.x - s->x;
    ay = p.y - s->y;
    az = p.z - s->z;
    da = sqrt(ax * ax + ay * ay + az * az);
    gn = sqrt(g.gx * g.gx + g.gy * g.gy + g.gz * g.gz);
    ee = sk3_lip(e) * (d + e->E);
    Gv = sk3_unc(e, v, d + e->E);
    margin = ax * g.gx + ay * g.gy + az * g.gz - da * Gv - ee * gn - ee * Gv;
    if (margin <= 0.0) {
        return 0;
    }
    curv = (da + ee) * g.H;
    if (curv <= 0.0) {
        return 1;
    }
    return (sig <= SK3_TWO * margin / curv * SK3_SHRINK) ? 1 : 0;
}

// 관절 한계 가능 (모델2 와 같음)
static int sk3_joint_ok(const sk3_env *e, const sk3_vec *q, const sk3_vec *v, sk3_span sp)
{
    const double d = sp.d;
    const double sig = sp.sig;
    const double dj = d + SK3_TWO * e->E;
    int i;
    for (i = 0; i < e->n; ++i) {
        const double nq = q->v[i] + sig * e->h * v->v[i];
        const double lo0 = e->qlo[i] - (q->v[i] - dj);
        const double lo1 = e->qlo[i] - (nq - dj);
        const double hi0 = (q->v[i] + dj) - e->qhi[i];
        const double hi1 = (nq + dj) - e->qhi[i];
        if (!(lo1 <= PYMAX(0.0, lo0) + SK3_EPS_JOINT)) {
            return 0;
        }
        if (!(hi1 <= PYMAX(0.0, hi0) + SK3_EPS_JOINT)) {
            return 0;
        }
    }
    return 1;
}

// 가능표 6 칸
static void sk3_flags(const sk3_ctx *x, const sk3_vec *v, int f[SK3_NFLAG])
{
    const sk3_env *e = x->env;
    const double sig = 1.0 + sk3_brake_sigma(e, v);
    const double flim = e->surf + e->surfvar - e->fmax / e->k;
    sk3_span sp;
    int c;
    int ok = 1;
    sp.d = x->delta;
    sp.sig = sig;
    f[SK3_F_JSPEED] = (sk3_maxabs(e, v) <= e->wmax) ? 1 : 0;
    f[SK3_F_TSPEED] = (sk3_tipspeed(e, v) <= e->vmax) ? 1 : 0;
    f[SK3_F_JOINT] = sk3_joint_ok(e, x->q, v, sp);
    // 작업 공간 6 면
    for (c = 0; c < SK3_DIM; ++c) {
        sk3_facespec lo;
        sk3_facespec hi;
        lo.c = c;
        lo.lower = 1;
        lo.lim = e->wlo[c];
        hi.c = c;
        hi.lower = 0;
        hi.lim = e->whi[c];
        if (!(sk3_face(e, x->q, v, sp, lo) != 0 && sk3_face(e, x->q, v, sp, hi) != 0)) {
            ok = 0;
        }
    }
    f[SK3_F_WORK] = ok;
    // 접촉 힘 (z 아래 면)
    {
        sk3_facespec fz;
        fz.c = 2;
        fz.lower = 1;
        fz.lim = flim;
        f[SK3_F_FORCE] = sk3_face(e, x->q, v, sp, fz);
    }
    // 금지구
    f[SK3_F_SPHERE] = 1;
    for (c = 0; c < x->ns; ++c) {
        if (sk3_sphere_ok(e, x->q, v, sp, &x->sph[c]) == 0) {
            f[SK3_F_SPHERE] = 0;
        }
    }
}

// 모두 참인가
static int sk3_all(const int f[SK3_NFLAG])
{
    int i;
    for (i = 0; i < SK3_NFLAG; ++i) {
        if (f[i] == 0) {
            return 0;
        }
    }
    return 1;
}

// 섞기: a + s (b − a)
static sk3_vec sk3_mix(const sk3_env *e, const sk3_vec *a, const sk3_vec *b, double s)
{
    sk3_vec o;
    int j;
    for (j = 0; j < SK3_MAXJ; ++j) {
        o.v[j] = (j < e->n) ? a->v[j] + s * (b->v[j] - a->v[j]) : 0.0;
    }
    return o;
}

// 유한한가
static int sk3_finite(const double *v, int n)
{
    int i;
    for (i = 0; i < n; ++i) {
        if (isfinite(v[i]) == 0) {
            return 0;
        }
    }
    return 1;
}

/* 환경 배열: h surf k fmax wmax vmax wlo0 wlo1 wlo2 whi0 whi1 whi2 E surfvar amax ab | 종류[n] | 축[3n] | 링크[3n] | L[n] | qlo[n] | qhi[n]
 * (16 + 10n) */
enum { SK3_I_H, SK3_I_SURF, SK3_I_K, SK3_I_FMAX, SK3_I_WMAX, SK3_I_VMAX, SK3_I_WLO, SK3_I_WHI = SK3_I_WLO + 3,
       SK3_I_E = SK3_I_WHI + 3, SK3_I_SURFVAR, SK3_I_AMAX, SK3_I_AB, SK3_I_REST };

// 입력 검사: 관절 수·구 수 범위, 모든 값 유한, 종류는 0·1, 축은 단위 벡터
static int sk3_bad(const double *envv, int n, const double *qv, const double *a, const double *b, double delta,
                   const double *sph, int ns)
{
    int j;
    if (n < 1 || n > SK3_MAXJ || ns < 0 || ns > SK3_MAXS) {
        return 1;
    }
    if (sk3_finite(envv, SK3_I_REST + SK3_PER_JOINT * n) == 0 || sk3_finite(qv, n) == 0 || sk3_finite(a, n) == 0
        || sk3_finite(b, n) == 0 || isfinite(delta) == 0 || sk3_finite(sph, SK3_SPH_STRIDE * ns) == 0) {
        return 1;
    }
    for (j = 0; j < n; ++j) {
        // 종류는 0·1
        const double kd = envv[SK3_I_REST + j];
        // 축은 단위 벡터 (1e-12 안)
        const ptrdiff_t ia = (ptrdiff_t)SK3_I_REST + (ptrdiff_t)SK3_OFF_AXIS * (ptrdiff_t)n + (ptrdiff_t)SK3_DIM * (ptrdiff_t)j;
        const double nn = envv[ia] * envv[ia] + envv[ia + 1] * envv[ia + 1] + envv[ia + 2] * envv[ia + 2];
        if (!(kd == 0.0 || kd == 1.0) || !(fabs(nn - 1.0) <= SK3_UNIT_TOL)) {
            return 1;
        }
    }
    return 0;
}

// 밖에서 받은 배열 묶음 (서로 바꿔 넣지 못하게 이름 붙인 묶음)
typedef struct {
    const double *envv;
    int n;
    const double *qv;
    const double *sph;
    int ns;
} sk3_in;

// 환경 배열의 칸 번호: 시작 + 묶음 × n + 관절 안 자리 (ptrdiff_t 로 계산 — 곱의 넓힘 경고 막기)
static ptrdiff_t sk3_ix(int block, int n, int j)
{
    return (ptrdiff_t)SK3_I_REST + (ptrdiff_t)block * (ptrdiff_t)n + (ptrdiff_t)j;
}

// 배열에서 환경·관절각·구를 읽는다
static void sk3_load(sk3_in in, sk3_env *e, sk3_vec *q, sk3_sphere ss[SK3_MAXS])
{
    const double *envv = in.envv;
    const int n = in.n;
    int j;
    e->n = n;
    e->h = envv[SK3_I_H];
    e->surf = envv[SK3_I_SURF];
    e->k = envv[SK3_I_K];
    e->fmax = envv[SK3_I_FMAX];
    e->wmax = envv[SK3_I_WMAX];
    e->vmax = envv[SK3_I_VMAX];
    for (j = 0; j < SK3_DIM; ++j) {
        e->wlo[j] = envv[SK3_I_WLO + j];
        e->whi[j] = envv[SK3_I_WHI + j];
    }
    e->E = envv[SK3_I_E];
    e->surfvar = envv[SK3_I_SURFVAR];
    e->amax = envv[SK3_I_AMAX];
    e->ab = envv[SK3_I_AB];
    for (j = 0; j < SK3_MAXJ; ++j) {
        const int on = (j < n) ? 1 : 0;
        e->kind[j] = (on != 0) ? (int)envv[sk3_ix(0, n, j)] : SK3_REV;
        e->axis[j].x = (on != 0) ? envv[sk3_ix(SK3_OFF_AXIS, n, SK3_DIM * j)] : 0.0;
        e->axis[j].y = (on != 0) ? envv[sk3_ix(SK3_OFF_AXIS, n, SK3_DIM * j + 1)] : 0.0;
        e->axis[j].z = (on != 0) ? envv[sk3_ix(SK3_OFF_AXIS, n, SK3_DIM * j + 2)] : 1.0;
        e->link[j].x = (on != 0) ? envv[sk3_ix(SK3_OFF_LINK, n, SK3_DIM * j)] : 0.0;
        e->link[j].y = (on != 0) ? envv[sk3_ix(SK3_OFF_LINK, n, SK3_DIM * j + 1)] : 0.0;
        e->link[j].z = (on != 0) ? envv[sk3_ix(SK3_OFF_LINK, n, SK3_DIM * j + 2)] : 0.0;
        e->L[j] = (on != 0) ? envv[sk3_ix(SK3_OFF_L, n, j)] : 0.0;
        e->qlo[j] = (on != 0) ? envv[sk3_ix(SK3_OFF_QLO, n, j)] : 0.0;
        e->qhi[j] = (on != 0) ? envv[sk3_ix(SK3_OFF_QHI, n, j)] : 0.0;
        q->v[j] = (on != 0) ? in.qv[j] : 0.0;
    }
    for (j = 0; j < in.ns; ++j) {
        const ptrdiff_t b = (ptrdiff_t)SK3_SPH_STRIDE * (ptrdiff_t)j;
        ss[j].x = in.sph[b];
        ss[j].y = in.sph[b + 1];
        ss[j].z = in.sph[b + 2];
        ss[j].r = in.sph[b + 3];
    }
}

// 밖에서 부르는 함수 선언 (경고 규칙: 원형이 먼저 있어야 함)
int sk3_decide(const double *envv, int n, const double *qv, const double *vprev, const double *cmdv, double delta,
               const double *sph, int ns, double *s_out, double *v_out, int *flags_out);
int sk3_table(const double *envv, int n, const double *qv, const double *vv, double delta, const double *sph, int ns,
              int *flags_out);
int sk3_tip_out(const double *envv, int n, const double *qv, double *out);

/* 결정. 반환: 1 인증됨 · 0 제동 (s = 0) · -1 입력 오류. sph: (x, y, z, r) × ns */
int sk3_decide(const double *envv, int n, const double *qv, const double *vprev, const double *cmdv, double delta,
               const double *sph, int ns, double *s_out, double *v_out, int *flags_out)
{
    sk3_env e;
    sk3_vec q;
    sk3_vec vp;
    sk3_vec cmd;
    sk3_vec br;
    sk3_vec rl;
    sk3_vec v;
    sk3_sphere ss[SK3_MAXS];
    sk3_ctx x;
    int f[SK3_NFLAG];
    int j;
    int it;
    double lo = 0.0;
    double hi = 1.0;
    *s_out = 0.0;
    // 입력 오류면 0 들
    if (sk3_bad(envv, n, qv, vprev, cmdv, delta, sph, ns) != 0) {
        for (j = 0; j < n && j < SK3_MAXJ; ++j) {
            v_out[j] = 0.0;
        }
        for (j = 0; j < SK3_NFLAG; ++j) {
            flags_out[j] = 0;
        }
        return -1;
    }
    {
        const sk3_in in = {envv, n, qv, sph, ns};
        sk3_load(in, &e, &q, ss);
    }
    for (j = 0; j < SK3_MAXJ; ++j) {
        const int in = (j < n) ? 1 : 0;
        vp.v[j] = (in != 0) ? vprev[j] : 0.0;
        cmd.v[j] = (in != 0) ? cmdv[j] : 0.0;
    }
    x.env = &e;
    x.q = &q;
    x.delta = delta;
    x.sph = ss;
    x.ns = ns;
    br = sk3_brake(&e, &vp);
    rl = sk3_ratelimit(&e, &vp, &cmd);
    // 그대로 되면
    sk3_flags(&x, &rl, f);
    if (sk3_all(f) != 0) {
        *s_out = 1.0;
        for (j = 0; j < n; ++j) {
            v_out[j] = rl.v[j];
        }
        for (j = 0; j < SK3_NFLAG; ++j) {
            flags_out[j] = f[j];
        }
        return 1;
    }
    // 이분법 (32 회)
    for (it = 0; it < SK3_ITERS; ++it) {
        const double mid = SK3_HALF * (lo + hi);
        const sk3_vec vm = sk3_mix(&e, &br, &rl, mid);
        sk3_flags(&x, &vm, f);
        if (sk3_all(f) != 0) {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    v = sk3_mix(&e, &br, &rl, lo);
    sk3_flags(&x, &v, f);
    *s_out = lo;
    for (j = 0; j < n; ++j) {
        v_out[j] = v.v[j];
    }
    for (j = 0; j < SK3_NFLAG; ++j) {
        flags_out[j] = f[j];
    }
    return sk3_all(f);
}

/* 가능표만 (다른 채널이 고른 속도를 확인). 1 모두 참 · 0 · -1 입력 오류 */
int sk3_table(const double *envv, int n, const double *qv, const double *vv, double delta, const double *sph, int ns,
              int *flags_out)
{
    sk3_env e;
    sk3_vec q;
    sk3_vec v;
    sk3_sphere ss[SK3_MAXS];
    sk3_ctx x;
    int j;
    if (sk3_bad(envv, n, qv, vv, vv, delta, sph, ns) != 0) {
        for (j = 0; j < SK3_NFLAG; ++j) {
            flags_out[j] = 0;
        }
        return -1;
    }
    {
        const sk3_in in = {envv, n, qv, sph, ns};
        sk3_load(in, &e, &q, ss);
    }
    for (j = 0; j < SK3_MAXJ; ++j) {
        v.v[j] = (j < n) ? vv[j] : 0.0;
    }
    x.env = &e;
    x.q = &q;
    x.delta = delta;
    x.sph = ss;
    x.ns = ns;
    sk3_flags(&x, &v, flags_out);
    return sk3_all(flags_out);
}

/* 끝 위치만 (시험용 — 0계 점화식이 파이썬과 같은지). 0 성공 · -1 입력 오류 */
int sk3_tip_out(const double *envv, int n, const double *qv, double *out)
{
    sk3_env e;
    sk3_vec q;
    sk3_sphere ss[SK3_MAXS];
    sk3_v3 p;
    if (sk3_bad(envv, n, qv, qv, qv, 0.0, envv, 0) != 0) {
        return -1;
    }
    {
        const sk3_in in = {envv, n, qv, envv, 0};
        sk3_load(in, &e, &q, ss);
    }
    p = sk3_tip(&e, &q);
    out[0] = p.x;
    out[1] = p.y;
    out[2] = p.z;
    return 0;
}
