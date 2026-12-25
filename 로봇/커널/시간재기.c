// [초보 안내] 시험용 C 프로그램 — 안전커널을 많은 입력으로 돌려 최악 실행 시간·반복 횟수를 재고, 코드 커버리지(gcov)를 얻는다. 제품 코드는 아니다.
/* 시간재기 — 안전커널의 최악 실행 시간·반복 수 계측과 gcov 커버리지용 시험 구동기 (제품 코드 아님)
 * 입력: 표준입력의 줄 "env18 q2 c2 delta" (Python 이 만든 시험 벡터). 출력: 줄마다 결과 5개(16진 비트), 끝에 통계 */
// SK_COUNT 를 정의하면 안전커널.c 의 계측 코드가 켜진다
#define SK_COUNT 1
// 안전커널.c 를 통째로 끌어와 함께 컴파일한다
#include "안전커널.c"
// stdio.h: scanf·printf (입력·출력)
#include <stdio.h>
// time.h: clock_gettime (시간 재기)
#include <time.h>

// ns_now: 지금 시각을 나노초로
static double ns_now(void)
{
    // 시각 구조체
    struct timespec t;
    // 단조 시계 읽기 (시스템 시간이 바뀌어도 거꾸로 가지 않는 시계)
    (void)clock_gettime(CLOCK_MONOTONIC, &t);
    // 초 × 10^9 + 나노초
    return (double)t.tv_sec * 1e9 + (double)t.tv_nsec;
}

// main: 프로그램 시작점
int main(void)
{
    // 환경 값 18 개
    double env[SK_NENV];
    // 관절각
    double q[SK_NJOINT];
    // 명령
    double c[SK_NJOINT];
    // δ
    double d;
    // 결과 5 개
    double out[SK_NSCALE];
    // 처리한 입력 수
    unsigned long n = 0UL;
    // 상자 계산 최대 횟수
    unsigned long max_box = 0UL;
    // 관절 술어 최대 횟수
    unsigned long max_joint = 0UL;
    // 최대 시간
    double max_ns = 0.0;
    // 시간 합
    double sum_ns = 0.0;
    // 입력이 끝날 때까지 무한 반복
    for (;;) {
        // 반복 변수
        int i;
        // 읽은 숫자 개수
        int k = 0;
        // 환경 18 개 읽기
        for (i = 0; i < SK_NENV; ++i) {
            k += scanf("%lf", &env[i]);
        }
        // 관절각 2·명령 2·δ 읽기
        k += scanf("%lf %lf %lf %lf %lf", &q[0], &q[1], &c[0], &c[1], &d);
        // 다 못 읽었으면 (입력 끝)
        if (k != SK_NENV + 5) {
            // 반복 끝
            break;
        }
        // 한 입력 처리
        {
            // 반복 변수
            int rep;
            // 가장 짧은 시간 (처음엔 아주 큰 값)
            double best = 1e300;
            // 결과 코드
            int r = 0;
            // 같은 입력을 3 번 돌려 가장 짧은 시간을 쓴다 (다른 프로그램 때문에 생기는 잡음을 줄이려고)
            for (rep = 0; rep < 3; ++rep) {               /* 같은 입력 3번 중 최소 = 선점·캐시 잡음을 줄인 그 입력의 시간 */
                double t0;
                double t1;
                // 계측 초기화
                sk_n_box = 0UL;
                sk_n_joint = 0UL;
                // 시작 시각
                t0 = ns_now();
                // 계산
                r = sk_base_scales(env, q, c, d, out);
                // 끝 시각
                t1 = ns_now();
                // 더 짧으면
                if (t1 - t0 < best) {
                    // 기록
                    best = t1 - t0;
                }
            }
            // 최대 반복 횟수 갱신
            if (sk_n_box > max_box) { max_box = sk_n_box; }
            if (sk_n_joint > max_joint) { max_joint = sk_n_joint; }
            // 최대 시간 갱신
            if (best > max_ns) { max_ns = best; }
            // 시간 합
            sum_ns += best;
            // 결과를 16진 비트(%a)로 출력 — 파이썬과 비트 단위로 비교하려고
            printf("%d %a %a %a %a %a\n", r, out[0], out[1], out[2], out[3], out[4]);
        }
        // 입력 수 +1
        ++n;
    }
    // 통계를 오류 출력으로
    fprintf(stderr, "통계 %lu %lu %lu %.1f %.1f\n", n, max_box, max_joint, max_ns, (n > 0UL) ? sum_ns / (double)n : 0.0);
    // 정상 종료
    return 0;
}
