// [초보 안내] C 언어 안전 커널 (1계 2관절용). 파이썬 로봇/모델.py 의 기본 제약 5 개를 똑같은 식·똑같은 계산 순서로 다시 짠 '두 번째 채널'.
// 틀은 판정마다 파이썬 결과와 이 결과를 비트 단위로 비교하고, 다르면 정지한다 (한쪽 구현의 버그를 잡는 장치).
// C 언어 기초: #include 는 다른 파일의 선언 가져오기, #define 은 이름에 값 붙이기, struct 는 여러 값을 묶은 자료형, static 은 이 파일 안에서만 쓰는 함수.
/*
 * 안전커널 — 로봇안전틀 기본 제약 5개의 두 번째(다양성) 구현. Python 구현(로봇/모델.py)과 독립적으로 같은 식을 계산한다.
 *
 * 쓰임: 틀이 판정마다 Python 값과 이 값을 비트 단위로 비교하고, 다르면 정지(계산불일치, 래치). 1oo2D 구조.
 *
 * 규칙 (MISRA C:2012 의 정신을 따른 자체 규칙):
 *   - 동적 메모리 없음, 재귀 없음, 전역 가변 상태 없음, 함수 포인터는 이 파일 안의 정적 술어만
 *   - 모든 반복은 정적 상한 (이분법 32회, 관절 2개, 면 5개) → 최악 실행 경로가 유한
 *   - 부동소수점: IEEE 754 binary64, -ffp-contract=off (FMA 금지), 연산 순서는 Python 식과 같게 (좌결합)
 *   - min/max 는 Python 의 min/max 와 같은 선택 규칙 (PYMIN/PYMAX)
 *   - 입력 검증은 호출 쪽(틀의 검문·계약)이 하고, 여기서는 유한성만 다시 본다 (유한하지 않으면 0 = 정지)
 * 컴파일: gcc -std=c11 -O2 -ffp-contract=off -fno-fast-math -Wall -Wextra -Wpedantic -Wconversion -Wshadow -Werror
 */
// math.h: sin, cos, fabs(절댓값), sqrt 등 수학 함수
#include <math.h>
// stddef.h: NULL, size_t 같은 기본 정의
#include <stddef.h>

// 이분법 반복 횟수
#define SK_BISECT_ITERS 32
// 관절 수
#define SK_NJOINT 2
// 결과 배율 개수
#define SK_NSCALE 5
// 환경 값 개수
#define SK_NENV 18
// PYMIN: 파이썬 min 과 똑같이 고르는 규칙 (같으면 앞의 것) — 부호 있는 0 까지 같게 하려고
#define PYMIN(a, b) (((b) < (a)) ? (b) : (a))
// PYMAX: 파이썬 max 와 같은 규칙
#define PYMAX(a, b) (((b) > (a)) ? (b) : (a))

// 뜻이 다른 값은 다른 struct 로 감싸서, 관절각 자리에 속도를 넘기는 실수를 컴파일러가 막게 한다
/* 서로 다른 뜻의 값은 서로 다른 타입 — 자리를 바꿔 넘길 수 없다 */
typedef struct { double v[SK_NJOINT]; } sk_joints;   /* 관절각 (rad) */
typedef struct { double v[SK_NJOINT]; } sk_rates;    /* 관절 속도 명령 (rad/s) */
// 점 (x, y)
typedef struct { double x, y; } sk_point;
// 1차 변화 (gx, gy) 와 2차 상한 H
typedef struct { double gx, gy, H; } sk_slope_t;
// 상자 (x 아래·위, y 아래·위)
typedef struct { double xlo, xhi, ylo, yhi; } sk_box;
// 경로 정보 (시작 끝점, 변화, 넓힐 폭)
typedef struct { sk_point p; sk_slope_t g; double e; } sk_path;
// 좌표 종류 (x 또는 y)
typedef enum { SK_X = 0, SK_Y = 1 } sk_coord;
// 면 종류 (위쪽 또는 아래쪽)
typedef enum { SK_UPPER = 0, SK_LOWER = 1 } sk_bound;
// 면 하나 (좌표, 위/아래, 한계)
typedef struct { sk_coord coord; sk_bound bound; double lim; } sk_face;

// 환경: 주기, 팔 길이, 표면, 강성, 최대 힘, 최대 속도, 관절·작업 한계, 추종 오차, 표면 변동
typedef struct {
    double h, L1, L2, surf, k, fmax, wmax, vmax;
    double qlo[SK_NJOINT], qhi[SK_NJOINT], wlo[SK_NJOINT], whi[SK_NJOINT];
    double E, surfvar;
} sk_env;

