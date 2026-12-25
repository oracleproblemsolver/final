// [초보 안내] C 로 짠 물리 장치 시뮬레이터 — 실제 로봇 팔 대신 컴퓨터 안에서 물리 법칙대로 움직이는 가짜 팔. 별도 프로그램으로 돌고, 감시기와 UDP 패킷으로 대화한다.
// 하는 일: (1) 운동방정식을 0.25ms 마다 RK4 로 적분해 팔을 움직이고 (2) 1kHz 서보가 설정 속도를 따라가게 모터 토크를 내고
// (3) 감시 주기마다 센서 값(엔코더·타코·힘)을 패킷으로 보내고 (4) 감시기의 명령 패킷을 받아 따르거나(가속도 한계 안) 제동한다.
// 고장(센서 고착·변조 등)을 일부러 넣을 수 있고, 참 상태가 안전 조건을 어겼는지 스스로 세어 마지막에 JSON 으로 알려 준다.
/*
 * 장치3.c — 공간 n 관절 팔(회전·직동, 임의 축)의 물리 장치 시뮬레이터 (별도 프로세스, UDP + HMAC-SHA256)
 *   평면 장치.c 와 같은 프로토콜·서보·센서·고장·드라이브 규칙을 쓰고, 기구학·동역학만 공간용으로 바꿨다.
 *
 * 물리 (중력 g = 9.81 이 −z 방향)
 *   링크 끝 점질량 m_j, 구동기 관성 Jr (직동이면 회전자 등가 질량), 점성·쿨롱 마찰, 관절 토크(힘) 한계
 *   M(q) q̈ + c(q, q̇) = τ + J_끝zᵀ F_접촉 − b q̇ − τ_쿨롱 tanh(q̇/w),   c = Σ m_k J_kᵀ (a_k(q̈=0) + g ẑ)
 *   M 과 c 는 기구학과 같은 점화식으로 관절마다 쌓는다 (칼럼 1장 — 미분 차수마다 한 칸):
 *     z_j = R_(j−1) a_j,  회전: ω ← ω + q̇_j z_j,  α ← α + q̇_j (ω × z_j),  R ← R·Rot(a_j, q_j)
 *                         직동: o ← o + q_j z_j,  v ← v + q̇_j z_j + q_j (ω × z_j),
 *                               a ← a + 2 q̇_j (ω × z_j) + q_j (α × z_j + ω × (ω × z_j))
 *     링크: r = R r_j,  o ← o + r,  v ← v + ω × r,  a ← a + α × r + ω × (ω × r)   (a 는 q̈ = 0 일 때의 가속도)
 *   접촉 면: z = 표면(t), 강성 k 의 탄성 벽 → F = (0, 0, k·max(0, 표면 − 끝 z))
 *   적분: RK4, 0.25 ms (서보 한 틱에 4 번)
 * 서보·센서·드라이브 규칙·고장 주입·참 기록·요약: 장치.c 와 같다 (끝 위치만 3 좌표)
 *
 * 쓰기: 장치3 --env (모델3 환경 배열 16 + 10n) --q0 ... (나머지 인자는 장치.c 와 같다)
 */
// POSIX 기능(clock_gettime 등)을 쓰겠다는 선언
#define _POSIX_C_SOURCE 200809L
// inet_pton 등 주소 변환
#include <arpa/inet.h>
// errno: 오류 번호
#include <errno.h>
// 수학 함수
#include <math.h>
// 소켓 주소 구조체
#include <netinet/in.h>
// poll: 패킷이 올 때까지 기다리기
#include <poll.h>
// uint64_t 같은 정해진 크기 정수
#include <stdint.h>
// printf 등
#include <stdio.h>
// malloc·strtod·exit 등
#include <stdlib.h>
// memcpy·strcmp 등
#include <string.h>
// socket·sendto·recvfrom
#include <sys/socket.h>
// 시간
#include <time.h>
// close·usleep 등
#include <unistd.h>

// SHA-256·HMAC 구현 (이 폴더의 헤더)
#include "sha256.h"

// 원주율
#define PI_D 3.14159265358979323846
// 관절 최대 8 개
#define MAXJ 8
// 고장 일정 최대 16 개
#define MAXF 16
// 서보 고유 진동수 (rad/s) — 패턴 표 검증으로 다시 정한 값
#define SERVO_WN 300.0     /* 서보 고유 진동수 (rad/s) */
// 서보 감쇠비 0.7
#define SERVO_ZETA 0.7     /* 감쇠비 */
// 속도 필터 (0 = 필터 없음)
#define SERVO_ALPHA 0.0    /* 속도 추정 IIR 의 옛 값 몫 (0 = 차분 그대로) */
// 서보 한 틱에 RK4 4 단계
#define SUB 4                 /* RK4 단계 / 서보 틱 */
// 서보 1kHz
#define TICKS_PER_S 1000.0
// 아래는 패킷 종류 표시 (4 글자를 숫자로 읽은 값)
#define MAG_SENS 0x4E533253u  /* 'S2SN' */
#define MAG_HOME 0x4D483253u  /* 'S2HM' */
#define MAG_CMD 0x4D433253u   /* 'S2CM' */
#define MAG_BYE 0x59423253u   /* 'S2BY' */
#define MAG_OP 0x504F3253u   /* 'S2OP' */

// env_t: 환경 (관절 수, 주기, 표면, 강성, 최대 힘·속도, 작업 한계, 추종 오차, 표면 변동, 최대·제동 가속, 링크 길이, 관절 한계)
typedef struct {
    int n;
    double h, surf, k, fmax, wmax, vmax, wlo[3], whi[3], E, surfvar, amax, ab;
    // 관절마다: 종류(0 회전 · 1 직동), 단위 축, 링크 벡터, 링크 길이, 한계
    int kind[MAXJ];
    double axis[MAXJ][3], link[MAXJ][3];
    double L[MAXJ], qlo[MAXJ], qhi[MAXJ];
} env_t;

// 중력 가속도 (−z 방향)
#define GRAV 9.81

// fault_t: 고장 일정 (이름, 시작 주기, 끝 주기, 관절)
typedef struct {
    char name[32];
    long a, b;
    int joint;
} fault_t;

// st_t: 물리 상태 (관절각 q, 각속도 qd, 타코 누적)
typedef struct {
    double q[MAXJ], qd[MAXJ], tach[MAXJ];
} st_t;

// arm_t: 팔 전체 (환경, 링크 질량, 회전자 관성, 점성·쿨롱 마찰, 토크 한계, 모델 어긋남, 타코 편향, 엔코더 눈금, 걸림 상태, 난수, 고장)
typedef struct {
    env_t e;
    double m[MAXJ], Jr, visc, coul, coulw, taumax[MAXJ], mis;
    double bias[MAXJ];
    double qstep;            /* 서보 고분해능 엔코더 눈금 (0 이면 양자화 없음 — 패턴 시험용) */
    int locked[MAXJ];
    double lockq[MAXJ];
    uint64_t rng;
    fault_t f[MAXF];
    int nf;
} arm_t;

// 아래는 난수 (xorshift64* 방식 — 씨앗이 같으면 늘 같은 수열)
/* ── 난수 (xorshift64*) ── */
// urand: 0 이상 1 미만의 난수
static double urand(arm_t *d)
{
    // 비트 섞기 세 번
    d->rng ^= d->rng >> 12;
    d->rng ^= d->rng << 25;
    d->rng ^= d->rng >> 27;
    // 곱하고 위쪽 53 비트를 [0, 1) 실수로
    return (double)((d->rng * 2685821657736338717ull) >> 11) * (1.0 / 9007199254740992.0);
}
// usym: −a ~ +a 의 난수
static double usym(arm_t *d, double a) { return a * (2.0 * urand(d) - 1.0); }

// active: 이름이 nm 인 고장이 주기 k 에 켜져 있는가 (켜져 있으면 관절 번호도 알려 줌)
static int active(const arm_t *d, const char *nm, long k, int *joint)
{
    int i;
    // 고장 일정마다
    for (i = 0; i < d->nf; ++i) {
        // 이름이 같고 기간 안이면
        if (strcmp(d->f[i].name, nm) == 0 && d->f[i].a <= k && k < d->f[i].b) {
            // 관절 번호를 원하면
            if (joint) {
                // 알려 주고
                *joint = d->f[i].joint;
            }
            // 켜짐
            return 1;
        }
    }
    // 꺼짐
    return 0;
}

// 아래는 기구학
/* ── 기구학 ── */
/* 3차원 벡터 도우미 */
// cross3: 외적 o = a × b (두 벡터에 모두 수직인 벡터 — 회전 속도 × 팔 길이 = 끝이 움직이는 속도)
static void cross3(const double *a, const double *b, double *o)
{
    // 성분마다 (y·z, z·x, x·y 순환 공식)
    o[0] = a[1] * b[2] - a[2] * b[1];
    o[1] = a[2] * b[0] - a[0] * b[2];
    o[2] = a[0] * b[1] - a[1] * b[0];
}
// R(열 셋, R[k] 가 열 k) 로 벡터 v 를 세계 좌표로
static void apply3(double R[3][3], const double *v, double *o)
{
    // 좌표 번호
    int i;
    // 세계 좌표 i = v 의 성분 × 각 열의 i 성분을 더한 것
    for (i = 0; i < 3; ++i) {
        o[i] = v[0] * R[0][i] + v[1] * R[1][i] + v[2] * R[2][i];
    }
}
// R ← R·Rot(a, θ)  (모델3._돌리기 와 같은 로드리게스 식)
// 출처: [S20] 로드리게스 회전 공식 (Rodrigues 1840) — 출처.md
static void turn3(double R[3][3], const double *a, double th)
{
    // 코사인·사인, 1 − cos, 축 성분
    const double c = cos(th), s = sin(th), t = 1.0 - c, x = a[0], y = a[1], z = a[2];
    // G = 축 a 둘레 θ 회전 행렬, N = 곱한 결과
    double G[3][3], N[3][3];
    int i, k;
    // 로드리게스 공식 (대각은 a_m² + (1 − a_m²)c 로 써서 좌표축이면 정확히 맞는다)
    G[0][0] = x * x + (1.0 - x * x) * c; G[0][1] = t * x * y - s * z; G[0][2] = t * x * z + s * y;
    G[1][0] = t * x * y + s * z; G[1][1] = y * y + (1.0 - y * y) * c; G[1][2] = t * y * z - s * x;
    G[2][0] = t * x * z - s * y; G[2][1] = t * y * z + s * x; G[2][2] = z * z + (1.0 - z * z) * c;
    for (k = 0; k < 3; ++k) {
        for (i = 0; i < 3; ++i) {
            N[k][i] = R[0][i] * G[0][k] + R[1][i] * G[1][k] + R[2][i] * G[2][k];
        }
    }
    // 결과를 R 에 되쓰기
    memcpy(R, N, sizeof N);
}
// eye3: 단위 행렬 (회전 없음 — 점화식의 출발점)
static void eye3(double R[3][3])
{
    int i, k;
    for (k = 0; k < 3; ++k) {
        for (i = 0; i < 3; ++i) {
            R[k][i] = (i == k) ? 1.0 : 0.0;
        }
    }
}

