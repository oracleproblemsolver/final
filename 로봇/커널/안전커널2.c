// [초보 안내] C 언어 안전 커널 2 — 2계(가속도 한계) n 관절 결정의 두 번째 구현. 명세 로봇/고차/모델2.py 와 같은 식·같은 계산 순서.
// 파이썬과 결과가 비트 단위로 같아야 한다. 함수 이름 앞 sk2_ 는 '안전커널2' 의 약자.
/*
 * 안전커널2 — 2계(가속도 한계)·n 관절 안전 결정의 C 구현. 명세는 로봇/고차/모델2.py, 같은 식을 같은 연산 순서로 계산한다
 * (Python 과 비트 단위로 같아야 한다 — 같은 libm).
 *
 * 자체 규칙: 동적 메모리·재귀·전역 가변 상태 없음 · 반복 정적 상한 (관절 ≤ SK2_MAXJ, 원 ≤ SK2_MAXC, 이분법 32회)
 *            · -ffp-contract=off · min/max 는 Python 과 같은 선택 규칙 · 서로 바꿔 넣을 수 없는 타입
 */
// math.h: sin, cos, fabs, sqrt, ceil(올림)
#include <math.h>
// stddef.h: 기본 정의
#include <stddef.h>

// 관절 최대 8 개
#define SK2_MAXJ 8
// 금지 원 최대 8 개
#define SK2_MAXC 8
// 이분법 32 번
#define SK2_ITERS 32
// 가능표 칸 수 6
#define SK2_NFLAG 6
// 파이썬 min 과 같은 선택 규칙
#define PYMIN(a, b) (((b) < (a)) ? (b) : (a))
// 파이썬 max 와 같은 선택 규칙
#define PYMAX(a, b) (((b) > (a)) ? (b) : (a))

// 상수 ½
static const double SK2_HALF = 0.5;
// 상수 2
static const double SK2_TWO = 2.0;
// 관절 비교 여유
static const double SK2_EPS_JOINT = 1e-12;
// (나) 경계를 안쪽으로 줄이는 계수
static const double SK2_SHRINK = 1.0 - 1e-9;

// 관절 값 묶음 (최대 8 개)
typedef struct { double v[SK2_MAXJ]; } sk2_vec;      /* 관절 값 (각도 또는 속도) */
// 점
typedef struct { double x, y; } sk2_pt;
// 1차 변화와 2차 상한
typedef struct { double gx, gy, H; } sk2_slope;
// 상자
typedef struct { double xlo, xhi, ylo, yhi; } sk2_box;
// 원 (중심, 반지름)
typedef struct { double x, y, r; } sk2_circle;
// 좌표 종류
typedef enum { SK2_X = 0, SK2_Y = 1 } sk2_coord;
// 면 위/아래
typedef enum { SK2_UPPER = 0, SK2_LOWER = 1 } sk2_bound;

// 환경 (관절 수, 주기, 표면, 강성, 최대 힘·속도, 작업 한계, 추종 오차, 표면 변동, 최대 가속, 제동 가속, 링크 길이, 관절 한계)
typedef struct {
    int n;
    double h, surf, k, fmax, wmax, vmax, wlo[2], whi[2], E, surfvar, amax, ab;
    double L[SK2_MAXJ], qlo[SK2_MAXJ], qhi[SK2_MAXJ];
} sk2_env;

// 여러 함수에 함께 넘기는 정보 묶음 (환경, 관절각, δ, 원들)
typedef struct {
    const sk2_env *env;
    const sk2_vec *q;
    double delta;
    const sk2_circle *circ;
    int nc;
} sk2_ctx;

// sk2_tip: 끝 위치 (모델2.끝위치)
static sk2_pt sk2_tip(const sk2_env *e, const sk2_vec *q)
{
    // (0, 0) 에서 시작
    sk2_pt p = {0.0, 0.0};
    // 누적 각도
    double th = 0.0;
    // 반복 변수
    int j;
    // 링크마다
    for (j = 0; j < e->n; ++j) {
        // 누적 각도
        th = th + q->v[j];
        // x 더하기
        p.x = p.x + e->L[j] * cos(th);
        // y 더하기
        p.y = p.y + e->L[j] * sin(th);
    }
    // 끝 위치
    return p;
}

