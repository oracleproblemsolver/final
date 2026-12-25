# [초보 안내] 이 파일은 '격리 판정' — 믿을 수 없는 패턴이 들어간 판정을 따로 떨어진 프로세스(자식 프로그램)에서 돌린다.
# 자식 쪽에서 무한 루프를 돌거나 메모리를 다 먹거나 파일을 건드리려 해도, 부모(원래 프로그램)는 멀쩡하고
# 결과로 '자원초과' 나 '칸오류' 값만 받는다. 자식을 만드는 방법은 상황에 따라 fork / 새 프로세스 중에서 고른다.
"""격리 — 판정을 별도 프로세스에서 (자원 상한 · 시간 상한 · 모래상자 · 프로세스 병렬)

    격리판정(판정기클래스, 항목들, 초, 메모리, 주입)
        자식 프로세스에서 메모리 상한·CPU 시간 상한을 걸고, 모래상자(틀.모래상자: fd 정리 → seccomp → 감사 훅)를 건 뒤 일괄판정을 돌린다.
        부모는 '초'만 기다린다. 무한 루프·메모리 폭주·인터프리터를 죽이는 패턴도 부모는 멀쩡하고, 결과는 자원초과(503) 값이 된다.
        파일·네트워크·프로세스에 닿으려는 실행 중 경로(바이트코드 검사가 못 보는 것)는 모래상자가 막고, 그 판정은 칸오류 값이 된다.
        관찰 상태는 자식에 남는다 (결과만 돌아온다) — 요청 하나 = 판정기 하나인 서버에 맞다.

    자식을 만드는 방식 (격리방식 이 고른다, 결과는 어느 방식이든 같다)
        fork       POSIX 이고 이 프로세스의 스레드가 하나일 때. 가장 빠르다. (스레드가 하나면 Python 3.12 의 fork 경고 대상이 아니다)
        새프로세스  스레드가 여럿이거나 Windows 일 때. `python -I` 새 인터프리터를 띄우고 (판정기, 주입, 항목들) 을 표준입력으로 보낸다.
                   이름으로 찾을 수 없는 클래스·함수(조합 결과, 함수 안·__main__ 에서 정의한 패턴)는 값으로 보내
                   (클래스 = 이름·부모·칸들, 함수 = 바이트코드·쓰는 전역·클로저) 자식에서 다시 만든다 (다시 만들 때 정의 검사를 다시 지난다). POSIX 는 자식이 스스로 rlimit 를 걸고, Windows 는 부모가
                   표준입력을 쓰기 전에 Job Object (메모리·CPU 시간·자식 프로세스 금지·닫으면 죽음) 에 넣는다 — 패턴 코드는
                   표준입력을 다 읽은 뒤에야 돌기 시작하므로 틈이 없다.
        fork(여럿)  스레드가 여럿인데 값으로도 보낼 수 없을 때(자기 자신을 전역으로 부르는 순환 등)만, POSIX 에서. 마지막 수단.
        같은프로세스 Windows 에서 그럴 때만. 결과는 같고 격리만 없다.
        거부된조합  조합 검사에서 거부된 판정기: 패턴 코드가 돌지 않고 조합거부 값만 내므로 격리할 것이 없다.

    병렬일괄(판정기, 항목들, K)
        항목을 K조각으로 나눠 fork 한 자식 K개가 계산하고(GIL 밖에서 진짜 병렬), 부모가 입력 순서로 모아 관찰에 알린다.
        상태적·판정 범위 상태·캐시·실행 패턴이 없는 조합만 (판정틀.가속가능) — 그래서 결과가 순차와 같다.
        스레드가 여럿이면 fork 하지 않고 순차로 돈다 (결과는 같다).
"""
import io
# multiprocessing: 자식 프로세스를 만들고 결과를 주고받는 도구
import multiprocessing as mp
# os: 프로세스 종료(_exit)·파일 기술자 등
import os
# pickle: 파이썬 객체를 바이트로 바꾸고(보내기) 되돌리는(받기) 도구
import pickle
# subprocess: 다른 프로그램(여기서는 새 파이썬)을 실행하는 도구
import subprocess
# sys: 파이썬 실행 정보 (모듈 목록, 경로)
import sys
# threading: 지금 스레드 수 세기
import threading