/* ── 기구학 (0계 점화식) ── */
// tip: 끝 위치 p (모델3.끝위치 와 같은 식 — 관절마다 R_j = R_{j−1}·Rot(a_j, q_j) 를 쌓고 링크를 더한다)
static void tip(const env_t *e, const double *q, double *p)
{
    // R = 지금까지의 회전, w = 세계 좌표 링크, a = 세계 좌표 직동 축
    double R[3][3], w[3], a[3];
    int j;
    // 회전 없음, 끝은 원점에서 출발
    eye3(R);
    p[0] = p[1] = p[2] = 0.0;
    // 관절마다
    for (j = 0; j < e->n; ++j) {
        // 회전 관절이면 회전을 쌓는다
        if (e->kind[j] == 0) {
            turn3(R, e->axis[j], q[j]);
        } else {
            // 직동 관절이면 축 방향으로 q 만큼 민다
            apply3(R, e->axis[j], a);
            p[0] += q[j] * a[0];
            p[1] += q[j] * a[1];
            p[2] += q[j] * a[2];
        }
        // 링크를 지금 회전으로 돌려 더한다
        apply3(R, e->link[j], w);
        p[0] += w[0];
        p[1] += w[1];
        p[2] += w[2];
    }
}

static double surface(const env_t *e, double t)
{
    return e->surf + e->surfvar * (0.5 - 0.5 * cos(2.0 * PI_D * 0.25 * t));
}

// brake_scale: 비례 제동 비율 (모델2.제동속도 와 같은 식)
static double brake_scale(const env_t *e, const double *v)
{
    // 가장 큰 속도
    double m = 0.0;
    int j;
    for (j = 0; j < e->n; ++j) {
        if (fabs(v[j]) > m) {
            m = fabs(v[j]);
        }
    }
    // 한 주기에 멈출 수 있으면 0
    if (m <= e->ab * e->h) {
        return 0.0;
    }
    // 줄이는 비율
    return 1.0 - e->ab * e->h / m;
}

// brake: 비례 제동한 속도
/* 비례 제동 — 모델2.제동속도 와 같은 식 (x * k) */
static void brake(const env_t *e, const double *v, double *out)
{
    // 비율
    const double k = brake_scale(e, v);
    int j;
    for (j = 0; j < e->n; ++j) {
        // 비율이 0 이면 0, 아니면 곱하기
        out[j] = (k == 0.0) ? 0.0 : v[j] * k;
    }
}

// 아래는 동역학 — 질량 행렬 M, 원심·코리올리 항 c, 끝 y 방향 야코비 Jty
/* ── 동역학: M, c, J_끝 ── */
// dyn_terms: 지금 상태에서 운동방정식의 항들을 계산한다 (mscale = 질량을 몇 배로 볼지 — 서보의 모델 어긋남용)
// 출처: [S21] 밑동→끝 각속도·가속도 재귀 전파 (Luh·Walker·Paul 1980), [S24] 점질량·중력 운동방정식 (Siciliano 외 2009) — 출처.md
static void dyn_terms(const arm_t *d, const double *q, const double *qd, double mscale, double M[MAXJ][MAXJ],
                      double c[MAXJ], double Jtz[MAXJ], double *tipz, double *tipzd)
{
    const env_t *e = &d->e;
    const int n = e->n;
    // 관절마다 기록: 세계 축 z_i, 관절 자리 o_i
    double Z[MAXJ][3], O[MAXJ][3];
    // 질량 점마다: 위치, q̈ = 0 일 때 가속도
    double P[MAXJ][3], Ab[MAXJ][3];
    double R[3][3], o[3] = {0, 0, 0}, w[3] = {0, 0, 0}, al[3] = {0, 0, 0}, ao[3] = {0, 0, 0};
    double z[3], r[3], t1[3], t2[3], t3[3];
    int i, j, k, x;
    eye3(R);
    // 앞으로: 점화식으로 각속도·각가속도·자리·가속도를 쌓는다
    for (j = 0; j < n; ++j) {
        apply3(R, e->axis[j], z);
        memcpy(Z[j], z, sizeof z);
        memcpy(O[j], o, sizeof o);
        if (e->kind[j] == 0) {
            // α ← α + q̇ (ω × z),  ω ← ω + q̇ z
            cross3(w, z, t1);
            for (x = 0; x < 3; ++x) {
                al[x] += qd[j] * t1[x];
                w[x] += qd[j] * z[x];
            }
            turn3(R, e->axis[j], q[j]);
        } else {
            // 직동: o ← o + q z,  a ← a + 2 q̇ (ω × z) + q (α × z + ω × (ω × z))
            cross3(w, z, t1);
            cross3(al, z, t2);
            cross3(w, t1, t3);
            for (x = 0; x < 3; ++x) {
                o[x] += q[j] * z[x];
                ao[x] += 2.0 * qd[j] * t1[x] + q[j] * (t2[x] + t3[x]);
            }
        }
        // 링크: o ← o + r,  a ← a + α × r + ω × (ω × r)
        apply3(R, e->link[j], r);
        cross3(al, r, t1);
        cross3(w, r, t2);
        cross3(w, t2, t3);
        for (x = 0; x < 3; ++x) {
            o[x] += r[x];
            ao[x] += t1[x] + t3[x];
        }
        // 링크 끝 점질량
        memcpy(P[j], o, sizeof o);
        memcpy(Ab[j], ao, sizeof ao);
    }
    // M = Jr I + Σ m_k J_kᵀ J_k,  c = Σ m_k J_kᵀ (a_k + g ẑ)
    // 처음 값: c = 0, M = 회전자 관성 Jr 만 대각에
    for (i = 0; i < n; ++i) {
        c[i] = 0.0;
        for (j = 0; j < n; ++j) {
            M[i][j] = (i == j) ? d->Jr : 0.0;
        }
    }
    // 질량 점(링크 끝)마다 그 점이 M 과 c 에 보태는 몫을 더한다
    for (k = 0; k < n; ++k) {
        double J[MAXJ][3];
        const double mk = d->m[k] * mscale;
        // 질량 점 k 의 야코비안 (관절 i ≤ k)
        for (i = 0; i < n; ++i) {
            if (i > k) {
                J[i][0] = J[i][1] = J[i][2] = 0.0;
            } else if (e->kind[i] == 0) {
                double rel[3];
                for (x = 0; x < 3; ++x) rel[x] = P[k][x] - O[i][x];
                cross3(Z[i], rel, J[i]);
            } else {
                memcpy(J[i], Z[i], sizeof J[i]);
            }
        }
        // c_i += m Jᵢ·(a + g ẑ) (중력은 z 방향),  M_ij += m Jᵢ·Jⱼ
        for (i = 0; i < n; ++i) {
            c[i] += mk * (J[i][0] * Ab[k][0] + J[i][1] * Ab[k][1] + J[i][2] * (Ab[k][2] + GRAV));
            for (j = 0; j < n; ++j) {
                M[i][j] += mk * (J[i][0] * J[j][0] + J[i][1] * J[j][1] + J[i][2] * J[j][2]);
            }
        }
        // 끝 (마지막 질량 점) 의 z 야코비안
        if (k == n - 1) {
            *tipzd = 0.0;
            for (i = 0; i < n; ++i) {
                Jtz[i] = J[i][2];
                *tipzd += J[i][2] * qd[i];
            }
            *tipz = P[k][2];
        }
    }
}

/* 부분 피벗 가우스 소거 (n ≤ 8) */
static int solve(int n, double A[MAXJ][MAXJ], double *b, double *x)
{
    // 반복 변수
    int i, j, k;
    // 크기가 이상하면 실패
    if (n < 1 || n > MAXJ) {
        return -1;
    }
    // 열 k 마다
    for (k = 0; k < n; ++k) {
        // 기준 행
        int p = k;
        // 아래 행 중
        for (i = k + 1; i < n; ++i) {
            // 더 큰 값이 있으면
            if (fabs(A[i][k]) > fabs(A[p][k])) {
                // 그 행을 기준으로
                p = i;
            }
        }
        // 기준 값이 거의 0 이면 풀 수 없다
        if (fabs(A[p][k]) < 1e-14) {
            return -1;
        }
        // 기준 행이 다르면 두 행을 바꾼다
        if (p != k) {
            double t;
            for (j = 0; j < n; ++j) {
                t = A[k][j]; A[k][j] = A[p][j]; A[p][j] = t;
            }
            t = b[k]; b[k] = b[p]; b[p] = t;
        }
        // 아래 행들에서 k 열을 지운다
        for (i = k + 1; i < n; ++i) {
            // 배수
            const double f = A[i][k] / A[k][k];
            // 행 빼기
            for (j = k; j < n; ++j) {
                A[i][j] -= f * A[k][j];
            }
            // 오른쪽도
            b[i] -= f * b[k];
        }
    }
    // 뒤에서부터 차례로 x 를 구한다 (뒤 대입)
    for (i = n - 1; i >= 0; --i) {
        // 오른쪽 값
        double s = b[i];
        // 이미 구한 x 들을 빼고
        for (j = i + 1; j < n; ++j) {
            s -= A[i][j] * x[j];
        }
        // 대각으로 나눈다
        x[i] = s / A[i][i];
    }
    // 성공
    return 0;
}