// sk2_slope_of: 1차 변화와 2차 상한 (모델2.기울기)
static sk2_slope sk2_slope_of(const sk2_env *e, const sk2_vec *q, const sk2_vec *v)
{
    // 0 으로 시작
    sk2_slope g = {0.0, 0.0, 0.0};
    // 누적 각도
    double th = 0.0;
    // 누적 각도 변화
    double thd = 0.0;
    int j;
    // 링크마다
    for (j = 0; j < e->n; ++j) {
        // 누적 각도
        th = th + q->v[j];
        // 누적 각도 변화
        thd = thd + e->h * v->v[j];
        // gx
        g.gx = g.gx - e->L[j] * sin(th) * thd;
        // gy
        g.gy = g.gy + e->L[j] * cos(th) * thd;
        // H
        g.H = g.H + e->L[j] * thd * thd;
    }
    // 결과
    return g;
}

// sk2_lip: Σ L_j (j+1)
static double sk2_lip(const sk2_env *e)
{
    double s = 0.0;
    int j;
    for (j = 0; j < e->n; ++j) {
        s = s + e->L[j] * (double)(j + 1);
    }
    return s;
}

// sk2_unc: 기울기 불확실 (모델2.기울기불확실)
static double sk2_unc(const sk2_env *e, const sk2_vec *v, double d)
{
    double s = 0.0;
    int i;
    int j;
    // 관절 i 마다
    for (i = 0; i < e->n; ++i) {
        // 꼬리 합
        double tail = 0.0;
        // j ≥ i 링크들
        for (j = i; j < e->n; ++j) {
            tail = tail + e->L[j] * (double)(j + 1);
        }
        // |Δ_i| × 꼬리
        s = s + fabs(e->h * v->v[i]) * tail;
    }
    // × δ
    return s * d;
}

// sk2_tipspeed: 끝 속도 상한
static double sk2_tipspeed(const sk2_env *e, const sk2_vec *v)
{
    double s = 0.0;
    double sum = 0.0;
    int j;
    // 링크마다
    for (j = 0; j < e->n; ++j) {
        // 관절 속도 누적
        sum = sum + v->v[j];
        // L_j × |누적|
        s = s + e->L[j] * fabs(sum);
    }
    return s;
}

// sk2_maxabs: 가장 큰 절댓값
static double sk2_maxabs(const sk2_env *e, const sk2_vec *v)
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

// sk2_brake_sigma: 제동 거리 (모델2.제동시그마)
static double sk2_brake_sigma(const sk2_env *e, const sk2_vec *v)
{
    // m = 가장 빠른 관절이 멈추는 데 걸리는 주기 수
    const double m = sk2_maxabs(e, v) / (e->ab * e->h);
    // K
    double K;
    // 한 주기 안에 멈추면
    if (m <= 1.0) {
        // 0
        return 0.0;
    }
    // K = 올림(m) − 1
    K = ceil(m) - 1.0;
    // 닫힌 꼴 K − K(K+1)/(2m)
    return K - K * (K + 1.0) / (SK2_TWO * m);
}

// sk2_brake: 한 주기 비례 제동 (모델2.제동속도)
static sk2_vec sk2_brake(const sk2_env *e, const sk2_vec *v)
{
    // 결과
    sk2_vec o;
    // 가장 빠른 관절
    const double m = sk2_maxabs(e, v);
    int j;
    // 한 주기에 멈출 수 있으면
    if (m <= e->ab * e->h) {
        // 모두 0
        for (j = 0; j < SK2_MAXJ; ++j) {
            o.v[j] = 0.0;
        }
        return o;
    }
    // 아니면 모두 같은 비율로 줄인다
    {
        // 비율
        const double k = 1.0 - e->ab * e->h / m;
        // 관절마다 (n 이후 자리는 0)
        for (j = 0; j < SK2_MAXJ; ++j) {
            o.v[j] = (j < e->n) ? v->v[j] * k : 0.0;
        }
    }
    return o;
}

