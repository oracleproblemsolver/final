# [초보 안내] Rust 로 옮긴 감시기의 '결정' 계산이 파이썬 원본(명세)과 같은지 무작위 입력 3000 개로 비교한다. 속도 차 1e−12 이하, 가능표는 똑같아야 한다.
# --황금 으로 실행하면 Rust 단위 시험이 쓰는 '황금 파일'(입력과 기대값)을 다시 만든다.
"""로봇_실시간_궤적비교 — Rust 감시기의 판정(모델2 포팅)이 파이썬 명세와 같은지 무작위 입력으로 비교

같은 입력 (환경, 관절각, 실행 속도, 명령, 여유, 금지원) 에 대해
  · 파이썬 M.결정 (s, v, 가능표, 인증) 과
  · Rust rt_monitor trace 의 결과 (libm 삼각함수 = Python math 와 같은 libm)
를 비교한다. 허용 오차 1e-12 (속도·s), 가능표는 정확히 같아야 한다.
"""
# math
import math
# os
import os
# random
import random
# subprocess
import subprocess
# sys
import sys

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 2계 모델 (명세)
from 로봇.고차 import 모델2 as M  # noqa: E402
# 환경을 숫자 배열로
from 로봇.커널.커널2 import 환경배열  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# Rust 감시기 경로
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")


# 입력들(개수, 씨앗): 비교할 무작위 입력을 하나씩 만들어 낸다 (yield)
def 입력들(개수, 씨앗=20261211):
    # 난수
    rng = random.Random(씨앗)
    # 개수만큼
    for i in range(개수):
        # 관절 수 2·3·4 돌아가며
        n = (2, 3, 4)[i % 3]
        # 환경
        env = M.기본환경2(n)
        # 3 번째마다: 관절 한계 근처·밖
        if i % 3 == 2:   # 관절 한계 근처·밖 (관절 제약의 거짓 갈래까지)
            q = tuple(rng.choice((lo, hi)) + rng.uniform(-0.02, 0.02) for lo, hi in zip(env.관절하한, env.관절상한))
        # 나머지: 한계 안쪽
        else:
            q = tuple(rng.uniform(lo * 0.6, hi * 0.6) for lo, hi in zip(env.관절하한, env.관절상한))
        # 5 번째마다: 끝이 작업 공간 면 바로 안쪽에 오도록
        if i % 5 == 4:   # 끝이 작업 공간 면 바로 안쪽 (면 제약의 빠른 갈래·테일러 갈래 모두)
            # 최대 2000 번 시도
            for _ in range(2000):
                # 무작위 자세
                q = tuple(rng.uniform(lo * 0.8, hi * 0.8) for lo, hi in zip(env.관절하한, env.관절상한))
                # 끝 위치
                x, y = M.끝위치(env, q)
                # 가장 가까운 면까지 여백
                여백 = min(x - env.작업하한[0], env.작업상한[0] - x, y - env.작업하한[1], env.작업상한[1] - y)
                # 1.5cm 안이면
                if 0.0 < 여백 < 0.015:
                    # 그만
                    break
        # 장치 설정 속도
        v앞 = tuple(rng.uniform(-1, 1) * env.최대관절속도 * rng.random() for _ in range(n))
        # 명령 속도
        명령 = tuple(rng.uniform(-3, 3) for _ in range(n))
        # 여유
        δ = rng.uniform(0.0, 0.01)
        # 금지원 0~2 개
        원들 = tuple(M.원(rng.uniform(0.2, 0.6), rng.uniform(-0.3, 0.3), rng.uniform(0.01, 0.05))
                   for _ in range(rng.randint(0, 2)))
        # 3 번째마다 하나 더: 끝 바로 옆 금지원
        if i % 3 == 1:   # 끝 바로 옆의 금지원 (원 제약의 테일러 갈래까지)
            # 끝 위치
            x, y = M.끝위치(env, q)
            # 반지름
            반 = rng.uniform(0.01, 0.04)
            # 방향
            각 = rng.uniform(0, 6.283)
            # 거리 (반지름보다 조금 바깥)
            거리 = 반 * rng.uniform(1.05, 2.5)
            # 원 추가
            원들 = 원들 + (M.원(x + 거리 * math.cos(각), y + 거리 * math.sin(각), 반),)
        # 입력 하나 내보내기
        yield env, q, v앞, 명령, δ, 원들


