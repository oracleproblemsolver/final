# [초보 안내] 이 파일은 '엔진' — 패턴을 칸에 끼워 넣는 공통 규칙을 담는다.
# 판정틀(첫 번째 틀), 문서틀(두 번째), 로봇안전틀(세 번째)이 모두 이 엔진 위에 세워진다.
# 엔진이 하는 일 네 가지:
# 1) 정의 검사 — 패턴 클래스를 만드는 순간, 위험한 코드(파일 열기, 전역 변수 쓰기 등)가 없는지 바이트코드를 읽어 검사
# 2) 조합 검사 — 패턴 여러 개를 합칠 때 칸 규칙(한 칸에 하나만 등)을 어기지 않는지 검사
# 3) 실행 — 칸을 부를 때 예외가 나면 칸오류 값으로 바꾸고, 출력이 계약에 맞는지 검사
# 4) 재사용 — 판정기 복제, 상태 저장(스냅샷)과 되돌리기(복원)
"""엔진 — 어떤 '칸 틀'에도 쓰는 패턴 조합 규칙 (판정틀은 이 엔진 위의 한 도메인이다)

틀 하나 = 칸표(칸 → 규칙, 인자) + 계약(칸 → 출력 검사) + 4단 메서드. 엔진이 맡는 것:

    정의    패턴 클래스를 만드는 순간 검사 (raise 없음, cls.정의문제)
              알 수 없는 칸 · 칸 인자 수 · 클래스 몸체의 가변 값 · __init__/__setattr__ 정의 · 선언 형식
              바이트코드 검사(허용 목록): 전역 이름은 허용한 내장·모듈·프로젝트 함수와 클래스·불변 값뿐,
              이중 밑줄·금지 속성(파일·ctypes·프레임) 차단, 전역 쓰기·import 금지, 전역·클로저의 가변 값 차단,
              패턴이 부르는 프로젝트 함수까지 따라가 검사 (틀 자신의 함수는 믿는 기반)
              (패턴 메서드와 그 메서드가 부르는 같은 모듈 함수까지)
              공유는 기억표만 (쓰기 한 번 · 불변 값 · 크기 상한 · 열거 불가)
    조합    틀 클래스를 만드는 순간 검사 (cls.조합문제)
              하나 칸 겹침 · 사슬 칸의 차례가 하나로 정해지지 않음(숫자 순서 + 앞/뒤 관계, 순환 포함) · 같은 이름
    실행    패턴마다 인스턴스 하나 (서로 볼 수 없음), 선언한 상태 이름 말고는 속성을 쓸 수 없음(잠금),
            칸 부르기 = 예외는 칸오류로, 출력은 계약 검사, 관찰은 격리
    재사용  복제(프로토타입) · 스냅샷/복원(메멘토) · 주입 검사

규칙: 사슬(차례대로 변환) · 하나(한 패턴만) · 교집합(모든 마스크 AND) · 모두(모두에게 알림, 실패 격리)
"""
# copy: 객체를 깊게 복사(deepcopy)하는 도구
import copy
# dis: 파이썬 함수를 '바이트코드'(파이썬이 실제로 실행하는 명령 목록)로 풀어 보는 도구 — 위험한 코드 검사에 쓴다
import dis
# inspect: 함수의 인자 목록 등을 알아내는 도구
import inspect
# os: 파일 경로 다루기
import os
# sys: 불러온 모듈 목록(sys.modules) 등 파이썬 실행 환경 정보
import sys
# types: 함수 타입·모듈 타입 등 '타입' 이름들
import types
# deque: 양쪽 끝에서 넣고 빼기 빠른 목록, namedtuple: 이름 붙은 튜플
from collections import deque, namedtuple
# MappingProxyType: 읽기만 되는 사전(dict) 보기 — 바꿀 수 없게 내보낼 때 쓴다
from types import MappingProxyType

# numpy 배열 검사에 쓴다
import numpy as np

# _가변: '바꿀 수 있는(가변)' 값의 타입들. 패턴끼리 몰래 값을 나눠 쓰지 못하게 이런 값은 전역에 둘 수 없다.
_가변 = (list, dict, set, bytearray, deque, np.ndarray)
# 기본메타: 패턴 클래스에 적을 수 있는 '설정용' 이름 목록 (칸 이름이 아닌 것들)
기본메타 = {"이름", "순서", "앞", "뒤", "상태", "상태범위", "성질", "필요", "공유", "병렬", "정의문제", "칸구현", "경고"}
# 성질들: 패턴의 성질 세 가지 — 값(결과를 만듦), 투명(결과를 안 바꿈), 상태적(앞 판정이 뒤 판정에 영향)
성질들 = ("값", "투명", "상태적")
# 위험이름: 패턴 코드에서 쓰면 안 되는 이름들 (코드 실행·파일·시스템·프로세스 등에 닿는 것)
위험이름 = frozenset({"eval", "exec", "compile", "open", "__import__", "globals", "locals", "vars", "getattr", "setattr",
                   "delattr", "breakpoint", "input", "os", "sys", "subprocess", "ctypes", "gc", "importlib", "builtins",
                   "socket", "shutil", "pickle", "marshal", "signal", "threading", "multiprocessing", "inspect", "system",
                   "popen", "_getframe", "f_back", "f_globals", "f_locals"})


# 아래는 '기억표' — 여러 판정기가 함께 쓰는(공유) 값은 오직 이것으로만 허용한다.
# ═══ 기억표: 공유(싱글턴·플라이웨이트)에 쓸 수 있는 유일한 것 ═══
# 불변(v): v 가 '바꿀 수 없는 값' 인가? (수·글자·튜플·읽기 전용 배열 등)
def 불변(v):
    # None·참거짓·정수·실수·복소수·글자·바이트·frozenset 은 바꿀 수 없다.
    if v is None or isinstance(v, (bool, int, float, complex, str, bytes, np.number, frozenset)):
        return True
    # 튜플은 안의 값까지 모두 불변이어야 불변이다.
    if isinstance(v, tuple):
        # all(...) 은 모두 참일 때만 참
        return all(불변(x) for x in v)
    # numpy 배열은 '쓰기 금지' 표시가 있고 파이썬 객체를 담지 않을 때만 불변으로 본다.
    return isinstance(v, np.ndarray) and not v.flags.writeable and v.dtype != object