# 모래상자: 자식이 파일·네트워크에 닿지 못하게 막는 장치
from 틀 import 모래상자
# 결과 종류들
from 틀.결과 import 사건, 자원초과, 칸오류

# resource(자원 상한 걸기)와 fork 는 리눅스·맥에만 있다.
try:
    import resource
    # fork: 지금 프로그램을 통째로 복제해 자식을 만드는 방식
    _포크 = mp.get_context("fork")
# 윈도우처럼 없으면 None 으로 표시
except (ImportError, ValueError):                            # Windows 등
    resource = _포크 = None

# _뿌리: 프로젝트 폴더 경로
_뿌리 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 마지막: 마지막 격리 판정이 어떤 방식으로 돌았고 모래상자가 걸렸는지 (확인용)
마지막 = {"방식": None, "모래상자": None}


# 스레드수(): 이 프로그램 안에서 동시에 도는 실행 흐름(스레드)의 수
def 스레드수():
    """이 프로세스의 OS 스레드 수 (리눅스는 /proc, 그 밖은 파이썬 스레드 수)"""
    # 리눅스는 /proc/self/status 파일에 'Threads: 숫자' 가 있다.
    try:
        with open("/proc/self/status") as f:
            # 줄마다 보다가
            for 줄 in f:
                # Threads 줄을 찾으면
                if 줄.startswith("Threads:"):
                    # 숫자를 꺼내 돌려준다
                    return int(줄.split()[1])
    # 파일이 없으면(리눅스가 아님)
    except OSError:
        pass
    # 파이썬이 아는 스레드 수
    return threading.active_count()


# 아래는 '판정기를 새 프로세스로 보내기' — 새 파이썬에 판정기 클래스와 입력을 바이트로 바꿔 보낸다.
# ── 판정기를 새 프로세스로 보내기 ──
# builtins: 파이썬 기본 함수 모음
import builtins  # noqa: E402
# marshal: 함수의 컴파일된 코드를 바이트로 바꾸는 도구
import marshal  # noqa: E402
# types: 함수·셀(클로저 칸)·모듈 타입
import types  # noqa: E402


# _클래스복원: 받는 쪽에서 클래스를 다시 만든다 (메타클래스(이름, 부모들, 속성들)). 만드는 순간 정의 검사가 다시 돈다.
def _클래스복원(메타, 이름, 부모들, 칸들, 모듈):
    칸들 = dict(칸들)
    # 어느 모듈 소속인지 적어 준다
    칸들["__module__"] = 모듈
    return 메타(이름, 부모들, 칸들)


# _함수복원: 받는 쪽에서 함수를 다시 만든다 (바이트코드 + 쓰는 전역 이름 + 기본값 + 클로저 값)
def _함수복원(코드, 전역, 이름, 기본값, 키기본값, 칸값들, 모듈, 이름경로, 속성):
    # 함수가 쓸 전역 이름표: 기본 함수 + 모듈 이름
    g = {"__builtins__": builtins, "__name__": 모듈}
    # 보내온 전역 값들을 더한다
    g.update(전역)
    # 클로저 칸(셀)들을 다시 만든다
    칸들 = tuple(types.CellType(v) for v in 칸값들) if 칸값들 is not None else None
    # 코드 바이트를 되살려 함수 객체를 만든다
    f = types.FunctionType(marshal.loads(코드), g, 이름, 기본값, 칸들)
    # 키워드 기본값·모듈·전체 이름도 되돌린다
    f.__kwdefaults__, f.__module__, f.__qualname__ = 키기본값, 모듈, 이름경로
    # 함수에 붙어 있던 속성도
    f.__dict__.update(속성)
    return f


# _모듈(이름): 모듈은 이름만 보내고 받는 쪽에서 다시 import 한다
def _모듈(이름):
    import importlib
    return importlib.import_module(이름)


# _쓰는이름(코드): 코드(와 안쪽 코드)가 쓰는 이름 전부 — 필요한 전역만 골라 보내려고
def _쓰는이름(코드):
    이름들 = set(코드.co_names)
    for c in 코드.co_consts:
        if isinstance(c, types.CodeType):
            이름들 |= _쓰는이름(c)
    return 이름들


