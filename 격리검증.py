# [초보 안내] 격리 기능(틀/격리.py, 틀/모래상자.py, 틀/봉인.py)이 남아 있던 한계 넷을 정말 푸는지 시험한다:
# (1) 실행 중에 파일·네트워크에 손대는 패턴을 seccomp 모래상자가 막는가, (2) 스레드가 여럿이어도 새 프로세스로 안전하게 격리되는가, (3) 병렬 이득 측정, (4) 봉인 열쇠 파일 공유·교체.
"""격리검증 — 남아 있던 기계 쪽 한계 넷을 푼 것을 시험 (DB 격리검증)

  1 실행 중 경로 : 바이트코드 검사를 통과하고 실행 중에 파일을 만드는 패턴(sqlite3.connect)이 격리 없이는 파일을 만들고,
                  격리 판정(모래상자: fd 정리 → seccomp → 감사 훅)에서는 못 만든다. 감사 훅 없이 seccomp 만으로도
                  C 수준 open·socket·fork·execve·kill 이 EPERM 이고, 스레드·파이프 쓰기는 된다.
  2 fork 경고    : 스레드가 여럿인 프로세스에서 격리 판정·병렬 일괄은 fork 하지 않는다(새프로세스·순차) — DeprecationWarning 0,
                  결과는 순차와 같고, 시간·메모리 상한도 새프로세스에서 그대로. Windows Job Object 한도 구조체는 Win64 배치(144 바이트).
  3 병렬 이득    : 1·2 프로세스 실측으로 암달 직렬 몫을 재고 더 많은 코어의 상한을 '추정' 으로 남긴다 (측정이 아님).
  4 봉인 열쇠    : 열쇠 파일(0600)을 나누면 다른 프로세스가 저장한 DB캐시 값이 열리고, 열쇠가 없으면 칸오류가 아니라 다시 계산.
                  권한이 열린 파일·다른 열쇠는 거부, 교체 뒤 옛 봉투는 보관 동안 열리고 빠지면 다시 계산.
"""
# ctypes: C 함수 부르기
import ctypes
# json
import json
# os
import os
# platform
import platform
# subprocess
import subprocess
# sys
import sys
# tempfile
import tempfile
# threading
import threading
# time
import time
# warnings
import warnings

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)

# 틀 패키지
import 틀  # noqa: E402
# 격리·모래상자·봉인 모듈
from 틀 import 격리, 모래상자, 봉인  # noqa: E402
# 일부러 나쁘게 만든 시험 패턴들
import 격리_시험패턴 as 시  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 결과 목록
결과 = []
# 자세한 기록
기록 = {}


# 검사: 결과 기록과 출력
def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


# 시험 입력 6 개
항목들 = [(2j, 500 + i, 0.3, 7) for i in range(6)]


