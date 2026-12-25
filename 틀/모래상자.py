# [초보 안내] 이 파일은 '모래상자' — 격리 판정의 자식 프로세스가 바깥(파일·네트워크·다른 프로그램)에 손대지 못하게 가두는 장치.
# 놀이터 모래상자처럼, 안에서는 계산을 마음껏 해도 밖으로는 아무것도 못 나가게 한다.
# 두 겹으로 막는다: (1) 파이썬 감사 훅 — 파이썬이 '파일 열기' 같은 일을 하려 할 때 알려 주는 신호를 받아 거부
# (2) seccomp — 리눅스 커널(운영체제 핵심)이 시스템 호출(프로그램이 운영체제에 하는 부탁) 번호를 보고 거부
"""모래상자 — 격리 자식 프로세스가 파일·네트워크·프로세스에 닿지 못하게 (바이트코드 검사가 못 보는 실행 중 경로의 결과를 막는다)

바이트코드 검사는 정적 검사라 '허용한 객체가 실행 중에 돌려준 값의 속성' (예: np.zeros(3).tofile(경로)) 까지는 증명하지 못한다.
그 경로가 무엇을 하든, 바깥에 영향을 주려면 결국 시스템 호출을 해야 한다. 그래서 결과 쪽을 두 겹으로 막는다.

    1겹  sys.addaudithook — 파이썬 수준 사건(open·socket·subprocess·os.system·os.exec·os.kill·ctypes·파일 이름 바꾸기 …)을
         PermissionError 로 거부. 한 번 걸면 떼어낼 수 없다.
    2겹  seccomp-BPF (리눅스 x86_64 · aarch64) — 커널이 시스템 호출 번호로 거부(EPERM): 파일 열기·만들기·지우기·이름 바꾸기·
         권한 바꾸기, 소켓 만들기·연결·보내기, 프로그램 실행, 프로세스 만들기(스레드는 허용), 다른 프로세스 죽이기·추적,
         io_uring·bpf·mount·네임스페이스. PR_SET_NO_NEW_PRIVS 와 함께 — 걸면 되돌릴 수 없고 자식(스레드)에게 이어진다.
         ctypes 로 C 함수를 바로 불러도 결국 같은 시스템 호출이라 막힌다. 다른 아키텍처의 시스템 호출 번호로 들어오는 것은 프로세스를 끝낸다.
    그 전에  자식에서 결과 파이프와 0·1·2 를 뺀 모든 파일 기술자를 닫는다 (fork 로 물려받은 서버 소켓·DB 파일로 새는 길을 끊는다).

열린 파이프에 쓰기(결과 돌려주기)·메모리·시간·난수·스레드는 그대로 된다. 판정 계산에는 이것만 필요하다.
seccomp 를 쓸 수 없는 곳(리눅스가 아니거나 커널이 거부)에서는 1겹만 걸리고, 상태()가 그렇게 알려 준다.
"""
# ctypes: C 라이브러리 함수(prctl 등)를 파이썬에서 부르는 도구
import ctypes
# os: 파일 기술자 닫기 등
import os
# platform: CPU 종류(x86_64, aarch64) 알아내기
import platform
# struct: 숫자를 C 구조체 모양의 바이트로 바꾸기
import struct
# sys: 감사 훅 걸기
import sys

# 아래는 1겹: 감사 훅
# ── 1겹: 감사 훅 ──
# _막는사건: 이 이름의 사건(또는 '.' 으로 끝나면 그 이름으로 시작하는 사건)은 모두 거부한다
# open = 파일 열기, socket = 네트워크, subprocess/os.system/os.exec = 다른 프로그램 실행, os.remove 등 = 파일 지우기·바꾸기, import = 새 모듈 불러오기
_막는사건 = ("open", "socket.", "subprocess.", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty",
          "os.kill", "os.killpg", "os.remove", "os.unlink", "os.rename", "os.replace", "os.rmdir", "os.mkdir", "os.chmod",
          "os.chown", "os.link", "os.symlink", "os.truncate", "os.putenv", "os.unsetenv", "os.startfile", "shutil.", "ctypes.dlopen",
          "ctypes.dlsym", "ctypes.call_function", "ctypes.addressof", "ctypes.string_at", "ctypes.wstring_at", "sqlite3.connect",
          "sqlite3.load_extension", "urllib.", "http.client.", "ftplib.", "smtplib.", "webbrowser.", "pty.", "glob.", "os.scandir",
          "os.listdir", "os.walk", "pathlib.", "tempfile.", "mmap.", "fcntl.", "msvcrt.", "winreg.", "_winapi.", "code.",
          "marshal.load", "pickle.find_class", "import")
