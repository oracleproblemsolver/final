# [초보 안내] 공간 물리 장치 시뮬레이터(로봇/장치/장치3.c)를 검증한다:
# (1) 동역학 자체 검사 — 에너지 보존(중력 포함)·RK4 차수·질량 행렬 대칭 양정치·야코비안, 6축·7축·직동 팔 × 씨앗 여러 개,
# (2) 경고를 오류로 한 컴파일과 gcc -fanalyzer 경고 0,
# (3) 장치 특성: 단순 시험대 제어기로 장치를 움직여 잰 추종 오차·엔코더 잡음·원점 오차·타코 편향·힘 잡음이 안전 계층 설정 이하인가,
# (4) 비례 제동이 파이썬 모델3(=모델2) 제동속도 와 비트까지 같은가.
"""로봇_공간장치검증 — 공간 장치 시뮬레이터 (DB 로봇공간장치검증)"""
# json
import json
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

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 장치 도우미
from 로봇 import 장치 as D  # noqa: E402
# 공간 모델·틀
from 로봇.공간 import 모델3 as M, 안전틀3 as T  # noqa: E402
# 환경 배열
from 로봇.커널.커널3 import 환경배열  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 소스
소스 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "로봇", "장치", "장치3.c")
# 결과 목록
결과 = []
# 팔들과 시작 자세 (끝이 작업 공간 안쪽)
팔들 = {"6축": (M.기본환경3(6), (0.0, -0.4, 0.9, 0.3, 0.2, 0.1)),
       "7축": (M.기본환경3(7), (0.0, 1.7, 0.0, -1.0, 0.0, 1.3, 0.0)),
       "직동": (M.직동팔(), (0.3, 0.05, 0.3, 0.4, 0.3, 0.2))}


# 검사: 결과 기록과 출력
def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


# 1·4. 자체 검사와 제동 비교
def 자체검사():
    exe = D.빌드("장치3")
    최악 = {"에너지": 0.0, "RK4비최소": 99.0, "대칭": 0.0, "정부호최소": 1e9, "야코비": 0.0}
    제동같음 = True
    for 이름, (env, _) in 팔들.items():
        n = len(env.L)
        for 씨앗 in range(1, 5):
            r = subprocess.run([exe, "--env", ",".join(map(repr, 환경배열(env))), "--q0", ",".join(["0.1"] * n), "--selftest",
                                "--seed", str(씨앗)], capture_output=True, text=True, timeout=300)
            j = json.loads(r.stdout)
            최악["에너지"] = max(최악["에너지"], j["에너지상대변화"])
            최악["RK4비최소"] = min(최악["RK4비최소"], j["RK4오차비"])
            최악["대칭"] = max(최악["대칭"], j["질량대칭"])
            최악["정부호최소"] = min(최악["정부호최소"], j["질량정부호최소"])
            최악["야코비"] = max(최악["야코비"], j["야코비안차"])
            제동같음 &= all(tuple(o) == M.제동속도(env, tuple(v)) for v, o in zip(j["제동"][::2], j["제동"][1::2]))
    검사(f"자체 검사 (6축·7축·직동 팔 × 씨앗 4, 중력 포함): 에너지 상대 변화 {최악['에너지']:.1e} · RK4 오차비 최소 {최악['RK4비최소']:.2f}"
         f" (4차면 16) · 질량 대칭 {최악['대칭']:.0e} · 정부호 최소 {최악['정부호최소']:.4f} · 야코비 차 {최악['야코비']:.1e}",
         최악["에너지"] < 1e-8 and 최악["RK4비최소"] >= 11 and 최악["대칭"] == 0 and 최악["정부호최소"] > 0 and 최악["야코비"] < 1e-7)
    검사("비례 제동 = 파이썬 제동속도 (비트 단위, 팔 셋 × 씨앗 4 × 6)", 제동같음)


# 2. 경고를 오류로 + -fanalyzer
def 정적분석():
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["gcc", *D.플래그, "-fanalyzer", "-I", os.path.dirname(소스), "-o", os.path.join(d, "a"), 소스, "-lm"],
                           capture_output=True, text=True)
    경고 = r.stderr.count("warning:") + r.stderr.count("error:")
    검사(f"컴파일 (경고=오류) + gcc -fanalyzer: 경고 {경고}", r.returncode == 0 and 경고 == 0)


