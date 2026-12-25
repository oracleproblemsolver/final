# [초보 안내] '커널' 폴더 — 안전 핵심 계산을 C 언어로 한 번 더 짠 것(두 번째 채널)을 컴파일하고 파이썬에서 부른다.
# 같은 계산을 다른 언어·다른 구현으로 두 번 해서 결과가 비트 단위로 같은지 비교하면, 한쪽의 버그나 컴파일러 문제를 잡을 수 있다.
"""커널 — 안전 핵심 계산의 C 구현(두 번째 채널)을 빌드하고 부른다

    빌드: 처음 쓸 때 gcc 로 공유 라이브러리를 만든다 (소스 해시로 이름을 지어 바뀌면 다시 빌드).
          플래그는 '같은 비트' 를 위한 것: -ffp-contract=off -fno-fast-math, 경고는 모두 오류.
    부름: 기본배율(env, q, 명령, δ) → 5개 배율 (관절속도 · 끝속도 · 관절한계 · 작업공간 · 접촉힘) 또는 None(커널 없음)
컴파일러가 없으면 가능() 이 False 이고, 이중채널을 요구하는 틀은 조합 시점에 거부된다.
"""
# ctypes: C 함수 부르기
import ctypes
# hashlib: 소스 해시 (바뀌면 다시 빌드)
import hashlib
# os: 경로
import os
# subprocess: gcc 실행
import subprocess
# threading: 동시에 두 번 빌드하지 않게 잠금
import threading

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# C 소스 파일
소스 = os.path.join(여기, "안전커널.c")
# gcc 옵션: C11, 최적화, 곱셈·덧셈을 합치지 않기(fp-contract=off — 파이썬과 비트까지 같게), 빠른 수학 끄기, 공유 라이브러리, 경고를 모두 오류로
플래그 = ["-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", "-fPIC", "-shared", "-Wall", "-Wextra", "-Wpedantic",
        "-Wconversion", "-Wshadow", "-Wdouble-promotion", "-Wcast-qual", "-Wstrict-prototypes", "-Werror"]
# 잠금
_자물쇠 = threading.Lock()
# 빌드 상태 (라이브러리, 오류, 시도했는지)
_상태 = {"lib": None, "오류": None, "시도": False}


# _빌드: C 소스를 공유 라이브러리(.so)로 컴파일하고 함수 모양을 알려 준다
def _빌드():
    # 소스를 읽어
    with open(소스, "rb") as f:
        # 소스 + 옵션의 해시 앞 16 글자 (내용이 바뀌면 이름도 바뀐다)
        해시 = hashlib.sha256(f.read() + " ".join(플래그).encode()).hexdigest()[:16]
    # 빌드 폴더
    폴더 = os.path.join(여기, "_빌드")
    # 없으면 만든다
    os.makedirs(폴더, exist_ok=True)
    # 라이브러리 파일 이름
    so = os.path.join(폴더, f"안전커널_{해시}.so")
    # 아직 없으면
    if not os.path.exists(so):
        # 임시 이름으로 먼저 만들고
        임시 = so + f".{os.getpid()}.tmp"
        # gcc 실행
        r = subprocess.run(["gcc", *플래그, "-o", 임시, 소스, "-lm"], capture_output=True, text=True)
        # 실패하면
        if r.returncode != 0:
            # 오류 메시지로 예외
            raise RuntimeError(r.stderr[-500:])
        # 완성되면 진짜 이름으로
        os.replace(임시, so)
    # 라이브러리 불러오기
    lib = ctypes.CDLL(so)
    # double 2 개짜리 배열 타입
    D2 = ctypes.c_double * 2
    # C 함수 sk_base_scales 의 인자 타입 (환경 18 개, q, 명령, 여유, 결과 5 개)
    lib.sk_base_scales.argtypes = [ctypes.c_double * 18, D2, D2, ctypes.c_double, ctypes.c_double * 5]
    # 돌려주는 타입 (int)
    lib.sk_base_scales.restype = ctypes.c_int
    # 라이브러리
    return lib


# 불러오기: 처음 한 번만 빌드를 시도하고 결과를 기억한다
def 불러오기():
    # 잠그고
    with _자물쇠:
        # 아직 시도 안 했으면
        if not _상태["시도"]:
            # 시도 표시
            _상태["시도"] = True
            try:
                # 빌드
                _상태["lib"] = _빌드()
            # 실패하면 (gcc 없음 등)
            except (OSError, RuntimeError, FileNotFoundError) as e:
                # 오류를 기록
                _상태["오류"] = f"{type(e).__name__}: {str(e)[:200]}"
    # 라이브러리 (실패면 None)
    return _상태["lib"]


# 기본켜짐: 이중 채널을 기본으로 켤지 (환경변수로만 끌 수 있다 — 변이 시험용)
def 기본켜짐():
    """틀의 이중채널 기본값. 변이 시험이 '시험만의 검출력' 을 잴 때만 환경변수 PANJEONG_DUAL_CHANNEL=off 로 끈다."""
    return os.environ.get("PANJEONG_DUAL_CHANNEL", "on") != "off"


# 가능: C 커널을 쓸 수 있는가
def 가능():
    return 불러오기() is not None


# 환경값: 환경 튜플을 C 함수에 넘길 숫자 18 개로 펼친다
def 환경값(env):
    return (env.주기, env.L1, env.L2, env.표면높이, env.강성, env.최대힘, env.최대관절속도, env.최대끝속도,
            env.관절하한[0], env.관절하한[1], env.관절상한[0], env.관절상한[1], env.작업하한[0], env.작업하한[1],
            env.작업상한[0], env.작업상한[1], env.추종오차, env.표면변동)


# 기본배율: 기본 제약 5 개 배율을 C 로 계산 (파이썬 결과와 비교용)
def 기본배율(env, q, 명령, 여유):
    # 라이브러리
    lib = 불러오기()
    # 없으면
    if lib is None:
        # None
        return None
    # 결과를 받을 C 배열
    나온 = (ctypes.c_double * 5)()
    # C 함수 부르기
    r = lib.sk_base_scales((ctypes.c_double * 18)(*환경값(env)), (ctypes.c_double * 2)(*q), (ctypes.c_double * 2)(*명령),
                           ctypes.c_double(여유), 나온)
    # 성공(0)이면 결과, 아니면 모두 0
    return tuple(나온) if r == 0 else (0.0, 0.0, 0.0, 0.0, 0.0)