// sk_pred: '배율 s 에서 가능한가' 를 묻는 함수의 모양 (함수 포인터 타입)
typedef int (*sk_pred)(const void *ctx, double s);

// 시험 빌드에서만 실행 횟수를 세는 계측 코드
#ifdef SK_COUNT                                       /* 최악 실행 경로 계측용 (시험 빌드에서만) */
unsigned long sk_n_box = 0UL;
unsigned long sk_n_joint = 0UL;
#define SK_TICK(x) ((x)++)
#else
#define SK_TICK(x) ((void)0)
#endif

// 상수들 (파이썬과 같은 값)
static const double SK_HALF = 0.5;
static const double SK_TWO = 2.0;
// 관절 '나빠지지 않음' 비교의 반올림 여유
static const double SK_EPS_NOWORSE = 1e-12;          /* 관절 '나빠지지 않음' 비교의 반올림 여유 (Python 과 같은 값) */
// (나) 경로의 경계를 안쪽으로 줄이는 계수
static const double SK_SHRINK_RETREAT = 1.0 - 1e-9;  /* (나) 의 경계값을 안쪽으로 (Python 과 같은 값) */

// sk_tip: 순기구학 — 관절각으로 끝 위치 (파이썬 끝위치)
static sk_point sk_tip(const sk_env *env, const sk_joints *q)
{
    // 첫 관절 각도
    const double a = q->v[0];
    // 두 관절 각도 합
    const double b = q->v[0] + q->v[1];
    // 결과 점
    sk_point p;
    // x = L1 cos a + L2 cos b
    p.x = env->L1 * cos(a) + env->L2 * cos(b);
    // y = L1 sin a + L2 sin b
    p.y = env->L1 * sin(a) + env->L2 * sin(b);
    // 돌려주기
    return p;
}

// sk_slope: 한 걸음 방향의 1차 변화와 2차 상한 (파이썬 기울기)
static sk_slope_t sk_slope(const sk_env *env, const sk_joints *q, const sk_rates *c)
{
    // 각도들
    const double a = q->v[0];
    const double b = q->v[0] + q->v[1];
    // 야코비 J 의 네 원소
    const double J00 = -env->L1 * sin(a) - env->L2 * sin(b);
    const double J01 = -env->L2 * sin(b);
    const double J10 = env->L1 * cos(a) + env->L2 * cos(b);
    const double J11 = env->L2 * cos(b);
    // 한 주기 관절 변화 Δ = h × 명령
    const double d1 = env->h * c->v[0];
    const double d2 = env->h * c->v[1];
    // 결과
    sk_slope_t g;
    // H = L1 Δ1² + L2 (Δ1+Δ2)²
    g.H = env->L1 * d1 * d1 + env->L2 * (d1 + d2) * (d1 + d2);
    // gx = J00 Δ1 + J01 Δ2
    g.gx = J00 * d1 + J01 * d2;
    // gy = J10 Δ1 + J11 Δ2
    g.gy = J10 * d1 + J11 * d2;
    // 돌려주기
    return g;
}

// sk_lip: 관절각 오차 → 끝 위치 오차 배율 L1 + 2 L2
static double sk_lip(const sk_env *env)
{
    return env->L1 + SK_TWO * env->L2;
}

// sk_path_init: 경로 정보 준비 (끝점, 변화, 넓힐 폭)
static sk_path sk_path_init(const sk_env *env, const sk_joints *q, const sk_rates *c, double delta)
{
    sk_path p;
    // 끝점
    p.p = sk_tip(env, q);
    // 변화
    p.g = sk_slope(env, q, c);
    // 넓힐 폭 = 립 × (δ + 2E)
    p.e = sk_lip(env) * (delta + SK_TWO * env->E);
    return p;
}

// sk_path_box: 배율 s 의 경로 상자 (파이썬 경로상자)
static sk_box sk_path_box(const sk_path *p, double s)
{
    // 2차 항 ½ s² H
    const double half = SK_HALF * s * s * p->g.H;
    sk_box b;
    // 계측 (시험 빌드만)
    SK_TICK(sk_n_box);
    // x 아래 끝
    b.xlo = PYMIN(p->p.x, p->p.x + s * p->g.gx - half) - p->e;
    // x 위 끝
    b.xhi = PYMAX(p->p.x, p->p.x + s * p->g.gx + half) + p->e;
    // y 아래 끝
    b.ylo = PYMIN(p->p.y, p->p.y + s * p->g.gy - half) - p->e;
    // y 위 끝
    b.yhi = PYMAX(p->p.y, p->p.y + s * p->g.gy + half) + p->e;
    // 상자
    return b;
}

