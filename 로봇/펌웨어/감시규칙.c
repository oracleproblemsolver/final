// 출처: [S11] STO·와치독 (IEC 61800-5-2), [S40] HMAC 패킷 인증 — 출처.md
// [초보 안내] 장치 쪽 안전 규칙 (펌웨어용, 장비 무관). 시뮬레이터 장치.c 와 파이썬 안전틀2.장치적용 과 같은 규칙을
// 마이크로컨트롤러에 그대로 올릴 수 있게 따로 떼어 냈다: 동적 메모리·재귀·전역 가변 상태 없음, 반복은 관절 수(≤ 8) 만큼.
//   맞는 속도 명령(HMAC·표시·관절 수·순번·유한 값)이 가속도 한계 안이면 따르고, 그 밖(제동 신호·한계 밖·못 받음)은 비례 제동.
//   명령을 sto_after 주기 연속 못 받고 속도가 0 이 되면 STO 를 걸고 사람이 풀 때까지 유지한다.
//   와치독은 한 주기를 끝까지 마쳤을 때만 걷어찬다 — 코드가 멈추면 하드웨어 와치독이 STO 를 건다.
// 머리 파일
#include "감시규칙.h"
// HMAC-SHA256 (장치 시뮬레이터와 같은 구현)
#include "sha256.h"
// fabs·isfinite
#include <math.h>
// size_t
#include <stddef.h>
// 고정 폭 정수
#include <stdint.h>

// 명령 패킷 머리 길이: 표시 4 + 관절 수 4 + 순번 8 + 종류 4
#define FW_HEAD 20
// 속도 하나의 바이트 수
#define FW_F64 8
// 꼬리표 길이
#define FW_TAG 32
// 머리 안의 자리: 관절 수 4, 순번 8, 종류 16
#define FW_AT_N 4
#define FW_AT_SEQ 8
#define FW_AT_KIND 16
// 바이트 하나의 비트 수
#define FW_BYTE 8u
// 가속도 비교 여유 (안전틀2.장치적용 과 같은 값)
static const double FW_REL = 1e-12;
static const double FW_ABS = 1e-15;

// fw_init: 속도 0, 순번 0, STO 풀림
void fw_init(fw_state *st)
{
    int j;
    for (j = 0; j < FW_MAXJ; ++j) {
        st->vset[j] = 0.0;
    }
    st->want_seq = 0;
    st->applied_seq = 0;
    st->miss = 0;
    st->sto = 0;
}

// fw_expect: 상태 패킷을 보낼 때 그 순번의 명령을 기다린다
void fw_expect(fw_state *st, uint64_t seq)
{
    st->want_seq = seq;
}

// 작은 끝(little-endian) 바이트에서 정수 읽기 — memcpy 없이, 장비의 바이트 순서와 무관하게
static uint64_t fw_le(const uint8_t *p, int nbytes)
{
    uint64_t x = 0;
    int i;
    for (i = nbytes - 1; i >= 0; --i) {
        x = (x << FW_BYTE) | (uint64_t)p[i];
    }
    return x;
}

// 작은 끝 바이트 8 개를 double 로 (같은 비트 — 공용체로 바꿔 읽는다)
static double fw_f64(const uint8_t *p)
{
    union {
        uint64_t u;
        double d;
    } b;
    b.u = fw_le(p, FW_F64);
    return b.d;
}

// fw_brake: 비례 제동 (모델2.제동속도 · 장치.c brake 와 같은 식)
static void fw_brake(const fw_cfg *cfg, fw_state *st)
{
    double m = 0.0;
    double k;
    int j;
    // 가장 큰 속도
    for (j = 0; j < cfg->n; ++j) {
        if (fabs(st->vset[j]) > m) {
            m = fabs(st->vset[j]);
        }
    }
    // 한 주기에 멈출 수 있으면 0
    if (m <= cfg->ab * cfg->h) {
        for (j = 0; j < cfg->n; ++j) {
            st->vset[j] = 0.0;
        }
        return;
    }
    // 모든 관절을 같은 비율로
    k = 1.0 - cfg->ab * cfg->h / m;
    for (j = 0; j < cfg->n; ++j) {
        st->vset[j] = st->vset[j] * k;
    }
}