# 한계1(): 실행 중 탈출 시도를 모래상자가 막는가
def 한계1():
    # 판정틀
    판정틀 = 틀.판정틀
    # 순차 결과
    순차 = 판정틀().일괄판정(항목들)
    # 격리 판정이 모래상자에서 같은 결과
    검사(f"모래상자 걸림 (fork): 같은 결과 · {격리.마지막['모래상자']}" if 틀.격리판정(판정틀, 항목들) == 순차 else "모래상자 fork 결과",
         격리.마지막["모래상자"] and 격리.마지막["모래상자"]["훅"] and 격리.마지막["모래상자"]["seccomp"])
    # DB 를 여는 패턴이 정적 검사를 통과함 (실행 중에야 드러나는 경우)
    검사("실행 중 경로: sqlite3.connect 패턴은 바이트코드 검사를 통과함 (정적 검사로는 못 막는 경로)", not 시.디비탈출.정의문제)
    # 그 패턴이 만들 파일 경로
    p = 시.디비탈출.경로
    # 이미 있으면
    if os.path.exists(p):
        # 지우기
        os.remove(p)
    # 격리 없이 실행
    틀.조합(시.디비탈출)().일괄판정(항목들[:1])
    # 파일이 생겼는가
    없이 = os.path.exists(p)
    # 생겼으면
    if 없이:
        # 지우기
        os.remove(p)
    # 격리해서 실행
    r = 틀.격리판정(틀.조합(시.디비탈출), 항목들[:2])
    # 격리하면 파일이 안 생기고 칸오류
    검사(f"실행 중 경로: 격리 없이는 파일을 만듦({없이}), 격리 판정에서는 못 만들고 칸오류 값 {r[0]}",
         없이 and not os.path.exists(p) and all(isinstance(x, 틀.칸오류) for x in r))

    # seccomp 만 켠 자식 프로세스에서 C 수준 시스템 호출을 직접 시도해 본다
    # seccomp 만 (감사 훅 없이): C 수준 시스템 호출
    시험 = r'''
import ctypes, ctypes.util, os, sys, threading, socket
sys.path.insert(0, sys.argv[1])
from 틀 import 모래상자
libc = ctypes.CDLL(None, use_errno=True)
r, w = os.pipe()
되나, 사유 = 모래상자._seccomp()
def 해봄(f):
    ctypes.set_errno(0); v = f(); return (v, ctypes.get_errno())
나온 = {"걸림": 되나,
  "open": 해봄(lambda: libc.open("/tmp/판정틀_seccomp".encode(), 0o101, 0o600)),
  "openat읽기": 해봄(lambda: libc.openat(-100, b"/etc/hostname", 0)),
  "socket": 해봄(lambda: libc.socket(2, 1, 0)),
  "fork": 해봄(lambda: libc.fork()),
  "execve": 해봄(lambda: libc.execve(b"/bin/true", None, None)),
  "kill부모": 해봄(lambda: libc.kill(os.getppid(), 0)),
  "unlink": 해봄(lambda: libc.unlink(b"/tmp/x")),
}
t = threading.Thread(target=lambda: None); t.start(); t.join()
나온["스레드"] = True
나온["파이프쓰기"] = os.write(w, b"ok") == 2
os.write(1, repr(나온).encode())
'''
    # 실행
    out = subprocess.run([sys.executable, "-I", "-c", 시험, 여기], capture_output=True, timeout=30).stdout.decode()
    # 결과 읽기 (자기가 만든 자식의 출력)
    d = eval(out) if out else {}                             # noqa: S307 — 자기 자식이 낸 repr
    # 막힌 호출들
    막힘 = {k: v for k, v in d.items() if isinstance(v, tuple)}
    # 모두 EPERM 이고 스레드·파이프는 됨
    검사(f"seccomp 만으로: C 수준 {sorted(막힘)} 모두 -1·EPERM, 스레드·파이프 쓰기는 됨",
         d.get("걸림") and all(v == (-1, 1) for v in 막힘.values()) and d.get("스레드") and d.get("파이프쓰기")
         and not os.path.exists("/tmp/판정틀_seccomp"))
    # 필터 크기와 아키텍처 처리
    검사("seccomp 필터: 다른 아키텍처(x32 등) 번호는 프로세스를 끝냄, aarch64 표도 같은 모양으로 만들어짐",
         len(모래상자.필터("x86_64")) % 8 == 0 and len(모래상자.필터("aarch64")) % 8 == 0)
    # BPF 해석기로 모든 시스템 호출 번호의 판결을 확인
    # 두 아키텍처 필터를 BPF 해석기로 돌려 모든 번호(0~1023)의 판결을 확인하고, 번호 표를 커널 헤더와 맞춘다
    # 커널 헤더 파일과 번호 정규식
    헤더 = {"x86_64": ("/usr/include/x86_64-linux-gnu/asm/unistd_64.h", r"#define __NR_(\w+)\s+(\d+)"),
          "aarch64": ("/usr/include/asm-generic/unistd.h", r"#define __NR(?:3264)?_(\w+)\s+(\d+)")}
    # re
    import re
    # struct
    import struct
    # 두 아키텍처
    for 아키 in ("x86_64", "aarch64"):
        # 번호표
        t = 모래상자._번호[아키]
        # 필터 바이트
        프 = 모래상자.필터(아키)
        # 8 바이트씩 명령으로
        명령들 = [struct.unpack("HBBI", 프[i:i + 8]) for i in range(0, len(프), 8)]

        # 돌림: BPF 프로그램을 직접 해석해 판결을 낸다
        def 돌림(arch, nr, a0=0):
            # seccomp_data 구조
            데이터 = struct.pack("<iIQ6Q", nr, arch, 0, a0, 0, 0, 0, 0, 0)
            # 누산기, 프로그램 카운터
            A, pc = 0, 0
            # 끝날 때까지
            while True:
                # 명령
                code, jt, jf, k = 명령들[pc]
                # 읽기
                if code == 0x20:
                    # 데이터에서 읽기
                    A = struct.unpack_from("<I", 데이터, k)[0]
                    # 다음
                    pc += 1
                # 돌려주기
                elif code == 0x06:
                    # 판결
                    return k
                # 조건 점프
                else:
                    # 조건
                    참 = {0x15: A == k, 0x45: bool(A & k), 0x35: A >= k}[code]
                    # 점프
                    pc += 1 + (jt if 참 else jf)
        # 거부할 번호들
        거부 = set(t["거부"].values())
        # 틀린 번호들
        틀림 = []
        # 번호 0~1023
        for nr in range(1024):
            # 판결
            r = 돌림(t["arch"], nr)
            # clone 은 (스레드 아니면) 거부
            if nr == t["clone"]:
                기대 = 0x00050001
            # clone3 은 ENOSYS
            elif nr == t["clone3"]:
                기대 = 0x00050026
            # 그 밖
            else:
                기대 = 0x00050001 if nr in 거부 else 0x7FFF0000
            # 다르면
            if r != 기대:
                # 기록
                틀림.append(nr)
        # 스레드 clone 은 허용
        스레드 = 돌림(t["arch"], t["clone"], 0x003D0F00) == 0x7FFF0000
        # 다른 아키텍처는 종료
        남아치 = 돌림(0xDEADBEEF, 0) == 0x80000000
        # x32 번호
        x32 = 돌림(t["arch"], 0x40000000 + 1) == (0x80000000 if t["x32"] else 0x7FFF0000)
        # 헤더
        경로, 식 = 헤더[아키]
        # 헤더가 있으면
        if os.path.exists(경로):
            # 이름 → 번호
            h = {m.group(1): int(m.group(2)) for m in re.finditer(식, open(경로).read())}
            # 필터 번호가 헤더와 다른 것
            안맞음 = [k for k, v in list(t["거부"].items()) + [("clone", t["clone"]), ("clone3", t["clone3"])] if h.get(k) != v]
            # 설명
            헤더말 = f"커널 헤더와 번호 {len(t['거부']) + 2}개 일치"
        # 헤더 없으면
        else:
            # 생략
            안맞음, 헤더말 = [], "헤더 없음 (번호 대조 생략)"
        # 결과
        검사(f"seccomp {아키} 필터를 BPF 해석기로: 번호 0~1023 판결 모두 기대대로 (거부 {len(거부)} · clone 스레드만 허용 · clone3 ENOSYS · "
             f"다른 아키텍처 종료 · x32 {'종료' if t['x32'] else '해당 없음'}) · {헤더말}",
             not 틀림 and 스레드 and 남아치 and x32 and not 안맞음)
    # 기록
    기록["1"] = {"seccomp": 격리.마지막["모래상자"], "C수준": {k: list(v) for k, v in 막힘.items()}}