// contact_force: 끝이 표면 아래로 들어간 만큼 강성 × 깊이 (위에 있으면 0)
static double contact_force(const env_t *e, double tipz, double t)
{
    const double pen = surface(e, t) - tipz;
    return pen > 0.0 ? e->k * pen : 0.0;
}

// deriv: 상태의 시간 미분 (q' = qd, qd' = 가속도, 타코' = qd + 편향) — 운동방정식 M q̈ = 오른쪽 을 풀어서
static void deriv(const arm_t *d, const st_t *s, const double *tau, double t, st_t *ds)
{
    // 환경
    const env_t *e = &d->e;
    // 관절 수
    const int n = e->n;
    // 행렬·벡터들
    double M[MAXJ][MAXJ], c[MAXJ], Jty[MAXJ], rhs[MAXJ] = {0}, qdd[MAXJ] = {0}, ty, tyd;
    // 반복 변수
    int i, j;
    // 운동방정식의 항들
    dyn_terms(d, s->q, s->qd, 1.0, M, c, Jty, &ty, &tyd);
    {
        // 접촉 힘
        const double F = contact_force(e, ty, t);
        // 관절마다 오른쪽 = 모터 토크 + 접촉 힘 토크 − 점성 마찰 − 쿨롱 마찰 − 원심·코리올리
        for (i = 0; i < n; ++i) {
            rhs[i] = tau[i] + Jty[i] * F - d->visc * s->qd[i] - d->coul * tanh(s->qd[i] / d->coulw) - c[i];
        }
    }
    // 걸린 관절은 가속도 0 으로 묶는다
    for (i = 0; i < n; ++i) {            /* 걸린 관절: q̈ = 0 (구속) */
        if (d->locked[i]) {
            for (j = 0; j < n; ++j) {
                M[i][j] = (i == j) ? 1.0 : 0.0;
            }
            rhs[i] = 0.0;
        }
    }
    // M q̈ = rhs 풀기 (실패하면 nan)
    if (solve(n, M, rhs, qdd) != 0) {
        for (i = 0; i < n; ++i) {
            qdd[i] = NAN;
        }
    }
    // 미분 결과 채우기
    for (i = 0; i < n; ++i) {
        ds->q[i] = s->qd[i];
        ds->qd[i] = qdd[i];
        ds->tach[i] = s->qd[i] + d->bias[i];
    }
}

// axpy: o = a + h × b (상태 벡터 연산)
static void axpy(int n, const st_t *a, double h, const st_t *b, st_t *o)
{
    int i;
    for (i = 0; i < n; ++i) {
        o->q[i] = a->q[i] + h * b->q[i];
        o->qd[i] = a->qd[i] + h * b->qd[i];
        o->tach[i] = a->tach[i] + h * b->tach[i];
    }
}

// rk4: 4 차 룽게-쿠타 적분 한 걸음 — 기울기를 네 번 재서 가중 평균으로 다음 상태를 만든다
// 출처: [S23] 4차 룽게–쿠타 (Kutta 1901)
static void rk4(const arm_t *d, st_t *s, const double *tau, double t, double dt)
{
    // 관절 수
    const int n = d->e.n;
    // 네 기울기와 임시 상태
    st_t k1, k2, k3, k4, tmp;
    int i;
    // k1 = 지금 기울기
    deriv(d, s, tau, t, &k1);
    // 반 걸음 앞 (k1 로)
    axpy(n, s, 0.5 * dt, &k1, &tmp);
    // k2
    deriv(d, &tmp, tau, t + 0.5 * dt, &k2);
    // 반 걸음 앞 (k2 로)
    axpy(n, s, 0.5 * dt, &k2, &tmp);
    // k3
    deriv(d, &tmp, tau, t + 0.5 * dt, &k3);
    // 한 걸음 앞 (k3 로)
    axpy(n, s, dt, &k3, &tmp);
    // k4
    deriv(d, &tmp, tau, t + dt, &k4);
    // 관절마다
    for (i = 0; i < n; ++i) {
        // q += dt/6 (k1 + 2k2 + 2k3 + k4)
        s->q[i] += dt / 6.0 * (k1.q[i] + 2.0 * k2.q[i] + 2.0 * k3.q[i] + k4.q[i]);
        // qd 도
        s->qd[i] += dt / 6.0 * (k1.qd[i] + 2.0 * k2.qd[i] + 2.0 * k3.qd[i] + k4.qd[i]);
        // 타코도
        s->tach[i] += dt / 6.0 * (k1.tach[i] + 2.0 * k2.tach[i] + 2.0 * k3.tach[i] + k4.tach[i]);
        // 걸린 관절은 제자리
        if (d->locked[i]) {
            s->q[i] = d->lockq[i];
            s->qd[i] = 0.0;
        }
    }
}

// 아래는 서보 — 모터 드라이브 안의 제어기 (계산 토크 PD + I, 모델 5% 어긋남, 토크 포화)
/* ── 서보 (계산 토크 PD + I, 모델 어긋남, 포화) ── */
// servo_t: 서보 상태 (앞 엔코더 값, 속도 추정, 적분 오차, 초기화 여부)
typedef struct {
    double qs_prev[MAXJ], vest[MAXJ], ei[MAXJ];
    int init;
} servo_t;

// quant: 눈금 단위로 반올림 (엔코더 양자화)
static double quant(double x, double step) { return round(x / step) * step; }

// servo: 기준 자세·설정 속도를 따라가게 모터 토크를 계산한다
static void servo(const arm_t *d, servo_t *sv, const st_t *s, const double *qref, const double *vset, double *tau)
{
    // 환경
    const env_t *e = &d->e;
    // 관절 수
    const int n = e->n;
    /* 이득: 로봇_패턴검증 이 이산 닫힌 고리의 패턴표(극)로 고른 값. 예전 값(wn 220, ζ 1, 속도 추정 IIR 0.6)은
       설계로는 s = −220 중근이었지만 실제 이산 극이 λ = −121 ± 451i (감쇠비 0.26) 로 출렁였다 — 추정 필터의 지연 탓 */
    // 틱 주기, 고유 진동수, 감쇠비
    const double T = 1.0 / TICKS_PER_S, wn = SERVO_WN, zeta = SERVO_ZETA;
    // 이득: 비례 Kp = ωn², 미분 Kd = 2ζωn, 적분 Ki = ωn³/8
    const double Kp = wn * wn, Kd = 2.0 * zeta * wn, Ki = wn * wn * wn / 8.0;
    // 엔코더 눈금
    const double step = d->qstep;                    /* 2²² 눈금 (패턴 시험에선 0) */
    // 측정 자세, 원하는 가속도, 행렬들
    double qs[MAXJ] = {0}, a[MAXJ] = {0}, M[MAXJ][MAXJ], c[MAXJ], Jty[MAXJ], ty, tyd;
    // 반복 변수
    int i, j;
    // 관절마다
    for (i = 0; i < n; ++i) {
        // 엔코더 양자화
        qs[i] = step > 0.0 ? quant(s->q[i], step) : s->q[i];
        // 처음이면
        if (!sv->init) {
            // 앞 값 = 지금 값
            sv->qs_prev[i] = qs[i];
            // 속도 0
            sv->vest[i] = 0.0;
        }
        // 속도 추정 = (지금 − 앞) / T
        sv->vest[i] = SERVO_ALPHA * sv->vest[i] + (1.0 - SERVO_ALPHA) * (qs[i] - sv->qs_prev[i]) / T;
        // 앞 값 갱신
        sv->qs_prev[i] = qs[i];
    }
    // 초기화 끝
    sv->init = 1;
    // 관절마다
    for (i = 0; i < n; ++i) {
        // 위치 오차
        const double er = qref[i] - qs[i];
        // 적분 오차 누적
        sv->ei[i] += er * T;
        // 적분 오차 상한 (와인드업 방지)
        if (sv->ei[i] > 2e-4) {
            sv->ei[i] = 2e-4;
        }
        // 하한
        if (sv->ei[i] < -2e-4) {
            sv->ei[i] = -2e-4;
        }
        // 원하는 가속도 = Kp 오차 + Kd 속도 오차 + Ki 적분
        a[i] = Kp * er + Kd * (vset[i] - sv->vest[i]) + Ki * sv->ei[i];
    }
    // 서보가 믿는 동역학 (질량을 1 + 어긋남 배로 — 실제와 조금 다르게)
    dyn_terms(d, qs, sv->vest, 1.0 + d->mis, M, c, Jty, &ty, &tyd);
    // 관절마다
    for (i = 0; i < n; ++i) {
        // 토크 = c + 점성 보상
        double t = c[i] + d->visc * sv->vest[i];
        // + M × 원하는 가속도
        for (j = 0; j < n; ++j) {
            t += M[i][j] * a[j];
        }
        // 토크 상한
        if (t > d->taumax[i]) {
            t = d->taumax[i];
        }
        // 토크 하한
        if (t < -d->taumax[i]) {
            t = -d->taumax[i];
        }
        // 토크 결과
        tau[i] = t;
    }
}

// 아래는 패킷
/* ── 패킷 ── */
// KEY: 링크 비밀 열쇠 (32 바이트)
static uint8_t KEY[32];