# 기억표: 계산 결과를 기억하는 특별한 표. 키마다 딱 한 번만 쓰고, 안을 들여다볼(목록 보기) 수 없다.
class 기억표:
    """순수 계산의 기억. 키마다 한 번만 쓰고, 값은 불변이어야 하며, 크기 상한이 있고, 무엇이 들었는지 열거할 수 없다.
    (저장 공간은 클로저 안에만 있다 — 패턴 코드는 이중 밑줄 이름을 쓸 수 없으므로 꺼내 볼 수 없다)"""
    # __slots__: 이 클래스의 객체가 가질 수 있는 속성 이름을 이 네 개로 못 박는다.
    __slots__ = ("꺼내기", "넣기", "크기", "최대")

    # __init__: 기억표를 만들 때 실행. 최대 = 담을 수 있는 최대 개수
    def __init__(self, 최대=512):
        # 진짜 저장 공간 '표' 는 이 함수 안의 지역 변수다 — 밖에서는 이름으로 닿을 수 없다(클로저).
        표 = {}

        # 꺼내기(키): 키에 해당하는 값을 꺼낸다. 없으면 기본값.
        def 꺼내기(키, 기본=None):
            return 표.get(키, 기본)

        # 넣기(키, 값): 값을 저장한다.
        def 넣기(키, 값):
            # 이미 있는 키면 새 값을 무시하고 원래 값을 돌려준다 (한 번만 쓰기).
            if 키 in 표:
                return 표[키]
            # 바꿀 수 있는 값은 넣을 수 없다 — TypeError 예외를 던진다.
            if not 불변(값):
                raise TypeError("기억표에는 불변 값만 (읽기 전용 배열·수·튜플)")
            # 상한보다 적게 들어 있을 때만 저장한다 (넘으면 저장 없이 값만 돌려줌).
            if len(표) < 최대:
                표[키] = 값
            return 값

        # object.__setattr__ 로 직접 속성을 단다 (아래 __setattr__ 이 일반적인 속성 쓰기를 막아 두었기 때문).
        object.__setattr__(self, "꺼내기", 꺼내기)
        object.__setattr__(self, "넣기", 넣기)
        # 크기(): 지금 몇 개 들어 있는지
        object.__setattr__(self, "크기", lambda: len(표))
        object.__setattr__(self, "최대", 최대)

    # __setattr__: '객체.이름 = 값' 을 할 때 불리는 함수. 무조건 오류를 내서 기억표를 바꿀 수 없게 한다.
    def __setattr__(self, k, v):
        raise AttributeError("기억표는 바꿀 수 없음")


# 아래는 '바이트코드 검사' — 패턴 함수가 위험한 일을 하지 않는지 실행 전에 읽어서 검사한다.
# ═══ 바이트코드 검사 ═══
# _코드들: 함수 코드와, 그 안에 들어 있는 안쪽 함수(람다·내부 함수)의 코드까지 하나씩 내놓는다(yield).
def _코드들(코드):
    # yield: 값을 하나 내놓고 잠시 멈췄다가, 다음 값을 달라고 하면 이어서 실행한다 (제너레이터).
    yield 코드
    # co_consts: 코드에 들어 있는 상수들. 안쪽 함수의 코드도 여기에 들어 있다.
    for c in 코드.co_consts:
        if isinstance(c, types.CodeType):
            # yield from: 안쪽 제너레이터가 내놓는 값을 그대로 이어서 내놓는다 (재귀).
            yield from _코드들(c)


# _뿌리: 이 프로젝트 폴더의 경로 (틀 폴더의 부모)
_뿌리 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 허용내장: 패턴이 써도 되는 파이썬 기본 함수 이름들
허용내장 = frozenset({"len", "range", "sum", "min", "max", "abs", "float", "int", "complex", "bool", "str", "repr", "list",
                   "tuple", "dict", "set", "frozenset", "sorted", "reversed", "enumerate", "zip", "map", "filter", "isinstance",
                   "any", "all", "round", "divmod", "pow", "type", "ValueError", "TypeError", "KeyError", "IndexError",
                   "ZeroDivisionError", "ArithmeticError", "Exception", "NotImplemented", "StopIteration"})
# 허용모듈: 패턴이 써도 되는 모듈들 (수학·해시·JSON·정규식·sqlite3 등)
허용모듈 = frozenset({"numpy", "math", "cmath", "계산", "itertools", "hashlib", "hmac", "json", "re", "sqlite3"})
# 허용클래스: 패턴이 써도 되는 표준 라이브러리 클래스들
허용클래스 = frozenset({("collections", "deque"), ("collections", "defaultdict"), ("collections", "namedtuple"),
                     ("concurrent.futures.thread", "ThreadPoolExecutor"), ("types", "MappingProxyType")})
# 금지속성: '점(.)' 뒤에 오면 안 되는 이름들 — 파일 읽기/쓰기(load, save...), 프레임 들여다보기(f_globals...) 등
금지속성 = frozenset({"ctypeslib", "ctypes", "load", "loadtxt", "genfromtxt", "fromfile", "tofile", "save", "savez",
                   "savetxt", "memmap", "lib", "system", "popen", "f_back", "f_globals", "f_locals", "gi_frame", "cr_frame",
                   "tb_frame", "tb_next", "func_globals", "mro"})


# _프로젝트(모듈이름): 그 모듈이 이 프로젝트 폴더 안의 파일인가?
def _프로젝트(모듈이름):
    # 이미 불러온 모듈 목록에서 찾는다.
    m = sys.modules.get(모듈이름)
    # 그 모듈의 파일 경로 (없으면 빈 글자)
    파일 = getattr(m, "__file__", None) or ""
    # 프로젝트 폴더로 시작하고, 가상환경(envs) 안이 아니면 프로젝트 모듈
    return 파일.startswith(_뿌리) and "/envs/" not in 파일


# _틀모듈: 틀 자신의 모듈인가? (계산, 틀, 틀.xxx)
def _틀모듈(모듈이름):
    return 모듈이름 == "계산" or 모듈이름 == "틀" or 모듈이름.startswith("틀.")