# 줄(...): 입력 하나를 Rust 가 읽는 한 줄 글자로
def 줄(env, q, v앞, 명령, δ, 원들):
    # 환경 숫자들
    xs = [float(x) for x in 환경배열(env)]
    # 순서대로 이어 붙이기
    parts = [str(len(xs)), *(repr(x) for x in xs), *(repr(x) for x in q), *(repr(x) for x in v앞),
             *(repr(x) for x in 명령), repr(δ), str(len(원들)),
             *(repr(x) for c in 원들 for x in (c.x, c.y, c.반지름))]
    # 빈칸으로 이어 한 줄
    return " ".join(parts)


# 황금(개수): 파이썬 결과를 기대값으로 하는 황금 파일 만들기 (Rust cargo test 가 사용)
def 황금(개수=600):
    # tests 폴더
    폴더 = os.path.join(루트, "로봇", "실시간", "tests")
    # 없으면 만들기
    os.makedirs(폴더, exist_ok=True)
    # 입력 줄들, 기대 줄들
    입, 기 = [], []
    # 입력마다
    for c in 입력들(개수, 씨앗=77):
        # 풀기
        env, q, v앞, 명령, δ, 원들 = c
        # 파이썬 결정
        s, v, 표, _ = M.결정(env, q, v앞, 명령, δ, 원들)
        # 입력 줄
        입.append(줄(*c))
        # 기대 줄 (s, v, 가능표)
        기.append(" ".join([repr(s), *map(repr, v), "".join("1" if x else "0" for x in 표)]))
    # 입력 파일 쓰기
    with open(os.path.join(폴더, "황금_결정_입력.txt"), "w") as f:
        f.write("\n".join(입) + "\n")
    # 기대 파일 쓰기
    with open(os.path.join(폴더, "황금_결정_기대.txt"), "w") as f:
        f.write("\n".join(기) + "\n")
    # 개수
    return len(입)


# 원황금: 원 제약 판정의 문턱 바로 위·아래 값을 담은 황금 파일
def 원황금(개수=400, 씨앗=91):
    """원 제약(테일러 갈래) 술어의 황금: 상자가 원과 겹치는 상태에서 σ 를 문턱 σ* × (1 ± 1e−6) 에 놓는다.
    σ* 는 파이썬 원가능 을 σ 에 대해 이분해 찾는다 (참 → 거짓 으로 바뀌는 곳)."""
    # 난수
    rng = random.Random(씨앗)
    # 줄들
    줄들 = []
    # 개수가 찰 때까지
    while len(줄들) < 개수:
        # 관절 수
        n = rng.choice((2, 3, 4))
        # 환경
        env = M.기본환경2(n)
        # 자세
        q = tuple(rng.uniform(lo * 0.6, hi * 0.6) for lo, hi in zip(env.관절하한, env.관절상한))
        # 끝 위치
        x, y = M.끝위치(env, q)
        # 반지름
        반 = rng.uniform(0.01, 0.05)
        # 속도
        v = tuple(rng.uniform(-1.5, 1.5) for _ in range(n))
        # 방향
        각 = rng.uniform(0, 6.283)
        # 거리 (아주 가까이)
        거리 = 반 * rng.uniform(1.0, 1.6)
        # 금지원
        c = M.원(x + 거리 * math.cos(각), y + 거리 * math.sin(각), 반)
        # 여유
        δ = rng.uniform(0.0, 0.004)
        # 상자가 원과 안 겹치면
        if M.상자원거리(M.경로상자(env, q, v, δ, 0.0), c) >= c.반지름:
            # 건너뜀
            continue                                     # 테일러 갈래를 타지 않음
        # 처음부터 불가능이면
        if not M.원가능(env, q, v, δ, 1e-9, c):
            # 건너뜀
            continue                                     # 처음부터 거짓 — 문턱이 없음
        # 이분 탐색 범위
        lo, hi = 1e-9, 50.0
        # 아주 큰 σ 에서도 가능이면 문턱 없음
        if M.원가능(env, q, v, δ, hi, c):
            continue
        # 200 번 이분
        for _ in range(200):
            # 가운데
            mid = 0.5 * (lo + hi)
            # 가능이면
            if M.원가능(env, q, v, δ, mid, c):
                # 아래 끝 올리기
                lo = mid
            # 아니면
            else:
                # 위 끝 내리기
                hi = mid
        # 문턱 바로 아래·위와 양 끝
        for σ in (lo * (1 - 1e-6), hi * (1 + 1e-6), lo, hi):
            # 환경 배열
            e = 환경배열(env)
            # 한 줄 (입력 + 기대 0/1)
            줄들.append(" ".join(map(repr, [len(e), *e, *q, *v, δ, σ, c.x, c.y, c.반지름]))
                        + " " + ("1" if M.원가능(env, q, v, δ, σ, c) else "0"))
    # 폴더
    폴더 = os.path.join(루트, "로봇", "실시간", "tests")
    # 파일 쓰기
    with open(os.path.join(폴더, "황금_원.txt"), "w") as f:
        f.write("\n".join(줄들) + "\n")
    # 개수
    return len(줄들)