// put_u32/put_u64/put_f64: 버퍼 b 의 o 위치에 4·8 바이트 값을 쓰고 다음 위치를 돌려준다
static size_t put_u32(uint8_t *b, size_t o, uint32_t v) { memcpy(b + o, &v, 4); return o + 4; }
static size_t put_u64(uint8_t *b, size_t o, uint64_t v) { memcpy(b + o, &v, 8); return o + 8; }
static size_t put_f64(uint8_t *b, size_t o, double v) { memcpy(b + o, &v, 8); return o + 8; }
// sign: 지금까지 쓴 o 바이트에 HMAC 꼬리표를 붙인다
static size_t sign(uint8_t *b, size_t o)
{
    hmac_sha256(KEY, 32, b, o, b + o);
    return o + 32;
}

// parse_cmd: 받은 CMD 패킷 검사·해석 (꼬리표·종류·관절 수·순번이 맞아야 1)
static int parse_cmd(const uint8_t *b, ssize_t len, int n, uint64_t want_seq, int *kind, double *v)
{
    // 표시, 관절 수, 종류
    uint32_t mag, nn, kd;
    // 순번
    uint64_t seq;
    // 계산한 꼬리표
    uint8_t tag[32];
    // 몸 길이
    const size_t body = 4 + 4 + 8 + 4 + 8 * (size_t)n;
    // 반복 변수
    int j;
    // 길이가 다르면 버림
    if (len != (ssize_t)(body + 32)) {
        return 0;
    }
    // 꼬리표 계산
    hmac_sha256(KEY, 32, b, body, tag);
    // 다르면 버림 (위조·변조)
    if (!hmac_equal(tag, b + body)) {
        return 0;
    }
    // 머리 읽기
    memcpy(&mag, b, 4);
    memcpy(&nn, b + 4, 4);
    memcpy(&seq, b + 8, 8);
    memcpy(&kd, b + 16, 4);
    // 표시·관절 수·순번·종류가 맞지 않으면 버림 (순번이 다르면 재전송된 옛 명령)
    if (mag != MAG_CMD || nn != (uint32_t)n || seq != want_seq || kd > 1) {
        return 0;
    }
    // 속도들 읽기
    for (j = 0; j < n; ++j) {
        memcpy(&v[j], b + 20 + 8 * (size_t)j, 8);
        // 무한·nan 이면 버림
        if (!isfinite(v[j])) {
            return 0;
        }
    }
    // 종류
    *kind = (int)kd;
    // 받아들임
    return 1;
}

// now_s: 단조 시계 (초)
static double now_s(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + 1e-9 * (double)ts.tv_nsec;
}

// wait_cmd: 마감 시각까지 맞는 순번의 명령을 기다린다
/* 응답 기다리기: 맞는 seq 의 인증된 명령이 오면 1 */
static int wait_cmd(int fd, int n, uint64_t seq, double deadline, int *kind, double *v)
{
    // 받기 버퍼
    uint8_t buf[512];
    // 올 때까지
    for (;;) {
        struct pollfd p;
        // 남은 시간
        const double left = deadline - now_s();
        int ms;
        // 다 지났으면
        if (left <= 0.0) {
            // 못 받음
            return 0;
        }
        // 밀리초
        ms = (int)ceil(left * 1000.0);
        // poll 준비
        p.fd = fd;
        p.events = POLLIN;
        p.revents = 0;
        // 기다리기 (안 오면 다시)
        if (poll(&p, 1, ms) <= 0) {
            continue;
        }
        {
            // 받기
            const ssize_t r = recv(fd, buf, sizeof buf, 0);
            // 맞는 명령이면
            if (r > 0 && parse_cmd(buf, r, n, seq, kind, v)) {
                // 받음
                return 1;
            }
        }
    }
}

// parse_list: "1.5,2,3" 같은 글을 실수 배열로 (개수를 돌려줌, 틀리면 −1)
static int parse_list(const char *s, double *out, int maxn)
{
    // 읽은 개수
    int k = 0;
    // 숫자 끝 위치
    char *end;
    // 글이 남았고 자리가 있으면
    while (*s && k < maxn) {
        // 숫자 하나 읽기
        out[k++] = strtod(s, &end);
        // 숫자가 아니면 실패
        if (end == s) {
            return -1;
        }
        // 다음으로
        s = end;
        // 쉼표 건너뛰기
        if (*s == ',') {
            ++s;
        }
    }
    // 개수
    return k;
}

// sleep_until: 단조 시계로 시각 t 까지 잠든다 (실시간 모드)
static void sleep_until(double t)
{
    // 시각 구조체
    struct timespec ts;
    // 초
    ts.tv_sec = (time_t)floor(t);
    // 나노초
    ts.tv_nsec = (long)((t - floor(t)) * 1e9);
    // 신호로 깨어나면(EINTR) 다시 잔다
    while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &ts, NULL) == EINTR) {
    }
}