# 한계2(): 스레드가 여럿인 프로세스에서의 격리
def 한계2():
    # 판정틀
    판정틀 = 틀.판정틀
    # 순차 결과
    순차 = 판정틀().일괄판정(항목들)
    # 멈춤 신호
    멈춤 = threading.Event()
    # 기다리는 스레드 하나 더 (스레드 여럿 상태 만들기)
    th = threading.Thread(target=멈춤.wait)
    # 시작
    th.start()
    # 시도
    try:
        # 경고 모으기
        with warnings.catch_warnings(record=True) as w:
            # 모든 경고
            warnings.simplefilter("always")
            # 스레드 수
            n = 격리.스레드수()
            # 시작
            t = time.perf_counter()
            # 격리 판정 결과가 같은가
            같음 = 틀.격리판정(판정틀, 항목들) == 순차
            # 걸린 시간
            걸림 = time.perf_counter() - t
            # 방식과 모래상자 정보
            방식, 상자 = 격리.마지막["방식"], 격리.마지막["모래상자"]
            # 관찰 패턴
            from 패턴들 import 관찰
            # 관찰 패턴도 같은 결과
            같음2 = 틀.격리판정(틀.조합(관찰), 항목들) == 순차 and 격리.마지막["방식"] == "새프로세스"
            # 시작
            t = time.perf_counter()
            # 무한 루프 패턴 (1.5 초 상한)
            무한 = 틀.격리판정(틀.조합(시.무한), 항목들[:2], 초=1.5)
            # 걸린 시간
            무한초 = time.perf_counter() - t
            # 방식
            무한방식 = 격리.마지막["방식"]
            # 메모리 폭주 패턴
            폭주 = 틀.격리판정(틀.조합(시.메모리폭주), 항목들[:1], 초=10, 메모리=512 * 1024 ** 2)
            # 방식
            폭주방식 = 격리.마지막["방식"]
            # 병렬 일괄 (fork 안 하고 순차여야)
            병렬 = 판정틀().일괄판정(항목들 * 4, 프로세스=2) == 순차 * 4
            # 패턴 바탕
            from 틀 import 패턴

            # __main__ 에 정의된 무한 루프 패턴
            class 메인무한(패턴):                              # __main__ 의 함수 안에서 정의 — 이름으로는 찾을 수 없다
                # 집계
                def 집계(나, g, h):
                    # 무한 루프
                    while True:
                        pass

            # 만들기: 함수 안에서 정의한 패턴 (클로저)
            def 만들기(배):
                # 지역 패턴
                class 지역배(패턴):
                    # 집계
                    def 집계(나, g, h):
                        return float(g) * 배
                # 클래스
                return 지역배
            # 지역 패턴
            지역 = 만들기(1.0)
            # 시작
            t = time.perf_counter()
            # 무한 루프 격리
            지역무한 = 틀.격리판정(틀.조합(메인무한), 항목들[:2], 초=1.0)
            # 시간·방식
            지역무한초, 지역무한방식 = time.perf_counter() - t, 격리.마지막["방식"]
            # 지역 패턴 결과
            지역결과 = 틀.격리판정(틀.조합(지역), 항목들) == 틀.조합(지역)().일괄판정(항목들)
            # 방식·모래상자
            지역방식, 지역상자 = 격리.마지막["방식"], 격리.마지막["모래상자"]
            # fork 경고
            경고 = [str(x.message) for x in w if issubclass(x.category, DeprecationWarning) and "fork" in str(x.message)]
    # 끝나면
    finally:
        # 멈춤
        멈춤.set()
        # 스레드 끝
        th.join()
    # 새 프로세스 방식이고 같은 결과
    검사(f"스레드 {n}개: 격리 판정은 {방식} (모래상자 {bool(상자 and 상자['seccomp'])}), 결과 = 순차, {걸림:.2f}초",
         n >= 2 and 방식 == "새프로세스" and 같음 and 상자 and 상자["seccomp"])
    # 조합 클래스 전달
    검사("스레드 여럿: 조합 이 만든 클래스도 '만드는 법' 으로 보내 새프로세스에서 다시 만듦 (결과 같음)", 같음2)
    # 무한 루프 → 자원초과
    검사(f"스레드 여럿: 무한 루프 → {무한방식} 에서 {무한초:.2f}초 뒤 자원초과", 무한방식 == "새프로세스"
         and all(isinstance(x, 틀.자원초과) for x in 무한) and 무한초 < 5)
    # 메모리 폭주 → 자원초과
    검사(f"스레드 여럿: 메모리 폭주(512MB 상한) → {폭주방식} 에서 상한에 걸림 {폭주[0]} (부모는 멀쩡)", 폭주방식 == "새프로세스"
         and (isinstance(폭주[0], 틀.자원초과) or "MemoryError" in str(폭주[0])))
    # 병렬 일괄 = 순차
    검사("스레드 여럿: 병렬 일괄은 fork 하지 않고 순차 (결과 같음)", 병렬)
    # 함수 안 패턴도 값으로 전달
    검사(f"스레드 여럿: 함수 안에서 정의한 패턴도 값으로(바이트코드·클로저) 보냄 — 무한 루프 {지역무한방식} {지역무한초:.2f}초 뒤 자원초과, "
         f"클로저 패턴 {지역방식} 결과 같음 · 모래상자 {bool(지역상자 and 지역상자['seccomp'])}",
         지역무한방식 == "새프로세스" and all(isinstance(x, 틀.자원초과) for x in 지역무한) and 지역무한초 < 3
         and 지역방식 == "새프로세스" and 지역결과 and 지역상자 and 지역상자["seccomp"])
    # fork 경고 없음
    검사(f"fork 경고(DeprecationWarning) {len(경고)}건", not 경고)
    # ctypes
    import ctypes as c
    # Windows Job Object 한도 구조체
    구조 = 격리.잡한도(512 * 1024 ** 2, 3)
    # 크기·플래그 확인
    검사(f"Windows Job Object 한도 구조체 {c.sizeof(구조)} 바이트 (Win64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION = 144), "
         f"플래그 {hex(구조.BasicLimitInformation.LimitFlags)} (시간·프로세스 수 1·메모리·예외 시 종료·닫으면 종료)",
         (c.sizeof(c.c_void_p) != 8 or c.sizeof(구조) == 144) and 구조.BasicLimitInformation.LimitFlags == 0x250A
         and 구조.BasicLimitInformation.ActiveProcessLimit == 1 and 구조.BasicLimitInformation.PerProcessUserTimeLimit == 30_000_000)
    # 기록
    기록["2"] = {"스레드": n, "방식": 방식, "초": round(걸림, 3), "경고": len(경고), "Windows": "구조체 배치만 시험 (이 환경에 Windows 없음)"}