// sk2_ratelimit: 가속도 한계로 자르기 (모델2.율제한)
static sk2_vec sk2_ratelimit(const sk2_env *e, const sk2_vec *vp, const sk2_vec *cmd)
{
    // 결과
    sk2_vec o;
    // 한 주기 최대 변화
    const double a = e->amax * e->h;
    int j;
    // 자리마다
    for (j = 0; j < SK2_MAXJ; ++j) {
        // 실제 관절이면
        if (j < e->n) {
            // 바꾸고 싶은 양
            double d = cmd->v[j] - vp->v[j];
            // 너무 크면 자르고
            if (d > a) {
                d = a;
            }
            // 너무 작으면 자르고
            if (d < -a) {
                d = -a;
            }
            // 앞 속도 + 변화
            o.v[j] = vp->v[j] + d;
        } else {
            // 빈 자리는 0
            o.v[j] = 0.0;
        }
    }
    return o;
}

// sk2_pathbox: 경로 상자 (모델2.경로상자)
static sk2_box sk2_pathbox(const sk2_env *e, const sk2_vec *q, const sk2_vec *v, double d, double sig)
{
    // 끝 위치
    const sk2_pt p = sk2_tip(e, q);
    // 변화
    const sk2_slope g = sk2_slope_of(e, q, v);
    // 넓힐 폭
    const double ee = sk2_lip(e) * (d + SK2_TWO * e->E);
    // 2차 항
    const double half = SK2_HALF * sig * sig * g.H;
    // 상자
    sk2_box b;
    // x 아래
    b.xlo = PYMIN(p.x, p.x + sig * g.gx - half) - ee;
    // x 위
    b.xhi = PYMAX(p.x, p.x + sig * g.gx + half) + ee;
    // y 아래
    b.ylo = PYMIN(p.y, p.y + sig * g.gy - half) - ee;
    // y 위
    b.yhi = PYMAX(p.y, p.y + sig * g.gy + half) + ee;
    // 결과
    return b;
}

// sk2_face: 면 하나를 걸음+제동 경로 전체가 지키는가 (모델2.면가능)
static int sk2_face(const sk2_env *e, const sk2_vec *q, const sk2_vec *v, double d, double sig, sk2_coord c, sk2_bound bd,
                    double lim)
{
    // 상자
    const sk2_box b = sk2_pathbox(e, q, v, d, sig);
    // 면 좌표 아래 끝
    const double lo = (c == SK2_X) ? b.xlo : b.ylo;
    // 위 끝
    const double hi = (c == SK2_X) ? b.xhi : b.yhi;
    sk2_slope g;
    double gg;
    double margin;
    // 아래쪽 면이면
    if (bd == SK2_LOWER) {
        // 상자 아래 끝 ≥ 한계면
        if (lo >= lim) {
            // (가) 성립
            return 1;
        }
    // 위쪽 면이면 위 끝 ≤ 한계면 성립
    } else if (hi <= lim) {
        return 1;
    }
    // 변화
    g = sk2_slope_of(e, q, v);
    // 면 좌표의 변화
    gg = (c == SK2_X) ? g.gx : g.gy;
    // 위쪽 면이면 부호 바꾸기
    if (bd == SK2_UPPER) {
        gg = -gg;
    }
    // 오차를 뺀 멀어짐
    margin = gg - sk2_unc(e, v, d + e->E);
    // 없으면
    if (margin <= 0.0) {
        // 불가
        return 0;
    }
    // H 가 0 이면
    if (g.H <= 0.0) {
        // 가능
        return 1;
    }
    // σ ≤ 2·여분/H 이면 가능
    return (sig <= SK2_TWO * margin / g.H * SK2_SHRINK) ? 1 : 0;
}