# _찾을수있나(obj): 받는 쪽에서 '모듈.이름' 으로 그대로 찾을 수 있는 클래스·함수인가?
def _찾을수있나(obj):
    # 그 객체의 모듈
    모듈 = sys.modules.get(getattr(obj, "__module__", None) or "")
    # 모듈이 없거나 __main__(실행한 스크립트 자체)이면 찾을 수 없다
    if 모듈 is None or obj.__module__ == "__main__":
        return False
    # 모듈에서 점(.)으로 이어진 이름을 따라가 본다
    v = 모듈
    for 조각 in obj.__qualname__.split("."):
        v = getattr(v, 조각, None)
    # 따라간 끝이 바로 그 객체면 찾을 수 있다
    return v is obj


# _보내기: pickle 의 Pickler 를 상속해, 이름으로 못 찾는 클래스·함수를 '값으로' 보내도록 고친 것
class _보내기(pickle.Pickler):
    """이름으로 찾을 수 없는 클래스·함수(조합 이 만든 클래스, 함수 안·__main__ 에서 정의한 패턴)는 값으로 보낸다:
    클래스 = (메타클래스, 이름, 부모, 칸들), 함수 = (바이트코드, 쓰는 전역만, 기본값, 클로저 값). 모듈은 이름으로.
    받는 쪽에서 클래스를 다시 만들 때 정의 검사(바이트코드 허용 목록)를 다시 지난다."""

    # reducer_override: 객체 하나를 보낼 때마다 불린다. NotImplemented 를 돌려주면 pickle 기본 방식을 쓴다.
    def reducer_override(self, obj):
        # 모듈은 이름으로
        if isinstance(obj, types.ModuleType):
            return _모듈, (obj.__name__,)
        # 함수인데
        if isinstance(obj, types.FunctionType):
            # 이름으로 찾을 수 있으면 기본 방식(이름만 보냄)
            if _찾을수있나(obj):
                return NotImplemented
            # 아니면 코드째로 보낸다
            코드 = obj.__code__
            # 그 함수가 실제로 쓰는 전역 이름만 골라서
            전역 = {k: obj.__globals__[k] for k in sorted(_쓰는이름(코드)) if k in obj.__globals__ and k != "__builtins__"}
            # 클로저 값들
            칸값들 = None if obj.__closure__ is None else [c.cell_contents for c in obj.__closure__]
            # _함수복원 으로 되살릴 재료
            return _함수복원, (marshal.dumps(코드), 전역, obj.__name__, obj.__defaults__, obj.__kwdefaults__, 칸값들,
                           obj.__module__, obj.__qualname__, dict(obj.__dict__))
        # 클래스가 아니거나 기본 클래스거나 이름으로 찾을 수 있으면 기본 방식
        if not isinstance(obj, type) or obj.__module__ == "builtins" or _찾을수있나(obj):
            return NotImplemented
        # 클래스 속성들 (자동으로 생기는 특수 이름은 뺌)
        칸들 = {k: v for k, v in vars(obj).items() if k not in ("__dict__", "__weakref__", "__module__", "__qualname__")}
        # _클래스복원 으로 되살릴 재료
        return _클래스복원, (type(obj), obj.__name__, obj.__bases__, 칸들, obj.__module__)


# 묶기(값): 값을 바이트로 바꾼다. 보낼 수 없으면 None.
def 묶기(값):
    """보낼 수 있으면 바이트열, 아니면 None"""
    # 메모리 속 바이트 파일
    b = io.BytesIO()
    try:
        # 위의 _보내기 로 쓴다
        _보내기(b, protocol=pickle.HIGHEST_PROTOCOL).dump(값)
    # 보낼 수 없는 것이 있으면
    except (pickle.PicklingError, TypeError, AttributeError, RecursionError, ValueError):
        return None
    # 다 쓴 바이트
    return b.getvalue()


# 격리방식(D, 주입, 항목들): 상황에 맞는 자식 만들기 방식을 고른다.
def 격리방식(D, 주입, 항목들):
    """(방식, 보낼 바이트열 또는 None)"""
    # 조합이 거부된 판정기는 패턴 코드가 돌지 않으므로 격리할 필요가 없다
    if getattr(D, "조합문제", None):                          # 거부된 조합: 패턴 코드가 한 줄도 돌지 않고 조합거부 값만 낸다
        return "거부된조합", None
    # fork 가 가능하고 스레드가 하나뿐이면 fork (가장 빠르다)
    if _포크 is not None and 스레드수() == 1:
        return "fork", None
    # 그 밖에는 판정기를 바이트로 묶어 본다
    덩이 = 묶기((D, 주입, 항목들))
    # 묶을 수 있으면 새 파이썬 프로세스로 보낸다
    if 덩이 is not None:
        return "새프로세스", 덩이
    # 묶을 수도 없으면: fork 가 되면 fork(마지막 수단), 안 되면 같은 프로세스(격리 없음)
    return ("fork(여럿)", None) if _포크 is not None else ("같은프로세스", None)        # 값으로도 보낼 수 없을 때만 (순환 참조 등)