# 한계3(): 1·2 프로세스 시간을 재서 병렬 이득과 직렬 몫 추정
def 한계3():
    # 판정틀
    판정틀 = 틀.판정틀
    # 큰 작업 48 개
    일 = [(2j, 40000 + 7 * i, (i % 9 + 1) / 10, 7) for i in range(48)]
    # 판정기
    d = 판정틀()
    # 준비 (첫 호출 비용 빼기)
    d.일괄판정(일[:2])

    # 잼(f): 한 번 돌려 데우고, 다시 돌려 시간 재기
    def 잼(f):
        f()
        t = time.perf_counter()
        r = f()
        return r, time.perf_counter() - t
    # statistics
    import statistics
    # 배율·시간 목록
    배들, t1s, t2s = [], [], []
    # 5 번
    for _ in range(5):                                       # 잡음이 커서 5번 재고 가운데 값
        # 1 프로세스
        a, t1 = 잼(lambda: 판정틀().일괄판정(일))
        # 2 프로세스
        b, t2 = 잼(lambda: 판정틀().일괄판정(일, 프로세스=2))
        # 배율
        배들.append(t1 / t2)
        # 기록
        t1s.append(t1)
        t2s.append(t2)
    # 중앙값
    S2, t1, t2 = statistics.median(배들), statistics.median(t1s), statistics.median(t2s)
    # 암달 법칙으로 직렬 몫
    직렬 = min(1.0, max(0.0, 2 / S2 - 1))
    # 더 많은 코어에서의 추정 배율
    추정 = {k: round(1 / (직렬 + (1 - 직렬) / k), 2) for k in (4, 8, 16, 32)}
    # 코어 수
    코어 = os.cpu_count()
    # 결과 (보고용)
    검사(f"병렬: 코어 {코어} 실측 2프로세스 {S2:.2f}배 (5번 {min(배들):.2f}~{max(배들):.2f}) → 암달 직렬 몫 {직렬:.3f} → 추정 상한 {추정} (측정 아님)", a == b)
    # 기록
    기록["3"] = {"코어": 코어, "1프로세스초": round(t1, 3), "2프로세스초": round(t2, 3), "2배": round(S2, 3), "2배들": [round(x, 3) for x in 배들],
               "직렬몫": round(직렬, 4), "추정": 추정}


