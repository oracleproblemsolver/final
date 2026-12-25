// [초보 안내] 모터 드라이브(또는 그 앞의 마이크로컨트롤러)에 올릴 '장치 쪽 안전 규칙' 의 머리 파일.
// 장비와 무관한 규칙만 담고, 장비마다 다른 부분(시계·통신·속도 지령·STO·와치독)은 아래 HAL(하드웨어 추상화 계층) 함수 묶음으로 받는다.
// 실제 장비에 올릴 때 새로 짤 것은 이 HAL 함수 다섯 개(드라이브 SDK·레지스터를 부르는 얇은 층)뿐이다.
#ifndef FW_WATCH_RULE_H
#define FW_WATCH_RULE_H

// 정수 타입
#include <stddef.h>
#include <stdint.h>

// 관절 수 상한
#define FW_MAXJ 8
// HMAC 열쇠 길이
#define FW_KEYLEN 32
// 명령 패킷 표시 'S2CM' (장치.c 와 같은 형식)
#define FW_MAG_CMD 0x4D433253u

// 설정 (조합 때 한 번 정하고 바꾸지 않는다)
typedef struct {
    // 관절 수
    int n;
    // 제어 주기 h [s], 최대 가속 [rad/s²], 제동 가속 [rad/s²]
    double h, amax, ab;
    // 링크 열쇠 (감시기와 공유)
    uint8_t key[FW_KEYLEN];
    // 명령이 이만큼 연속으로 오지 않고 속도가 0 이 되면 STO(안전 토크 차단)를 건다 [주기 수]
    uint32_t sto_after;
} fw_cfg;

// 상태 (매 주기 바뀐다)
typedef struct {
    // 지금 드라이브 설정 속도
    double vset[FW_MAXJ];
    // 기다리는 명령 순번 (상태 패킷을 보낼 때 정한다)
    uint64_t want_seq;
    // 마지막으로 받아들인 명령 순번 (상태 패킷에 실어 보고)
    uint64_t applied_seq;
    // 연속으로 명령을 못 받은 주기 수
    uint32_t miss;
    // STO 가 걸렸는가 (걸리면 사람이 풀 때까지 유지 — 래치)
    int sto;
} fw_state;

// 한 주기의 결과
typedef enum {
    FW_APPLIED = 0,     // 속도 명령을 따름
    FW_BRAKE_SIGNAL,    // 제동 신호를 받아 비례 제동
    FW_REJECT,          // 가속도 한계 밖 명령 → 거부하고 비례 제동
    FW_MISS,            // 맞는 패킷 없음(끊김·위조·재생·순번 틀림) → 비례 제동
    FW_STO              // STO 가 걸려 있음 (속도 0, 토크 차단)
} fw_event;

// HAL: 장비마다 새로 짤 얇은 층 (ctx 는 장비 쪽이 쓰는 자리)
typedef struct {
    void *ctx;
    // 받은 패킷 하나를 buf 에 (없으면 0 을 돌려준다). 기다리지 않는다
    size_t (*recv)(void *ctx, uint8_t *buf, size_t cap);
    // 관절 속도 지령
    void (*set_velocity)(void *ctx, const double *v, int n);
    // STO 걸기 (1) — 하드웨어 안전 토크 차단 회로
    void (*sto)(void *ctx, int on);
    // 와치독 걷어차기 — 한 주기를 끝까지 마쳤을 때만 부른다 (코드가 멈추면 하드웨어 와치독이 STO 를 건다)
    void (*wdt_kick)(void *ctx);
} fw_hal;

// 초기화: 속도 0, 순번 0, STO 풀림
void fw_init(fw_state *st);
// 상태 패킷을 보낼 때 그 순번을 기다리게 한다
void fw_expect(fw_state *st, uint64_t seq);
// 규칙 한 주기 (pkt 가 NULL 이면 이번 주기에 받은 것 없음). 새 설정 속도는 st->vset
fw_event fw_step(const fw_cfg *cfg, fw_state *st, const uint8_t *pkt, size_t len);
// STO 풀기 (사람이 확인한 뒤에만 — 속도 0 에서 시작)
void fw_release(fw_state *st, int n);
// 장비 루프 한 번: 받기 → 규칙 → 지령 → STO → 와치독
fw_event fw_loop_once(const fw_hal *hal, const fw_cfg *cfg, fw_state *st);

#endif