# _걸림: 무엇이 걸렸는지 기록 (확인용)
_걸림 = {"훅": False, "seccomp": False, "seccomp사유": ""}


# _훅(사건, 인자): 파이썬이 사건이 일어날 때마다 부르는 함수
def _훅(사건, 인자):
    # 막을 사건 목록과 하나씩 비교해서
    for p in _막는사건:
        # 이름이 같거나, '.' 으로 끝나는 항목으로 시작하면
        if 사건 == p or (p.endswith(".") and 사건.startswith(p)):
            # PermissionError(권한 없음) 예외를 던져 그 일을 못 하게 한다
            raise PermissionError(f"모래상자: '{사건}' 거부")


# 아래는 2겹: seccomp-BPF — BPF 는 커널 안에서 도는 아주 작은 프로그램 언어다. 시스템 호출마다 이 프로그램이 '허용/거부' 를 정한다.
# ── 2겹: seccomp-BPF ──
# BPF 명령 번호들: 값 읽기(LD), 같으면 건너뛰기(JEQ), 비트가 있으면 건너뛰기(JSET), 크거나 같으면 건너뛰기(JGE), 결과 돌려주기(RET)
_LD_W_ABS, _JEQ, _JSET, _JGE, _RET = 0x20, 0x15, 0x45, 0x35, 0x06
# 결과 값들: 허용(ALLOW), 프로세스 끝내기(KILL), 오류 번호 돌려주기(ERRNO)
_ALLOW, _KILL, _ERRNO = 0x7FFF0000, 0x80000000, 0x00050000
# 오류 번호: EPERM(1) = 권한 없음, ENOSYS(38) = 그런 시스템 호출 없음
_EPERM, _ENOSYS = 1, 38
# CLONE_THREAD 비트: clone 시스템 호출이 '스레드' 를 만드는지 '프로세스' 를 만드는지 구분하는 표시
_CLONE_THREAD = 0x00010000

# 거부할 시스템 호출 번호 (아키텍처마다). clone 은 따로 — CLONE_THREAD 가 있으면(스레드) 허용. clone3 는 ENOSYS → glibc 가 clone 으로 다시 부른다.
# _번호: CPU 종류별로 거부할 시스템 호출의 이름 → 번호 표 (번호는 CPU 종류마다 다르다)
_번호 = {
    # x86_64 (보통 PC·서버): arch = CPU 종류 표시 값, x32 = 32비트 호환 번호도 막아야 하는가
    "x86_64": {"arch": 0xC000003E, "clone": 56, "clone3": 435, "x32": True, "거부": {
        "open": 2, "openat": 257, "openat2": 437, "creat": 85, "open_by_handle_at": 304, "name_to_handle_at": 303,
        "socket": 41, "socketpair": 53, "connect": 42, "bind": 49, "listen": 50, "accept": 43, "accept4": 288,
        "sendto": 44, "sendmsg": 46, "sendmmsg": 307, "execve": 59, "execveat": 322, "fork": 57, "vfork": 58,
        "unlink": 87, "unlinkat": 263, "rename": 82, "renameat": 264, "renameat2": 316, "mkdir": 83, "mkdirat": 258,
        "rmdir": 84, "link": 86, "linkat": 265, "symlink": 88, "symlinkat": 266, "chmod": 90, "fchmod": 91, "fchmodat": 268,
        "chown": 92, "fchown": 93, "lchown": 94, "fchownat": 260, "truncate": 76, "mknod": 133, "mknodat": 259,
        "kill": 62, "tkill": 200, "tgkill": 234, "ptrace": 101, "process_vm_readv": 310, "process_vm_writev": 311,
        "pidfd_open": 434, "pidfd_getfd": 438, "pidfd_send_signal": 424,
        "io_uring_setup": 425, "io_uring_enter": 426, "io_uring_register": 427, "bpf": 321, "perf_event_open": 298,
        "mount": 165, "umount2": 166, "pivot_root": 155, "chroot": 161, "setns": 308, "unshare": 272,
        "memfd_create": 319, "userfaultfd": 323, "keyctl": 250, "add_key": 248, "request_key": 249,
        "init_module": 175, "finit_module": 313, "delete_module": 176, "reboot": 169, "swapon": 167, "swapoff": 168,
        "setuid": 105, "setgid": 106, "setreuid": 113, "setregid": 114, "setresuid": 117, "setresgid": 119,
        "prctl": 157, "seccomp": 317, "personality": 135, "utime": 132, "utimes": 235, "utimensat": 280, "futimesat": 261,
        "setxattr": 188, "lsetxattr": 189, "fsetxattr": 190, "removexattr": 197, "lremovexattr": 198, "fremovexattr": 199}},
    # aarch64 (ARM 64비트: 휴대폰·맥 M칩·ARM 서버)
    "aarch64": {"arch": 0xC00000B7, "clone": 220, "clone3": 435, "x32": False, "거부": {
        "openat": 56, "openat2": 437, "open_by_handle_at": 265, "name_to_handle_at": 264,
        "socket": 198, "socketpair": 199, "connect": 203, "bind": 200, "listen": 201, "accept": 202, "accept4": 242,
        "sendto": 206, "sendmsg": 211, "sendmmsg": 269, "execve": 221, "execveat": 281,
        "unlinkat": 35, "renameat": 38, "renameat2": 276, "mkdirat": 34, "linkat": 37, "symlinkat": 36,
        "fchmod": 52, "fchmodat": 53, "fchown": 55, "fchownat": 54, "truncate": 45, "mknodat": 33,
        "kill": 129, "tkill": 130, "tgkill": 131, "ptrace": 117, "process_vm_readv": 270, "process_vm_writev": 271,
        "pidfd_open": 434, "pidfd_getfd": 438, "pidfd_send_signal": 424,
        "io_uring_setup": 425, "io_uring_enter": 426, "io_uring_register": 427, "bpf": 280, "perf_event_open": 241,
        "mount": 40, "umount2": 39, "pivot_root": 41, "chroot": 51, "setns": 268, "unshare": 97,
        "memfd_create": 279, "userfaultfd": 282, "keyctl": 219, "add_key": 217, "request_key": 218,
        "init_module": 105, "finit_module": 273, "delete_module": 106, "reboot": 142, "swapon": 224, "swapoff": 225,
        "setuid": 146, "setgid": 144, "setreuid": 145, "setregid": 143, "setresuid": 147, "setresgid": 149,
        "prctl": 167, "seccomp": 277, "personality": 92, "utimensat": 88,
        "setxattr": 5, "lsetxattr": 6, "fsetxattr": 7, "removexattr": 14, "lremovexattr": 15, "fremovexattr": 16}},
}


