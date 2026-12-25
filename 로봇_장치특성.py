# [초보 안내] 물리 장치 시뮬레이터의 실제 특성(추종 오차·엔코더 잡음·원점 오차·타코 편향·힘 잡음)을 재서, 안전 계층 설정값이 잰 값 이상인지(덮는지) 확인한다. sha256.h 도 파이썬 hashlib 과 비교한다.
"""로봇_장치특성 — 물리 장치 시뮬레이터(C)의 특성을 재고, 안전 계층 설정이 잰 값 이상인지 확인 (DB 장치특성)

시험대(안전 계층이 아닌 단순 제어기)가 장치를 움직인다: 작업 공간을 돌고, 표면을 눌렀다(힘 7N 까지) 떼고, 빠르게 오간다.
잰 값                                   설정(안전틀2 · 모델2)         관계
    추종 오차 max|q − q_ref| (0.25ms 마다)   환경.추종오차 E              잰 값 ≤ E
    엔코더 한 채널 오차 max|qa − q|          잡음한계                     잰 값 ≤ 잡음한계
    두 채널 차 max|qa − qb|                  채널허용                     잰 값 < 채널허용 (정상에서 오경보 없음)
    원점 오차 max|q원점 − q0|                원점여유                     잰 값 ≤ 원점여유
    타코 편향 max|타코 − (q − q0)|/t         적분편향한계                 잰 값 ≤ 적분편향한계
    힘 센서 잡음 max|f측정 − f참|            힘잡음한계                   잰 값 ≤ 힘잡음한계
그리고 sha256.h 를 hashlib/hmac 과 비교한다 (FIPS·RFC 4231 시험값 + 무작위 열쇠·길이).
"""
# hashlib, hmac: 비교 기준
import hashlib
import hmac
# math
import math
# os
import os
# random
import random
# socket: UDP
import socket
# subprocess
import subprocess
# sys
import sys
# tempfile
import tempfile
# time
import time

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 장치 도우미
from 로봇 import 장치 as D  # noqa: E402
# 2계 모델
from 로봇.고차 import 모델2 as M  # noqa: E402
# 2계 안전틀 (설정값 비교용)
from 로봇.고차.안전틀2 import 가속안전틀 as T  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402


# sha시험(): sha시험 프로그램 출력이 파이썬 계산과 같은가
def sha시험():
    # 빌드
    exe = D.빌드("sha시험")
    # 실행 결과 줄들
    나온 = subprocess.run([exe], capture_output=True, text=True, timeout=30).stdout.split()
    # 1000 바이트 입력 (C 쪽과 같은 규칙)
    big = bytes((i * 7 + 3) & 255 for i in range(1000))
    # 파이썬으로 같은 시험 값 계산
    기대 = [hashlib.sha256(b"abc").hexdigest(), hashlib.sha256(big).hexdigest(),
          hmac.new(b"\x0b" * 20, b"Hi There", hashlib.sha256).hexdigest(),
          hmac.new(b"Jefe", b"what do ya want for nothing?", hashlib.sha256).hexdigest(),
          hmac.new(big[:131], big[200:700], hashlib.sha256).hexdigest()]
    # 모두 같고 표준 기대값과도 맞는가
    return 나온 == 기대 and 기대[2].startswith("b0344c61") and 기대[3].startswith("5bdcc146")