# 아래는 '자식 쪽' 에서 하는 일
# ── 자식 쪽 ──
# _자원상한: 메모리(주소 공간)와 CPU 시간에 상한을 건다. 넘으면 운영체제가 막거나 끝낸다.
def _자원상한(메모리, cpu초):
    if resource is not None:
        resource.setrlimit(resource.RLIMIT_AS, (메모리, 메모리))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu초, cpu초 + 1))


# _미리: 판정 도중에 늦게 import 되는 모듈들 — 모래상자를 걸면 새 import 가 막히므로 미리 불러 둔다
_미리 = ("틀.가속", "틀.봉인", "틀.생성검사", "틀.칸", "틀.결과")
# 로봇 쪽 판정이면 이것도 미리
_미리_로봇 = ("로봇.결과",)


# _판정: 모래상자를 걸기 전에 할 준비 — 모듈 미리 불러오기, 판정기 만들기
def _판정(D, 주입, 항목들):
    """모래상자 전에: 판정기를 만들고, 틀이 판정 중에 늦게 부르는 모듈을 미리 불러 둔다 (모래상자 안에서는 새 import 가 막힌다)"""
    # importlib: 이름으로 모듈을 불러오는 도구
    import importlib
    # 미리 불러올 모듈들 (로봇 모듈이 쓰이고 있으면 로봇.결과 도)
    for 이름 in _미리 + (_미리_로봇 if any(m.split(".")[0] == "로봇" for m in list(sys.modules)) else ()):
        importlib.import_module(이름)
    # 판정기 객체 만들기
    판정기 = D(**주입)
    # 결과를 보낼 때 쓰는 pickle 기능도 한 번 써 두어 미리 준비
    pickle.dumps([자원초과("x", "y"), 칸오류("x", "y"), 1.0])            # 결과를 돌려보낼 때 필요한 것을 모래상자 전에 다 불러 둔다
    return 판정기


# _자식: fork 방식의 자식이 실행하는 함수
def _자식(연결, D, 주입, 항목들, 메모리, cpu초):
    try:
        # 자원 상한 걸기
        _자원상한(메모리, cpu초)
        # 판정기 준비
        판정기 = _판정(D, 주입, 항목들)
        # 모래상자 걸기 — 결과를 보낼 통로(연결)만 남기고 나머지 파일·통로를 닫는다
        상태 = 모래상자.걸기(남길=[연결.fileno()])
        # 판정하고 결과를 부모에게 보낸다
        연결.send(("결과", 판정기.일괄판정(항목들), 상태))
    # 어떤 실패든 부모에게 예외 이름만 보낸다
    except BaseException as e:                              # noqa: BLE001 — 자식의 어떤 실패도 부모에게 이름만
        try:
            연결.send(("오류", type(e).__name__, None))
        except BaseException:                               # noqa: BLE001
            pass
    # finally: 반드시 통로를 닫고
    finally:
        try:
            연결.close()
        finally:
            # 자식 프로세스를 곧바로 끝낸다
            os._exit(0)