# _전역허용(이름, v, f): 함수 f 가 전역 이름 '이름'(값 v)을 써도 되는가?
# 돌려줌: (허용 여부, 더 따라가 검사할 함수, 거부 사유)
def _전역허용(이름, v, f):
    """(허용?, 따라갈 함수 또는 None, 사유)"""
    # 모듈이면: 허용모듈 목록에 있을 때만 허용
    if isinstance(v, types.ModuleType):
        return v.__name__.split(".")[0] in 허용모듈, None, f"허용되지 않은 모듈 '{v.__name__}'"
    # 바꿀 수 있는 값(목록·사전 등)이면 거부 — 패턴끼리 몰래 공유하는 통로가 되므로
    if isinstance(v, _가변):
        return False, None, f"모듈 전역의 가변 값 '{이름}' — 상태 또는 공유(기억표)로 선언"
    # 불변 값이나 읽기 전용 사전이면 허용
    if 불변(v) or isinstance(v, MappingProxyType):
        return True, None, ""
    # 함수나 클래스면: 어디서 온 것인지 본다.
    if isinstance(v, (types.FunctionType, type)):
        # 그 함수/클래스가 정의된 모듈 이름
        모듈 = getattr(v, "__module__", "") or ""
        # 같은 모듈이거나 프로젝트 안(틀 제외)이면 허용 — 단, 함수면 그 함수 안도 따라가서 검사한다.
        if 모듈 == f.__module__ or (_프로젝트(모듈) and not _틀모듈(모듈)):
            return True, (v if isinstance(v, types.FunctionType) else None), ""
        # 틀 자신의 것이면 밑줄로 시작하지 않는 공개 이름만 허용 (틀 내부 함수는 패턴이 쓸 수 없다)
        if _틀모듈(모듈):
            return (not v.__name__.startswith("_")), None, f"틀 내부 이름 '{v.__name__}'"
        # 허용클래스 목록에 있으면 허용
        if isinstance(v, type) and (모듈, v.__name__) in 허용클래스:
            return True, None, ""
        # 파이썬 기본 예외 클래스(ValueError 등)는 허용
        if isinstance(v, type) and issubclass(v, BaseException) and 모듈 == "builtins":
            return True, None, ""
        # 그 밖(프로젝트 밖의 함수·클래스)은 거부
        return False, None, f"프로젝트 밖의 함수·클래스 '{이름}' ({모듈})"
    # 위 어디에도 해당하지 않으면 거부
    return False, None, f"허용되지 않은 전역 '{이름}' ({type(v).__name__})"



# 코드검사(함수): 패턴 함수 하나를 검사해 '문제 목록' 을 돌려준다 (빈 목록 = 문제 없음).
# 깊이 = 따라 들어간 단계(너무 깊으면 멈춤), 본 = 이미 검사한 함수들(무한 반복 방지)
def 코드검사(함수, 깊이=0, 본=None):
    """허용 목록 방식: 패턴 메서드(와 그 메서드가 부르는 프로젝트 함수)가 쓰는 전역 이름은 허용한 내장·모듈·
    프로젝트 함수와 클래스·불변 값뿐. 속성 이름은 이중 밑줄과 금지 속성(파일·ctypes·프레임 접근)을 막는다. import 금지."""
    # 처음 부를 때는 빈 집합으로 시작
    본 = set() if 본 is None else 본
    # 메서드면 안쪽의 진짜 함수(__func__)를 꺼낸다.
    f = getattr(함수, "__func__", 함수)
    # 함수가 아니거나, 이미 봤거나, 너무 깊으면 검사할 것 없음
    if not isinstance(f, types.FunctionType) or f in 본 or 깊이 > 4:
        return []
    # 이번 함수를 '봤음' 에 넣는다.
    본.add(f)
    # 찾은 문제를 모을 목록
    문제 = []
    # 클로저(바깥 함수의 변수를 붙잡은 것)를 하나씩 검사한다.
    for 이름, 칸 in zip(f.__code__.co_freevars, f.__closure__ or ()):
        try:
            # 붙잡은 값 꺼내기
            값 = 칸.cell_contents
        # 아직 값이 안 채워진 칸이면 건너뛴다.
        except ValueError:                                    # 아직 채워지지 않은 클로저 칸
            continue
        # 가변 값을 붙잡았으면 문제
        if isinstance(값, _가변):
            문제.append(f"바깥 함수의 가변 값 '{이름}' ({f.__qualname__}) — 상태 또는 공유(기억표)로 선언")
            continue
        # 클로저 값도 전역과 같은 기준으로 검사
        허용, 따라갈, 사유 = _전역허용(이름, 값, f)               # 클로저로 잡은 것도 전역과 같은 허용 목록으로
        # 허용되지 않으면 문제 목록에 추가
        if not 허용:
            문제.append(f"{사유} (클로저, {f.__qualname__})")
        # 따라갈 함수가 있으면 그 함수도 검사 (재귀)
        elif 따라갈 is not None:
            문제 += 코드검사(따라갈, 깊이 + 1, 본)
    # 이 함수가 쓰는 파이썬 기본 이름표(__builtins__)를 얻는다.
    내장 = f.__globals__.get("__builtins__", {})
    # 사전이 아니면 모듈이므로 vars 로 사전을 꺼낸다.
    내장 = 내장 if isinstance(내장, dict) else vars(내장)
    # 함수 코드와 안쪽 코드 하나하나를 검사
    for 코드 in _코드들(f.__code__):
        # 바이트코드 명령 목록으로 풀기
        명령들 = list(dis.get_instructions(코드))
        # 전역 이름을 읽는 명령(LOAD_GLOBAL)이 가리키는 이름들
        전역 = {i.argval for i in 명령들 if i.opname in ("LOAD_GLOBAL", "LOAD_NAME")}
        # 전역 변수에 쓰거나 지우는 명령이 있으면 문제
        if any(i.opname in ("STORE_GLOBAL", "DELETE_GLOBAL", "STORE_NAME", "DELETE_NAME") for i in 명령들):
            문제.append(f"전역 변수에 쓰기 ({f.__qualname__})")
        # 코드가 쓰는 모든 이름(전역 이름 + 점 뒤의 속성 이름)을 검사
        for 이름 in 코드.co_names:                          # 전역 이름과 속성 이름 모두
            # __로 시작하는 이름(파이썬 내부에 닿는 통로)은 __init__·__name__ 말고 금지
            if 이름.startswith("__") and 이름 not in ("__init__", "__name__"):
                문제.append(f"이중 밑줄 이름 '{이름}' ({f.__qualname__})")
            # 위험한 이름이거나, 금지 속성이면 문제
            elif 이름 in 위험이름 or (이름 in 금지속성 and 이름 not in 전역):
                문제.append(f"위험한 이름 '{이름}' ({f.__qualname__})")
        # 전역 이름 하나하나가 허용되는지 검사
        for 이름 in 전역:
            # 모듈 전역에 있는 이름이면 _전역허용으로 판단
            if 이름 in f.__globals__:
                허용, 따라갈, 사유 = _전역허용(이름, f.__globals__[이름], f)
            # 없으면 파이썬 기본 이름: 허용 목록이나 예외 클래스만 허용
            else:                                            # 내장: 허용 목록의 이름과 예외 클래스만
                b = 내장.get(이름)
                허용 = 이름 in 허용내장 or (isinstance(b, type) and issubclass(b, Exception))
                따라갈, 사유 = None, f"허용되지 않은 내장 이름 '{이름}'"
            # 허용 안 되면 문제
            if not 허용:
                문제.append(f"{사유} ({f.__qualname__})")
            # 따라갈 프로젝트 함수가 있으면 그 안도 검사
            elif 따라갈 is not None:
                문제 += 코드검사(따라갈, 깊이 + 1, 본)
        # import 명령이 있으면 문제 (패턴 안에서는 모듈을 새로 불러올 수 없다)
        if any(i.opname in ("IMPORT_NAME", "IMPORT_FROM") for i in 명령들):
            문제.append(f"패턴 안의 import ({f.__qualname__})")
    # 중복을 없애고 정렬해서 돌려준다.
    return sorted(set(문제))


