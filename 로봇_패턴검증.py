# [초보 안내] 장치의 서보(관절 하나 제어기)는 어긋남을 끄면 정확히 'x[k+1] = A·x[k]' 꼴의 선형 점화식이다. 이걸 유리수(분수)로 정확히 계산해서
# (1) C 구현이 점화식과 같은지, (2) 특성다항식으로 해가 완전히 설명되는지, (3) 모든 근이 단위원 안(안정)인지 증명하고, (4) 근 표를 출력, (5) 어긋남 원인별 몫을 잰다.
"""로봇_패턴검증 — 장치 서보를 칼럼의 패턴표(상수계수 선형계의 t^k·μ^k 패턴)에 대어 검증 (DB 로봇패턴검증)

칼럼: 상수계수 선형계의 해는 t^k·e^(λt) 패턴으로 완비되고, 구현은 '다항식 ↔ 다항식' 이라 정확한 등식으로,
참 해·전역 상수와는 부등식 구간으로 비교한다. 장치 서보 (관절 하나, 계산 토크 + PD + I, 속도 추정 필터, 1 kHz) 의
닫힌 고리는 어긋남(모델·마찰·양자화)을 끄면 정확히 상수계수 선형 점화식 x[k+1] = A·x[k] 이다.

  1. 구현 ↔ 관계식: 장치(C, 부동소수점)가 낸 오차열 e[k] 를 같은 점화식을 유리수로 돌린 값과 비교 — 반올림 몫 안
  2. 패턴 완비: A 의 특성다항식 p(μ) 을 유리수로 정확히 구하고 (파데예프–르베리에), 유리수 오차열이 Σ p_j·e[k+j] = 0
     을 정확히 (0 으로) 만족함을 확인 — 해는 k^m·μ_i^k 패턴의 합뿐 (케일리–해밀턴)
  3. 안정: 특성다항식의 모든 근이 단위원 안임을 슈어–콘 판정으로 유리수에서 증명 (근을 구하지 않음)
  4. 패턴표: 근 μ_i (그리고 λ_i = ln μ_i / T) 를 설계 극 (s = −220 중근과 적분 극) 과 나란히 적는다
  5. 국소화 (6장 육하원칙의 '왜'): 어긋남을 하나씩 켜서 패턴에서 벗어난 몫을 원인별로 — 모델 5% 어긋남·쿨롱·점성·양자화
"""
# cmath: 복소수 로그
import cmath
# json
import json
# os
import os
# subprocess
import subprocess
# sys
import sys
# Fraction: 정확한 분수 계산
from fractions import Fraction as F

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 장치 도우미
from 로봇 import 장치 as D  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 처음 오차 크기
e0 = 1e-4
# 관절 하나 환경 (글자)
환경 = "0.01,-0.25,500,10,1,0.25,0.05,-0.35,0.7,0.4,0.0005,0.004,8,5,0.5,-2,1"   # 관절 하나 (L = 0.5)


# 장치열(): 장치의 --patterntest 를 돌려 변형별 오차열 e[k] 를 받는다
def 장치열():
    # 실행
    r = subprocess.run([D.빌드(), "--env", 환경, "--q0", "0.3", "--patterntest", repr(e0)], capture_output=True, text=True, timeout=60)
    # {변형 이름: 오차열}
    return {j["변형"]: j["e"] for j in map(json.loads, r.stdout.strip().splitlines())}