# 시험대: 안전 계층 대신 단순한 제어기로 장치를 움직이며 응답한다 (작업 공간을 돌고 표면을 누름)
def 시험대(env, q0, 씨앗, 주기수=2600, 모드="lockstep"):
    """장치를 띄우고 시험대 제어기로 응답한다. (요약, 기록 경로, 원점 자세, 시험대가 본 최대 힘)"""
    # 관절 수
    n = len(env.L)
    # 무작위 열쇠
    열쇠 = os.urandom(32)
    # 내 UDP 소켓
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    # 내 포트
    내포트 = sock.getsockname()[1]
    # 장치 포트
    장치포트 = D.빈포트()
    # 참 기록 파일
    기록 = tempfile.NamedTemporaryFile(suffix=".csv", delete=False).name
    # 장치 실행
    p = subprocess.Popen(D.장치인자(env, q0, 장치포트, 내포트, 열쇠, 주기수, 씨앗, 모드, 기록), stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True)
    # 난수
    rng = random.Random(씨앗)
    # 원점
    원점 = None
    # 본 최대 힘
    힘최대 = 0.0
    # 돌아다닐 목표들
    목표들 = [(0.45, 0.10), (0.30, -0.15), (0.55, -0.27), (0.55, -0.10), (0.25, 0.25), (0.40, -0.265), (0.40, 0.0),
            (0.62, 0.05)]
    # 순서 섞기
    rng.shuffle(목표들)
    # 받기 시간 제한
    sock.settimeout(5.0)
    try:
        # 장치가 끝낼 때까지
        while True:
            # 패킷 받기
            데이터, 주소 = sock.recvfrom(2048)
            # 해석 (꼬리표 확인)
            r = D.풀기(열쇠, 데이터, n)
            # 틀리면 무시
            if r is None:
                continue
            # 종류와 내용
            종류, m = r
            # 원점 패킷이면
            if 종류 == "HOME":
                # 기록하고
                원점 = m["q"]
                # 순번 0 으로 응답
                sock.sendto(D.명령(열쇠, n, 0), 주소)
                continue
            # 끝 패킷이면 그만
            if 종류 == "BYE":
                break
            # 주기 번호
            k = m["seq"] - 1
            # 두 채널 평균
            q = tuple((a + b) / 2 for a, b in zip(m["qa"], m["qb"]))
            # 장치 설정 속도
            v앞 = m["실행"]
            # 최대 힘
            힘최대 = max(힘최대, m["힘"])
            # 300 주기마다 목표 바꾸기
            목표 = 목표들[(k // 300) % len(목표들)]
            # 끝 위치
            x, y = M.끝위치(env, q)
            # 느린 구간과 빠른 구간을 번갈아
            이득 = 3.0 if (k // 90) % 2 else 1.2                       # 느린 구간과 빠른 구간
            # 원하는 끝 속도
            끝v = (이득 * (목표[0] - x), 이득 * (목표[1] - y))
            # 7N 넘게 누르면 위로 (시험대의 안전 장치)
            if m["힘"] > 7.0:
                끝v = (끝v[0], max(끝v[1], 0.05))                       # 누르는 힘 한계 (시험대)
            # 관절 속도
            w = M.역기구학속도(env, q, 끝v)
            # 속도 한계의 80% 안으로 줄이기
            s = 1.0
            s = min(s, 0.8 * env.최대관절속도 / max(1e-12, M.최대절대(w)))
            s = min(s, 0.8 * env.최대끝속도 / max(1e-12, M.끝속도상한(env, w)))
            # 가속도 한계 안으로
            w = M.율제한(env, v앞, tuple(s * a for a in w))
            # 명령 보내기
            sock.sendto(D.명령(열쇠, n, m["seq"], w), 주소)
    finally:
        # 소켓 닫기
        sock.close()
        # 장치 종료 기다리기
        out, err = p.communicate(timeout=30)
    # (요약, 기록 경로, 원점, 최대 힘, 오류 출력)
    return D.요약(out), 기록, 원점, 힘최대, err


# 기록읽기: CSV 기록 읽기
def 기록읽기(경로, n):
    import csv
    with open(경로) as f:
        줄들 = list(csv.DictReader(f))
    return 줄들


# 한번(n, 씨앗): 관절 n 개로 한 번 재고 설정과 비교
def 한번(n, 씨앗):
    # 환경
    env = M.기본환경2(n)
    # 시작 자세
    q0 = {2: (-0.6, 1.2), 3: (-0.3, 0.9, 0.6)}[n]
    # 시험대 실행
    요, 기록, 원점, 힘최대, err = 시험대(env, q0, 씨앗)
    # 실패면
    if 요 is None:
        return {"오류": err[-300:]}
    # 기록 읽기
    줄들 = 기록읽기(기록, n)
    # 임시 파일 지우기
    os.unlink(기록)
    채널차 = 0.0
    # 두 채널 차: 한 채널 오차 ≤ e 이면 차 ≤ 2e. 기록에는 qa 만 있으므로 상한으로 본다
    # 두 채널 차 상한 = 한 채널 오차 × 2
    채널차 = 2 * 요["엔코더오차최대"]
    # 잰 값들
    잰 = {"추종오차": 요["추종오차최대"], "엔코더오차": 요["엔코더오차최대"], "채널차상한": 채널차,
         "원점오차": max(abs(a - b) for a, b in zip(원점, q0)), "타코편향": 요["타코편향최대"], "힘잡음": 요["힘잡음최대"],
         "누른힘최대": 힘최대, "참끝속도최대": 요["참끝속도최대"], "참관절속도최대": 요["참관절속도최대"]}
    # 설정값들
    설정 = {"추종오차": env.추종오차, "엔코더오차": T.잡음한계, "채널차상한": T.채널허용, "원점오차": T.원점여유,
          "타코편향": T.적분편향한계, "힘잡음": T.힘잡음한계}
    # 잰 값 ≤ 설정 인가
    관계 = {k: 잰[k] <= 설정[k] for k in 설정}
    # 채널 차는 '미만' 이어야 (같으면 오경보 가능)
    관계["채널차상한"] = 잰["채널차상한"] < 설정["채널차상한"]
    # 표면을 실제로 눌렀는가
    접촉 = 힘최대 > 5.0
    # 결과 (가장 빠듯한 비율 포함)
    return {"n": n, "씨앗": 씨앗, "잰": 잰, "설정": 설정, "관계": 관계, "접촉함": 접촉, "주기": len(줄들),
            "여유비": round(max(잰[k] / 설정[k] for k in 설정 if 설정[k] > 0), 3)}


# main
def main():
    # 시작 시각
    t = time.perf_counter()
    # sha 시험
    sha = sha시험()
    # 관절 3 개 세 번, 2 개 두 번
    결과 = [한번(n, s) for n, s in ((3, 1), (3, 2), (3, 3), (2, 4), (2, 5))]
    # 결과 출력
    for r in 결과:
        if "오류" in r:
            print("[실패] 장치 실행", r["오류"])
            continue
        print(f"[{'통과' if all(r['관계'].values()) and r['접촉함'] else '실패'}] n={r['n']} 씨앗 {r['씨앗']}: "
              + " · ".join(f"{k} {r['잰'][k]:.3g} ≤ {r['설정'][k]:.3g}" for k in r["설정"])
              + f" · 누른 힘 {r['잰']['누른힘최대']:.2f}N · 가장 빠듯한 비 {r['여유비']}")
    print(f"[{'통과' if sha else '실패'}] sha256.h ≡ hashlib/hmac (FIPS 180-4 · RFC 4231 · 긴 열쇠)")
    # 모두 만족하면 좋음
    좋음 = sha and all("오류" not in r and all(r["관계"].values()) and r["접촉함"] for r in 결과)
    # DB 저장
    저장소.기록("장치특성", [(f"n{r.get('n')}_씨앗{r.get('씨앗')}", r) for r in 결과] + [("sha256", {"통과": sha}),
                              ("요약", {"모두만족": bool(좋음), "회수": len(결과), "sha": sha,
                                       "가장빠듯한비": max((r.get("여유비", 9) for r in 결과), default=9)})])
    # 출력
    print(f"장치 특성 {len(결과)}회 · 설정 ≥ 잰 값: {'모두 만족' if 좋음 else '어긋남'} / {time.perf_counter() - t:.1f}초")
    return 좋음


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
