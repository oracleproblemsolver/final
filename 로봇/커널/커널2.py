# [초보 안내] 커널2 — 2계 n 관절 결정의 C 구현(안전커널2.c)을 컴파일하고 부른다. 빌드 방식은 커널(__init__.py)과 같다.
"""커널2 — 안전커널2.c (2계·n 관절 결정) 를 빌드하고 부른다. 빌드·플래그 규칙은 커널(안전커널.c)과 같다."""
# ctypes: C 함수 부르기
import ctypes
# hashlib: 소스 해시
import hashlib
# os: 경로
import os
# subprocess: gcc
import subprocess
# threading: 잠금
import threading

# gcc 옵션 (커널과 같은 것)
from 로봇.커널 import 플래그

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# C 소스
소스 = os.path.join(여기, "안전커널2.c")
# 잠금
_자물쇠 = threading.Lock()
# 빌드 상태
_상태 = {"lib": None, "오류": None, "시도": False}


# _빌드: 컴파일하고 함수 모양 알려 주기
def _빌드():
    # 소스 읽기
    with open(소스, "rb") as f:
        # 소스 + 옵션 해시
        해시 = hashlib.sha256(f.read() + " ".join(플래그).encode()).hexdigest()[:16]
    # 빌드 폴더
    폴더 = os.path.join(여기, "_빌드")
    os.makedirs(폴더, exist_ok=True)
    # 라이브러리 파일 이름
    so = os.path.join(폴더, f"안전커널2_{해시}.so")
    # 없으면
    if not os.path.exists(so):
        # 임시 이름으로
        임시 = so + f".{os.getpid()}.tmp"
        # gcc
        r = subprocess.run(["gcc", *플래그, "-o", 임시, 소스, "-lm"], capture_output=True, text=True)
        # 실패
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-800:])
        # 진짜 이름으로
        os.replace(임시, so)
    # 불러오기
    lib = ctypes.CDLL(so)
    # double 포인터 타입
    P = ctypes.POINTER(ctypes.c_double)
    # sk2_decide 인자: 환경 배열, n, q, v앞, 명령, 여유, 원 배열, 원 개수, 결과 s, 결과 v, 결과 가능표
    lib.sk2_decide.argtypes = [P, ctypes.c_int, P, P, P, ctypes.c_double, P, ctypes.c_int, P, P, ctypes.POINTER(ctypes.c_int)]
    # 반환 int
    lib.sk2_decide.restype = ctypes.c_int
    # sk2_table 인자: 환경, n, q, v, 여유, 원, 원 개수, 결과 가능표
    lib.sk2_table.argtypes = [P, ctypes.c_int, P, P, ctypes.c_double, P, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.sk2_table.restype = ctypes.c_int
    # 라이브러리
    return lib


# 불러오기: 한 번만 빌드
def 불러오기():
    with _자물쇠:
        if not _상태["시도"]:
            _상태["시도"] = True
            try:
                _상태["lib"] = _빌드()
            except (OSError, RuntimeError) as e:
                _상태["오류"] = f"{type(e).__name__}: {str(e)[:300]}"
    return _상태["lib"]


# 환경배열: 환경2 를 숫자 배열로 (앞 14 개 + 링크 길이 n + 관절 하한 n + 관절 상한 n)
def 환경배열(env):
    return ((env.주기, env.표면높이, env.강성, env.최대힘, env.최대관절속도, env.최대끝속도, env.작업하한[0], env.작업하한[1],
             env.작업상한[0], env.작업상한[1], env.추종오차, env.표면변동, env.최대가속, env.제동가속)
            + tuple(env.L) + tuple(env.관절하한) + tuple(env.관절상한))


# 결정: C 로 결정 — (배율, 실행 속도, 가능표 6 개, 반환코드)
def 결정(env, q, v앞, 명령, 여유, 원들=()):
    """(s, 실행속도, 가능표(6), 반환코드) 또는 None (커널 없음). 반환코드 1 인증 · 0 제동 · −1 입력 오류"""
    # 라이브러리
    lib = 불러오기()
    # 없으면 None
    if lib is None:
        return None
    # 관절 수
    n = len(env.L)
    # double 타입
    D = ctypes.c_double
    # 환경 배열
    e = 환경배열(env)
    # 원들을 (x, y, 반지름) 으로 펼친 배열 (없으면 0 하나)
    원배열 = [x for c in 원들 for x in (c.x, c.y, c.반지름)] or [0.0]
    # 결과 배율
    s = D()
    # 결과 속도 배열
    v = (D * n)()
    # 결과 가능표
    f = (ctypes.c_int * 6)()
    # C 함수 부르기
    r = lib.sk2_decide((D * len(e))(*e), n, (D * n)(*q), (D * n)(*v앞), (D * n)(*명령), D(여유), (D * len(원배열))(*원배열),
                       len(원들), ctypes.byref(s), v, f)
    # 파이썬 값으로 바꿔 돌려준다
    return s.value, tuple(v), tuple(bool(x) for x in f), r


# 가능표: 주어진 실행 속도의 가능표만 C 로 계산
def 가능표(env, q, v, 여유, 원들=()):
    """(가능표(6), 반환코드) 또는 None — 다른 채널이 고른 실행 속도를 이 채널로 확인"""
    # 라이브러리
    lib = 불러오기()
    if lib is None:
        return None
    # 관절 수
    n = len(env.L)
    # double
    D = ctypes.c_double
    # 환경
    e = 환경배열(env)
    # 원 배열
    원배열 = [x for c in 원들 for x in (c.x, c.y, c.반지름)] or [0.0]
    # 결과
    f = (ctypes.c_int * 6)()
    # C 함수
    r = lib.sk2_table((D * len(e))(*e), n, (D * n)(*q), (D * n)(*v), D(여유), (D * len(원배열))(*원배열), len(원들), f)
    # 가능표와 반환코드
    return tuple(bool(x) for x in f), r