// sk_bisect: 이분법으로 가능한 최대 배율 (파이썬 배율찾기)
static double sk_bisect(sk_pred ok, const void *ctx)
{
    // 아래 끝 0
    double lo = 0.0;
    // 위 끝 1
    double hi = 1.0;
    // 반복 변수
    int i;
    // 1 이 가능하면
    if (ok(ctx, 1.0) != 0) {
        // 그대로 1
        return 1.0;
    }
    // 32 번
    for (i = 0; i < SK_BISECT_ITERS; ++i) {
        // 가운데
        const double mid = SK_HALF * (lo + hi);
        // 가능하면
        if (ok(ctx, mid) != 0) {
            // 아래를 올리고
            lo = mid;
        } else {
            // 아니면 위를 내린다
            hi = mid;
        }
    }
    // 아래 끝
    return lo;
}

// sk_no_worse: 한계를 지키거나 더 나빠지지 않는가 (참이면 1)
static int sk_no_worse(double v0, double vs, double lim)
{
    return (vs <= PYMAX(lim, v0) + SK_EPS_NOWORSE) ? 1 : 0;
}

// sk_slope_unc: 관절각이 δ 틀렸을 때 1차 변화의 차 상한
static double sk_slope_unc(const sk_env *env, const sk_rates *c, double delta)
{
    // |Δ1|
    const double d1 = fabs(env->h * c->v[0]);
    // |Δ2|
    const double d2 = fabs(env->h * c->v[1]);
    // ((L1+2L2)|Δ1| + 2L2|Δ2|) × δ
    return (sk_lip(env) * d1 + SK_TWO * env->L2 * d2) * delta;
}

// 아래는 면 하나의 배율 계산 — (가) 상자가 안쪽 / (나) 멀어짐이 인증됨
/* ── 면 하나: (가) 인증 상자 / (나) 기준 경로의 인증된 멀어짐 ── */
// sk_side_ctx: 이분법 술어에 넘길 정보 (경로, 면)
typedef struct {
    const sk_path *path;
    sk_face face;
} sk_side_ctx;

// sk_side_pred: 배율 s 의 상자가 면 안쪽인가
static int sk_side_pred(const void *vctx, double s)
{
    // void 포인터를 원래 타입으로
    const sk_side_ctx *ctx = (const sk_side_ctx *)vctx;
    // 상자
    const sk_box b = sk_path_box(ctx->path, s);
    // 면 좌표의 아래 끝
    const double lo = (ctx->face.coord == SK_X) ? b.xlo : b.ylo;
    // 위 끝
    const double hi = (ctx->face.coord == SK_X) ? b.xhi : b.yhi;
    // 아래쪽 면이면 아래 끝 ≥ 한계, 위쪽 면이면 위 끝 ≤ 한계
    return (ctx->face.bound == SK_LOWER) ? ((lo >= ctx->face.lim) ? 1 : 0) : ((hi <= ctx->face.lim) ? 1 : 0);
}

// sk_side: 면 하나를 지키는 최대 배율 (파이썬 _측면)
static double sk_side(const sk_env *env, const sk_joints *q, const sk_rates *c, double delta, sk_face face)
{
    // 경로 정보
    const sk_path p = sk_path_init(env, q, c, delta);
    // 술어 정보
    sk_side_ctx ctx;
    double sa;
    double sb;
    double g;
    double margin;
    // 채우기
    ctx.path = &p;
    ctx.face = face;
    // (가): s=0 에서 가능하면 이분법, 아니면 0
    sa = (sk_side_pred(&ctx, 0.0) != 0) ? sk_bisect(sk_side_pred, &ctx) : 0.0;
    // 면 좌표의 1차 변화
    g = (face.coord == SK_X) ? p.g.gx : p.g.gy;
    // 위쪽 면이면 부호를 바꾼다 (멀어지는 방향을 + 로)
    if (face.bound == SK_UPPER) {
        g = -g;
    }
    // 센서·추종 오차를 뺀 멀어짐
    margin = g - sk_slope_unc(env, c, delta + env->E);
    // 멀어짐이 없으면
    if (margin <= 0.0) {
        // (나) 배율 0
        sb = 0.0;
    // H 가 0 이면 (아주 작은 명령)
    } else if (p.g.H <= 0.0) {                         /* 아주 작은 명령에서 H 가 언더플로로 0 → 2·margin/H = ∞ → 1 */
        // (나) 배율 1
        sb = 1.0;
    // 그 밖에는
    } else {
        // 2·여분/H 를 조금 안쪽으로, 최대 1
        sb = PYMIN(1.0, SK_TWO * margin / p.g.H * SK_SHRINK_RETREAT);
    }
    // (가)·(나) 중 큰 것
    return PYMAX(sa, sb);
}