# 행렬(): 장치.c 의 서보 한 틱을 유리수로 옮겨 5×5 행렬 A 를 만든다
def 행렬():
    """상태 x = (e, ė, v추정, e앞, ∫) 에서 한 틱: 장치.c servo() 와 rk4 (등가속이라 정확) 를 그대로 유리수로"""
    # 정규식
    import re
    # 장치.c 소스 읽기
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "로봇", "장치", "장치.c"), encoding="utf-8").read()
    # 소스에서 서보 상수 읽기 (분수로)
    상수 = {k: F(float(re.search(rf"#define {k} ([\d.]+)", src).group(1))) for k in ("SERVO_WN", "SERVO_ZETA", "SERVO_ALPHA")}
    # 주기 1ms
    T = F(1.0 / 1000.0)
    # 고유진동수, 감쇠비
    wn, ζ = 상수["SERVO_WN"], 상수["SERVO_ZETA"]
    # 비례·미분·적분 이득
    Kp, Kd, Ki = F(float(wn * wn)), F(float(2 * ζ * wn)), F(float(wn ** 3 / 8))
    # 속도 추정 필터 계수
    a6, a4 = 상수["SERVO_ALPHA"], F(float(1 - 상수["SERVO_ALPHA"]))
    # v' = a6·v + a4·(e − e앞)/T ; e앞' = e ; ∫' = ∫ − e·T ; a = −Kp·e − Kd·v' + Ki·∫' ; e' = e + T·ė + T²/2·a ; ė' = ė + T·a
    # 한틱(x): 상태 하나를 한 틱 진행 (모두 분수 계산)
    def 한틱(x):
        # 상태: 오차, 오차 속도, 속도 추정, 앞 오차, 적분
        e, ed, v, ep, ii = x
        # 속도 추정
        v2 = a6 * v + a4 * (e - ep) / T
        # 적분
        ii2 = ii - e * T
        # 가속도
        a = -Kp * e - Kd * v2 + Ki * ii2
        # 새 상태
        return (e + T * ed + T * T / 2 * a, ed + T * a, v2, e, ii2)
    # 행렬 열 모으기
    A = []
    # 단위벡터마다
    for k in range(5):
        # k 번째만 1
        단위 = tuple(F(1 if i == k else 0) for i in range(5))
        # 그 상
        A.append(한틱(단위))
    # 전치해서 행렬로
    A = [[A[c][r] for c in range(5)] for r in range(5)]          # 열 = 단위벡터의 상
    # 행렬과 한틱 함수
    return A, 한틱