# 아래는 '패턴기반' — 모든 틀의 패턴이 상속하는 맨 위 클래스
# ═══ 패턴 기반 ═══
# 패턴기반: 칸 이름과 같은 함수를 만들면 그 칸을 채운다. 각 틀은 이것을 상속해 자기 칸표를 정한다.
class 패턴기반:
    """칸 이름의 메서드를 정의하면 그 칸을 채운다. 첫 인자는 패턴 자신('나'). 틀마다 이 클래스를 한 번 상속해
    _칸표·_보조칸을 정한 '그 틀의 패턴'을 만든다 (판정틀의 패턴 = 틀.패턴)."""
    # _칸표: 이 틀의 칸 목록 (각 틀이 덮어쓴다)
    _칸표 = {}
    # _보조칸: 덧붙일 수 있는 보조 칸 목록
    _보조칸 = {}
    # 순서: 사슬 칸에서의 차례 번호 (작을수록 먼저)
    순서 = 0
    # 앞: 이 패턴이 '앞' 에 와야 하는 상대 패턴 이름들
    앞 = ()                  # 이 패턴보다 뒤에 와야 하는 패턴 이름들 (사슬 칸)
    # 뒤: 이 패턴이 '뒤' 에 와야 하는 상대 패턴 이름들
    뒤 = ()                  # 이 패턴보다 앞에 와야 하는 패턴 이름들 (사슬 칸)
    # 상태: {이름: 처음 값을 만드는 함수} — 패턴이 판정 사이에 기억할 값
    상태 = {}
    # 상태범위: '세션'(판정기 하나 동안 유지) 또는 '판정'(판정마다 새로)
    상태범위 = "세션"
    # 성질: 값 / 투명 / 상태적
    성질 = "값"
    # 필요: 판정기를 만들 때 밖에서 넣어 줘야 하는 것의 이름들
    필요 = ()
    # 공유: {이름: 기억표 만드는 함수} — 프로세스 전체가 함께 쓰는 기억표
    공유 = {}
    # 병렬: 실행 칸에서 진짜 스레드를 쓰는가
    병렬 = False

    # __init_subclass__: 누군가 이 클래스를 상속해 새 패턴 클래스를 만들 때마다 자동으로 실행된다 — 여기서 정의 검사를 한다.
    def __init_subclass__(cls, **kw):
        # 부모 쪽의 같은 처리도 해 준다.
        super().__init_subclass__(**kw)
        # 패턴 이름: 따로 적지 않았으면 클래스 이름을 쓴다.
        cls.이름 = vars(cls).get("이름") or cls.__name__
        # 칸구현: {칸 이름: 그 칸을 채운 함수} — 이 패턴이 어떤 칸을 채웠는지 찾아 적어 둔다.
        cls.칸구현 = {}
        # 칸 이름(보조 칸 포함) 하나하나에 대해
        for 칸 in list(cls._칸표) + list(cls._보조칸):
            # 자신부터 부모 쪽으로 올라가며
            for c in cls.__mro__:
                # 패턴기반이나 object(맨 위)에 닿으면 그만 찾는다.
                if c is 패턴기반 or c is object:
                    break
                # 그 클래스에 칸 이름의 함수가 직접 정의돼 있으면
                if 칸 in vars(c) and callable(vars(c)[칸]):
                    # 그 함수를 칸구현에 적고
                    cls.칸구현[칸] = vars(c)[칸]
                    # 더 올라가지 않는다.
                    break
        # 경고: 문제는 아니지만 알려 줄 것 (처음엔 없음)
        cls.경고 = ()
        # 정의문제: 정의 검사에서 찾은 문제들 (비어 있으면 통과). 예외를 던지지 않고 값으로 남긴다.
        cls.정의문제 = tuple(정의검사(cls))
        # 문제는 없는데, 결과를 바꾸는 패턴이 '명세_' 함수(의도 설명)를 하나도 안 적었으면
        if not cls.정의문제 and cls.성질 != "투명" and not 명세들(cls) and any(k in cls.칸구현 for k in cls._칸표):
            # 경고를 남긴다.
            cls.경고 = ("명세 없음: 값을 바꾸는 패턴의 의도는 명세_ 메서드로 적어야 확인된다",)

    # __setattr__: 패턴 객체에 '나.이름 = 값' 을 할 때 불린다. '상태' 로 선언한 이름만 바꿀 수 있게 잠근다.
    def __setattr__(self, 이름, 값):                     # 잠금: 선언한 상태만 바꿀 수 있다
        # 선언하지 않은 이름이면
        if 이름 not in type(self).상태:
            # 오류를 낸다.
            raise AttributeError(f"패턴 {type(self).이름}: 선언하지 않은 속성 '{이름}' (상태 = {{…}} 로 선언)")
        # 선언한 이름이면 실제로 값을 쓴다.
        object.__setattr__(self, 이름, 값)

    # __delattr__: 속성 지우기('del 나.이름')도 막는다.
    def __delattr__(self, 이름):
        raise AttributeError("패턴의 속성은 지울 수 없음")


# 명세들(cls): 이 패턴(과 부모들)에 있는 '명세_' 로 시작하는 함수 이름들
def 명세들(cls):
    return sorted(k for c in cls.__mro__ for k, v in vars(c).items() if k.startswith("명세_") and callable(v))


# _인자수(f): 함수가 받는 위치 인자 개수 (나·self 포함)
def _인자수(f):
    return len([p for p in inspect.signature(f).parameters.values()
                if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)])