// sk2_boxdist: 상자와 원 중심의 최소 거리 (파이썬 max(...) 와 같은 순서로 비교)
static double sk2_boxdist(const sk2_box *b, const sk2_circle *c)
{
    // x 쪽 차 후보
    double dx = b->xlo - c->x;
    // y 쪽 차 후보
    double dy = b->ylo - c->y;
    // 0 보다 작으면 0
    if (0.0 > dx) {
        dx = 0.0;
    }
    // 반대쪽 차가 더 크면 그것
    if (c->x - b->xhi > dx) {
        dx = c->x - b->xhi;
    }
    // y 도 같게
    if (0.0 > dy) {
        dy = 0.0;
    }
    if (c->y - b->yhi > dy) {
        dy = c->y - b->yhi;
    }
    // 피타고라스
    return sqrt(dx * dx + dy * dy);
}

// sk2_circle_ok: 경로 전체가 금지 원 밖인가 (모델2.원가능)
static int sk2_circle_ok(const sk2_env *e, const sk2_vec *q, const sk2_vec *v, double d, double sig, const sk2_circle *c)
{
    // 상자
    const sk2_box b = sk2_pathbox(e, q, v, d, sig);
    sk2_pt p;
    sk2_slope g;
    double ax;
    double ay;
    double da;
    double gn;
    double ee;
    double Gv;
    double margin;
    double curv;
    // 상자가 원과 떨어져 있으면 가능
    if (sk2_boxdist(&b, c) >= c->r) {
        return 1;
    }
    // 끝 위치
    p = sk2_tip(e, q);
    // 변화
    g = sk2_slope_of(e, q, v);
    // 중심 → 끝 벡터
    ax = p.x - c->x;
    ay = p.y - c->y;
    // 그 길이
    da = sqrt(ax * ax + ay * ay);
    // 변화 크기
    gn = sqrt(g.gx * g.gx + g.gy * g.gy);
    // 시작 불확실
    ee = sk2_lip(e) * (d + e->E);
    // 변화 불확실
    Gv = sqrt(SK2_TWO) * sk2_unc(e, v, d + e->E);
    // 오차를 뺀 멀어짐
    margin = ax * g.gx + ay * g.gy - da * Gv - ee * gn - ee * Gv;
    // 없으면 불가
    if (margin <= 0.0) {
        return 0;
    }
    // 2차 항 계수
    curv = (da + ee) * sqrt(SK2_TWO) * g.H;
    // 0 이면 가능
    if (curv <= 0.0) {
        return 1;
    }
    // σ 가 범위 안이면 가능
    return (sig <= SK2_TWO * margin / curv * SK2_SHRINK) ? 1 : 0;
}

// sk2_joint_ok: 관절 한계 (모델2.관절가능)
static int sk2_joint_ok(const sk2_env *e, const sk2_vec *q, const sk2_vec *v, double d, double sig)
{
    // 여유 δ + 2E
    const double dj = d + SK2_TWO * e->E;
    int i;
    // 관절마다
    for (i = 0; i < e->n; ++i) {
        // 경로 끝 각도
        const double nq = q->v[i] + sig * e->h * v->v[i];
        // 지금 하한 초과량
        const double lo0 = e->qlo[i] - (q->v[i] - dj);
        // 경로 끝 하한 초과량
        const double lo1 = e->qlo[i] - (nq - dj);
        // 지금 상한 초과량
        const double hi0 = (q->v[i] + dj) - e->qhi[i];
        // 경로 끝 상한 초과량
        const double hi1 = (nq + dj) - e->qhi[i];
        // 하한 쪽이 나빠지면 불가
        if (!(lo1 <= PYMAX(0.0, lo0) + SK2_EPS_JOINT)) {
            return 0;
        }
        // 상한 쪽이 나빠지면 불가
        if (!(hi1 <= PYMAX(0.0, hi0) + SK2_EPS_JOINT)) {
            return 0;
        }
    }
    // 가능
    return 1;
}