# _원격: '새 프로세스' 방식의 자식이 실행하는 함수 — 표준입력으로 재료를 받고 표준출력으로 결과를 보낸다
def _원격():
    """새프로세스 방식의 자식: 표준입력 = pickle((sys.path, 메모리, cpu초, 덩이)) → 표준출력 = pickle(결과)"""
    # 표준출력(1번)을 바이트 쓰기용으로
    밖 = os.fdopen(1, "wb", closefd=False)
    try:
        # 부모가 보낸 (경로, 메모리, CPU, 덩이) 를 읽는다
        경로, 메모리, cpu초, 덩이 = pickle.loads(sys.stdin.buffer.read())
        # 부모와 같은 모듈 검색 경로
        sys.path[:] = 경로
        # 자원 상한
        _자원상한(메모리, cpu초)
        # 판정기 클래스·주입·항목들을 되살린다
        D, 주입, 항목들 = pickle.loads(덩이)
        # 준비
        판정기 = _판정(D, 주입, 항목들)
        # 모래상자 (표준출력만 남김)
        상태 = 모래상자.걸기(남길=[1])
        # 판정
        나온 = ("결과", 판정기.일괄판정(항목들), 상태)
    # 실패하면 예외 이름
    except BaseException as e:                              # noqa: BLE001
        나온 = ("오류", type(e).__name__, None)
    # 결과를 바이트로
    try:
        글 = pickle.dumps(나온)
    # 바이트로 못 바꾸면 그 예외 이름
    except BaseException as e:                              # noqa: BLE001
        글 = pickle.dumps(("오류", type(e).__name__, None))
    # 표준출력에 쓰고
    밖.write(글)
    밖.flush()
    # 끝
    os._exit(0)