# 정의검사(cls): 패턴 클래스 하나의 정의 규칙을 검사해 문제 목록을 돌려준다.
def 정의검사(cls):
    # 찾은 문제를 모을 목록
    문제 = []
    # 이 틀의 칸표와 보조칸
    칸표, 보조 = cls._칸표, cls._보조칸
    # 설정용 이름 목록
    메타 = 기본메타
    # 클래스에 적힌 이름과 값을 하나씩 본다.
    for 이름, 값 in vars(cls).items():
        # __이름__ 모양(특수 이름)이면
        if 이름.startswith("__") and 이름.endswith("__"):
            # 객체 만들기·속성 쓰기 등 틀의 잠금을 우회할 수 있는 특수 함수는 금지
            if 이름 in ("__init__", "__new__", "__setattr__", "__getattribute__", "__getattr__", "__delattr__",
                       "__init_subclass__", "__class_getitem__", "__del__"):
                문제.append(f"'{이름}' 은 쓸 수 없음 — 상태는 상태 = {{이름: 만드는 함수}} 로 선언")
            # 다음 이름으로
            continue
        # 설정용 이름은 검사할 것 없음
        if 이름 in 메타 or 이름 in ("_칸표", "_보조칸"):
            continue
        # 메서드라면 안쪽 진짜 함수
        f = getattr(값, "__func__", 값)
        # 칸 이름이면
        if 이름 in 칸표 or 이름 in 보조:
            # 그 칸이 받아야 하는 인자 이름들
            인자 = 칸표[이름][1] if 이름 in 칸표 else 보조[이름][1]
            # 함수가 아니면 문제
            if not callable(값):
                문제.append(f"칸 '{이름}' 은 메서드여야 함")
            # 인자 개수가 (나 + 칸 인자) 와 다르면 문제
            elif _인자수(값) != 1 + len(인자):
                문제.append(f"칸 '{이름}' 의 인자는 (나, {', '.join(인자)}) 이어야 함")
        # '명세_' 로 시작하는 함수는 (나) 하나만 받아야 한다
        elif 이름.startswith("명세_"):
            if not callable(값) or _인자수(값) != 1:
                문제.append(f"명세 '{이름}' 은 (나) 하나만 받는 메서드여야 함")
        # 그 밖의 공개 함수는 칸이 아니므로 '알 수 없는 칸' (보조 함수는 _ 로 시작해야 함)
        elif callable(값) and not 이름.startswith("_") and not isinstance(값, (staticmethod, classmethod, property)):
            문제.append(f"알 수 없는 칸 '{이름}' (칸: {', '.join(칸표)}; 보조 메서드는 _로, 명세는 명세_로 시작)")
        # 클래스 몸체에 바꿀 수 있는 값(목록 등)을 두면, 그 패턴의 모든 판정기가 하나를 나눠 쓰게 되므로 문제
        elif isinstance(값, _가변):
            문제.append(f"공유 상태 '{이름}' — 모든 판정기가 하나를 나눠 씀. 상태 = {{'{이름}': …}} 로 선언")
        # 함수면 바이트코드 검사도 한다.
        if isinstance(f, types.FunctionType):
            문제 += 코드검사(f)
    # 보조 칸은 그 주인 칸을 채운 패턴만 쓸 수 있다.
    for 이름, (주칸, _) in 보조.items():
        if 이름 in cls.칸구현 and 주칸 not in cls.칸구현:
            문제.append(f"보조 칸 '{이름}' 는 '{주칸}' 칸을 채운 패턴만")
    # 상태·공유 선언의 모양 검사: {이름(글자): 만드는 함수} 여야 한다.
    for 선언 in ("상태", "공유"):
        d = getattr(cls, 선언)
        if not isinstance(d, dict) or not all(isinstance(k, str) and callable(f) for k, f in d.items()):
            문제.append(f"{선언}는 {{이름: 만드는 함수}} 여야 함")
        # 상태·공유 이름이 칸이나 설정 이름과 겹치면 안 된다.
        elif set(d) & (set(칸표) | set(보조) | 메타):
            문제.append(f"{선언} 이름이 칸·메타 이름과 겹침: {sorted(set(d) & (set(칸표) | 메타))}")
    # 공유로 만드는 것은 반드시 기억표여야 한다.
    if isinstance(cls.공유, dict):
        for k, 만들기 in cls.공유.items():
            # 만들기() 를 한 번 불러 기억표인지 확인
            if callable(만들기) and not isinstance(만들기(), 기억표):
                문제.append(f"공유 '{k}' 는 기억표여야 함 (쓰기 한 번 · 불변 값 · 크기 상한 · 열거 불가)")
    # 같은 이름이 상태와 공유 둘 다에 있으면 안 된다.
    if isinstance(cls.상태, dict) and isinstance(cls.공유, dict) and set(cls.상태) & set(cls.공유):
        문제.append(f"상태와 공유에 같은 이름: {sorted(set(cls.상태) & set(cls.공유))}")
    # 필요·앞·뒤 는 빈 글자가 아닌 이름들의 튜플이어야 한다.
    for 선언 in ("필요", "앞", "뒤"):
        v = getattr(cls, 선언)
        if not (isinstance(v, tuple) and all(isinstance(x, str) and x for x in v)):
            문제.append(f"{선언}는 이름의 튜플이어야 함")
    # 상태범위는 '세션' 이나 '판정' 둘 중 하나
    if cls.상태범위 not in ("세션", "판정"):
        문제.append(f"상태범위는 '세션' 또는 '판정' (받은 값 {cls.상태범위!r})")
    # 성질은 값·투명·상태적 중 하나
    if cls.성질 not in 성질들:
        문제.append(f"성질은 {'·'.join(성질들)} 중 하나 (받은 값 {cls.성질!r})")
    # 순서는 정수 (bool 은 안 됨)
    if not isinstance(cls.순서, int) or isinstance(cls.순서, bool):
        문제.append("순서는 정수여야 함")
    # 병렬은 참/거짓
    if not isinstance(cls.병렬, bool):
        문제.append("병렬은 참/거짓")
    # 칸을 하나도 안 채웠으면 패턴이 아니다.
    if not any(k in cls.칸구현 for k in 칸표):
        문제.append("채운 칸이 없음")
    # 모은 문제를 돌려준다.
    return 문제


# 아래는 '사슬 칸의 차례' — 여러 패턴이 한 칸을 차례로 채울 때 그 순서를 하나로 정한다.
# ═══ 사슬 칸의 차례: 숫자 순서 + 앞/뒤 관계, 하나로 정해져야 한다 ═══
# 사슬차례(채움): 채운 패턴 목록 → (차례대로 정렬한 목록, 문제 또는 None)
def 사슬차례(채움):
    """(차례 목록, 문제 또는 None). 관계(앞/뒤)가 있는 쌍은 관계를, 없는 쌍은 숫자 순서를 쓴다. 둘 다 없으면 정해지지 않음."""
    # 이름 → 패턴 클래스 사전
    이름 = {P.이름: P for P in 채움}
    # 먼저[P] = P 보다 먼저 와야 하는 패턴들의 집합
    먼저 = {P: set() for P in 채움}                        # P 보다 먼저 와야 하는 것들
    # 관계 = '앞/뒤' 로 직접 순서를 정한 패턴 쌍들
    관계 = set()
    # 각 패턴의 앞/뒤 선언을 읽어
    for P in 채움:
        # P.뒤 에 적힌 q 는 P 보다 먼저 와야 한다
        for q in P.뒤:
            if q in 이름:
                # 그래서 먼저[P] 에 q 를 넣는다.
                먼저[P].add(이름[q])
                # 이 쌍은 관계로 정해졌다고 적어 둔다.
                관계.add(frozenset((P, 이름[q])))
        # P.앞 에 적힌 q 는 P 보다 뒤에 와야 한다 → 먼저[q] 에 P
        for q in P.앞:
            if q in 이름:
                먼저[이름[q]].add(P)
                관계.add(frozenset((P, 이름[q])))
    # 관계가 없는 쌍은 '순서' 숫자로 정한다 (작은 쪽이 먼저).
    for P in 채움:
        for Q in 채움:
            if P is not Q and frozenset((P, Q)) not in 관계 and Q.순서 < P.순서:
                먼저[P].add(Q)
    # 차례 = 결과, 남은 = 아직 자리를 못 잡은 패턴들
    차례, 남은 = [], list(채움)
    # 남은 것이 있는 동안 반복 (위상 정렬)
    while 남은:
        # 후보 = 먼저 와야 할 것이 모두 자리 잡은 패턴들
        후보 = [P for P in 남은 if not (먼저[P] & set(남은))]
        # 후보가 없으면 서로가 서로보다 먼저라는 '순환' — 순서를 정할 수 없다.
        if not 후보:
            return [], f"순서가 돈다: {'·'.join(sorted(P.이름 for P in 남은))}"
        # 후보가 둘 이상이면 순서가 하나로 정해지지 않는다 — 조합 거부
        if len(후보) > 1:
            return [], f"차례가 정해지지 않음: {'·'.join(sorted(P.이름 for P in 후보))} — 순서를 다르게 하거나 앞/뒤로 선언"
        # 후보가 딱 하나면 그것을 다음 차례로 놓고
        차례.append(후보[0])
        # 남은 목록에서 뺀다.
        남은.remove(후보[0])
    # 순서가 다 정해졌다.
    return 차례, None