// 아래는 기본 제약 다섯 가지
/* ── 기본 제약 5개 ── */
// sk_joint_speed: 관절 속도 배율
static double sk_joint_speed(const sk_env *env, const sk_rates *c)
{
    // 가장 빠른 관절
    const double m = PYMAX(fabs(c->v[0]), fabs(c->v[1]));
    // 한계 이하면 1, 넘으면 비율
    return (m <= env->wmax) ? 1.0 : env->wmax / m;
}

// sk_tip_speed: 끝 속도 배율
static double sk_tip_speed(const sk_env *env, const sk_rates *c)
{
    // 끝 속도 상한 L1|ω1| + L2|ω1+ω2|
    const double v = env->L1 * fabs(c->v[0]) + env->L2 * fabs(c->v[0] + c->v[1]);
    // 한계 이하면 1, 넘으면 비율
    return (v <= env->vmax) ? 1.0 : env->vmax / v;
}

// sk_joint_ctx: 관절 한계 술어에 넘길 정보
typedef struct {
    const sk_env *env;
    const sk_joints *q;
    const sk_rates *c;
    double delta;
} sk_joint_ctx;

// sk_joint_pred: 배율 s 로 움직여도 두 관절이 한계를 지키는가 (나빠지지 않는가)
static int sk_joint_pred(const void *vctx, double s)
{
    // 원래 타입으로
    const sk_joint_ctx *ctx = (const sk_joint_ctx *)vctx;
    // 환경
    const sk_env *env = ctx->env;
    // 반복 변수
    int i;
    // 계측
    SK_TICK(sk_n_joint);
    // 관절마다
    for (i = 0; i < SK_NJOINT; ++i) {
        // 지금 각도
        const double q = ctx->q->v[i];
        // 움직인 뒤 각도
        const double nq = q + s * env->h * ctx->c->v[i];
        // 하한 쪽과 상한 쪽 모두 '나빠지지 않음' 이 아니면
        if (!((sk_no_worse(env->qlo[i] - (q - ctx->delta), env->qlo[i] - (nq - ctx->delta), 0.0) != 0)
              && (sk_no_worse((q + ctx->delta) - env->qhi[i], (nq + ctx->delta) - env->qhi[i], 0.0) != 0))) {
            // 불가
            return 0;
        }
    }
    // 가능
    return 1;
}

// sk_joint_limit: 관절 한계 배율
static double sk_joint_limit(const sk_env *env, const sk_joints *q, const sk_rates *c, double delta)
{
    // 술어 정보
    sk_joint_ctx ctx;
    ctx.env = env;
    ctx.q = q;
    ctx.c = c;
    // 여유 = δ + 2E
    ctx.delta = delta + SK_TWO * env->E;
    // 이분법
    return sk_bisect(sk_joint_pred, &ctx);
}

// sk_workspace: 작업 공간 네 면의 최소 배율
static double sk_workspace(const sk_env *env, const sk_joints *q, const sk_rates *c, double delta)
{
    // x 하한 면
    const sk_face xlo = {.coord = SK_X, .bound = SK_LOWER, .lim = env->wlo[0]};
    // x 상한 면
    const sk_face xhi = {.coord = SK_X, .bound = SK_UPPER, .lim = env->whi[0]};
    // y 하한 면
    const sk_face ylo = {.coord = SK_Y, .bound = SK_LOWER, .lim = env->wlo[1]};
    // y 상한 면
    const sk_face yhi = {.coord = SK_Y, .bound = SK_UPPER, .lim = env->whi[1]};
    // 면마다 배율을 구해 차례로 최소를 남긴다 (파이썬 min 과 같은 순서)
    double m = sk_side(env, q, c, delta, xlo);
    double v = sk_side(env, q, c, delta, xhi);
    m = PYMIN(m, v);
    v = sk_side(env, q, c, delta, ylo);
    m = PYMIN(m, v);
    v = sk_side(env, q, c, delta, yhi);
    return PYMIN(m, v);
}