// sk2_flags: 가능표 6 칸 (모델2.가능표)
static void sk2_flags(const sk2_ctx *x, const sk2_vec *v, int f[SK2_NFLAG])
{
    // 환경
    const sk2_env *e = x->env;
    // 경로 길이 = 1 + 제동 거리
    const double sig = 1.0 + sk2_brake_sigma(e, v);
    // 힘 한계 높이
    const double flim = e->surf + e->surfvar - e->fmax / e->k;
    int c;
    // 0 관절 속도
    f[0] = (sk2_maxabs(e, v) <= e->wmax) ? 1 : 0;
    // 1 끝 속도
    f[1] = (sk2_tipspeed(e, v) <= e->vmax) ? 1 : 0;
    // 2 관절 한계
    f[2] = sk2_joint_ok(e, x->q, v, x->delta, sig);
    // 3 작업 공간 네 면
    f[3] = (sk2_face(e, x->q, v, x->delta, sig, SK2_X, SK2_LOWER, e->wlo[0]) != 0
            && sk2_face(e, x->q, v, x->delta, sig, SK2_X, SK2_UPPER, e->whi[0]) != 0
            && sk2_face(e, x->q, v, x->delta, sig, SK2_Y, SK2_LOWER, e->wlo[1]) != 0
            && sk2_face(e, x->q, v, x->delta, sig, SK2_Y, SK2_UPPER, e->whi[1]) != 0) ? 1 : 0;
    // 4 접촉 힘
    f[4] = sk2_face(e, x->q, v, x->delta, sig, SK2_Y, SK2_LOWER, flim);
    // 5 금지 원 (처음엔 참)
    f[5] = 1;
    // 원마다
    for (c = 0; c < x->nc; ++c) {
        // 하나라도 불가면
        if (sk2_circle_ok(e, x->q, v, x->delta, sig, &x->circ[c]) == 0) {
            // 거짓
            f[5] = 0;
        }
    }
}

// sk2_all: 6 칸 모두 참인가
static int sk2_all(const int f[SK2_NFLAG])
{
    int i;
    for (i = 0; i < SK2_NFLAG; ++i) {
        if (f[i] == 0) {
            return 0;
        }
    }
    return 1;
}

// sk2_mix: 제동 속도와 원하는 속도를 s 비율로 섞기 (모델2.섞기)
static sk2_vec sk2_mix(const sk2_env *e, const sk2_vec *a, const sk2_vec *b, double s)
{
    sk2_vec o;
    int j;
    for (j = 0; j < SK2_MAXJ; ++j) {
        o.v[j] = (j < e->n) ? a->v[j] + s * (b->v[j] - a->v[j]) : 0.0;
    }
    return o;
}

// sk2_finite: 배열이 모두 유한한가
static int sk2_finite(const double *v, int n)
{
    int i;
    for (i = 0; i < n; ++i) {
        if (isfinite(v[i]) == 0) {
            return 0;
        }
    }
    return 1;
}

// 환경 배열 자리: 앞 14 개 + 링크 길이 n + 관절 하한 n + 관절 상한 n
/* 환경 배열: h surf k fmax wmax vmax wlo0 wlo1 whi0 whi1 E surfvar amax ab | L[n] | qlo[n] | qhi[n]  (14 + 3n) */
enum { SK2_I_H, SK2_I_SURF, SK2_I_K, SK2_I_FMAX, SK2_I_WMAX, SK2_I_VMAX, SK2_I_WLO0, SK2_I_WLO1, SK2_I_WHI0, SK2_I_WHI1,
       SK2_I_E, SK2_I_SURFVAR, SK2_I_AMAX, SK2_I_AB, SK2_I_REST };

/*
 * 결정. 반환: 1 인증됨 (s 에서 6 제약 모두 참), 0 제동 (s = 0, 앞 주기의 인증으로 안전), -1 입력 오류 (s = 0, v = 0)
 * circ: (x, y, r) × nc
 */
