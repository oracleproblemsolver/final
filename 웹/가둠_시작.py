# [초보 안내] 가둠 안에서 맨 처음 도는 작은 프로그램. 스스로를 가둔 다음(되돌릴 수 없음) 진짜 프로그램으로 바뀐다(exec).
#   ① 자원 상한  ② Landlock: 허락한 폴더만 읽고, 작업 폴더에만 쓴다  ③ seccomp: 네트워크·새 프로세스·추적을 커널이 거부
# 하나라도 걸지 못하면 실행하지 않는다 (닫힌 쪽으로 실패).
import ctypes
import importlib.util
import json
import os
import platform
import resource
import struct
import sys

LL_만들기, LL_규칙, LL_걸기 = 444, 445, 446          # landlock 시스템 호출 번호 (x86_64·aarch64 같음)
읽기권 = (1 << 0) | (1 << 2) | (1 << 3)               # 실행 · 파일 읽기 · 폴더 읽기
파일권 = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 14)   # 파일에 걸 수 있는 권한만 (폴더용 권한을 파일에 걸면 커널이 거부)


def 땅잠금(읽을곳, 쓸곳):
    libc = ctypes.CDLL(None, use_errno=True)
    판 = libc.syscall(LL_만들기, None, 0, 1)
    if 판 < 3:                                          # 3 부터 파일 자르기(truncate)까지 막을 수 있다
        raise OSError(f"Landlock 을 쓸 수 없음 (판 {판})")
    모든권 = (1 << (16 if 판 >= 5 else 15)) - 1
    모양 = struct.pack("QQQ", 모든권, 3 if 판 >= 4 else 0, 3 if 판 >= 6 else 0)   # 파일 · TCP · 다른 프로세스에 신호
    모양 = 모양[:24 if 판 >= 6 else 16 if 판 >= 4 else 8]
    규칙집 = libc.syscall(LL_만들기, 모양, len(모양), 0)
    if 규칙집 < 0:
        raise OSError("Landlock 규칙집 실패")
    for 곳들, 권 in ((읽을곳, 읽기권), (쓸곳, 모든권)):
        for p in 곳들:
            if not os.path.exists(p):
                continue
            fd = os.open(p, os.O_PATH | os.O_CLOEXEC)
            줄권 = 권 if os.path.isdir(p) else 권 & 파일권
            if libc.syscall(LL_규칙, 규칙집, 1, struct.pack("=Qi", 줄권, fd), 0) != 0:
                raise OSError(f"Landlock 규칙 실패 {p}")
            os.close(fd)
    if libc.prctl(38, 1, 0, 0, 0) != 0 or libc.syscall(LL_걸기, 규칙집, 0) != 0:
        raise OSError("Landlock 걸기 실패")
    os.close(규칙집)


# 프로그램이 돌려면 파일 열기·exec 는 있어야 한다. 나머지(네트워크·프로세스·추적·마운트·권한)는 판정틀의 거부 목록을 그대로 쓴다.
허락할것 = {"open", "openat", "creat", "execve", "unlink", "unlinkat", "rename", "renameat", "renameat2", "mkdir", "mkdirat",
          "rmdir", "fchmod", "truncate", "tgkill", "prctl", "seccomp", "utimensat", "memfd_create"}


def 모래상자읽기():
    """판정틀의 seccomp 코드와 표 (땅을 잠그기 전에 읽어 둔다)"""
    길 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "틀", "모래상자.py")
    명 = importlib.util.spec_from_file_location("모래상자", 길)
    m = importlib.util.module_from_spec(명)
    명.loader.exec_module(m)
    표 = m._번호.get(platform.machine())
    if 표 is None:
        raise OSError("모르는 CPU")
    return m._seccomp, dict(표, 거부={k: v for k, v in 표["거부"].items() if k not in 허락할것})


def main():
    설 = json.loads(sys.argv[1])
    for 이름, 값 in 설["상한"].items():
        resource.setrlimit(getattr(resource, 이름), (값, 값))
    try:
        거르개, 표 = 모래상자읽기()
        땅잠금([*설["읽기"], os.path.realpath("/proc/self")], [설["작업"], "/dev/null"])
        ok, 말 = 거르개(표)
        if not ok:
            raise OSError(말)
    except OSError as e:
        print(f"가둠실패: {e}", file=sys.stderr)
        os._exit(97)
    os.execve(설["명령"][0], 설["명령"], 설["환경"])


main()