// fw_parse: 명령 패킷 검사 (맞으면 1, 종류·속도를 채운다). 꼬리표 → 표시 → 관절 수 → 순번 → 종류 → 유한 순서
static int fw_parse(const fw_cfg *cfg, const fw_state *st, const uint8_t *pkt, size_t len, uint32_t *kind, double *v)
{
    const size_t body = (size_t)FW_HEAD + (size_t)FW_F64 * (size_t)cfg->n;
    uint8_t tag[FW_TAG];
    uint32_t mag;
    uint32_t nn;
    uint64_t seq;
    int j;
    // 길이
    if (pkt == NULL || len != body + (size_t)FW_TAG) {
        return 0;
    }
    // HMAC 꼬리표 (위조·변조면 버림)
    hmac_sha256(cfg->key, FW_KEYLEN, pkt, body, tag);
    if (!hmac_equal(tag, pkt + body)) {
        return 0;
    }
    // 머리
    mag = (uint32_t)fw_le(pkt, FW_AT_N);
    nn = (uint32_t)fw_le(pkt + FW_AT_N, FW_AT_N);
    seq = fw_le(pkt + FW_AT_SEQ, FW_F64);
    *kind = (uint32_t)fw_le(pkt + FW_AT_KIND, FW_AT_N);
    // 표시·관절 수·순번(재전송된 옛 명령이면 다름)·종류(0 제동, 1 속도)
    if (mag != FW_MAG_CMD || nn != (uint32_t)cfg->n || seq != st->want_seq || *kind > 1u) {
        return 0;
    }
    // 속도들 (무한·nan 이면 버림)
    for (j = 0; j < cfg->n; ++j) {
        v[j] = fw_f64(pkt + FW_HEAD + (size_t)FW_F64 * (size_t)j);
        if (!isfinite(v[j])) {
            return 0;
        }
    }
    return 1;
}

// fw_step: 규칙 한 주기
fw_event fw_step(const fw_cfg *cfg, fw_state *st, const uint8_t *pkt, size_t len)
{
    double v[FW_MAXJ];
    uint32_t kind = 0;
    int j;
    int ok;
    // 설정이 이상하면 (관절 수 범위 밖) 멈춤 쪽으로
    if (cfg->n < 1 || cfg->n > FW_MAXJ) {
        st->sto = 1;
        return FW_STO;
    }
    // STO 가 걸려 있으면 속도 0 유지
    if (st->sto != 0) {
        for (j = 0; j < FW_MAXJ; ++j) {
            st->vset[j] = 0.0;
        }
        return FW_STO;
    }
    // 맞는 패킷이 없으면 비례 제동, 못 받은 주기 수를 센다
    if (fw_parse(cfg, st, pkt, len, &kind, v) == 0) {
        fw_brake(cfg, st);
        if (st->miss < UINT32_MAX) {
            st->miss = st->miss + 1u;
        }
        // 오래 못 받았고 이미 멈췄으면 STO (래치)
        if (st->miss >= cfg->sto_after) {
            ok = 1;
            for (j = 0; j < cfg->n; ++j) {
                if (st->vset[j] != 0.0) {
                    ok = 0;
                }
            }
            if (ok != 0) {
                st->sto = 1;
                return FW_STO;
            }
        }
        return FW_MISS;
    }
    // 맞는 패킷을 받았다
    st->miss = 0;
    // 제동 신호
    if (kind == 0u) {
        fw_brake(cfg, st);
        return FW_BRAKE_SIGNAL;
    }
    // 속도 명령: 관절마다 가속도 한계 안인가 (안전틀2.장치적용 과 같은 비교)
    ok = 1;
    for (j = 0; j < cfg->n; ++j) {
        if (!(fabs(v[j] - st->vset[j]) <= cfg->amax * cfg->h * (1 + FW_REL) + FW_ABS)) {
            ok = 0;
        }
    }
    // 한계 밖이면 거부하고 비례 제동
    if (ok == 0) {
        fw_brake(cfg, st);
        return FW_REJECT;
    }
    // 따른다 (적용 순번 기록)
    for (j = 0; j < cfg->n; ++j) {
        st->vset[j] = v[j];
    }
    st->applied_seq = st->want_seq;
    return FW_APPLIED;
}

// fw_release: STO 풀기 (사람이 확인한 뒤) — 속도 0 에서 다시 시작
void fw_release(fw_state *st, int n)
{
    int j;
    (void)n;
    for (j = 0; j < FW_MAXJ; ++j) {
        st->vset[j] = 0.0;
    }
    st->miss = 0;
    st->sto = 0;
}

// fw_loop_once: 장비 루프 한 번 (받기 → 규칙 → 지령 → STO → 와치독)
fw_event fw_loop_once(const fw_hal *hal, const fw_cfg *cfg, fw_state *st)
{
    uint8_t buf[FW_HEAD + FW_F64 * FW_MAXJ + FW_TAG + 1];
    const size_t got = hal->recv(hal->ctx, buf, sizeof buf);
    const fw_event ev = fw_step(cfg, st, (got > 0u) ? buf : NULL, got);
    // 지령 (STO 면 0)
    hal->set_velocity(hal->ctx, st->vset, cfg->n);
    // STO 회로
    hal->sto(hal->ctx, st->sto);
    // 끝까지 마쳤을 때만 와치독
    hal->wdt_kick(hal->ctx);
    return ev;
}