// sk2_load: 배열에서 구조체로 옮겨 담기
static void sk2_load(const double *envv, int n, const double *qv, const double *circ, int nc, sk2_env *e, sk2_vec *q,
                     sk2_circle cs[SK2_MAXC])
{
    int j;
    // 관절 수
    e->n = n;
    // 앞 14 개 값
    e->h = envv[SK2_I_H];
    e->surf = envv[SK2_I_SURF];
    e->k = envv[SK2_I_K];
    e->fmax = envv[SK2_I_FMAX];
    e->wmax = envv[SK2_I_WMAX];
    e->vmax = envv[SK2_I_VMAX];
    e->wlo[0] = envv[SK2_I_WLO0];
    e->wlo[1] = envv[SK2_I_WLO1];
    e->whi[0] = envv[SK2_I_WHI0];
    e->whi[1] = envv[SK2_I_WHI1];
    e->E = envv[SK2_I_E];
    e->surfvar = envv[SK2_I_SURFVAR];
    e->amax = envv[SK2_I_AMAX];
    e->ab = envv[SK2_I_AB];
    // 8 자리마다 (n 이후는 0)
    for (j = 0; j < SK2_MAXJ; ++j) {
        // 실제 관절인가
        const int in = (j < n) ? 1 : 0;
        // 링크 길이
        e->L[j] = (in != 0) ? envv[SK2_I_REST + j] : 0.0;
        // 관절 하한
        e->qlo[j] = (in != 0) ? envv[SK2_I_REST + n + j] : 0.0;
        // 관절 상한
        e->qhi[j] = (in != 0) ? envv[SK2_I_REST + 2 * n + j] : 0.0;
        // 관절각
        q->v[j] = (in != 0) ? qv[j] : 0.0;
    }
    // 원들
    for (j = 0; j < nc; ++j) {
        cs[j].x = circ[3 * j];
        cs[j].y = circ[3 * j + 1];
        cs[j].r = circ[3 * j + 2];
    }
}

// sk2_bad: 입력이 잘못됐는가 (관절 수·원 수 범위, 무한·nan)
static int sk2_bad(const double *envv, int n, const double *a, const double *b, const double *c, double delta,
                   const double *circ, int nc)
{
    // 개수 범위 밖이면 잘못
    if (n < 1 || n > SK2_MAXJ || nc < 0 || nc > SK2_MAXC) {
        return 1;
    }
    // 무한·nan 이 있으면 잘못
    return (sk2_finite(envv, SK2_I_REST + 3 * n) == 0 || sk2_finite(a, n) == 0 || sk2_finite(b, n) == 0
            || sk2_finite(c, n) == 0 || isfinite(delta) == 0 || sk2_finite(circ, 3 * nc) == 0) ? 1 : 0;
}