// sk_force: 접촉 힘 배율 — 끝 y 가 힘 한계 높이 아래로 가지 않게
static double sk_force(const sk_env *env, const sk_joints *q, const sk_rates *c, double delta)
{
    // 힘 한계 높이 = 가장 높은 표면 − 최대힘/강성
    const sk_face f = {.coord = SK_Y, .bound = SK_LOWER, .lim = env->surf + env->surfvar - env->fmax / env->k};
    // y 아래쪽 면 하나로 계산
    return sk_side(env, q, c, delta, f);
}

// sk_finite: 배열의 모든 값이 유한한가
static int sk_finite(const double *v, size_t n)
{
    // 반복 변수
    size_t i;
    // 하나씩
    for (i = 0; i < n; ++i) {
        // 무한·nan 이면
        if (isfinite(v[i]) == 0) {
            // 0 (아님)
            return 0;
        }
    }
    // 1 (모두 유한)
    return 1;
}

// 환경 배열의 각 자리 이름 (파이썬 환경 튜플과 같은 순서)
/* 환경 값의 자리 (모델.환경 의 순서, 쌍은 펼침) */
enum {
    SK_I_H, SK_I_L1, SK_I_L2, SK_I_SURF, SK_I_K, SK_I_FMAX, SK_I_WMAX, SK_I_VMAX,
    SK_I_QLO0, SK_I_QLO1, SK_I_QHI0, SK_I_QHI1, SK_I_WLO0, SK_I_WLO1, SK_I_WHI0, SK_I_WHI1, SK_I_E, SK_I_SURFVAR
};

/*
 * 공개 함수 하나. envv = 환경 18개 값, out[0..4] = 관절속도 · 끝속도 · 관절한계 · 작업공간 · 접촉힘 배율.
 * 반환: 0 정상, 1 입력이 유한하지 않음 (out 은 모두 0 = 정지)
 */
// sk_base_scales: 바깥(파이썬)에서 부르는 유일한 함수 — 기본 제약 5 개 배율을 out 에 채운다
int sk_base_scales(const double envv[SK_NENV], const double qv[SK_NJOINT], const double cv[SK_NJOINT], double delta,
                   double out[SK_NSCALE])
{
    // 환경
    sk_env env;
    // 관절각
    sk_joints q;
    // 명령
    sk_rates c;
    // 반복 변수
    int i;
    // 입력에 무한·nan 이 있으면
    if ((sk_finite(envv, SK_NENV) == 0) || (sk_finite(qv, SK_NJOINT) == 0) || (sk_finite(cv, SK_NJOINT) == 0)
        || (isfinite(delta) == 0)) {
        // 모든 배율 0 (정지)
        for (i = 0; i < SK_NSCALE; ++i) {
            out[i] = 0.0;
        }
        // 1 을 돌려준다 (입력 오류)
        return 1;
    }
    // 배열에서 환경 구조체로 옮겨 담기
    env.h = envv[SK_I_H];
    env.L1 = envv[SK_I_L1];
    env.L2 = envv[SK_I_L2];
    env.surf = envv[SK_I_SURF];
    env.k = envv[SK_I_K];
    env.fmax = envv[SK_I_FMAX];
    env.wmax = envv[SK_I_WMAX];
    env.vmax = envv[SK_I_VMAX];
    env.qlo[0] = envv[SK_I_QLO0];
    env.qlo[1] = envv[SK_I_QLO1];
    env.qhi[0] = envv[SK_I_QHI0];
    env.qhi[1] = envv[SK_I_QHI1];
    env.wlo[0] = envv[SK_I_WLO0];
    env.wlo[1] = envv[SK_I_WLO1];
    env.whi[0] = envv[SK_I_WHI0];
    env.whi[1] = envv[SK_I_WHI1];
    env.E = envv[SK_I_E];
    env.surfvar = envv[SK_I_SURFVAR];
    // 관절각과 명령 옮기기
    for (i = 0; i < SK_NJOINT; ++i) {
        q.v[i] = qv[i];
        c.v[i] = cv[i];
    }
    // 관절 속도 배율
    out[0] = sk_joint_speed(&env, &c);
    // 끝 속도 배율
    out[1] = sk_tip_speed(&env, &c);
    // 관절 한계 배율
    out[2] = sk_joint_limit(&env, &q, &c, delta);
    // 작업 공간 배율
    out[3] = sk_workspace(&env, &q, &c, delta);
    // 접촉 힘 배율
    out[4] = sk_force(&env, &q, &c, delta);
    // 0 (정상)
    return 0;
}