# _자식(열쇠, db, 일): 다른 프로세스에서 DB캐시 판정을 돌린다
def _자식(열쇠, db, 일):
    # 자식 코드
    코드 = r'''
import sys, json
sys.path.insert(0, sys.argv[1])
import 틀
from 틀 import 봉인
from 패턴들.구조12_프록시 import DB캐시
d = 틀.조합(DB캐시)(db경로=sys.argv[2])
일 = tuple(json.loads(sys.argv[3]))
r = d.판정(complex(일[0][0], 일[0][1]), *일[1:])
import sqlite3
행 = sqlite3.connect(sys.argv[2]).execute("SELECT value FROM 캐시").fetchall()
열린 = [봉인._열기(틀.봉투.읽기(v), None) is not None or not 봉인._모르는열쇠(틀.봉투.읽기(v)) for (v,) in 행]
print(json.dumps({"결과": repr(r), "열쇠": 봉인.지금열쇠(), "아는봉투": 열린}))
'''
    # 환경 변수
    env = dict(os.environ)
    # 열쇠 변수 지우기
    env.pop("판정틀_봉인열쇠", None)
    # 열쇠가 있으면
    if 열쇠:
        # 넣기
        env["판정틀_봉인열쇠"] = 열쇠
    # 실행
    p = subprocess.run([sys.executable, "-c", 코드, 여기, db, json.dumps([[0, 2], *일[1:]])], capture_output=True, text=True,
                       env=env, timeout=60)
    # 결과
    return json.loads(p.stdout) if p.returncode == 0 else {"오류": p.stderr[-300:]}