# _명령(code, jt, jf, k): BPF 명령 하나를 8바이트로 만든다 (명령 번호, 참이면 건너뛸 수, 거짓이면 건너뛸 수, 값)
def _명령(code, jt, jf, k):
    return struct.pack("HBBI", code, jt, jf, k)


# 필터(아키텍처): BPF 프로그램 전체를 만든다
def 필터(아키텍처, 표=None):
    """BPF 프로그램 (바이트열). 순서: 아키텍처 확인 → (x86_64) x32 번호 차단 → clone → clone3 → 거부 목록 → 나머지 허용"""
    # 이 CPU 종류의 번호 표
    t = 표 or _번호[아키텍처]
    # 거부할 번호들을 정렬
    거부 = sorted(set(t["거부"].values()))
    # 1) 시스템 호출 정보의 4번째 바이트부터 = CPU 종류를 읽어서
    p = [_명령(_LD_W_ABS, 0, 0, 4),                         # seccomp_data.arch
         # 같으면 다음 줄을 건너뛰고, 다르면
         _명령(_JEQ, 1, 0, t["arch"]),
         # 프로세스를 끝낸다 (다른 CPU 종류의 번호로 우회하는 것을 막음)
         _명령(_RET, 0, 0, _KILL),
         # 2) 0번째 바이트 = 시스템 호출 번호를 읽는다
         _명령(_LD_W_ABS, 0, 0, 0)]                          # seccomp_data.nr
    # x86_64 면 x32(번호 + 0x40000000) 호출도 끝낸다
    if t["x32"]:
        p += [_명령(_JGE, 0, 1, 0x40000000), _명령(_RET, 0, 0, _KILL)]
    # clone: args[0] (flags) 의 낮은 32비트 (리틀 엔디언: 오프셋 16)
    # 3) clone 이면: 첫 번째 인자(flags)를 읽어 CLONE_THREAD 비트가 있으면 허용(스레드), 없으면 거부(새 프로세스)
    p += [_명령(_JEQ, 0, 4, t["clone"]),
          _명령(_LD_W_ABS, 0, 0, 16),
          _명령(_JSET, 0, 1, _CLONE_THREAD),
          _명령(_RET, 0, 0, _ALLOW),
          _명령(_RET, 0, 0, _ERRNO | _EPERM),
          # 4) clone3 는 '없음' 이라고 답해서 C 라이브러리가 clone 으로 다시 시도하게 한다
          _명령(_JEQ, 0, 1, t["clone3"]),
          _명령(_RET, 0, 0, _ERRNO | _ENOSYS)]
    # 5) 거부 목록의 번호마다 '같으면 맨 끝의 거부로 건너뛰기' 명령을 하나씩 넣는다
    for i, n in enumerate(거부):
        # 맨 끝까지 남은 명령 수
        남은 = len(거부) - i - 1                              # 맞으면 끝의 '거부' 로, 아니면 다음 비교로
        # 같으면 (남은 비교 + 허용 줄) 을 건너뛰어 거부 줄로
        p.append(_명령(_JEQ, 남은 + 1, 0, n))
    # 6) 아무것에도 안 걸리면 허용, 맨 끝 줄은 거부(위에서 건너뛰어 오는 곳)
    p += [_명령(_RET, 0, 0, _ALLOW), _명령(_RET, 0, 0, _ERRNO | _EPERM)]
    # 명령들을 이어 하나의 바이트열로
    return b"".join(p)


