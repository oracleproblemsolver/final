# [초보 안내] 펌웨어용 장치 규칙(로봇/펌웨어/감시규칙.c)을 검증한다. 장비가 없어도 할 수 있는 몫만:
# (1) 경고·정적 분석 0, (2) 파이썬 장치적용 과 비트까지 같은 속도, (3) 위조·재생·순번·관절 수·NaN 패킷은 버리고 제동,
# (4) 링크가 끊기면 비례 제동으로 멈춘 뒤 STO 를 걸고 사람이 풀 때까지 유지, (5) HAL 루프가 주기마다 지령·STO·와치독을 부른다.
# 실제 장비가 있어야 하는 것(드라이브 SDK 바인딩, 와치독·STO 타이밍 실측)은 여기서 하지 않는다.
"""로봇_펌웨어검증 — 장비 무관 펌웨어 감시 규칙 (DB 로봇펌웨어검증)"""
# ctypes
import ctypes
# math
import math
# os
import os
# random
import random
# shutil
import shutil
# struct
import struct
# subprocess
import subprocess
# sys
import sys
# tempfile
import tempfile

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 평면 2계 모델·장치 규칙 (파이썬 기준)
from 로봇.고차 import 모델2 as M  # noqa: E402
from 로봇.고차.안전틀2 import 장치적용  # noqa: E402
# 공통 컴파일 플래그
from 로봇.커널 import 플래그  # noqa: E402
# 패킷 만들기 (장치 시뮬레이터와 같은 형식)
from 로봇 import 장치 as D  # noqa: E402
# 정적 분석 설정
from 로봇_커널검증 import 경고플래그, 티디검사  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 폴더들
여기 = os.path.dirname(os.path.abspath(__file__))
펌 = os.path.join(여기, "로봇", "펌웨어")
소스 = os.path.join(펌, "감시규칙.c")
장치폴더 = os.path.join(여기, "로봇", "장치")
# 결과 목록
결과 = []


# 검사: 결과 기록과 출력
def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


# C 구조체 모양 (감시규칙.h 와 같은 순서)
class 설정(ctypes.Structure):
    _fields_ = [("n", ctypes.c_int), ("h", ctypes.c_double), ("amax", ctypes.c_double), ("ab", ctypes.c_double),
                ("key", ctypes.c_uint8 * 32), ("sto_after", ctypes.c_uint32)]


class 상태(ctypes.Structure):
    _fields_ = [("vset", ctypes.c_double * 8), ("want_seq", ctypes.c_uint64), ("applied_seq", ctypes.c_uint64),
                ("miss", ctypes.c_uint32), ("sto", ctypes.c_int)]


# HAL 함수 모양
받기형 = ctypes.CFUNCTYPE(ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t)
속도형 = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.POINTER(ctypes.c_double), ctypes.c_int)
정수형 = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int)
빈형 = ctypes.CFUNCTYPE(None, ctypes.c_void_p)


class HAL(ctypes.Structure):
    _fields_ = [("ctx", ctypes.c_void_p), ("recv", 받기형), ("set_velocity", 속도형), ("sto", 정수형), ("wdt_kick", 빈형)]


# 사건 이름 (fw_event 순서)
사건 = ("따름", "제동신호", "거부", "못받음", "STO")