# main
def main():
    # --황금 이면
    if "--황금" in sys.argv:
        # 황금 파일 다시 만들기
        print("원 황금", 원황금())
        print("결정 황금", 황금())
        # 끝
        return True
    # 감시기가 없으면 빌드
    if not os.path.exists(RT):
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.dirname(os.path.dirname(os.path.dirname(RT))),
                       timeout=600)
    # 그래도 없으면
    if not os.path.exists(RT):
        # 실패
        print("[실패] rt_monitor 가 빌드되지 않음")
        return False
    # 입력 3000 개
    케이스 = list(입력들(3000))
    # 모두 한 글자로
    입력문 = "\n".join(줄(*c) for c in 케이스) + "\n"
    # Rust trace 모드로 한꺼번에 계산
    r = subprocess.run([RT, "trace"], input=입력문, capture_output=True, text=True, timeout=300)
    # 실패면
    if r.returncode != 0:
        # 출력
        print("[실패] rt_monitor trace:", r.stderr[-300:])
        return False
    # Rust 출력 줄들
    줄들 = r.stdout.strip().split("\n")
    # 최대 오차
    최대오차 = 0.0
    # 다른 수
    다름 = 0
    # 인증 수
    인증 = 0
    # 입력마다
    for c, out in zip(케이스, 줄들):
        # 풀기
        env, q, v앞, 명령, δ, 원들 = c
        # 파이썬 결과
        s_py, v_py, 표_py, 인증_py = M.결정(env, q, v앞, 명령, δ, 원들)
        # Rust 결과 칸들
        f = out.split()
        # Rust 배율 s
        s_rs = float(f[0])
        # Rust 속도
        v_rs = [float(x) for x in f[1:1 + env.L.__len__()]]
        # Rust 가능표
        표_rs = f[1 + env.L.__len__()]
        # 파이썬 가능표 글자
        표_py_str = "".join("1" if x else "0" for x in 표_py) if isinstance(표_py, (list, tuple)) else ""
        # 차
        차 = max([abs(s_py - s_rs)] + [abs(a - b) for a, b in zip(v_py, v_rs)])
        # 최대 갱신
        최대오차 = max(최대오차, 차)
        # 인증 세기
        인증 += bool(인증_py)
        # 1e−12 보다 크거나 가능표가 다르면
        if 차 > 1e-12 or (표_py_str and 표_py_str != 표_rs):
            # 다름
            다름 += 1
    # 다름 0 이고 줄 수가 같으면 통과
    ok = 다름 == 0 and len(줄들) == len(케이스)
    # 출력
    print(f"[{'통과' if ok else '실패'}] Rust 감시기 ≡ 파이썬 명세: {len(케이스)}개 입력 (인증 {인증}) · "
          f"다름 {다름} · 최대 오차 {최대오차:.2e}")
    # DB 저장
    저장소.기록("로봇궤적비교", [("요약", {"입력": len(케이스), "인증": 인증, "다름": 다름, "최대오차": 최대오차, "통과": ok})])
    # 결과
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