# 아래는 윈도우용 Job Object — 윈도우에서 자식 프로세스의 메모리·CPU·자식 만들기를 제한하는 장치
# ── Windows Job Object ──
# _잡구조(): 윈도우 API 가 받는 구조체 모양을 ctypes 로 정의한다 (C 언어 구조체와 같은 배치)
def _잡구조():
    # ctypes: C 함수·구조체를 파이썬에서 다루는 도구
    import ctypes
    # C 의 정수 타입들 (64비트 정수, 크기 정수, 32비트 부호 없는 정수 ...)
    from ctypes import c_int64, c_size_t, c_uint32, c_uint64

    # 기본 한도 구조체 (JOBOBJECT_BASIC_LIMIT_INFORMATION)
    class 기본(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", c_int64), ("PerJobUserTimeLimit", c_int64), ("LimitFlags", c_uint32),
                    ("MinimumWorkingSetSize", c_size_t), ("MaximumWorkingSetSize", c_size_t), ("ActiveProcessLimit", c_uint32),
                    ("Affinity", c_size_t), ("PriorityClass", c_uint32), ("SchedulingClass", c_uint32)]

    # 입출력 횟수 구조체 (IO_COUNTERS)
    class 입출력(ctypes.Structure):
        _fields_ = [(n, c_uint64) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    # 확장 한도 구조체 (JOBOBJECT_EXTENDED_LIMIT_INFORMATION) — 위 둘 + 메모리 한도
    class 확장(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", 기본), ("IoInfo", 입출력), ("ProcessMemoryLimit", c_size_t),
                    ("JobMemoryLimit", c_size_t), ("PeakProcessMemoryUsed", c_size_t), ("PeakJobMemoryUsed", c_size_t)]
    # 확장 구조체 타입을 돌려준다
    return 확장


# 윈도우 API 의 플래그 값들: 프로세스 시간 한도, 동시 프로세스 수 한도
JOB_OBJECT_LIMIT_PROCESS_TIME, JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x2, 0x8
# 메모리 한도, 처리 안 된 예외 시 종료, 핸들을 닫으면 종료
JOB_OBJECT_LIMIT_PROCESS_MEMORY, JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x100, 0x400, 0x2000
# SetInformationJobObject 에 넘길 '정보 종류' 번호 (확장 한도 = 9)
JobObjectExtendedLimitInformation = 9


# 잡한도(메모리, cpu초): 윈도우 Job Object 에 넣을 한도 값을 채운 구조체를 만든다.
def 잡한도(메모리, cpu초):
    """Job Object 확장 한도 구조체 (Windows 가 아니어도 만들 수 있다 — 배치 시험용)"""
    # 빈 구조체 하나
    한도 = _잡구조()()
    # 기본 한도 부분
    b = 한도.BasicLimitInformation
    # 켤 한도들: 시간·프로세스 수·메모리·예외 시 종료·닫으면 종료 (| 는 비트를 합치는 연산)
    b.LimitFlags = (JOB_OBJECT_LIMIT_PROCESS_TIME | JOB_OBJECT_LIMIT_ACTIVE_PROCESS | JOB_OBJECT_LIMIT_PROCESS_MEMORY
                    | JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
    # CPU 시간 한도 (윈도우는 100 나노초 단위)
    b.PerProcessUserTimeLimit = int(cpu초 * 10_000_000)      # 100ns 단위
    # 동시에 돌 수 있는 프로세스 1개 = 자식이 또 다른 프로세스를 만들 수 없다
    b.ActiveProcessLimit = 1                                # 자식 프로세스를 만들 수 없다
    # 메모리 한도 (바이트)
    한도.ProcessMemoryLimit = 메모리
    return 한도


# _잡에넣기(p, ...): 윈도우에서 자식 프로세스 p 를 한도가 걸린 Job 에 넣는다.
def _잡에넣기(p, 메모리, cpu초):
    import ctypes
    # 윈도우 kernel32.dll 을 불러온다
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    # CreateJobObjectW 가 돌려주는 값의 타입(포인터)을 알려 준다
    k32.CreateJobObjectW.restype = ctypes.c_void_p
    # Job 만들기
    잡 = k32.CreateJobObjectW(None, None)
    # 한도 구조체
    한도 = 잡한도(메모리, cpu초)
    # Job 에 한도를 설정 (실패하면 예외)
    if not 잡 or not k32.SetInformationJobObject(ctypes.c_void_p(잡), JobObjectExtendedLimitInformation,
                                                 ctypes.byref(한도), ctypes.sizeof(한도)):
        raise OSError(ctypes.get_last_error(), "Job Object 한도 실패")
    # 자식 프로세스를 Job 에 넣는다 (실패하면 예외)
    if not k32.AssignProcessToJobObject(ctypes.c_void_p(잡), ctypes.c_void_p(int(p._handle))):
        raise OSError(ctypes.get_last_error(), "Job Object 넣기 실패")
    # Job 핸들을 돌려준다 (나중에 닫으려고)
    return 잡


# _새프로세스: 새 파이썬을 띄워 덩이(판정 재료)를 보내고 결과를 받는다.
def _새프로세스(덩이, 항목수, 초, 메모리, cpu초):
    # 실행할 명령: 파이썬 -I(바깥 설정 무시) -c "틀.격리._원격() 실행"
    명령 = [sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {_뿌리!r}); from 틀.격리 import _원격; _원격()"]
    # 자식을 띄운다 (표준입력·표준출력을 파이프로 연결, 오류 출력은 버림)
    p = subprocess.Popen(명령, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    # 윈도우 Job 핸들
    잡 = None
    try:
        # 윈도우면 재료를 보내기 '전에' Job 에 넣는다 — 자식은 재료를 다 읽기 전에는 패턴 코드를 돌리지 않으므로 틈이 없다
        if os.name == "nt":
            잡 = _잡에넣기(p, 메모리, cpu초)
        # 재료를 보내고 결과를 기다린다 (시간 상한 + 0.5초)
        try:
            out, _ = p.communicate(pickle.dumps((list(sys.path), 메모리, cpu초, 덩이)), timeout=초 + 0.5)
        # 시간을 넘기면
        except subprocess.TimeoutExpired:
            # 자식을 강제로 끝내고
            p.kill()
            # 남은 출력을 정리하고
            p.communicate()
            # 모든 항목을 '시간 초과' 로
            return [자원초과("시간", f"{초:g}초를 넘음") for _ in range(항목수)]
    # 무엇이 되든 Job 핸들은 닫는다
    finally:
        if 잡:
            import ctypes
            ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(잡))
    # 받은 바이트를 결과로 되살린다
    try:
        return pickle.loads(out) if out else None
    # 망가진 출력이면 None (위에서 자원초과로 처리)
    except Exception:                                       # noqa: BLE001
        return None


# 격리판정(D, 항목들, 초, 메모리, 주입): 판정기 클래스 D 로 항목들을 격리해서 판정한다. 이 파일의 대표 함수.
def 격리판정(D, 항목들, 초=5.0, 메모리=2 * 1024 ** 3, 주입=None):
    # 목록으로
    항목들 = list(항목들)
    # 주입이 없으면 빈 사전
    주입 = 주입 or {}
    # 방식 고르기
    방식, 덩이 = 격리방식(D, 주입, 항목들)
    # 마지막 기록
    마지막["방식"], 마지막["모래상자"] = 방식, None
    # CPU 시간 상한 = 기다리는 시간 + 1초 (정수, 최소 1)
    cpu초 = max(1, int(초) + 1)
    # 격리가 필요 없거나 불가능하면 이 프로세스에서 그냥 판정
    if 방식 in ("같은프로세스", "거부된조합"):
        return D(**주입).일괄판정(항목들)
    # 새 프로세스 방식
    if 방식 == "새프로세스":
        # 띄워서 결과 받기
        나온 = _새프로세스(덩이, len(항목들), 초, 메모리, cpu초)
        # 목록이면 정상 결과
        if isinstance(나온, list):
            return 나온
    # fork 방식
    else:
        # 부모↔자식 통로(파이프) 만들기 (한 방향)
        부모, 자식 = _포크.Pipe(duplex=False)
        # 자식 프로세스 준비 (daemon = 부모가 끝나면 같이 끝남)
        p = _포크.Process(target=_자식, args=(자식, D, 주입, 항목들, 메모리, cpu초), daemon=True)
        # 시작
        p.start()
        # 부모 쪽에서는 자식용 끝을 닫는다
        자식.close()
        나온 = None
        # '초' 동안 결과가 오기를 기다린다
        if 부모.poll(초):
            try:
                # 결과 받기
                나온 = 부모.recv()
            # 통로가 끊겼으면 None
            except (EOFError, OSError):
                나온 = None
        # 시간 안에 안 오면
        else:
            # 자식을 죽이고
            p.kill()
            p.join(1)
            부모.close()
            # 모든 항목을 '시간 초과' 로
            return [자원초과("시간", f"{초:g}초를 넘음") for _ in 항목들]
        # 자식이 끝나기를 잠깐 기다리고
        p.join(1)
        # 통로를 닫는다
        부모.close()
    # 결과 없이 끝났으면 메모리·CPU 상한에 걸려 운영체제가 끝낸 것
    if 나온 is None:
        return [자원초과("자원", "자식 프로세스가 결과 없이 끝남 (메모리·CPU 상한)") for _ in 항목들]
    # (종류, 값, 모래상자 상태)
    종류, 값, 상태 = 나온
    # 정상 결과면
    if 종류 == "결과":
        # 모래상자 상태를 기록하고
        마지막["모래상자"] = 상태
        # 결과 목록을 돌려준다
        return 값
    # 메모리 부족 예외였으면 메모리 초과
    if 값 == "MemoryError":
        return [자원초과("메모리", f"{메모리 / 1024 ** 3:g}GB 를 넘음") for _ in 항목들]
    # 그 밖의 예외는 칸오류
    return [칸오류("격리", f"격리 프로세스 예외 {값}") for _ in 항목들]


# _대상: 병렬 일괄에서 자식들이 쓸 판정기를 담아 두는 자리 (fork 하면 자식에게 그대로 복사된다)
_대상 = [None]


# _조각(범위): 자식 하나가 맡은 범위(시작, 끝)의 항목들을 판정
def _조각(범위):
    판정기 = _대상[0]
    return 판정기.일괄판정([판정기._병렬항목[i] for i in range(*범위)])


# 병렬일괄(판정기, 항목들, K): 항목들을 K 조각으로 나눠 K 개 프로세스가 동시에 계산한다.
def 병렬일괄(판정기, 항목들, K):
    # fork 가 안 되거나 K 가 1 이하거나 항목이 너무 적거나 스레드가 여럿이면 그냥 차례로
    if _포크 is None or K <= 1 or len(항목들) < 2 * K or 스레드수() != 1:
        return 판정기.일괄판정(항목들)
    # 자식들이 볼 판정기와 항목들을 걸어 둔다
    _대상[0] = 판정기
    판정기._병렬항목 = 항목들
    # 항목들을 K 조각으로 나눌 경계 번호들
    경계 = [round(i * len(항목들) / K) for i in range(K + 1)]
    # K 개 프로세스 풀(일꾼 모음)을 만들어
    with _포크.Pool(K) as 풀:
        # 조각마다 나눠 계산 (map 은 결과를 조각 순서대로 돌려준다)
        조각들 = 풀.map(_조각, list(zip(경계[:-1], 경계[1:])))
    # 정리
    _대상[0] = None
    del 판정기._병렬항목
    # 조각별 결과를 이어 하나의 목록으로
    결과 = [r for 조각 in 조각들 for r in 조각]
    # 관찰자 알림은 부모에서 입력 순서대로
    for x, r in zip(항목들, 결과):                            # 관찰: 부모에서 입력 순서로
        if not isinstance(x, 사건):
            판정기._판정알림(판정기._입구(x if isinstance(x, tuple) else (x, None, None, None)), r)
    # 결과
    return 결과