# 빌드(폴더): 공유 라이브러리로 컴파일
def 빌드(폴더):
    so = os.path.join(폴더, "펌웨어.so")
    r = subprocess.run(["gcc", *플래그, "-I", 펌, "-I", 장치폴더, "-o", so, 소스, "-lm"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    lib = ctypes.CDLL(so)
    lib.fw_step.argtypes = [ctypes.POINTER(설정), ctypes.POINTER(상태), ctypes.c_char_p, ctypes.c_size_t]
    lib.fw_step.restype = ctypes.c_int
    lib.fw_init.argtypes = [ctypes.POINTER(상태)]
    lib.fw_expect.argtypes = [ctypes.POINTER(상태), ctypes.c_uint64]
    lib.fw_release.argtypes = [ctypes.POINTER(상태), ctypes.c_int]
    lib.fw_loop_once.argtypes = [ctypes.POINTER(HAL), ctypes.POINTER(설정), ctypes.POINTER(상태)]
    lib.fw_loop_once.restype = ctypes.c_int
    return lib


# 1. 정적 분석
def 정적분석():
    with tempfile.TemporaryDirectory() as d:
        r = subprocess.run(["gcc", *경고플래그, "-O2", "-fanalyzer", "-I", 펌, "-I", 장치폴더, "-c", 소스, "-o",
                            os.path.join(d, "a.o")], capture_output=True, text=True)
    경고 = r.stderr.count("warning:") + r.stderr.count("error:")
    티디 = None
    if shutil.which("clang-tidy"):
        r2 = subprocess.run(["clang-tidy", 소스, f"-checks={티디검사}", "--", "-std=c11", "-I", 펌, "-I", 장치폴더],
                            capture_output=True, text=True)
        티디 = [x for x in (r2.stdout + r2.stderr).splitlines() if "warning:" in x and "감시규칙" in x]
    검사(f"정적 분석: gcc -fanalyzer(경고=오류) {경고}, clang-tidy {'도구 없음' if 티디 is None else len(티디)}"
         + (f" 예 {티디[:2]}" if 티디 else ""), r.returncode == 0 and 경고 == 0 and not 티디)


# 설정만들기(env, 열쇠, sto_after)
def 설정만들기(env, 열쇠, sto_after=50):
    c = 설정()
    c.n, c.h, c.amax, c.ab, c.sto_after = len(env.L), env.주기, env.최대가속, env.제동가속, sto_after
    for i, b in enumerate(열쇠):
        c.key[i] = b
    return c


# 2·3. 파이썬 장치적용 과 같은가 + 나쁜 패킷 버림
def 같음(lib):
    rng = random.Random(9)
    다름 = 0
    세기 = {}
    for 회 in range(60):
        n = rng.choice((2, 3, 5, 6, 7))
        env = M.기본환경2(n)
        열쇠 = os.urandom(32)
        c = 설정만들기(env, 열쇠, sto_after=10 ** 9)
        s = 상태()
        lib.fw_init(ctypes.byref(s))
        v설정 = tuple(0.0 for _ in range(n))
        seq = 1
        for k in range(200):
            lib.fw_expect(ctypes.byref(s), seq)
            a = env.최대가속 * env.주기
            종류 = rng.choice(("속도", "속도", "속도", "큰속도", "제동", "없음", "위조", "재생", "관절수", "nan"))
            v = tuple(x + rng.uniform(-a, a) for x in v설정)
            출력 = None
            패킷 = b""
            if 종류 == "속도":
                패킷, 출력 = D.명령(열쇠, n, seq, v), ("속도", v, seq)
            elif 종류 == "큰속도":
                vv = tuple(x + 3 * a for x in v설정)
                패킷, 출력 = D.명령(열쇠, n, seq, vv), ("속도", vv, seq)
            elif 종류 == "제동":
                패킷, 출력 = D.명령(열쇠, n, seq, None), ("제동",)
            elif 종류 == "위조":
                패킷 = D.명령(os.urandom(32), n, seq, v)
            elif 종류 == "재생":
                패킷 = D.명령(열쇠, n, seq - 1, v)
            elif 종류 == "관절수":
                패킷 = D.명령(열쇠, n + 1, seq, v + (0.0,))
            elif 종류 == "nan":
                패킷 = D.명령(열쇠, n, seq, (float("nan"),) + v[1:])
            # 기대: 파이썬 장치 규칙 (버린 패킷은 '없음' 과 같다)
            기대v, 거부 = 장치적용(출력, v설정, env)
            r = lib.fw_step(ctypes.byref(c), ctypes.byref(s), 패킷 or None, len(패킷))
            얻은 = tuple(s.vset[j] for j in range(n))
            기대사건 = "거부" if 거부 else ("따름" if 출력 and 출력[0] == "속도" else ("제동신호" if 출력 else "못받음"))
            다름 += 얻은 != tuple(기대v) or 사건[r] != 기대사건 or (사건[r] == "따름" and s.applied_seq != seq)
            세기[종류] = 세기.get(종류, 0) + 1
            v설정 = tuple(기대v)
            seq += 1
    검사(f"파이썬 장치적용 ≡ 펌웨어 규칙 (60 회 × 200 주기, 비트 단위 속도·사건): 다름 {다름} — 패킷 종류 {세기}", 다름 == 0)


# 4. 링크가 끊기면: 비례 제동으로 멈추고 → STO (래치) → 사람이 풀면 0 에서 다시
def 끊김(lib):
    env = M.기본환경2(3)
    열쇠 = os.urandom(32)
    c = 설정만들기(env, 열쇠, sto_after=50)
    s = 상태()
    lib.fw_init(ctypes.byref(s))
    # 가속해서 속도를 올린다
    v = (0.0, 0.0, 0.0)
    for k in range(1, 40):
        lib.fw_expect(ctypes.byref(s), k)
        v = tuple(min(0.9, x + env.최대가속 * env.주기 * 0.9) for x in v)
        p = D.명령(열쇠, 3, k, v)
        lib.fw_step(ctypes.byref(c), ctypes.byref(s), p, len(p))
    처음 = max(abs(s.vset[j]) for j in range(3))
    # 끊김: 주기마다 비례 제동
    속도들, 사건들 = [], []
    for k in range(80):
        사건들.append(사건[lib.fw_step(ctypes.byref(c), ctypes.byref(s), None, 0)])
        속도들.append(max(abs(s.vset[j]) for j in range(3)))
    줄어듦 = all(b <= a for a, b in zip([처음] + 속도들, 속도들))
    한주기 = all(a - b <= env.제동가속 * env.주기 * (1 + 1e-12) for a, b in zip([처음] + 속도들, 속도들))
    멈춤 = next(i for i, x in enumerate(속도들) if x == 0.0)
    기대멈춤 = math.ceil(처음 / (env.제동가속 * env.주기)) - 1
    sto = 사건들.index("STO")
    검사(f"끊김: 속도 {처음:.3f} → 주기마다 제동가속·h 씩 줄어 {멈춤 + 1} 주기에 0 (기대 {기대멈춤 + 1}), "
         f"못 받은 지 {sto + 1} 주기에 STO (설정 50)", 줄어듦 and 한주기 and 멈춤 == 기대멈춤 and sto + 1 == 50)
    # STO 뒤에는 맞는 명령이 와도 0 (래치)
    lib.fw_expect(ctypes.byref(s), 1000)
    p = D.명령(열쇠, 3, 1000, (0.01, 0.0, 0.0))
    r = lib.fw_step(ctypes.byref(c), ctypes.byref(s), p, len(p))
    검사("STO 래치: 맞는 명령이 와도 속도 0 유지", 사건[r] == "STO" and all(s.vset[j] == 0.0 for j in range(3)) and s.sto == 1)
    # 사람이 풀면 0 에서 다시 (한계 안 명령만)
    lib.fw_release(ctypes.byref(s), 3)
    lib.fw_expect(ctypes.byref(s), 1001)
    p = D.명령(열쇠, 3, 1001, (0.05, 0.0, 0.0))
    r = lib.fw_step(ctypes.byref(c), ctypes.byref(s), p, len(p))
    검사("풀기 뒤: 0 에서 가속도 한계 안 명령은 따름", 사건[r] == "따름" and s.vset[0] == 0.05 and s.sto == 0)
    # 속도가 남아 있으면 STO 로 바로 끊지 않는다 (제동으로 먼저 멈춤 — 토크를 끊으면 관성으로 미끄러질 수 있으므로)
    c2 = 설정만들기(env, 열쇠, sto_after=1)
    s2 = 상태()
    lib.fw_init(ctypes.byref(s2))
    s2.vset[0] = 0.8
    r = lib.fw_step(ctypes.byref(c2), ctypes.byref(s2), None, 0)
    검사("속도가 남아 있으면 STO 전에 비례 제동부터", 사건[r] == "못받음" and 0 < s2.vset[0] < 0.8)


# 5. HAL 루프: 주기마다 받기 → 지령 → STO → 와치독
def HAL루프(lib):
    env = M.기본환경2(2)
    열쇠 = os.urandom(32)
    c = 설정만들기(env, 열쇠, sto_after=5)
    s = 상태()
    lib.fw_init(ctypes.byref(s))
    큐 = []
    기록 = {"속도": [], "sto": [], "와치독": 0}

    def 받기(ctx, buf, cap):
        if not 큐:
            return 0
        p = 큐.pop(0)
        if len(p) > cap:
            return 0
        ctypes.memmove(buf, p, len(p))
        return len(p)

    def 속도(ctx, v, n):
        기록["속도"].append(tuple(v[j] for j in range(n)))

    def sto(ctx, on):
        기록["sto"].append(on)

    def 와치독(ctx):
        기록["와치독"] += 1
    h = HAL(None, 받기형(받기), 속도형(속도), 정수형(sto), 빈형(와치독))
    사건들 = []
    for k in range(1, 21):
        lib.fw_expect(ctypes.byref(s), k)
        if k <= 8:
            큐.append(D.명령(열쇠, 2, k, (0.05 * min(k, 1), 0.0)))
        사건들.append(사건[lib.fw_loop_once(ctypes.byref(h), ctypes.byref(c), ctypes.byref(s))])
    검사(f"HAL 루프 20 주기: 와치독 {기록['와치독']} 번 · 지령 {len(기록['속도'])} 번 · STO 지령 마지막 {기록['sto'][-1]}"
         f" · 사건 {사건들[0]}…{사건들[-1]}",
         기록["와치독"] == 20 and len(기록["속도"]) == 20 and 기록["sto"][:8] == [0] * 8 and 기록["sto"][-1] == 1
         and 사건들[0] == "따름" and 사건들[-1] == "STO")


# main
def main():
    정적분석()
    with tempfile.TemporaryDirectory() as d:
        lib = 빌드(d)
        같음(lib)
        끊김(lib)
        HAL루프(lib)
    통과 = sum(ok for _, ok in 결과)
    저장소.기록("로봇펌웨어검증", [(f"펌웨어.{i:02d}", {"이름": n, "통과": ok}) for i, (n, ok) in enumerate(결과)]
              + [("요약", {"통과": 통과 == len(결과), "시험": len(결과)})])
    print(f"\n{통과}/{len(결과)} 통과")
    return 통과 == len(결과)


# 직접 실행하면
if __name__ == "__main__":
    _ = struct
    raise SystemExit(0 if main() else 1)