# _seccomp(): 지금 프로세스에 필터를 건다. 돌려줌: (걸렸는지, 설명)
def _seccomp(표=None):
    # 리눅스가 아니면 걸 수 없다
    if sys.platform != "linux":
        return False, "리눅스가 아님"
    # CPU 종류
    아키텍처 = platform.machine()
    # 번호 표가 없는 CPU 면 걸 수 없다
    if 아키텍처 not in _번호:
        return False, f"시스템 호출 표가 없는 아키텍처 {아키텍처}"
    try:
        # C 표준 라이브러리(libc)를 불러온다
        libc = ctypes.CDLL(None, use_errno=True)
    except OSError as e:
        return False, f"libc 없음 {e}"
    # BPF 프로그램 바이트
    프로그램 = 필터(아키텍처, 표)
    # 명령 개수 (명령 하나 = 8바이트)
    n = len(프로그램) // 8
    # C 쪽에서 읽을 수 있는 메모리 버퍼에 복사
    버퍼 = ctypes.create_string_buffer(프로그램, len(프로그램))

    # 커널이 받는 구조체 모양 (명령 개수, 명령 배열의 주소)
    class _sock_fprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]
    # 구조체 채우기
    fprog = _sock_fprog(n, ctypes.cast(버퍼, ctypes.c_void_p))
    # prctl 에 쓰는 상수들
    PR_SET_NO_NEW_PRIVS, PR_SET_SECCOMP, SECCOMP_MODE_FILTER = 38, 22, 2
    # prctl 함수의 인자 타입 알려 주기
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
    # '새 권한을 얻지 않겠다' 고 선언 (seccomp 를 걸기 위한 조건)
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, None, 0, 0) != 0:
        return False, f"no_new_privs 실패 errno {ctypes.get_errno()}"
    # 필터를 건다 — 이제 되돌릴 수 없다
    if libc.prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.addressof(fprog), 0, 0) != 0:
        return False, f"seccomp 실패 errno {ctypes.get_errno()}"
    # 성공
    return True, f"{아키텍처} 거부 {len(set(_번호[아키텍처]['거부'].values()))} + clone(프로세스)·clone3"


# 파일기술자정리(남길): 열려 있는 파일·통로(파일 기술자 번호)를 남길 것과 0·1·2(표준 입출력)만 빼고 모두 닫는다.
def 파일기술자정리(남길):
    """남길 것과 0·1·2 를 뺀 모든 fd 를 닫는다"""
    # 남길 번호들을 정렬
    남길 = sorted({0, 1, 2, *남길})
    # 닫기 시작할 번호
    앞 = 0
    # 남길 번호 사이사이의 구간을 닫는다 (마지막은 열 수 있는 최대 번호까지)
    for fd in 남길 + [os.sysconf("SC_OPEN_MAX") if hasattr(os, "sysconf") else 65536]:
        if fd > 앞:
            # [앞, fd) 구간의 모든 번호를 닫는다
            os.closerange(앞, fd)
        # 남길 번호 다음부터 다시
        앞 = fd + 1


# 걸기(남길): 자식 프로세스에서 한 번 부른다 — 통로 정리 → seccomp → 감사 훅. 되돌릴 수 없으므로 부모에서 부르면 안 된다.
def 걸기(남길=()):
    """자식 프로세스에서 한 번: fd 정리 → seccomp → 감사 훅. (돌이킬 수 없음 — 부모에서 부르지 말 것)"""
    # 리눅스·맥이면 통로 정리
    if os.name == "posix":
        파일기술자정리(남길)
    # seccomp 걸기
    _걸림["seccomp"], _걸림["seccomp사유"] = _seccomp()
    # 감사 훅 걸기
    sys.addaudithook(_훅)
    # 기록
    _걸림["훅"] = True
    # 무엇이 걸렸는지 돌려준다
    return 상태()


# 상태(): 지금까지 걸린 것의 복사본
def 상태():
    return dict(_걸림)
