# [초보 안내] C 로 짠 공간 안전 결정(안전커널3.c)을 컴파일해서 파이썬에서 부를 수 있게 해 주는 연결 코드.
# 컴파일 플래그는 커널2 와 같다 (비트까지 같은 계산을 위해 -ffp-contract=off -fno-fast-math, 경고는 모두 오류).
"""커널3 — 안전커널3.c (2계·공간 n 관절 결정) 를 빌드하고 부른다. 빌드·플래그 규칙은 커널2 와 같다."""
# ctypes: C 함수 부르기
import ctypes
# hashlib: 소스 해시 (바뀌면 다시 빌드)
import hashlib
# os
import os
# subprocess: gcc 실행
import subprocess
# threading: 빌드를 한 번만
import threading

# 공통 컴파일 플래그
from 로봇.커널 import 플래그

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# C 소스
소스 = os.path.join(여기, "안전커널3.c")
# 잠금
_자물쇠 = threading.Lock()
# 빌드 상태
_상태 = {"lib": None, "오류": None, "시도": False}


# _빌드(): 소스를 .so 로 컴파일하고 함수 모양을 알려 준다
def _빌드():
    # 소스 + 플래그 해시
    with open(소스, "rb") as f:
        해시 = hashlib.sha256(f.read() + " ".join(플래그).encode()).hexdigest()[:16]
    # 빌드 폴더
    폴더 = os.path.join(여기, "_빌드")
    os.makedirs(폴더, exist_ok=True)
    # 결과 파일
    so = os.path.join(폴더, f"안전커널3_{해시}.so")
    # 없으면 컴파일 (임시 파일에 쓰고 바꿔 넣기)
    if not os.path.exists(so):
        임시 = so + f".{os.getpid()}.tmp"
        r = subprocess.run(["gcc", *플래그, "-o", 임시, 소스, "-lm"], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-800:])
        os.replace(임시, so)
    # 불러오기
    lib = ctypes.CDLL(so)
    # double 포인터
    P = ctypes.POINTER(ctypes.c_double)
    # 결정 함수 모양
    lib.sk3_decide.argtypes = [P, ctypes.c_int, P, P, P, ctypes.c_double, P, ctypes.c_int, P, P, ctypes.POINTER(ctypes.c_int)]
    lib.sk3_decide.restype = ctypes.c_int
    # 가능표 함수 모양
    lib.sk3_table.argtypes = [P, ctypes.c_int, P, P, ctypes.c_double, P, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.sk3_table.restype = ctypes.c_int
    # 끝 위치 함수 모양
    lib.sk3_tip_out.argtypes = [P, ctypes.c_int, P, P]
    lib.sk3_tip_out.restype = ctypes.c_int
    return lib


# 불러오기(): 처음 한 번만 빌드 (실패하면 None, 이유는 _상태["오류"])
def 불러오기():
    with _자물쇠:
        if not _상태["시도"]:
            _상태["시도"] = True
            try:
                _상태["lib"] = _빌드()
            except (OSError, RuntimeError) as e:
                _상태["오류"] = f"{type(e).__name__}: {str(e)[:300]}"
    return _상태["lib"]


# 환경배열(env): 환경3 을 C 가 읽는 숫자 배열로 (16 + 10n 개: 종류·축·링크·길이·하한·상한)
def 환경배열(env):
    return ((env.주기, env.표면높이, env.강성, env.최대힘, env.최대관절속도, env.최대끝속도)
            + tuple(env.작업하한) + tuple(env.작업상한)
            + (env.추종오차, env.표면변동, env.최대가속, env.제동가속)
            + tuple(float(t) for t in env.종류) + tuple(x for a in env.축 for x in a) + tuple(x for r in env.링크 for x in r)
            + tuple(env.L) + tuple(env.관절하한) + tuple(env.관절상한))


# _구배열(구들): (x, y, z, r) 를 이어 붙인 배열 (없으면 [0])
def _구배열(구들):
    return [x for c in 구들 for x in (c.x, c.y, c.z, c.반지름)] or [0.0]


# 결정(...): (s, 실행속도, 가능표(6), 반환코드) 또는 None (커널 없음). 반환코드 1 인증 · 0 제동 · −1 입력 오류
def 결정(env, q, v앞, 명령, 여유, 구들=()):
    lib = 불러오기()
    if lib is None:
        return None
    n = len(env.L)
    D = ctypes.c_double
    e = 환경배열(env)
    구 = _구배열(구들)
    s = D()
    v = (D * n)()
    f = (ctypes.c_int * 6)()
    r = lib.sk3_decide((D * len(e))(*e), n, (D * n)(*q), (D * n)(*v앞), (D * n)(*명령), D(여유), (D * len(구))(*구),
                       len(구들), ctypes.byref(s), v, f)
    return s.value, tuple(v), tuple(bool(x) for x in f), r


# 가능표(...): (가능표(6), 반환코드) 또는 None
def 가능표(env, q, v, 여유, 구들=()):
    lib = 불러오기()
    if lib is None:
        return None
    n = len(env.L)
    D = ctypes.c_double
    e = 환경배열(env)
    구 = _구배열(구들)
    f = (ctypes.c_int * 6)()
    r = lib.sk3_table((D * len(e))(*e), n, (D * n)(*q), (D * n)(*v), D(여유), (D * len(구))(*구), len(구들), f)
    return tuple(bool(x) for x in f), r


# 끝위치(env, q): C 로 계산한 끝 위치 (시험용) 또는 None
def 끝위치(env, q):
    lib = 불러오기()
    if lib is None:
        return None
    n = len(env.L)
    D = ctypes.c_double
    e = 환경배열(env)
    o = (D * 3)()
    r = lib.sk3_tip_out((D * len(e))(*e), n, (D * n)(*q), o)
    return None if r != 0 else tuple(o)