// sk2_decide: 바깥에서 부르는 결정 함수 (모델2.결정) — 반환 1 인증, 0 제동, −1 입력 오류
int sk2_decide(const double *envv, int n, const double *qv, const double *vprev, const double *cmdv, double delta,
               const double *circ, int nc, double *s_out, double *v_out, int *flags_out)
{
    // 환경
    sk2_env e;
    // 관절각
    sk2_vec q;
    // 앞 속도
    sk2_vec vp;
    // 명령
    sk2_vec cmd;
    // 제동 속도
    sk2_vec br;
    // 원하는 속도(가속도 한계로 자른 것)
    sk2_vec rl;
    // 최종 속도
    sk2_vec v;
    // 원들
    sk2_circle cs[SK2_MAXC];
    // 정보 묶음
    sk2_ctx x;
    // 가능표
    int f[SK2_NFLAG];
    int j;
    int it;
    // 이분법 아래
    double lo = 0.0;
    // 이분법 위
    double hi = 1.0;
    // 배율 결과 초기값 0
    *s_out = 0.0;
    // 입력이 잘못됐으면
    if (sk2_bad(envv, n, qv, vprev, cmdv, delta, circ, nc) != 0) {
        // 속도 0
        for (j = 0; j < n && j < SK2_MAXJ; ++j) {
            v_out[j] = 0.0;
        }
        // 가능표 0
        for (j = 0; j < SK2_NFLAG; ++j) {
            flags_out[j] = 0;
        }
        // −1
        return -1;
    }
    // 구조체로 옮기기
    sk2_load(envv, n, qv, circ, nc, &e, &q, cs);
    // 앞 속도와 명령 옮기기
    for (j = 0; j < SK2_MAXJ; ++j) {
        const int in = (j < n) ? 1 : 0;
        vp.v[j] = (in != 0) ? vprev[j] : 0.0;
        cmd.v[j] = (in != 0) ? cmdv[j] : 0.0;
    }
    // 정보 묶음 채우기
    x.env = &e;
    x.q = &q;
    x.delta = delta;
    x.circ = cs;
    x.nc = nc;
    // 제동 속도
    br = sk2_brake(&e, &vp);
    // 원하는 속도
    rl = sk2_ratelimit(&e, &vp, &cmd);
    // 원하는 속도의 가능표
    sk2_flags(&x, &rl, f);
    // 모두 참이면
    if (sk2_all(f) != 0) {
        // 배율 1
        *s_out = 1.0;
        // 그 속도
        for (j = 0; j < n; ++j) {
            v_out[j] = rl.v[j];
        }
        // 가능표
        for (j = 0; j < SK2_NFLAG; ++j) {
            flags_out[j] = f[j];
        }
        // 인증
        return 1;
    }
    // 아니면 이분법 32 번
    for (it = 0; it < SK2_ITERS; ++it) {
        // 가운데
        const double mid = SK2_HALF * (lo + hi);
        // 섞은 속도
        const sk2_vec vm = sk2_mix(&e, &br, &rl, mid);
        // 가능표
        sk2_flags(&x, &vm, f);
        // 모두 참이면
        if (sk2_all(f) != 0) {
            // 아래를 올리고
            lo = mid;
        } else {
            // 아니면 위를 내린다
            hi = mid;
        }
    }
    // 찾은 비율로 섞은 속도
    v = sk2_mix(&e, &br, &rl, lo);
    // 가능표
    sk2_flags(&x, &v, f);
    // 배율
    *s_out = lo;
    // 속도 결과
    for (j = 0; j < n; ++j) {
        v_out[j] = v.v[j];
    }
    // 가능표 결과
    for (j = 0; j < SK2_NFLAG; ++j) {
        flags_out[j] = f[j];
    }
    // 모두 참이면 1, 아니면 0 (제동)
    return sk2_all(f);
}

// sk2_table: 주어진 속도의 가능표만 계산 (다른 채널이 고른 속도를 확인할 때)
/* 가능표만: 실행 속도 v 를 쓰고 제동해 멈출 때 6 제약 (다른 채널이 고른 속도를 이 채널이 확인할 때). 1 모두 참 · 0 · −1 입력 오류 */
int sk2_table(const double *envv, int n, const double *qv, const double *vv, double delta, const double *circ, int nc,
              int *flags_out)
{
    sk2_env e;
    sk2_vec q;
    sk2_vec v;
    sk2_circle cs[SK2_MAXC];
    sk2_ctx x;
    int j;
    // 입력 오류면
    if (sk2_bad(envv, n, qv, vv, vv, delta, circ, nc) != 0) {
        // 가능표 0
        for (j = 0; j < SK2_NFLAG; ++j) {
            flags_out[j] = 0;
        }
        // −1
        return -1;
    }
    // 옮기기
    sk2_load(envv, n, qv, circ, nc, &e, &q, cs);
    // 속도 옮기기
    for (j = 0; j < SK2_MAXJ; ++j) {
        v.v[j] = (j < n) ? vv[j] : 0.0;
    }
    // 정보 묶음
    x.env = &e;
    x.q = &q;
    x.delta = delta;
    x.circ = cs;
    x.nc = nc;
    // 가능표 계산
    sk2_flags(&x, &v, flags_out);
    // 모두 참이면 1
    return sk2_all(flags_out);
}
