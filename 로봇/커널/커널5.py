# [초보 안내] C 로 짠 5계 안전 판단(안전커널5.c)을 컴파일해서 파이썬에서 부를 수 있게 해 주는 연결 코드.
# 컴파일 플래그는 커널2·3 과 같다 (-ffp-contract=off -fno-fast-math, 경고는 모두 오류).
# 이 채널은 파이썬 명세(모델5)와 다른 방법(표 대신 닫힌 식)으로 같은 양을 계산한다 — 비트가 아니라 '인증하는가' 를 맞춘다.
"""커널5 — 안전커널5.c (5계 · 공간 n 관절 가능표·결정) 를 빌드하고 부른다"""
# ctypes: C 함수 부르기
import ctypes
# hashlib: 소스 해시 (바뀌면 다시 빌드)
import hashlib
# os: 경로
import os
# subprocess: gcc 실행
import subprocess
# threading: 빌드를 한 번만, 부르기는 하나씩 (C 쪽 작업 배열이 하나라서)
import threading

# 공통 컴파일 플래그
from 로봇.커널 import 플래그
# 환경3 부분은 커널3 과 같은 순서로 펼친다
from 로봇.커널.커널3 import 환경배열 as _환경배열3

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# C 소스
소스 = os.path.join(여기, "안전커널5.c")
# 빌드 잠금
_자물쇠 = threading.Lock()
# 부르기 잠금 (C 의 g_V·g_M 작업 배열을 한 번에 한 판정만 쓰게)
_부름자물쇠 = threading.Lock()
# 빌드 상태
_상태 = {"lib": None, "오류": None, "시도": False}
# 기본 허용: 반올림 몫 (두 채널은 더하는 방법이 달라 1e−9 쯤 다를 수 있다 — 그보다 100 배 너그럽게)
허용 = 1e-7
# 제약 수
제약수 = 8


# _빌드(): 소스를 .so 로 컴파일하고 함수 모양을 알려 준다
def _빌드():
    # 소스 + 플래그 해시 (바뀌면 새 파일)
    with open(소스, "rb") as f:
        해시 = hashlib.sha256(f.read() + " ".join(플래그).encode()).hexdigest()[:16]
    # 빌드 폴더
    폴더 = os.path.join(여기, "_빌드")
    os.makedirs(폴더, exist_ok=True)
    # 결과 파일
    so = os.path.join(폴더, f"안전커널5_{해시}.so")
    # 없으면 컴파일 (임시 파일에 쓰고 바꿔 넣기)
    if not os.path.exists(so):
        임시 = so + f".{os.getpid()}.tmp"
        r = subprocess.run(["gcc", *플래그, "-o", 임시, 소스, "-lm"], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-800:])
        os.replace(임시, so)
    # 불러오기
    lib = ctypes.CDLL(so)
    # 포인터 모양
    P = ctypes.POINTER(ctypes.c_double)
    I = ctypes.POINTER(ctypes.c_int)
    c_int, c_double = ctypes.c_int, ctypes.c_double
    # 가능표
    lib.sk5_table.argtypes = [P, c_int, c_int, P, P, c_int, P, c_double, P, c_int, c_double, I, I]
    lib.sk5_table.restype = c_int
    # 결정
    lib.sk5_decide.argtypes = [P, c_int, c_int, P, P, c_int, P, c_double, P, c_int, c_int, P, P, I]
    lib.sk5_decide.restype = c_int
    # 미분 (시험용)
    lib.sk5_derivs.argtypes = [P, c_int, c_int, P, c_int, P, c_int, P]
    lib.sk5_derivs.restype = c_int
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


# 가능(): C 커널5 를 쓸 수 있는가
def 가능():
    return 불러오기() is not None


# 환경배열(env): 환경5 → 숫자 배열 (환경3 부분 16 + 10n, 그 뒤 필터 3 · 최대힘률 · 최대끝저크)
def 환경배열(env):
    return tuple(_환경배열3(env)) + tuple(env.필터) + (env.최대힘률, env.최대끝저크)


# 공통 배열 만들기
def _배열(env, 역사, 구들):
    D = ctypes.c_double
    e = 환경배열(env)
    n = len(env.L)
    h = [x for v in 역사 for x in v] or [0.0]
    구 = [x for c in 구들 for x in (c.x, c.y, c.z, c.반지름)] or [0.0]
    return (D * len(e))(*e), len(e), n, (D * len(h))(*h), len(역사), (D * len(구))(*구), len(구들)


# 가능표(env, q, 역사, v1, 여유, 구들, 허용): (가능표 8개, 칸 수, 점 수) 또는 None (커널 없음 · 입력 오류)
def 가능표(env, q, 역사, v1, 여유, 구들=(), 허용값=None):
    lib = 불러오기()
    if lib is None:
        return None
    D = ctypes.c_double
    ea, el, n, ha, H, sa, ns = _배열(env, 역사, 구들)
    f = (ctypes.c_int * 제약수)()
    info = (ctypes.c_int * 2)()
    with _부름자물쇠:
        r = lib.sk5_table(ea, el, n, (D * n)(*q), ha, H, (D * n)(*v1), D(여유), sa, ns, D(허용 if 허용값 is None else 허용값), f, info)
    if r != 0:
        return None
    return tuple(bool(x) for x in f), info[0], info[1]


# 결정(env, q, 역사, 명령, 여유, 구들, 반복): (s, v, 가능표, 반환코드) 또는 None
def 결정(env, q, 역사, 명령, 여유, 구들=(), 반복=10):
    lib = 불러오기()
    if lib is None:
        return None
    D = ctypes.c_double
    ea, el, n, ha, H, sa, ns = _배열(env, 역사, 구들)
    s = D()
    v = (D * n)()
    f = (ctypes.c_int * 제약수)()
    with _부름자물쇠:
        r = lib.sk5_decide(ea, el, n, (D * n)(*q), ha, H, (D * n)(*명령), D(여유), sa, ns, 반복, ctypes.byref(s), v, f)
    return s.value, tuple(v), tuple(bool(x) for x in f), r


# 미분들(env, 역사, v1, p): 점 p 의 Δq^{(m)} (5, n) 과 칸 수 — 시험용
def 미분들(env, 역사, v1, p):
    lib = 불러오기()
    if lib is None:
        return None
    D = ctypes.c_double
    ea, el, n, ha, H, _, _ = _배열(env, 역사, ())
    out = (D * (5 * n))()
    with _부름자물쇠:
        L = lib.sk5_derivs(ea, el, n, ha, H, (D * n)(*v1), p, out)
    return [[out[m * n + i] for i in range(n)] for m in range(5)], L