# 시험대(env, q0, 씨앗): 장치를 띄우고 단순 제어기(끝 비례 + 역기구학, 한계의 80%)로 응답한다
def 시험대(env, q0, 씨앗, 주기수=1800):
    n = len(env.L)
    열쇠 = os.urandom(32)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    내포트 = sock.getsockname()[1]
    장치포트 = D.빈포트()
    p = subprocess.Popen(D.장치인자3(env, q0, 장치포트, 내포트, 열쇠, 주기수, 씨앗, "lockstep"), stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True)
    rng = random.Random(씨앗)
    원점 = None
    p0 = M.끝위치(env, q0)
    # 돌아다닐 목표 (시작 둘레 ± 10cm, 표면 쪽 하나)
    # 표면 목표를 먼저 (접촉을 꼭 지나가게), 나머지는 순서를 섞는다
    나머지 = [(p0[0] + 0.08, p0[1] + 0.06, p0[2]), (p0[0] - 0.06, p0[1] - 0.08, p0[2] + 0.04), (p0[0] + 0.05, p0[1], p0[2] + 0.05)]
    rng.shuffle(나머지)
    목표들 = [(p0[0], p0[1], env.표면높이 - 0.005)] + 나머지
    sock.settimeout(10.0)
    try:
        while True:
            데이터, 주소 = sock.recvfrom(4096)
            r = D.풀기(열쇠, 데이터, n)
            if r is None:
                continue
            종류, m = r
            if 종류 == "HOME":
                원점 = m["q"]
                sock.sendto(D.명령(열쇠, n, 0), 주소)
                continue
            if 종류 == "BYE":
                break
            k = m["seq"] - 1
            q = tuple((a + b) / 2 for a, b in zip(m["qa"], m["qb"]))
            v앞 = m["실행"]
            목표 = 목표들[(k // 450) % len(목표들)]
            x = M.끝위치(env, q)
            끝v = tuple(1.5 * (g - c) for g, c in zip(목표, x))
            if m["힘"] > 7.0:
                끝v = (끝v[0], 끝v[1], max(끝v[2], 0.05))
            w = M.역기구학속도(env, q, 끝v)
            s = min(1.0, 0.8 * env.최대관절속도 / max(1e-12, M.최대절대(w)), 0.8 * env.최대끝속도 / max(1e-12, M.끝속도상한(env, w)))
            w = M.율제한(env, v앞, tuple(s * a for a in w))
            sock.sendto(D.명령(열쇠, n, m["seq"], w), 주소)
    finally:
        sock.close()
        out, err = p.communicate(timeout=60)
    return D.요약(out), 원점, err


# 3. 장치 특성: 잰 값 ≤ 설정
def 특성():
    c = T.공간안전틀
    for 이름, (env, q0) in 팔들.items():
        요, 원점, err = 시험대(env, q0, 7)
        if 요 is None:
            검사(f"장치 특성 {이름}: 장치 실행 오류 {err[-200:]}", False)
            continue
        잰 = {"추종오차": 요["추종오차최대"], "엔코더오차": 요["엔코더오차최대"], "원점오차": max(abs(a - b) for a, b in zip(원점, q0)),
             "타코편향": 요["타코편향최대"], "힘잡음": 요["힘잡음최대"]}
        설정 = {"추종오차": env.추종오차, "엔코더오차": c.잡음한계, "원점오차": c.원점여유, "타코편향": c.적분편향한계, "힘잡음": c.힘잡음한계}
        좋음 = all(잰[k] <= 설정[k] for k in 설정)
        검사(f"장치 특성 {이름} (시험대 1800 주기, 표면 접촉 포함 · 최대 힘 {요['힘최대']:.2f}N): "
             + " · ".join(f"{k} {잰[k]:.2e} ≤ {설정[k]:.1e}" for k in 설정) + f" · (시험대는 안전 계층이 아니라 장치 쪽 위반 {sum(요['위반'].values())} 은 보고만)",
             좋음 and 요["힘최대"] > 0.5)


# main
def main():
    자체검사()
    정적분석()
    특성()
    통과 = sum(ok for _, ok in 결과)
    저장소.기록("로봇공간장치검증", [(f"장치3.{i:02d}", {"이름": n, "통과": ok}) for i, (n, ok) in enumerate(결과)]
              + [("요약", {"통과": 통과 == len(결과), "시험": len(결과)})])
    print(f"\n{통과}/{len(결과)} 통과")
    return 통과 == len(결과)


# 직접 실행하면
if __name__ == "__main__":
    _ = math
    raise SystemExit(0 if main() else 1)