// cmpd: qsort 용 실수 비교 함수
static int cmpd(const void *a, const void *b)
{
    const double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

// send_home: 원점 패킷을 보내고 감시기가 순번 0 으로 응답할 때까지 (최대 50 번) 다시 보낸다
/* 원점 사건: HOME 을 보내고 감시기의 seq 0 응답을 기다린다. 타코 값은 그 순간의 누적값 (재원점 때 0 이 아니다). */
static int send_home(arm_t *d, const st_t *s, double t, int fd, int n, uint8_t *pkt, const double *q0)
{
    // 원점 자세, 타코 값
    double qh[MAXJ], th[MAXJ];
    // 패킷 쓰기 위치
    size_t o = 0;
    // 응답 종류, 반복 변수
    int kind = -1, i, j;
    // 응답 속도 (쓰지 않음)
    double vv[MAXJ];
    // 엔코더 눈금 (2^17)
    const double step = 2.0 * PI_D / 131072.0;
    // 관절마다
    for (j = 0; j < n; ++j) {
        // 두 채널 엔코더 평균 (잡음·양자화 포함)
        qh[j] = 0.5 * (quant(s->q[j] + usym(d, 2e-4), step) + quant(s->q[j] + usym(d, 2e-4), step));
        // 타코 값 (1e−5 단위)
        th[j] = quant(s->tach[j], 1e-5);
    }
    // 쓰지 않는 인자 표시
    (void)q0;
    // 패킷: 표시, 관절 수, 순번 0, 시각, 원점 자세, 타코, 꼬리표
    o = put_u32(pkt, o, MAG_HOME);
    o = put_u32(pkt, o, (uint32_t)n);
    o = put_u64(pkt, o, 0);
    o = put_f64(pkt, o, t);
    for (j = 0; j < n; ++j) o = put_f64(pkt, o, qh[j]);
    for (j = 0; j < n; ++j) o = put_f64(pkt, o, th[j]);
    o = sign(pkt, o);
    // 최대 50 번
    for (i = 0; i < 50; ++i) {
        // 보내고
        send(fd, pkt, o, 0);
        // 0.1 초 안에 응답이 오면 끝
        if (wait_cmd(fd, n, 0, now_s() + 0.1, &kind, vv)) break;
    }
    // 못 받았으면 −1
    return i == 50 ? -1 : 0;
}

// send_op: 조작 패킷 (비상정지 1·해제 2) 을 감시기에 보낸다 — 시험에서 장치가 조작자 역할도 할 때
/* 조작 사건 (비상정지 1 · 해제 2) 을 감시기에 보낸다 — 조작자 역할 */
static void send_op(int fd, int n, uint64_t seq, uint32_t kind, uint8_t *pkt)
// 쓰기 위치
{
    // 표시, 관절 수, 순번, 종류, x, y, 꼬리표
    size_t o = 0;
    o = put_u32(pkt, o, MAG_OP);
    o = put_u32(pkt, o, (uint32_t)n);
    o = put_u64(pkt, o, seq);
    o = put_u32(pkt, o, kind);
    o = put_f64(pkt, o, 0.0);
    o = put_f64(pkt, o, 0.0);
    o = sign(pkt, o);
    // 보내기
    send(fd, pkt, o, 0);
}

// 아래는 자체 검사 (--selftest) — 동역학 식이 스스로 맞는지 (에너지 보존·RK4 차수·질량 행렬·야코비)
/* ── 자체 검사 (--selftest): 동역학 식의 내부 일관성. 실제 장비와 맞는지는 이것으로 알 수 없다. ── */
// potential: 위치 에너지 Σ m_k g z_k (링크 끝 점질량의 높이), scale 에는 Σ m_k g |z_k| 를 돌려준다
static double potential(const arm_t *d, const double *q, double *scale)
{
    const env_t *e = &d->e;
    double R[3][3], o[3] = {0, 0, 0}, a[3], r[3], u = 0.0;
    int j;
    eye3(R);
    *scale = 0.0;
    for (j = 0; j < e->n; ++j) {
        if (e->kind[j] == 0) {
            turn3(R, e->axis[j], q[j]);
        } else {
            apply3(R, e->axis[j], a);
            o[0] += q[j] * a[0];
            o[1] += q[j] * a[1];
            o[2] += q[j] * a[2];
        }
        apply3(R, e->link[j], r);
        o[0] += r[0];
        o[1] += r[1];
        o[2] += r[2];
        u += d->m[j] * GRAV * o[2];
        *scale += d->m[j] * GRAV * fabs(o[2]);
    }
    return u;
}

// kinetic: 운동 에너지 ½ qdᵀ M qd
static double kinetic(const arm_t *d, const st_t *s)
{
    // 행렬들
    double M[MAXJ][MAXJ], c[MAXJ], J[MAXJ], ty, tyd, k = 0.0;
    int i, j;
    // M
    dyn_terms(d, s->q, s->qd, 1.0, M, c, J, &ty, &tyd);
    // 이중 합
    for (i = 0; i < d->e.n; ++i) {
        for (j = 0; j < d->e.n; ++j) {
            k += 0.5 * s->qd[i] * M[i][j] * s->qd[j];
        }
    }
    // 에너지
    return k;
}

// integrate: 토크 0 으로 T 초 동안 dt 간격 RK4 적분
static void integrate(const arm_t *d, st_t *s, double T, double dt)
{
    // 토크 0
    double tau[MAXJ] = {0};
    // 걸음 수
    const long steps = lround(T / dt);
    long i;
    // 걸음마다
    for (i = 0; i < steps; ++i) {
        rk4(d, s, tau, (double)i * dt, dt);
    }
}

// selftest: 자체 검사를 하고 JSON 한 줄을 출력
static int selftest(arm_t *d)
{
    // 복사본 (마찰·접촉 끈 것)
    arm_t f = *d;
    // 관절 수
    const int n = d->e.n;
    // 최대 에너지 변화, 최소 오차 비, 최대 비대칭, 최소 대각, 최대 야코비 차
    double drift = 0.0, ratio = 0.0, sym = 0.0, pd_min = 1e300, jac = 0.0;
    // 반복 변수
    int trial, i, j, k;
    // 마찰 끄기
    f.visc = 0.0;
    f.coul = 0.0;
    // 접촉 없게 표면을 멀리
    f.e.surf = -100.0;          /* 접촉 없음 */
    f.e.surfvar = 0.0;
    // 무작위 상태 8 개
    for (trial = 0; trial < 8; ++trial) {
        // 상태들
        st_t s, a, b, c4, ref;
        // 에너지·오차
        double e0, e1, ea, eb;
        // 0 으로
        memset(&s, 0, sizeof s);
        // 무작위 각도·속도
        for (j = 0; j < n; ++j) {
            s.q[j] = usym(d, 1.5);
            s.qd[j] = usym(d, 1.5);
        }
        /* 1. 에너지 보존 (토크·마찰·접촉 0): 2 초, 0.25 ms */
        // 에너지가 보존되는지 (마찰·토크가 없으면 일정해야 함)
        a = s;
        {
            // 비교 기준 (운동 + Σ m g |z|)
            double sc0, sc1;
            // 처음 에너지 (운동 + 위치)
            e0 = kinetic(&f, &a) + potential(&f, a.q, &sc0);
            // 2 초 적분
            integrate(&f, &a, 2.0, 0.25e-3);
            // 나중 에너지
            e1 = kinetic(&f, &a) + potential(&f, a.q, &sc1);
            // 기준
            sc0 += kinetic(&f, &s);
            // 상대 변화의 최대
            if (fabs(e1 - e0) / sc0 > drift) drift = fabs(e1 - e0) / sc0;
            (void)sc1;
        }
        /* 2. RK4 수렴 차수: 0.5 초, 5 ms · 2.5 ms 를 (중력·가벼운 회전자로 평면판보다 빨라 걸음을 1/4 로) 0.25 ms 기준과 비교 (4차면 비 ≈ 16) */
        // RK4 가 4 차 정확도인지 — 걸음을 반으로 줄이면 오차가 16 배 줄어야 한다
        a = s; b = s; ref = s;
        // 20ms 걸음
        integrate(&f, &a, 0.5, 5e-3);
        // 10ms 걸음
        integrate(&f, &b, 0.5, 2.5e-3);
        // 기준 (0.25ms)
        integrate(&f, &ref, 0.5, 0.25e-3);
        // 오차
        ea = 0.0; eb = 0.0;
        // 관절마다 최대 오차
        for (j = 0; j < n; ++j) {
            if (fabs(a.q[j] - ref.q[j]) > ea) ea = fabs(a.q[j] - ref.q[j]);
            if (fabs(b.q[j] - ref.q[j]) > eb) eb = fabs(b.q[j] - ref.q[j]);
        }
        // 오차 비의 최소
        if (trial == 0 || ea / eb < ratio) ratio = ea / eb;
        /* 3. 질량 행렬: 대칭·양의 정부호 (촐레스키 대각 최소) */
        // 질량 행렬이 대칭이고 양의 정부호인지 (촐레스키 분해의 대각이 양수인지)
        {
            // 행렬들
            double M[MAXJ][MAXJ], cc[MAXJ], J[MAXJ], L[MAXJ][MAXJ], ty, tyd;
            // M
            dyn_terms(&f, s.q, s.qd, 1.0, M, cc, J, &ty, &tyd);
            // L = 0
            memset(L, 0, sizeof L);
            // 대칭 검사
            for (i = 0; i < n; ++i) {
                for (j = 0; j < n; ++j) {
                    if (fabs(M[i][j] - M[j][i]) > sym) sym = fabs(M[i][j] - M[j][i]);
                }
            }
            // 촐레스키 분해
            for (i = 0; i < n; ++i) {
                for (j = 0; j <= i; ++j) {
                    // t = M_ij − Σ L_ik L_jk
                    double t = M[i][j];
                    for (k = 0; k < j; ++k) t -= L[i][k] * L[j][k];
                    // 대각이면
                    if (i == j) {
                        // 최소 대각 기록
                        if (t < pd_min) pd_min = t;
                        // 제곱근
                        L[i][i] = sqrt(t > 0 ? t : 0);
                    } else {
                        // 아래 삼각
                        L[i][j] = t / L[j][j];
                    }
                }
            }
            /* 4. 끝 y 의 야코비안 = 수치 미분 */
            // 끝 y 야코비를 수치 미분과 비교
            for (j = 0; j < n; ++j) {
                // 앞뒤 자세
                double qp[MAXJ], qm[MAXJ], pp[3], pm[3];
                // 미분 간격
                const double hh = 1e-6;
                // 복사
                memcpy(qp, s.q, sizeof qp);
                memcpy(qm, s.q, sizeof qm);
                // 조금 앞
                qp[j] += hh;
                // 조금 뒤
                qm[j] -= hh;
                // 끝 위치
                tip(&f.e, qp, pp);
                tip(&f.e, qm, pm);
                // (앞 − 뒤)/(2h) 의 z 와 해석 야코비의 차
                if (fabs((pp[2] - pm[2]) / (2 * hh) - J[j]) > jac) jac = fabs((pp[2] - pm[2]) / (2 * hh) - J[j]);
            }
            // 쓰지 않는 변수 표시
            (void)c4;
        }
    }
    // 결과 JSON 출력
    printf("{\"에너지상대변화\":%.3e,\"RK4오차비\":%.3f,\"질량대칭\":%.3e,\"질량정부호최소\":%.6g,\"야코비안차\":%.3e,\"제동\":[",
           drift, ratio, sym, pd_min, jac);
    // 비례 제동 예시 6 개도 출력 (파이썬 명세와 비트 비교용)
    for (trial = 0; trial < 6; ++trial) {
        // 속도, 제동 결과
        double v[MAXJ], o[MAXJ];
        // 무작위 속도
        for (j = 0; j < n; ++j) v[j] = usym(d, 2.0);
        // 제동
        brake(&d->e, v, o);
        // [ 속도 ],[ 제동 ] 출력
        printf("%s[", trial ? "," : "");
        for (j = 0; j < n; ++j) printf("%s%.17g", j ? "," : "", v[j]);
        printf("],[");
        for (j = 0; j < n; ++j) printf("%s%.17g", j ? "," : "", o[j]);
        printf("]");
    }
    // 닫기
    printf("]}\n");
    // 정상
    return 0;
}

/* ── 패턴 시험 (--patterntest e0): 관절 하나, 기준 고정, 처음 오차 e0 에서 서보가 오차를 지우는 응답 e[k] (틱마다).
   이상(모델 어긋남·마찰·양자화 0)이면 닫힌 고리가 정확히 상수계수 선형 점화식이어야 한다 — 로봇_패턴검증 이 유리수로 확인.
   그 뒤 어긋남 하나씩 켜서 패턴에서 벗어난 몫을 원인별로 잰다. ── */
// patterntest: 서보 응답 시험 — 관절 하나, 기준 고정, 처음 오차 e0 에서 틱마다 오차를 출력 (6 가지 변형)
static void patterntest(arm_t *d, double e0)
{
    // 변형 이름: 이상, 모델 어긋남, 쿨롱 마찰, 점성 마찰, 양자화, 전부
    static const char *const names[] = {"이상", "모델어긋남", "쿨롱", "점성", "양자화", "전부"};
    // 반복 변수
    int v, k;
    // 변형마다
    for (v = 0; v < 6; ++v) {
        // 복사본
        arm_t f = *d;
        // 상태
        st_t s;
        // 서보 상태
        servo_t sv;
        // 기준 0.3, 설정 속도 0
        double qref[MAXJ] = {0.3}, vset[MAXJ] = {0.0};
        // 0 으로
        memset(&s, 0, sizeof s);
        memset(&sv, 0, sizeof sv);
        // 접촉 없게
        f.e.surf = -100.0;
        f.e.surfvar = 0.0;
        // 변형에 따라 모델 어긋남 켜기
        f.mis = (v == 1 || v == 5) ? 0.05 : 0.0;
        // 쿨롱 마찰
        f.coul = (v == 2 || v == 5) ? 0.3 : 0.0;
        // 점성 마찰
        f.visc = (v == 3 || v == 5) ? 0.05 : 0.0;
        // 양자화
        f.qstep = (v == 4 || v == 5) ? 2.0 * PI_D / 4194304.0 : 0.0;
        // 편향 0
        f.bias[0] = 0.0;
        // 처음 오차 e0
        s.q[0] = qref[0] + e0;
        // JSON 시작
        printf("{\"변형\":\"%s\",\"e\":[", names[v]);
        // 160 틱
        for (k = 0; k < 160; ++k) {
            // 토크
            double tau[MAXJ];
            // 반복 변수
            int sb;
            // 오차 출력 (%.17g = 비트까지 되살릴 수 있는 자릿수)
            printf("%s%.17g", k ? "," : "", s.q[0] - qref[0]);
            // 서보 토크
            servo(&f, &sv, &s, qref, vset, tau);
            // RK4 4 단계
            for (sb = 0; sb < SUB; ++sb) {
                rk4(&f, &s, tau, 0.0, 1.0 / TICKS_PER_S / SUB);
            }
        }
        // 닫기
        printf("]}\n");
    }
}

// main: 프로그램 시작점 — 인자 읽기 → 설정 → (자체 검사·패턴 시험이면 그것만) → 원점 → 주기 반복 → 요약
int main(int argc, char **argv)
{
    // 팔 (static = 프로그램 내내 있는 큰 변수)
    static arm_t D;
    // 지연 시간 기록 (실시간 모드)
    static double lat[200000];
    // 팔 포인터
    arm_t *d = &D;
    // 환경 포인터
    env_t *e = &d->e;
    // 환경 배열, 시작 자세
    double envv[16 + 10 * MAXJ], q0[MAXJ];
    // 자체 검사만 할지
    int selftest_only = 0;
    // 패턴 시험 처음 오차
    double pattern_e0 = 0.0;
    // 개수·관절 수·반복 변수·모드·포트
    int nenv = 0, nq = 0, n, i, j, rt = 0, port = 0, peerport = 0;
    // 주기 수
    long cycles = 600, k;
    // 기록 파일 경로, 상대 주소
    const char *logp = NULL, *peerhost = "127.0.0.1";
    // 기록 파일
    FILE *lg = NULL;
    // 물리 상태
    st_t s;
    // 서보 상태
    servo_t sv;
    // 기준 자세, 설정 속도
    double qref[MAXJ], vset[MAXJ], prev_pkt[1];
    // 패킷 버퍼, 옛 패킷 (재생 고장용)
    uint8_t pkt[1024], oldpkt[1024];
    // 옛 패킷 길이
    size_t oldlen = 0;
    // 소켓
    int fd;
    // 내 주소, 상대 주소
    struct sockaddr_in me, peer;
    // 적용한 명령 순번
    uint32_t applied_seq = 0;   /* 원점 응답(seq 0, 속도 0) 이 첫 명령 */
    // 세기: 명령 수, 제동 수, 놓침, 거부, 늦음, 지연 수
    long n_cmd = 0, n_brake = 0, n_miss = 0, n_rej = 0, n_late = 0, nlat = 0;
    // 위반 세기: 관절, 작업, 힘, 속도, 끝 속도, 가속, 유한
    long v_joint = 0, v_work = 0, v_force = 0, v_speed = 0, v_tip = 0, v_acc = 0, v_fin = 0;
    // 최대값들: 추종 오차, 엔코더 오차, 힘 잡음, 타코 표류, 참 관절 속도, 참 끝 속도
    double eps_max = 0.0, enc_err = 0.0, fnoise = 0.0, tach_drift = 0.0, qd_true_max = 0.0, tipv_true_max = 0.0;
    // 시작 시각, 본 최대 힘
    double t0wall, fmax_seen = 0.0;
    (void)prev_pkt;
    // 0 으로 초기화
    memset(d, 0, sizeof *d);
    memset(&sv, 0, sizeof sv);
    // 난수 씨앗 기본값
    d->rng = 0x9E3779B97F4A7C15ull;
    // 명령줄 인자 읽기
    for (i = 1; i < argc; ++i) {
        // 인자
        const char *a = argv[i];
        // 다음 값
        const char *v = (i + 1 < argc) ? argv[i + 1] : "";
        // --env 환경 배열
        if (strcmp(a, "--env") == 0) { nenv = parse_list(v, envv, 16 + 10 * MAXJ); ++i; }
        // --q0 시작 자세
        else if (strcmp(a, "--q0") == 0) { nq = parse_list(v, q0, MAXJ); ++i; }
        // --port 내 포트
        else if (strcmp(a, "--port") == 0) { port = atoi(v); ++i; }
        // --peer 상대 주소:포트
        else if (strcmp(a, "--peer") == 0) {
            static char host[64];
            const char *c = strchr(v, ':');
            if (!c || (size_t)(c - v) >= sizeof host) { fprintf(stderr, "--peer host:port\n"); return 2; }
            memcpy(host, v, (size_t)(c - v));
            host[c - v] = 0;
            peerhost = host;
            peerport = atoi(c + 1);
            ++i;
        }
        // --key 열쇠
        else if (strcmp(a, "--key") == 0) {
            // 64 글자가 아니면 오류
            if (strlen(v) != 64) { fprintf(stderr, "--key 는 16진 64자\n"); return 2; }
            // 16진 두 글자씩 바이트로
            for (j = 0; j < 32; ++j) { unsigned x; sscanf(v + 2 * j, "%2x", &x); KEY[j] = (uint8_t)x; }
            ++i;
        }
        // --selftest 자체 검사만
        else if (strcmp(a, "--selftest") == 0) { selftest_only = 1; }
        // --patterntest 서보 패턴 시험만
        else if (strcmp(a, "--patterntest") == 0) { pattern_e0 = atof(v); selftest_only = 2; ++i; }
        // --mode rt 면 실시간 (아니면 lockstep: 응답을 기다리며 한 걸음씩)
        else if (strcmp(a, "--mode") == 0) { rt = strcmp(v, "rt") == 0; ++i; }
        // --cycles 주기 수
        else if (strcmp(a, "--cycles") == 0) { cycles = atol(v); ++i; }
        // --seed 난수 씨앗
        else if (strcmp(a, "--seed") == 0) { d->rng ^= (uint64_t)atoll(v) * 0xD1B54A32D192ED03ull; ++i; }
        // --log 참 기록 CSV 경로
        else if (strcmp(a, "--log") == 0) { logp = v; ++i; }
        // --fault 이름:시작:끝[:관절] 고장 일정
        else if (strcmp(a, "--fault") == 0 && d->nf < MAXF) {
            // 다음 고장 자리
            fault_t *f = &d->f[d->nf];
            // 이름
            char nm[32];
            // 관절 기본 0
            f->joint = 0;
            // 읽기 (실패하면 오류)
            if (sscanf(v, "%31[^:]:%ld:%ld:%d", nm, &f->a, &f->b, &f->joint) < 3) { fprintf(stderr, "--fault 이름:시작:끝[:관절]\n"); return 2; }
            // 이름 복사
            snprintf(f->name, sizeof f->name, "%s", nm);
            // 개수 +1
            d->nf++;
            ++i;
        }
        // 모르는 인자
        else { fprintf(stderr, "모르는 인자 %s\n", a); return 2; }
    }
    // 환경 배열 길이 검사 (14 + 3n)
    if (nenv < 26 || (nenv - 16) % 10 != 0) { fprintf(stderr, "--env 길이 (16 + 10n)\n"); return 2; }
    // 관절 수
    n = (nenv - 16) / 10;
    // 인자들이 말이 되는지
    if (n < 1 || n > MAXJ || nq != n || (!selftest_only && (!port || !peerport)) || cycles < 1 || cycles > 200000) { fprintf(stderr, "인자 확인\n"); return 2; }
    // 환경 구조체 채우기
    e->n = n;
    e->h = envv[0]; e->surf = envv[1]; e->k = envv[2]; e->fmax = envv[3]; e->wmax = envv[4]; e->vmax = envv[5];
    for (j = 0; j < 3; ++j) {
        e->wlo[j] = envv[6 + j];
        e->whi[j] = envv[9 + j];
    }
    e->E = envv[12]; e->surfvar = envv[13]; e->amax = envv[14]; e->ab = envv[15];
    // 관절마다: 종류 · 축 · 링크 · 길이 · 하한 · 상한 (커널3.환경배열 순서)
    for (j = 0; j < n; ++j) {
        int x;
        e->kind[j] = (envv[16 + j] != 0.0) ? 1 : 0;
        for (x = 0; x < 3; ++x) {
            e->axis[j][x] = envv[16 + n + 3 * j + x];
            e->link[j][x] = envv[16 + 4 * n + 3 * j + x];
        }
        e->L[j] = envv[16 + 7 * n + j];
        e->qlo[j] = envv[16 + 8 * n + j];
        e->qhi[j] = envv[16 + 9 * n + j];
    }
    /* 물리 파라미터 (장치만 앎) */
    // 관절마다
    for (j = 0; j < n; ++j) {
        // 링크 끝 질량 (길이에 비례)
        d->m[j] = 0.6 + 3.0 * e->L[j];
        // 토크 한계 (바깥 관절일수록 작게)
        // 토크 한계 (회전 N·m) · 힘 한계 (직동 N — 중력을 들어 올릴 수 있게)
        d->taumax[j] = e->kind[j] == 0 ? 150.0 / (double)(j + 1) : 200.0;
        // 타코 편향 (무작위, ±1e−4 rad/s)
        d->bias[j] = usym(d, 1e-4);
    }
    // 회전자 관성
    d->Jr = 0.02;
    // 점성 마찰
    d->visc = 0.05;
    // 쿨롱 마찰
    d->coul = 0.3;
    // 쿨롱 마찰을 부드럽게 하는 폭
    d->coulw = 0.002;
    // 서보가 믿는 질량의 어긋남 5%
    d->mis = 0.05;
    // 서보 엔코더 눈금 2^22
    d->qstep = 2.0 * PI_D / 4194304.0;
    // 패턴 시험만이면
    if (selftest_only == 2) {
        // 하고
        patterntest(d, pattern_e0);
        // 끝
        return 0;
    }
    // 자체 검사만이면
    if (selftest_only) {
        // 하고 끝
        return selftest(d);
    }
    // 처음 상태: 시작 자세, 속도 0, 타코 0, 기준 = 시작, 설정 속도 0
    for (j = 0; j < n; ++j) {
        s.q[j] = q0[j];
        s.qd[j] = 0.0;
        s.tach[j] = 0.0;
        qref[j] = q0[j];
        vset[j] = 0.0;
    }
    // 가동 전 자리잡기: 중력 아래에서 서보가 자세를 잡을 때까지 3 초 (실제 장비의 '서보 켜고 브레이크 풀기' 단계).
    // 평면판(중력 없음)에는 없는 단계 — 이것 없이 시작하면 첫 몇 주기에 팔이 처진다. 타코는 끝나고 0 으로 맞춘다.
    {
        const double T0 = 1.0 / TICKS_PER_S, dt0 = T0 / SUB;
        int tk0, sb0;
        for (tk0 = 0; tk0 < 3000; ++tk0) {
            double tau0[MAXJ];
            servo(d, &sv, &s, qref, vset, tau0);
            for (sb0 = 0; sb0 < SUB; ++sb0) {
                rk4(d, &s, tau0, 0.0, dt0);
            }
        }
        for (j = 0; j < n; ++j) {
            s.tach[j] = 0.0;
        }
    }
    // UDP 소켓
    fd = socket(AF_INET, SOCK_DGRAM, 0);
    // 내 주소: 127.0.0.1:port
    memset(&me, 0, sizeof me);
    me.sin_family = AF_INET;
    me.sin_port = htons((uint16_t)port);
    me.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    // 묶기 (실패하면 끝)
    if (fd < 0 || bind(fd, (struct sockaddr *)&me, sizeof me) != 0) { perror("bind"); return 3; }
    // 상대 주소
    memset(&peer, 0, sizeof peer);
    peer.sin_family = AF_INET;
    peer.sin_port = htons((uint16_t)peerport);
    // 글자 주소 → 숫자
    inet_pton(AF_INET, peerhost, &peer.sin_addr);
    // 상대에게만 보내고 받도록 연결
    if (connect(fd, (struct sockaddr *)&peer, sizeof peer) != 0) { perror("connect"); return 3; }
    // 기록 파일을 쓰면
    if (logp) {
        // 열고
        lg = fopen(logp, "w");
        if (!lg) { perror("log"); return 3; }
        // 머리줄 (열 이름들)
        fprintf(lg, "k,t");
        for (j = 0; j < n; ++j) fprintf(lg, ",q%d", j);
        for (j = 0; j < n; ++j) fprintf(lg, ",qd%d", j);
        for (j = 0; j < n; ++j) fprintf(lg, ",qref%d", j);
        for (j = 0; j < n; ++j) fprintf(lg, ",set%d", j);
        for (j = 0; j < n; ++j) fprintf(lg, ",qa%d", j);
        for (j = 0; j < n; ++j) fprintf(lg, ",tach%d", j);
        fprintf(lg, ",f_meas,f_true,eps_max,f_max,cmd,rejected,lat_us\n");
    }
    // 원점: 원점 패킷을 보내고 응답을 기다린다
    /* ── 원점: (원점 자세, 타코, 시각) 를 보내고 응답(seq 0)을 기다린다 ── */
    {
        // 지금 상태 복사
        st_t s0 = s;
        // 응답이 없으면 끝
        if (send_home(d, &s0, 0.0, fd, n, pkt, q0) != 0) { fprintf(stderr, "감시기가 원점에 응답하지 않음\n"); return 4; }
    }
    // 시작 시각
    t0wall = now_s();
    // 주기마다
    for (k = 0; k < cycles; ++k) {
        // 이 주기 시각
        const double t = (double)k * e->h;
        // 순번
        const uint64_t seq = (uint64_t)k + 1;
        // 센서 값, 명령, 새 설정 속도, 힘, 끝, 이번 주기 최대 오차·힘, 지연
        double qa[MAXJ], qb[MAXJ], tachm[MAXJ], vcmd[MAXJ], vnew[MAXJ], fm, ft, tp[3], eps_c = 0.0, f_c = 0.0, latus = -1.0;
        // 응답 종류, 받았는지, 거부했는지, 관절
        int kind = -1, got = 0, rej = 0, jj = 0;
        // 엔코더 눈금
        const double step = 2.0 * PI_D / 131072.0;
        // 이 주기 시작 벽시계 시각
        const double cyc_start = t0wall + t;
        // 실시간 모드면 그때까지 잠든다
        if (rt) sleep_until(cyc_start);
        // 걸림 고장: 관절이 물리적으로 멈춤
        /* 걸림: 물리적으로 관절이 멈춤 */
        // 관절마다
        for (j = 0; j < n; ++j) {
            // 이 관절에 걸림 고장이 켜져 있는가
            const int lk = active(d, "걸림", k, &jj) && jj == j;
            // 새로 걸리면 그 자리에 고정
            if (lk && !d->locked[j]) { d->locked[j] = 1; d->lockq[j] = s.q[j]; s.qd[j] = 0.0; }
            // 아니면 풀기
            if (!lk) d->locked[j] = 0;
        }
        // 사건 고장: 재원점, 조작(비상정지·해제)
        /* 사건: 재원점 (HOME 재전송), 조작 (비상정지·해제) */
        // 고장 일정마다
        for (j = 0; j < d->nf; ++j) {
            // 재원점 시각이면
            if (strcmp(d->f[j].name, "재원점") == 0 && d->f[j].a == k) {
                st_t sc = s;
                // 원점 패킷 다시 보내기
                if (send_home(d, &sc, t, fd, n, pkt, q0) != 0) { fprintf(stderr, "재원점 응답 없음\n"); return 4; }
            }
            // 비상정지 일정이면
            if (strcmp(d->f[j].name, "비상정지") == 0) {
                // 시작에 비상정지 보내고
                if (d->f[j].a == k) send_op(fd, n, seq, 1, pkt);
                // 끝에 해제 보내기
                if (d->f[j].b == k) send_op(fd, n, seq, 2, pkt);
            }
        }
        // 아래는 센서 값 만들기
        /* 센서 */
        // 끝 위치
        tip(e, s.q, tp);
        // 참 힘
        ft = contact_force(e, tp[2], t);
        // 측정 힘 (잡음)
        fm = ft + usym(d, 0.15);
        // 관절마다
        for (j = 0; j < n; ++j) {
            // 엔코더 A (잡음 + 2^17 눈금)
            qa[j] = quant(s.q[j] + usym(d, 2e-4), step);
            // 엔코더 B
            qb[j] = quant(s.q[j] + usym(d, 2e-4), step);
            // 타코 (1e−5 눈금)
            tachm[j] = quant(s.tach[j], 1e-5);
            // 엔코더 오차 최대 기록
            if (fabs(qa[j] - s.q[j]) > enc_err) enc_err = fabs(qa[j] - s.q[j]);
            if (fabs(qb[j] - s.q[j]) > enc_err) enc_err = fabs(qb[j] - s.q[j]);
            // 타코 표류 최대 기록
            if (t > 0.5 && fabs(tachm[j] - (s.q[j] - q0[j])) / t > tach_drift) tach_drift = fabs(tachm[j] - (s.q[j] - q0[j])) / t;
        }
        // 힘 잡음 최대 기록
        if (fabs(fm - ft) > fnoise) fnoise = fabs(fm - ft);
        // 고착 고장들 (처음 값을 기억해 두고 계속 그 값을 보냄)
        {
            // 기억 자리
            static double fz_a[MAXJ], fz_b[MAXJ], fz_t[MAXJ];
            // 기억했는지 표시
            static int za = 0, zc = 0, zt = 0;
            // 공통고착: 두 엔코더 모두 멈춤
            if (active(d, "공통고착", k, NULL)) {
                if (!zc) { memcpy(fz_a, qa, sizeof qa); memcpy(fz_b, qb, sizeof qb); zc = 1; }
                memcpy(qa, fz_a, sizeof qa); memcpy(qb, fz_b, sizeof qb);
            }
            // 고착: 엔코더 A 만 멈춤
            if (active(d, "고착", k, NULL)) {
                if (!za) { memcpy(fz_a, qa, sizeof qa); za = 1; }
                memcpy(qa, fz_a, sizeof qa);
            }
            // 타코고착
            if (active(d, "타코고착", k, NULL)) {
                if (!zt) { memcpy(fz_t, tachm, sizeof tachm); zt = 1; }
                memcpy(tachm, fz_t, sizeof tachm);
            }
        }
        // 타코편향: 타코가 점점 흘러감
        if (active(d, "타코편향", k, NULL)) {
            for (j = 0; j < n; ++j) tachm[j] += 4e-3 * t;
        }
        // 아래는 센서 패킷 만들어 보내기
        /* 패킷 */
        {
            // 쓰기 위치
            size_t o = 0;
            // 보고할 설정 속도
            double vrep[MAXJ];
            // 복사
            memcpy(vrep, vset, sizeof vrep);
            // 구동이상 고장: 보고하는 설정 속도가 실제와 조금 다름
            if (active(d, "구동이상", k, NULL)) {
                for (j = 0; j < n; ++j) vrep[j] = vset[j] * 1.001 + 1e-4;
            }
            // 표시, 관절 수, 순번, 시각(시각역행 고장이면 뒤로), 엔코더 A·B, 힘, 타코, 설정 속도, 적용 순번, 꼬리표
            o = put_u32(pkt, o, MAG_SENS);
            o = put_u32(pkt, o, (uint32_t)n);
            o = put_u64(pkt, o, seq);
            o = put_f64(pkt, o, active(d, "시각역행", k, NULL) ? t - 0.05 : t);
            for (j = 0; j < n; ++j) o = put_f64(pkt, o, qa[j]);
            for (j = 0; j < n; ++j) o = put_f64(pkt, o, qb[j]);
            o = put_f64(pkt, o, fm);
            for (j = 0; j < n; ++j) o = put_f64(pkt, o, tachm[j]);
            for (j = 0; j < n; ++j) o = put_f64(pkt, o, vrep[j]);
            o = put_u32(pkt, o, applied_seq);   /* 지금 설정 속도가 따르는 마지막 속도 명령의 seq (그 뒤로는 제동) */
            o = sign(pkt, o);
            // 변조 고장: 서명한 뒤 한 비트를 뒤집는다 (감시기가 버려야 함)
            if (active(d, "변조", k, NULL)) pkt[30] ^= 0x01;
            // 끊김 고장이 아니면
            if (!active(d, "끊김", k, NULL)) {
                // 보낸 시각
                const double sent = now_s();
                // 중복 고장: 옛 패킷도 한 번 더
                if (active(d, "중복", k, NULL) && oldlen) send(fd, oldpkt, oldlen, 0);
                // 보내기
                send(fd, pkt, o, 0);
                // 명령을 기다린다 (실시간이면 주기 절반까지, lockstep 이면 50ms)
                got = wait_cmd(fd, n, seq, rt ? cyc_start + 0.5 * e->h : now_s() + 0.05, &kind, vcmd);
                // 받았으면
                if (got) {
                    // 지연 시간 (마이크로초)
                    latus = (now_s() - sent) * 1e6;
                    // 기록
                    if (nlat < 200000) lat[nlat++] = latus;
                // 실시간인데 못 받았으면
                } else if (rt) {
                    // 마감 넘김
                    n_late++;
                }
            }
            // 옛 패킷으로 기억
            memcpy(oldpkt, pkt, o);
            oldlen = o;
        }
        // 드라이브 규칙 (= 안전틀2.장치적용): 속도 명령이 가속도 한계 안이면 따르고, 아니면 제동
        /* 드라이브 규칙 (= 장치적용) */
        // 속도 명령을 받았으면
        if (got && kind == 1) {
            // 따를 수 있는지
            int ok = 1;
            // 관절마다
            for (j = 0; j < n; ++j) {
                // 가속도 한계 밖이면 안 됨
                if (!(fabs(vcmd[j] - vset[j]) <= e->amax * e->h * (1 + 1e-12) + 1e-15)) ok = 0;
            }
            // 따르기 (적용 순번 갱신)
            if (ok) { memcpy(vnew, vcmd, sizeof vnew); n_cmd++; applied_seq = (uint32_t)seq; }
            // 한계 밖이면 거부하고 제동
            else { brake(e, vset, vnew); rej = 1; n_rej++; }
        // 제동 신호이거나 못 받았으면
        } else {
            // 비례 제동
            brake(e, vset, vnew);
            // 세기
            if (got) n_brake++; else n_miss++;
        }
        // 설정 속도가 안전 조건을 지키는지 (장치 쪽 확인)
        /* 설정 속도 불변식 */
        {
            // 최대 속도, 누적, 끝 속도 상한
            double m = 0.0, sum = 0.0, tv = 0.0;
            // 관절마다
            for (j = 0; j < n; ++j) {
                // 유한
                if (!isfinite(vnew[j])) v_fin++;
                // 최대
                if (fabs(vnew[j]) > m) m = fabs(vnew[j]);
                // 누적
                // 끝 속도 상한
                // 가속도
                if (fabs(vnew[j] - vset[j]) > e->amax * e->h * (1 + 1e-12) + 1e-15) v_acc++;
            }
            // 관절 속도 한계
            // 끝 속도 상한 (모델3.끝속도상한 과 같은 식: 회전 누적 + 직동 몫)
            for (j = 0; j < n; ++j) {
                if (e->kind[j] == 0) {
                    sum += fabs(vnew[j]);
                } else {
                    tv += fabs(vnew[j]) + (fmax(fabs(e->qlo[j]), fabs(e->qhi[j])) + 1.0) * sum;
                }
                tv += e->L[j] * sum;
            }
            if (m > e->wmax + 1e-9) v_speed++;
            // 끝 속도 한계
            if (tv > e->vmax + 1e-9) v_tip++;
        }
        // 설정 속도 갱신
        memcpy(vset, vnew, sizeof vset);
        // 아래는 물리 진행: 서보 10 틱 × RK4 4 단계, 0.25ms 마다 참 상태의 안전 조건 검사
        /* 서보 10 틱 × RK4 4 단계, 참 상태 불변식 */
        {
            // 한 주기의 틱 수
            const int ticks = (int)lround(e->h * TICKS_PER_S);
            // 틱 주기, RK4 걸음
            const double T = 1.0 / TICKS_PER_S, dt = T / SUB;
            // 반복 변수
            int tk, sb;
            // 이번 주기 위반 표시
            int bad_j = 0, bad_w = 0, bad_f = 0;
            // 틱마다
            for (tk = 0; tk < ticks; ++tk) {
                // 토크
                double tau[MAXJ];
                // 서보
                servo(d, &sv, &s, qref, vset, tau);
                // RK4 4 단계
                for (sb = 0; sb < SUB; ++sb) {
                    // 시각
                    const double tt = t + (double)tk * T + (double)sb * dt;
                    // 끝 위치·힘·끝 속도 계산용
                    double pt[3], fc, tipv = 0.0;
                    rk4(d, &s, tau, tt, dt);
                    tip(e, s.q, pt);
                    fc = contact_force(e, pt[2], tt + dt);
                    if (fc > f_c) f_c = fc;
                    if (fc > e->fmax + 1e-9) bad_f = 1;
                    // 작업 공간 (3 좌표)
                    for (j = 0; j < 3; ++j) {
                        if (!(e->wlo[j] - 1e-12 <= pt[j] && pt[j] <= e->whi[j] + 1e-12)) bad_w = 1;
                    }
                    for (j = 0; j < n; ++j) {
                        const double r = qref[j] + vset[j] * ((double)sb + 1.0) * dt;
                        if (!isfinite(s.q[j])) v_fin++;
                        if (s.q[j] < e->qlo[j] - 1e-12 || s.q[j] > e->qhi[j] + 1e-12) bad_j = 1;
                        if (fabs(s.q[j] - r) > eps_c) eps_c = fabs(s.q[j] - r);
                        if (fabs(s.qd[j]) > qd_true_max) qd_true_max = fabs(s.qd[j]);
                    }
                    // 참 끝 속도 (수치 미분: 아주 작은 시간 앞의 끝 위치)
                    {
                        double qn[MAXJ], pn[3];
                        const double hh = 1e-7;
                        for (j = 0; j < n; ++j) qn[j] = s.q[j] + hh * s.qd[j];
                        tip(e, qn, pn);
                        tipv = sqrt((pn[0] - pt[0]) * (pn[0] - pt[0]) + (pn[1] - pt[1]) * (pn[1] - pt[1])
                                    + (pn[2] - pt[2]) * (pn[2] - pt[2])) / hh;
                    }
                    if (tipv > tipv_true_max) tipv_true_max = tipv;
                }
                // 기준 궤적 적분
                for (j = 0; j < n; ++j) qref[j] += vset[j] * T;
            }
            // 위반 세기
            v_joint += bad_j;
            v_work += bad_w;
            v_force += bad_f;
            // 최대 추종 오차
            if (eps_c > eps_max) eps_max = eps_c;
            // 최대 힘
            if (f_c > fmax_seen) fmax_seen = f_c;
        }
        // 기록 파일에 한 줄
        if (lg) {
            fprintf(lg, "%ld,%.6f", k, t);
            for (j = 0; j < n; ++j) fprintf(lg, ",%.17g", s.q[j]);
            for (j = 0; j < n; ++j) fprintf(lg, ",%.17g", s.qd[j]);
            for (j = 0; j < n; ++j) fprintf(lg, ",%.17g", qref[j]);
            for (j = 0; j < n; ++j) fprintf(lg, ",%.17g", vset[j]);
            for (j = 0; j < n; ++j) fprintf(lg, ",%.17g", qa[j]);
            for (j = 0; j < n; ++j) fprintf(lg, ",%.17g", tachm[j]);
            fprintf(lg, ",%.6g,%.6g,%.6g,%.6g,%d,%d,%.1f\n", fm, ft, eps_c, f_c, kind, rej, latus);
        }
    }
    // 끝 패킷 (BYE)
    {
        size_t o = 0;
        o = put_u32(pkt, o, MAG_BYE);
        o = put_u32(pkt, o, (uint32_t)n);
        o = put_u64(pkt, o, (uint64_t)cycles + 1);
        o = sign(pkt, o);
        send(fd, pkt, o, 0);
    }
    // 기록 파일 닫기
    if (lg) fclose(lg);
    // 지연 시간 정렬 (중앙값·99% 계산용)
    qsort(lat, (size_t)nlat, sizeof lat[0], cmpd);
    // 마지막 요약 JSON 한 줄
    {
        double pe[3];
        // 마지막 끝 위치
        tip(e, s.q, pe);
        // 주기 수, 명령·제동·놓침·거부·마감 넘김, 위반들, 최대값들, 지연 통계, 끝 위치
        printf("{\"주기\":%ld,\"명령\":%ld,\"제동신호\":%ld,\"응답없음\":%ld,\"거부\":%ld,\"마감넘김\":%ld,"
               "\"위반\":{\"관절한계\":%ld,\"작업공간\":%ld,\"힘\":%ld,\"관절속도\":%ld,\"끝속도\":%ld,\"가속도\":%ld,\"유한\":%ld},"
               "\"추종오차최대\":%.6g,\"엔코더오차최대\":%.6g,\"힘잡음최대\":%.6g,\"타코편향최대\":%.6g,\"힘최대\":%.6g,"
               "\"참관절속도최대\":%.6g,\"참끝속도최대\":%.6g,\"응답us\":{\"p50\":%.1f,\"p99\":%.1f,\"최대\":%.1f,\"수\":%ld},"
               "\"끝\":[%.5f,%.5f,%.5f]}\n",
               cycles, n_cmd, n_brake, n_miss, n_rej, n_late, v_joint, v_work, v_force, v_speed, v_tip, v_acc, v_fin,
               eps_max, enc_err, fnoise, tach_drift, fmax_seen, qd_true_max, tipv_true_max,
               nlat ? lat[nlat / 2] : -1.0, nlat ? lat[(long)((double)nlat * 0.99)] : -1.0, nlat ? lat[nlat - 1] : -1.0, nlat,
               pe[0], pe[1], pe[2]);
    }
    // 정상 종료
    return 0;
}
