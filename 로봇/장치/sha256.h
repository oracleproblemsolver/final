// 출처: [S41] SHA-256 (NIST FIPS 180-4), [S40] HMAC (RFC 2104), 시험 벡터 RFC 4231 — 출처.md
// [초보 안내] SHA-256 해시와 HMAC-SHA256 서명을 C 로 직접 구현한 헤더. 장치 시뮬레이터가 패킷에 꼬리표(서명)를 붙일 때 쓴다.
// SHA-256: 아무 길이의 데이터를 32 바이트 '지문' 으로 줄이는 함수. 한 비트만 바뀌어도 지문이 완전히 달라진다.
// HMAC: 비밀 열쇠를 섞은 SHA-256 — 열쇠를 모르면 올바른 꼬리표를 만들 수 없다.
/*
 * sha256.h — SHA-256 (FIPS 180-4) 와 HMAC-SHA256 (RFC 2104). 장치 시뮬레이터가 패킷에 붙이는 인증 꼬리표.
 * 동적 메모리 없음. 시험: FIPS "abc", RFC 4231 시험 1·2 (로봇_장치_특성.py 가 hashlib/hmac 과 비교).
 */
// 이 헤더를 두 번 포함해도 한 번만 처리되게 하는 장치 (include guard)
#ifndef SHA256_H
#define SHA256_H
// size_t
#include <stddef.h>
// uint32_t 등
#include <stdint.h>
// memcpy, memset
#include <string.h>

// sha256_ctx: 계산 중간 상태 (해시 값 8 개, 64 바이트 버퍼, 지금까지 길이, 버퍼에 찬 양)
typedef struct {
    uint32_t h[8];
    uint8_t buf[64];
    uint64_t len;
    size_t used;
} sha256_ctx;

// SHA256_K: 표준에 정해진 64 개 상수 (소수의 세제곱근 소수부)
static const uint32_t SHA256_K[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};

// sha256_rotr: 32 비트 값을 오른쪽으로 n 비트 회전
static uint32_t sha256_rotr(uint32_t x, unsigned n) { return (x >> n) | (x << (32u - n)); }

