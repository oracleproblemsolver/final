# [초보 안내] 바깥 프로그램(연구 스크립트·오라클 검증기·Lean)을 '가둬서' 돌리는 유일한 문.
#   사용자가 보낸 Lean 코드는 무엇이든 할 수 있다고 보고, 프로그램을 믿는 대신 운영체제가 막게 한다.
#   못 하는 것: 허락 안 한 파일 읽기 · 작업 폴더 밖 쓰기 · 네트워크 · 새 프로세스 · 서버의 환경 변수 보기 · 시간·출력 상한 넘기기
#   실제로 가두는 일은 가둠_시작.py (Landlock + seccomp). 이 파일은 작업 폴더·상한·환경을 준비하고 결과를 거둔다.
#   리눅스 Landlock + seccomp 가 없으면 아무것도 돌리지 않는다 (닫힌 쪽으로 실패).
"""가둠 — 가둠().실행(명령, 입력, 초, 읽기, 파일들, 메모리) → 실행결과(코드, 출력, 오류, 초과, 걸린초)"""
# json: 가둠_시작.py 에 설정을 한 줄로 넘김
import json
# os·shutil·tempfile: 작업 폴더 만들고 지우기, 파일 복사
import os
import shutil
# signal: 시간이 넘으면 프로세스 묶음 전체를 끔
import signal
# subprocess: 가둠_시작.py 를 새 프로세스로
import subprocess
import sys
import tempfile
# time: 걸린 시간
import time
# namedtuple: 결과 묶음
from collections import namedtuple

# 실행결과: 종료 코드 · 표준 출력 · 표준 오류 · 시간 초과였나 · 걸린 초
실행결과 = namedtuple("실행결과", "코드 출력 오류 초과 걸린초")


class 가둠:
    # ── 전역상수 (default · 미분연산자) ──
    출력한도 = 512 * 1024                                   # 출력은 이 바이트까지만 읽음
    시작 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "가둠_시작.py")
    기본읽기 = ("/usr/lib", "/usr/lib64", "/lib", "/lib64", "/etc/ld.so.cache", "/dev/urandom", "/dev/random",
            "/proc/meminfo", "/proc/cpuinfo", "/proc/stat", "/sys/fs/cgroup", "/sys/devices/system/cpu")
    가둠실패 = 97                                           # 가둠_시작.py 가 가두지 못했을 때의 종료 코드
    파일크기한도 = 8 << 20                                  # 작업 폴더에 쓰는 파일 하나의 상한 (출력 파일 포함)
    열린파일한도 = 256

    # 파이썬경로(): 파이썬 스크립트를 돌릴 때 읽어야 하는 곳 (인터프리터와 설치된 꾸러미)
    @staticmethod
    def 파이썬경로():
        import numpy
        곳 = {os.path.realpath(sys.executable), os.path.dirname(os.__file__), os.path.join(sys.base_prefix, "lib"),
             os.path.dirname(os.path.dirname(numpy.__file__))}
        return tuple(sorted(곳))

    # 실행(명령, 입력, 초, 읽기, 파일들, 메모리)
    #   매개변수: 파일들 = 작업 폴더에 복사할 {작업 폴더 안의 상대 경로: 원본} (목록이면 이름 그대로)
    #             메모리 = None 이면 주소 공간 상한을 걸지 않는다 (Java 는 -Xmx 로)
    def 실행(나, 명령, 입력=b"", 초=10, 읽기=(), 파일들=(), 메모리=1 << 30):
        작업 = tempfile.mkdtemp(prefix="가둠_")
        try:
            나._복사(작업, 파일들)
            결과 = 나._돌리기(작업, 나._설정(작업, 명령, 읽기, 초, 메모리), 입력, 초)
        finally:
            shutil.rmtree(작업, ignore_errors=True)
        # 비교: 가두기 자체가 실패했으면 결과를 주지 않고 오류로 (닫힌 쪽으로 실패)
        if 결과.코드 == 나.가둠실패 and "가둠실패" in 결과.오류:
            raise RuntimeError(결과.오류.strip()[-200:])
        return 결과

    def _복사(나, 작업, 파일들):
        짝들 = 파일들.items() if isinstance(파일들, dict) else ((os.path.basename(f), f) for f in 파일들)
        for 상대, 원본 in 짝들:
            곳 = os.path.join(작업, 상대)
            os.makedirs(os.path.dirname(곳), exist_ok=True)
            shutil.copy(원본, 곳)

    def _설정(나, 작업, 명령, 읽기, 초, 메모리):
        상한 = {"RLIMIT_CPU": int(초 * 2) + 1, "RLIMIT_FSIZE": 나.파일크기한도, "RLIMIT_NOFILE": 나.열린파일한도, "RLIMIT_CORE": 0}
        if 메모리:
            상한["RLIMIT_AS"] = 메모리
        명령 = [os.path.realpath(shutil.which(명령[0]) or 명령[0]), *명령[1:]]
        환경 = {"PATH": "/usr/bin", "HOME": 작업, "TMPDIR": 작업, "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
              "OPENBLAS_NUM_THREADS": "1"}                         # 서버의 환경 변수(비밀)는 하나도 넘기지 않는다
        return {"명령": 명령, "읽기": [*나.기본읽기, 명령[0], *읽기], "작업": 작업, "상한": 상한, "환경": 환경}

    def _돌리기(나, 작업, 설정, 입력, 초):
        시작 = time.perf_counter()
        # 출력은 파일로 받는다 — 상한(RLIMIT_FSIZE)을 커널이 지키므로 서버 메모리를 채울 수 없다
        with tempfile.TemporaryFile() as 나옴, tempfile.TemporaryFile() as 오류, tempfile.TemporaryFile() as 들어감:
            들어감.write(입력)
            들어감.seek(0)
            p = subprocess.Popen([sys.executable, "-I", "-S", 나.시작, json.dumps(설정)], stdin=들어감, stdout=나옴, stderr=오류,
                                 cwd=작업, env=설정["환경"], start_new_session=True, close_fds=True)
            초과 = False
            try:
                p.wait(초)
            except subprocess.TimeoutExpired:
                초과 = True
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
            return 실행결과(p.returncode, 나._읽기(나옴), 나._읽기(오류), 초과, round(time.perf_counter() - 시작, 2))

    def _읽기(나, f):
        f.seek(0)
        return f.read(나.출력한도).decode("utf-8", "ignore")