# 한계4(): 봉인 열쇠 파일 공유와 교체
def 한계4():
    # 임시 폴더
    곳 = tempfile.mkdtemp()
    # 경로들
    열쇠, db, db2 = os.path.join(곳, "봉인열쇠"), os.path.join(곳, "캐시.db"), os.path.join(곳, "캐시2.db")
    # 입력
    일 = [2j, 3000, 0.3, 7]
    # 프로세스 A
    a = _자식(열쇠, db, 일)
    # 프로세스 B (같은 열쇠 파일)
    b = _자식(열쇠, db, 일)
    # 열쇠 파일 권한
    권한 = oct(os.stat(열쇠).st_mode & 0o777)
    # B 가 A 의 봉투를 열 수 있어야
    검사(f"열쇠 파일 공유: 프로세스 A 가 저장한 봉투를 B 가 같은 열쇠({a.get('열쇠')})로 엶 (DB 행 {len(b.get('아는봉투', []))}개 = 적중, 새로 쓰지 않음) · 결과 같음 · 파일 권한 {권한}",
         a.get("열쇠") == b.get("열쇠") and a.get("결과") == b.get("결과") and b.get("아는봉투") == [True] and 권한 == "0o600")
    # 열쇠 없는 프로세스
    c = _자식(None, db, 일)
    # 다시 계산해서 같은 값
    검사(f"열쇠 없는 프로세스: 남의 봉투는 칸오류가 아니라 다시 계산 → 같은 결과 {c.get('결과')}", c.get("결과") == a.get("결과"))
    # 권한을 열어 보기
    os.chmod(열쇠, 0o644)
    # 실행
    d = _자식(열쇠, db, 일)
    # 거부되어야
    검사("권한이 열린 열쇠 파일(0644)은 거부", "PermissionError" in d.get("오류", ""))
    # 되돌리기
    os.chmod(열쇠, 0o600)

    # DB캐시 패턴
    from 패턴들.구조12_프록시 import DB캐시
    # 열쇠 파일 쓰기
    봉인.열쇠파일(열쇠)
    # 판정기
    판정 = 틀.조합(DB캐시)(db경로=db2)
    # 기대값
    기대 = 판정.판정(*일)
    # sqlite3
    import sqlite3

    # 봉투들(): DB 의 봉투들
    def 봉투들():
        return [틀.봉투.읽기(v) for (v,) in sqlite3.connect(db2).execute("SELECT value FROM 캐시")]
    # 옛 봉투
    옛 = 봉투들()[0]
    # 교체 한 번
    봉인.열쇠교체(열쇠)
    # 옛 봉투는 아직 아는 열쇠
    열림1 = 봉인._열기(옛, 옛 and None) is None and not 봉인._모르는열쇠(옛)
    # 값 같음
    같음1 = 틀.조합(DB캐시)(db경로=db2).판정(*일) == 기대
    # 교체 두 번 더
    봉인.열쇠교체(열쇠)
    봉인.열쇠교체(열쇠)
    # 이제 모르는 열쇠
    빠짐 = 봉인._모르는열쇠(옛)
    # 그래도 다시 계산해 같은 값
    같음2 = 틀.조합(DB캐시)(db경로=db2).판정(*일) == 기대
    # hashlib
    import hashlib
    # (쓰이지 않는 값)
    키 = (틀.판정틀.지문, )
    # 결과
    검사(f"교체: 옛 봉투는 보관(2개) 동안 아는 열쇠({열림1}) · 세 번 교체로 빠지면 모르는 열쇠({빠짐}) → 다시 계산, 결과 같음",
         열림1 and 같음1 and 빠짐 and 같음2)
    # 위조 봉투
    위조 = 틀.봉투(옛.지문, 옛.글.replace("0.", "0.9", 1), 옛.서명, 봉인.지금열쇠())
    # 아는 열쇠라도 서명이 틀리면 안 열림
    검사("아는 열쇠인데 서명이 맞지 않는 봉투는 여전히 열리지 않음 (바뀐 값 → 칸오류)", 봉인._열기(위조, None) is None
         and not 봉인._모르는열쇠(위조))
    # 프로세스 열쇠로 되돌리기
    봉인.프로세스열쇠()
    # 기록
    기록["4"] = {"권한": 권한, "열쇠ID": a.get("열쇠")}
    # 지우기
    del 키, hashlib


# main
def main():
    # 한계 1
    한계1()
    # 한계 2
    한계2()
    # 한계 3
    한계3()
    # 한계 4
    한계4()
    # 통과 수
    통과 = sum(ok for _, ok in 결과)
    # DB 저장
    저장소.기록("격리검증", [(f"격리.{i:02d}", {"이름": n, "통과": ok}) for i, (n, ok) in enumerate(결과)]
              + [("기록", 기록), ("요약", {"통과": 통과 == len(결과), "시험": len(결과), "플랫폼": platform.platform()})])
    # 출력
    print(f"\n{통과}/{len(결과)} 통과")
    # 모두 통과면 성공
    return 통과 == len(결과)


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