// sha256_block: 64 바이트 블록 하나를 처리해 해시 상태를 갱신 (표준의 압축 함수)
static void sha256_block(sha256_ctx *c, const uint8_t *p)
{
    // 메시지 일정 w[0..63]
    uint32_t w[64];
    // 작업 변수
    uint32_t a, b, cc, d, e, f, g, h;
    // 반복 변수
    int i;
    // 처음 16 개는 블록의 바이트를 큰 끝(big-endian) 32 비트로
    for (i = 0; i < 16; ++i) {
        w[i] = ((uint32_t)p[4 * i] << 24) | ((uint32_t)p[4 * i + 1] << 16) | ((uint32_t)p[4 * i + 2] << 8)
               | (uint32_t)p[4 * i + 3];
    }
    // 나머지 48 개는 앞 값들을 섞어서 만든다
    for (i = 16; i < 64; ++i) {
        const uint32_t s0 = sha256_rotr(w[i - 15], 7) ^ sha256_rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
        const uint32_t s1 = sha256_rotr(w[i - 2], 17) ^ sha256_rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    // 작업 변수를 지금 상태로
    a = c->h[0]; b = c->h[1]; cc = c->h[2]; d = c->h[3]; e = c->h[4]; f = c->h[5]; g = c->h[6]; h = c->h[7];
    // 64 라운드
    for (i = 0; i < 64; ++i) {
        // Σ1(e)
        const uint32_t S1 = sha256_rotr(e, 6) ^ sha256_rotr(e, 11) ^ sha256_rotr(e, 25);
        // Ch(e, f, g): e 가 1 인 비트는 f, 0 인 비트는 g
        const uint32_t ch = (e & f) ^ (~e & g);
        // t1
        const uint32_t t1 = h + S1 + ch + SHA256_K[i] + w[i];
        // Σ0(a)
        const uint32_t S0 = sha256_rotr(a, 2) ^ sha256_rotr(a, 13) ^ sha256_rotr(a, 22);
        // Maj(a, b, c): 셋 중 다수결
        const uint32_t mj = (a & b) ^ (a & cc) ^ (b & cc);
        // t2
        const uint32_t t2 = S0 + mj;
        // 변수들을 한 칸씩 밀기
        h = g; g = f; f = e; e = d + t1; d = cc; cc = b; b = a; a = t1 + t2;
    }
    // 상태에 더하기
    c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d; c->h[4] += e; c->h[5] += f; c->h[6] += g; c->h[7] += h;
}

// sha256_init: 초기 상태 (표준 초기값 — 소수의 제곱근 소수부)
static void sha256_init(sha256_ctx *c)
{
    // 초기 해시 값 8 개
    static const uint32_t H0[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
                                   0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};
    // 복사
    memcpy(c->h, H0, sizeof H0);
    // 길이 0
    c->len = 0;
    // 버퍼 비움
    c->used = 0;
}

// sha256_update: 데이터를 더 넣는다 (64 바이트가 찰 때마다 블록 처리)
static void sha256_update(sha256_ctx *c, const uint8_t *p, size_t n)
{
    // 전체 길이
    c->len += (uint64_t)n;
    // 남은 데이터가 있는 동안
    while (n > 0) {
        // 버퍼 남은 자리
        size_t k = 64 - c->used;
        // 넣을 양
        if (k > n) {
            k = n;
        }
        // 버퍼에 복사
        memcpy(c->buf + c->used, p, k);
        // 찬 양
        c->used += k;
        // 입력 포인터 이동
        p += k;
        // 남은 양
        n -= k;
        // 버퍼가 차면
        if (c->used == 64) {
            // 블록 처리
            sha256_block(c, c->buf);
            // 비우기
            c->used = 0;
        }
    }
}

// sha256_final: 끝맺기 — 0x80 하나, 0 들, 길이(비트)를 붙여 마지막 블록을 처리하고 32 바이트 결과를 낸다
static void sha256_final(sha256_ctx *c, uint8_t out[32])
{
    // 전체 길이(비트)
    const uint64_t bits = c->len * 8u;
    // 덧붙임 시작 바이트
    uint8_t pad = 0x80;
    // 0 바이트
    uint8_t z = 0;
    // 길이 8 바이트
    uint8_t lb[8];
    // 반복 변수
    int i;
    // 0x80 붙이기
    sha256_update(c, &pad, 1);
    // 56 바이트 자리까지 0 채우기
    while (c->used != 56) {
        sha256_update(c, &z, 1);
    }
    // 길이를 큰 끝으로
    for (i = 0; i < 8; ++i) {
        lb[i] = (uint8_t)(bits >> (56 - 8 * i));
    }
    // 길이 붙이기 (마지막 블록 처리됨)
    sha256_update(c, lb, 8);
    // 상태를 바이트로 출력
    for (i = 0; i < 8; ++i) {
        out[4 * i] = (uint8_t)(c->h[i] >> 24);
        out[4 * i + 1] = (uint8_t)(c->h[i] >> 16);
        out[4 * i + 2] = (uint8_t)(c->h[i] >> 8);
        out[4 * i + 3] = (uint8_t)c->h[i];
    }
}

// hmac_sha256: HMAC = SHA256((열쇠 ⊕ opad) ‖ SHA256((열쇠 ⊕ ipad) ‖ 메시지))
static inline void hmac_sha256(const uint8_t *key, size_t kn, const uint8_t *msg, size_t mn, uint8_t out[32])
{
    // 64 바이트로 맞춘 열쇠
    uint8_t k0[64];
    // 안쪽 패드
    uint8_t ipad[64];
    // 바깥 패드
    uint8_t opad[64];
    // 안쪽 해시
    uint8_t inner[32];
    // 상태
    sha256_ctx c;
    // 반복 변수
    int i;
    // 0 으로
    memset(k0, 0, sizeof k0);
    // 열쇠가 64 바이트보다 길면
    if (kn > 64) {
        // 해시로 줄인다
        sha256_init(&c);
        sha256_update(&c, key, kn);
        sha256_final(&c, k0);
    // 짧으면
    } else {
        // 그대로 복사 (나머지는 0)
        memcpy(k0, key, kn);
    }
    // 패드 만들기
    for (i = 0; i < 64; ++i) {
        // 0x36 과 XOR
        ipad[i] = (uint8_t)(k0[i] ^ 0x36u);
        // 0x5c 와 XOR
        opad[i] = (uint8_t)(k0[i] ^ 0x5cu);
    }
    // 안쪽 해시: ipad ‖ 메시지
    sha256_init(&c);
    sha256_update(&c, ipad, 64);
    sha256_update(&c, msg, mn);
    sha256_final(&c, inner);
    // 바깥 해시: opad ‖ 안쪽 해시
    sha256_init(&c);
    sha256_update(&c, opad, 64);
    sha256_update(&c, inner, 32);
    sha256_final(&c, out);
}

// hmac_equal: 두 꼬리표가 같은가 — 처음 다른 곳에서 멈추지 않고 끝까지 비교해 시간으로 정보가 새지 않게 (상수 시간)
/* 꼬리표 비교는 상수 시간 */
static inline int hmac_equal(const uint8_t *a, const uint8_t *b)
{
    // 다른 비트 누적
    unsigned d = 0;
    int i;
    // 32 바이트 모두
    for (i = 0; i < 32; ++i) {
        // XOR 해서 OR
        d |= (unsigned)(a[i] ^ b[i]);
    }
    // 모두 같으면 1
    return d == 0;
}
// include guard 끝
#endif