# 조합검사(틀클래스): 패턴 여러 개를 합친 판정기 클래스가 조합 규칙을 지키는지 검사
def 조합검사(틀클래스):
    """패턴 정의·조합 규칙. 도메인 규칙은 틀클래스._도메인검사() 가 더한다."""
    # 찾은 문제 목록
    문제 = []
    # 조합한 패턴들과, 이 틀의 패턴 부모 클래스
    패턴들, 기반 = 틀클래스.패턴들, 틀클래스.패턴기반
    # 패턴들은 튜플이어야 한다
    if not isinstance(패턴들, tuple):
        return ["패턴들은 튜플이어야 함"]
    # 각 패턴이
    for P in 패턴들:
        # 이 틀의 패턴 클래스가 아니면 문제
        if not (isinstance(P, type) and issubclass(P, 기반)):
            문제.append(f"{P!r} 는 이 틀의 패턴이 아님")
        # 정의 검사에서 문제가 있었던 패턴이면 그 문제를 옮겨 적는다
        elif P.정의문제:
            문제.append(f"{P.이름}: " + " / ".join(P.정의문제))
    # 여기까지 문제가 있으면 더 볼 필요 없이 돌려준다.
    if 문제:
        return 문제
    # 같은 이름의 패턴이 두 번 들어가면 문제
    이름들 = [P.이름 for P in 패턴들]
    if len(set(이름들)) != len(이름들):
        문제.append(f"같은 이름의 패턴이 두 번: {sorted({x for x in 이름들 if 이름들.count(x) > 1})}")
    # 칸마다 규칙 검사
    for 칸, (규칙, _) in 틀클래스.칸표.items():
        # 이 칸을 채운 패턴들
        채움 = [P for P in 패턴들 if 칸 in P.칸구현]
        # '하나' 규칙인데 둘 이상이 채웠으면 문제
        if 규칙 == "하나" and len(채움) > 1:
            문제.append(f"하나만 채우는 칸 '{칸}'에 둘 이상: {'·'.join(P.이름 for P in 채움)}")
        # '사슬' 규칙이면 차례가 하나로 정해지는지 검사
        if 규칙 == "사슬":
            _, 사유 = 사슬차례(채움)
            if 사유:
                문제.append(f"사슬 칸 '{칸}': {사유}")
    return 문제


# 스냅샷: (판정기 클래스, 패턴 상태들) 을 묶은 저장본 — 메멘토 패턴
스냅샷 = namedtuple("스냅샷", "클래스 상태")