# 특성다항식(A): 파데예프–르베리에 방법으로 계수를 정확히 구한다
def 특성다항식(A):
    """파데예프–르베리에: p(μ) = μ^n + c_(n−1) μ^(n−1) + … + c_0 (유리수 정확)"""
    # 크기
    n = len(A)
    # 단위행렬
    I = [[F(int(i == j)) for j in range(n)] for i in range(n)]
    # 보조 행렬
    M = [[F(0)] * n for _ in range(n)]
    # 계수
    c = [F(0)] * (n + 1)
    # 최고차 계수 1
    c[n] = F(1)
    # k = 1..n
    for k in range(1, n + 1):
        # A·M
        AM = [[sum(A[i][t] * M[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        # M 갱신
        M = [[AM[i][j] + c[n - k + 1] * I[i][j] for j in range(n)] for i in range(n)]
        # 다시 A·M
        AM = [[sum(A[i][t] * M[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        # 대각합으로 계수
        c[n - k] = -sum(AM[i][i] for i in range(n)) / k
    # c[j] = μ^j 의 계수
    return c                                                     # c[j] 는 μ^j 의 계수


# 쥬리(c): 근을 구하지 않고 모든 근이 단위원 안인지 판정 (슈어–콘 재귀)
def 쥬리(c):
    """모든 근이 |μ| < 1 인가 — 슈어–콘 재귀 (유리수 정확, 근을 구하지 않음).
    p(z) = Σ a_k z^k (차수 n): |a_0| < |a_n| 이고 q(z) = (a_n·p(z) − a_0·z^n·p(1/z)) / z 의 근이 모두 단위원 안이면 참.
    q_k = a_n·a_(k+1) − a_0·a_(n−1−k)"""
    # 계수 복사
    a = list(c)
    # 차수가 0 이 될 때까지
    while len(a) > 1:
        # 현재 차수
        n = len(a) - 1
        # 조건 실패면
        if not abs(a[0]) < abs(a[n]):
            # 안정 아님
            return False
        # 한 차수 낮은 다항식
        a = [a[n] * a[k + 1] - a[0] * a[n - 1 - k] for k in range(n)]
    # 끝까지 통과면 안정
    return True


# 근(c): 근의 근삿값 (보고용) — 듀란드–케르너 반복
def 근(c):
    """수치 근 (보고용 패턴표) — 듀란드–케르너"""
    # 차수
    n = len(c) - 1
    # 복소 계수
    cc = [complex(x) for x in c]
    # 시작 추정
    z = [complex(0.4, 0.9) ** k for k in range(n)]
    # 2000 번 반복
    for _ in range(2000):
        # 새 추정
        새 = []
        # 근마다
        for i in range(n):
            # p(z_i)
            p = sum(cc[j] * z[i] ** j for j in range(n + 1))
            # 다른 근과의 차의 곱
            q = 1
            for j in range(n):
                if j != i:
                    q *= z[i] - z[j]
            # 갱신
            새.append(z[i] - p / q)
        # 교체
        z = 새
    # 크기 순 정렬
    return sorted(z, key=lambda x: (abs(x), x.imag))


# main
def main():
    # 장치 오차열
    열 = 장치열()
    # 행렬과 한틱
    A, 한틱 = 행렬()
    # 1. 구현 ↔ 관계식: 유리수 점화식 (장치의 첫 틱: 속도 추정 0, e앞 = e)
    # 같은 시작에서 분수로 점화식 돌리기
    x0 = (F(열["이상"][0]), F(0), F(0), F(열["이상"][0]), F(0))
    # 분수 오차열
    유리 = [x0[0]]
    # 상태
    x = x0
    # 장치 열 길이만큼
    for _ in range(len(열["이상"]) - 1):
        # 한 틱
        x = 한틱(x)
        # 오차 기록
        유리.append(x[0])
    # 장치(실수) vs 분수의 최대 차
    차 = max(abs(float(F(a) - b)) for a, b in zip(열["이상"], 유리))
    # 1e−15 이하면 같다
    구현ok = 차 <= 1e-15
    # 2. 패턴 완비: Σ c_j e[k+j] = 0 (정확)
    # 특성다항식
    c = 특성다항식(A)
    # 점화식 잔차 (분수 계산이라 정확히 0 이어야)
    잔차 = max(abs(sum(c[j] * 유리[k + j] for j in range(6))) for k in range(len(유리) - 6))
    # 0 이면 완비
    완비ok = 잔차 == 0
    # 장치 열로 잰 잔차 (참고)
    잔차장치 = max(abs(sum(float(c[j]) * 열["이상"][k + j] for j in range(6))) for k in range(len(유리) - 6))
    # 3. 안정 (유리수 슈어–콘)
    # 안정 판정
    안정 = 쥬리(c)
    # 쥬리 판정 자체의 확인: 근이 밖에 있는 다항식은 거짓
    # 판정기 자체 확인: 알려진 예 (근 2 → 불안정, 근 1/2 → 안정, 근 ±i → 불안정)
    안정 = 안정 and not 쥬리([F(-2), F(1)]) and 쥬리([F(-1, 2), F(1)]) and not 쥬리([F(1), F(0), F(1)])
    # 4. 패턴표
    # 근들
    μ = 근(c)
    # 주기
    T = 1e-3
    # 연속시간 극 λ = ln μ / T
    λ = [cmath.log(z) / T if abs(z) > 1e-300 else None for z in μ]
    # 5. 국소화: 원인별 이탈
    # 이상 열
    이상 = 열["이상"]
    # 원인별 이상에서 벗어난 최대 몫
    몫 = {k: max(abs(a - b) for a, b in zip(v, 이상)) for k, v in 열.items() if k != "이상"}
    # 결과 출력
    print(f"[{'증명' if 구현ok else '실패'}] 구현 ↔ 관계식: 장치(C) 오차열과 유리수 점화식의 최대 차 {차:.1e} (e0 = {e0}, 160 틱)")
    print(f"[{'증명' if 완비ok else '실패'}] 패턴 완비: 특성다항식 μ⁵ + … 의 점화식 Σ c_j·e[k+j] 가 유리수 열에서 정확히 0 "
          f"(장치 열에서 {잔차장치:.1e})")
    # 가장 약한 감쇠비
    감쇠 = min((-l.real / abs(l)) for l in λ if l is not None and abs(l) > 0)
    print(f"[{'증명' if 안정 else '실패'}] 안정: 슈어–콘 판정 (유리수) — 모든 근 |μ| < 1")
    print(f"[{'통과' if 감쇠 >= 0.7 else '실패'}] 패턴표 감쇠: 가장 약한 감쇠비 {감쇠:.2f} (기준 0.7 — 출렁이는 서보는 추종오차 E 를 키운다)")
    print("     패턴표: " + " · ".join(f"μ={z.real:.5f}{z.imag:+.5f}i (λ={l.real:.1f}{l.imag:+.1f}i)" if l is not None else "μ=0"
                              for z, l in zip(μ, λ)) + " — 설계 극 (계산 토크 PD + 적분) 과 비교")
    print("     국소화 (원인별, 이상 패턴에서 벗어난 최대 몫 / e0): " + " · ".join(f"{k} {v / e0:.2%}" for k, v in 몫.items()))
    # 모두 통과면
    ok = 구현ok and 완비ok and 안정 and 감쇠 >= 0.7
    # DB 저장
    저장소.기록("로봇패턴검증", [("요약", {"통과": ok, "구현차": 차, "완비잔차": float(잔차), "장치잔차": 잔차장치, "안정": 안정,
                                     "근": [[z.real, z.imag] for z in μ], "최소감쇠비": 감쇠, "원인별몫": {k: v / e0 for k, v in 몫.items()}})])
    # 출력
    print(f"패턴 검증: {'통과' if ok else '실패'}")
    # 결과
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
