// [초보 안내] sha256.h 가 맞는지 시험하는 작은 C 프로그램. 표준 시험 값들의 결과를 16진수로 출력하면, 파이썬(hashlib·hmac)이 같은 값을 계산해 비교한다.
/* sha시험.c — sha256.h 의 시험 출력 (FIPS 180-4 "abc", 긴 입력, RFC 4231 시험 1·2). Python hashlib/hmac 과 비교 */
// printf
#include <stdio.h>
// memset
#include <string.h>

// SHA-256·HMAC 구현
#include "sha256.h"

// hexout: 32 바이트를 16진수 한 줄로 출력
static void hexout(const uint8_t *d)
{
    int i;
    for (i = 0; i < 32; ++i) {
        printf("%02x", d[i]);
    }
    printf("\n");
}

// main
int main(void)
{
    // 결과
    uint8_t out[32];
    // 열쇠
    uint8_t key[20];
    // 긴 입력
    uint8_t big[1000];
    // 상태
    sha256_ctx c;
    // 반복 변수
    int i;
    // "abc" 의 SHA-256 (표준 시험)
    sha256_init(&c);
    sha256_update(&c, (const uint8_t *)"abc", 3);
    sha256_final(&c, out);
    hexout(out);
    // 1000 바이트 입력 만들기
    for (i = 0; i < 1000; ++i) {
        big[i] = (uint8_t)(i * 7 + 3);
    }
    // 그 SHA-256
    sha256_init(&c);
    sha256_update(&c, big, 1000);
    sha256_final(&c, out);
    hexout(out);
    // RFC 4231 시험 1: 열쇠 0x0b × 20, 메시지 "Hi There"
    memset(key, 0x0b, sizeof key);
    hmac_sha256(key, 20, (const uint8_t *)"Hi There", 8, out);
    hexout(out);
    // RFC 4231 시험 2: 열쇠 "Jefe"
    hmac_sha256((const uint8_t *)"Jefe", 4, (const uint8_t *)"what do ya want for nothing?", 28, out);
    hexout(out);
    // 긴 열쇠(131 바이트 > 64)로 HMAC
    hmac_sha256(big, 131, big + 200, 500, out);
    hexout(out);
    // 정상 종료
    return 0;
}