# 칸틀: 모든 틀(판정틀·문서틀·로봇안전틀)의 공통 부모 클래스
class 칸틀:
    """칸 틀의 기반. 하위 틀은 칸표·패턴기반·계약·틀메서드를 정하고 4단 메서드를 쓴다."""
    # 칸표: 이 틀의 칸 목록 (각 틀이 정한다)
    칸표 = {}
    # 패턴기반: 이 틀에 쓸 수 있는 패턴의 부모 클래스
    패턴기반 = 패턴기반
    # 계약: 칸 출력 검사 클래스
    계약 = None
    # 틀메서드: 패턴이나 하위 클래스가 덮어쓰면 안 되는 틀의 메서드 이름들
    틀메서드 = ("복제", "스냅샷", "복원", "패턴")
    # 패턴들: 이 판정기를 이루는 패턴 클래스들 (조합할 때 채워진다)
    패턴들 = ()
    # _빌더문제: 빌더로 조립하다 생긴 문제
    _빌더문제 = ()

    # __init_subclass__: 칸틀을 상속한 클래스(새 틀 또는 조합한 판정기)가 만들어질 때마다 자동 실행
    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        # '틀메서드' 나 '칸표' 를 새로 적은 클래스 = 새 틀(도메인)의 정의. 조합 검사는 하지 않는다.
        if "틀메서드" in vars(cls) or "칸표" in vars(cls):  # 새 틀(도메인)을 정의하는 클래스
            # 조합문제는 없음, 칸별 차례는 빈 목록
            cls.조합문제, cls._차례 = (), {칸: [] for 칸 in cls.칸표}
            return
        # 이 판정기가 속한 도메인(틀메서드를 정의한 가장 가까운 조상)을 찾는다.
        도메인 = next(c for c in cls.__mro__ if "틀메서드" in vars(c))
        # 하위 클래스가 틀메서드를 덮어썼는지 찾는다.
        고친 = [m for m in cls.틀메서드 if m in vars(cls)]
        # 덮어쓴 것은 도메인의 원래 메서드로 되돌린다 (판정 절차를 바꿀 수 없게 — 템플릿 메서드 패턴)
        for m in 고친:                                       # 틀의 메서드는 되돌린다 (템플릿 메서드)
            setattr(cls, m, getattr(도메인, m))
        # 빌더에서 생긴 문제부터 모은다.
        문제 = list(cls._빌더문제)
        # 틀의 메서드를 고치려 했으면 문제로 적는다 (이미 위에서 되돌렸음)
        if 고친:
            문제.append(f"판정기는 틀의 메서드({', '.join(고친)})를 고치지 않는다 — 패턴으로 칸을 채운다")
        # 판정기 클래스에 칸 함수를 직접 적으면 문제 — 칸은 패턴으로만 채운다
        if any(k in vars(cls) for k in cls.칸표):
            문제.append("판정기에 칸을 직접 정의하지 않는다 — 패턴으로 칸을 채운다")
        # 일반 조합 규칙 검사
        문제 += 조합검사(cls)
        # 문제가 없으면 각 틀만의 추가 규칙도 검사
        if not 문제:
            문제 += cls._도메인검사()
        # 찾은 문제를 클래스에 저장 (비어 있으면 정상 조합)
        cls.조합문제 = tuple(문제)
        # 칸별 실행 차례 (처음엔 빈 목록)
        cls._차례 = {칸: [] for 칸 in cls.칸표}
        # 문제가 없을 때만 차례를 계산한다.
        if not cls.조합문제:
            # 칸마다
            for 칸, (규칙, _) in cls.칸표.items():
                # 그 칸을 채운 패턴들
                채움 = [P for P in cls.패턴들 if 칸 in P.칸구현]
                # 사슬 칸이면 정한 차례대로, 아니면 이름 순으로
                cls._차례[칸] = 사슬차례(채움)[0] if 규칙 == "사슬" else sorted(채움, key=lambda P: P.이름)

    # _도메인검사: 각 틀이 덮어써서 자기만의 추가 규칙을 검사하는 자리 (기본은 문제 없음)
    @classmethod
    def _도메인검사(cls):
        return []

    # __init__: 판정기 객체를 만들 때 실행. 주입 = 패턴이 '필요' 라고 선언한 것을 밖에서 넣어 주는 값들
    def __init__(self, **주입):
        # 이 판정기의 클래스
        cls = type(self)
        # 관찰자(옵저버)가 실패한 기록 목록
        self.관찰실패 = []
        # 패턴 클래스 → 그 패턴의 객체(인스턴스). 패턴마다 하나씩 따로 만든다 (서로 볼 수 없음).
        self._인스턴스 = {}
        # 받은 주입을 복사해 저장
        self._주입 = dict(주입)
        # 주입 관련 문제 (처음엔 없음)
        self._주입문제 = ()
        # 조합에 문제가 있으면 패턴 객체를 만들지 않는다.
        if cls.조합문제:
            return
        # 모든 패턴이 필요하다고 한 이름들의 집합
        필요 = {x for P in cls.패턴들 for x in P.필요}
        # 필요한데 안 준 것, 주었는데 아무도 필요 없는 것을 문제로 적는다.
        self._주입문제 = tuple([f"필요한 주입이 없음: {x}" for x in sorted(필요 - set(주입))]
                            + [f"모르는 주입: {x}" for x in sorted(set(주입) - 필요)])
        # 패턴마다 객체를 하나씩 만든다.
        for P in cls.패턴들:
            # object.__new__: __init__ 을 거치지 않고 빈 객체를 만든다 (패턴은 __init__ 을 정의할 수 없으므로).
            나 = object.__new__(P)
            # 필요한 주입값을 그 패턴 객체에 붙인다.
            for k in P.필요:
                if k in 주입:
                    object.__setattr__(나, k, 주입[k])
            # 공유 기억표는 프로세스에 하나만 만들어 모든 판정기가 같이 쓴다.
            for k, 만들기 in P.공유.items():
                # 아직 없으면 새로 만들고
                if (P, k) not in 공유저장:
                    공유저장[(P, k)] = 만들기()
                # 패턴 객체에 붙인다.
                object.__setattr__(나, k, 공유저장[(P, k)])
            # '세션' 범위 상태를 처음 값으로 채운다.
            self._상태채우기(나, "세션")
            # '판정' 범위 상태도 채운다 (판정마다 다시 채워진다).
            self._상태채우기(나, "판정")
            # 완성된 패턴 객체를 저장
            self._인스턴스[P] = 나

    # _상태채우기(나, 범위): 패턴의 상태범위가 '범위' 와 같으면, 선언한 상태를 처음 값으로 채운다.
    @staticmethod
    def _상태채우기(나, 범위):
        if type(나).상태범위 == 범위:
            for k, 만들기 in type(나).상태.items():
                object.__setattr__(나, k, 만들기())

    # 패턴(P): 이 판정기 안에서 패턴 P 의 객체를 꺼낸다 (상태를 읽어 볼 때).
    def 패턴(self, P):
        """조합 안의 패턴 인스턴스 (그 패턴의 상태를 읽을 때)"""
        return self._인스턴스.get(P)

    # _문제값: 조합·주입 문제가 있으면 조합거부 결과 하나로 만든다 (없으면 None).
    def _문제값(self, 조합거부):
        문제 = type(self).조합문제 + self._주입문제
        return 조합거부("패턴" if type(self).조합문제 else "주입", " / ".join(문제)) if 문제 else None

    # 아래는 '칸 부르기' — 틀이 패턴의 칸 함수를 부르는 유일한 통로
    # ── 칸 부르기 ──
    # _부름(칸, P, 인자들): 패턴 P 의 칸 함수를 불러 결과를 검사해서 돌려준다.
    def _부름(self, 칸, P, *인자, 칸오류, 판정예외):
        # 패턴 함수를 불러 본다.
        try:
            # 칸구현[칸] 이 그 함수, 첫 인자는 패턴 객체(나)
            v = P.칸구현[칸](self._인스턴스[P], *인자)
        # 판정예외(정해진 실패 결과)는 그대로 위로 던진다.
        except 판정예외:
            raise
        # 그 밖의 예외(패턴의 버그)는 칸오류로 바꾼다 — 오류 메시지 대신 예외 타입 이름만 남긴다.
        except Exception as e:                                # noqa: BLE001 — 패턴의 결함을 값으로
            오류 = 칸오류(칸, f"패턴 {P.이름}: {type(e).__name__}", 패턴=P.이름)
            # 예외 금고가 있으면: 원래 오류 문장·자리까지 이중 잠금·조각으로 보관하고, 밖으로는 key 만 (보안/금고.py)
            오류._원인 = e                                   # 원래 오류 (객체 속성만 — 본문·자료·직렬화에는 들어가지 않음)
            금 = self.금고
            if 금 is not None and not self.금고미룸:
                오류.자료["금고"] = 금.넣기(오류, {"칸": 칸, "패턴": P.이름, "틀": type(self).__name__}, 원인=e)
            raise 오류 from None
        # 이 칸의 계약 검사 함수를 찾는다.
        검사 = getattr(type(self).계약, 칸, None)
        # 계약이 없으면 그대로 돌려준다.
        if 검사 is None:
            return v
        # 계약 검사를 한다.
        나온 = 검사(v, self, *인자)
        # 계약 위반이면 칸오류
        if 나온 is type(self).계약 or (나온 is None and 칸 not in type(self).없음허용):
            raise 칸오류(칸, f"패턴 {P.이름}: 출력이 칸 계약을 어김", 패턴=P.이름)
        # 검사를 통과한(필요하면 다듬은) 값
        return 나온

    # 없음허용: None 을 돌려줘도 되는 칸 이름들 (각 틀이 정한다)
    없음허용 = frozenset()
    # 금고: 예외 금고 (보안/금고.py). None 이면 예전처럼 예외 타입 이름만 남긴다. 판정기마다 넣는다: 판정기.금고 = 금고
    금고 = None
    # 금고미룸: True 면 엔진은 금고에 넣지 않고 원래 오류만 붙여 둔다 — 틀이 더 많은 맥락(요청 길·사람)과 함께 넣는다 (웹틀)
    금고미룸 = False

    # _하나(칸): '하나' 규칙 칸을 채운 패턴 (없으면 None)
    def _하나(self, 칸):
        차례 = type(self)._차례[칸]
        return 차례[0] if 차례 else None

    # _알림(칸, 기록): '모두' 규칙 칸(관찰)을 채운 패턴 모두에게 기록을 보낸다.
    def _알림(self, 칸, 기록):
        # 차례대로
        for P in type(self)._차례[칸]:
            try:
                # 패턴의 관찰 함수를 부른다.
                P.칸구현[칸](self._인스턴스[P], 기록)
            # 관찰자가 실패해도 판정 결과에는 영향이 없게, 실패를 따로 적어 두기만 한다 (격리).
            except Exception as e:                            # noqa: BLE001 — 관찰자의 실패는 결과와 격리
                self.관찰실패.append((P.이름, type(e).__name__))

    # 아래는 프로토타입(복제)·메멘토(스냅샷/복원) 패턴을 틀이 직접 제공하는 부분
    # ── 프로토타입·메멘토 ──
    # 복제(): 이 판정기와 상태까지 똑같은 새 판정기를 만든다.
    def 복제(self):
        """상태를 깊이 복사한 새 판정기. 공유·주입 대상은 같은 것을 가리킨다 (그것들은 원래 나눠 쓰는 것)."""
        # 빈 판정기 객체
        새 = object.__new__(type(self))
        # 기본 속성 채우기
        새.관찰실패, 새._주입, 새._주입문제, 새._인스턴스 = [], dict(self._주입), self._주입문제, {}
        # 패턴 객체마다
        for P, 나 in self._인스턴스.items():
            # 빈 패턴 객체를 만들고
            복사 = object.__new__(P)
            # 속성을 하나씩 복사한다 — 공유·주입은 같은 것을 가리키고, 나머지는 깊은 복사(완전히 별개)
            for k, v in vars(나).items():
                object.__setattr__(복사, k, v if (k in P.공유 or k in P.필요) else copy.deepcopy(v))
            # 새 판정기에 넣는다.
            새._인스턴스[P] = 복사
        # 완성된 복제본
        return 새

    # 스냅샷(): 지금 상태를 떠 둔다 — (클래스, {패턴 이름: 상태 사전}) 를 읽기 전용으로
    def 스냅샷(self):
        return 스냅샷(type(self), MappingProxyType({P.이름: copy.deepcopy({k: getattr(나, k) for k in P.상태})
                                                   for P, 나 in self._인스턴스.items()}))

    # _복원(떠둔): 스냅샷으로 상태를 되돌린다.
    def _복원(self, 떠둔):
        # 같은 클래스의 스냅샷이 아니면 실패
        if not (isinstance(떠둔, 스냅샷) and 떠둔.클래스 is type(self)):
            return False
        # 패턴마다 저장한 상태를 깊은 복사해서 다시 써 넣는다.
        for P, 나 in self._인스턴스.items():
            for k, v in copy.deepcopy(dict(떠둔.상태[P.이름])).items():
                object.__setattr__(나, k, v)
        # 성공
        return True


# 공유저장: (패턴, 이름) → 기억표. 프로세스 전체에 하나뿐인 저장소.
공유저장 = {}                                       # (패턴, 이름) → 프로세스에 하나뿐인 기억표


# 공유목록(): 지금 무엇을 나눠 쓰고 있는지 목록으로 보여 준다 (숨은 공유가 없다는 것을 드러내려고).
def 공유목록():
    """지금까지 만들어진 공유 대상 (패턴 이름, 이름, 타입, 크기) — 무엇을 나눠 쓰는지 드러낸다"""
    return sorted((P.이름, k, type(v).__name__, v.크기()) for (P, k), v in 공유저장.items())


# _틀찾기(P): 패턴 P 가 속한 틀(판정틀·문서틀·로봇안전틀 등)을 찾는다.
def _틀찾기(P):
    # 칸틀의 자식들부터 살펴본다.
    쌓기 = list(칸틀.__subclasses__())
    while 쌓기:
        # 하나 꺼내서
        T = 쌓기.pop()
        # 틀 정의 클래스이고 P 가 그 틀의 패턴이면 찾았다.
        if "틀메서드" in vars(T) and issubclass(P, T.패턴기반):
            return T
        # 아니면 그 자식들도 살펴볼 목록에 넣는다.
        쌓기.extend(T.__subclasses__())
    # 못 찾음
    return None


# 명세확인(P): 패턴 P 의 '명세_' 함수들을 모두 실행해서, 거짓이나 오류가 난 것의 목록을 돌려준다.
def 명세확인(P, **주입):
    """패턴 P의 명세_ 메서드를 모두 돌려 어긋난 것의 목록 (빈 목록이면 통과). 그 패턴의 틀에서 패턴 하나만 든 판정기로 돈다."""
    # P 의 틀을 찾는다.
    T = _틀찾기(P)
    if T is None:
        return ["이 패턴의 틀을 찾지 못함"]
    # 주입이 필요한 패턴인데 주입을 안 주면 확인할 수 없다.
    if P.필요 and not 주입:
        return ["주입이 필요한 패턴 — 주입을 주고 확인"]
    # P 하나만 든 판정기 클래스를 즉석에서 만들어 객체를 만든다.
    d = type("명세_" + P.이름, (T,), {"패턴들": (P,)})(**주입)
    # 패턴 객체가 없으면 정의·조합 문제가 있었다는 뜻
    if d.패턴(P) is None:
        return [f"정의·조합 문제: {' / '.join(type(d).조합문제)}"]
    # 패턴 객체
    나 = d.패턴(P)
    # 틀린 명세 목록
    틀림 = []
    # 명세 함수 하나하나를
    for k in 명세들(P):
        try:
            # 불러서 정확히 True 를 돌려주는지 본다.
            맞음 = getattr(나, k)() is True
        # 예외가 나도 '틀림' 으로 적는다.
        except Exception as e:                                # noqa: BLE001 — 명세의 실패를 목록으로
            맞음, k = False, f"{k} ({type(e).__name__})"
        # 틀렸으면 목록에 추가
        if not 맞음:
            틀림.append(k)
    # 틀린 명세 목록 (비어 있으면 모두 통과)
    return 틀림

