# [초보 안내] '장치' 폴더 — C 로 짠 물리 장치 시뮬레이터(장치.c)를 컴파일하고, 장치와 주고받는 UDP 패킷을 만들고 읽는 도우미.
# 장치 = 실제 로봇 팔 대신 컴퓨터 안에서 물리 법칙(질량·관성·마찰)대로 움직이는 가짜 팔. 감시기와 네트워크 패킷으로 대화한다.
# 모든 패킷 끝에는 HMAC 꼬리표(비밀 열쇠 서명)가 붙어, 위조·변조된 패킷은 버려진다.
"""로봇.장치 — C 물리 장치 시뮬레이터(장치.c) 의 빌드·프로토콜·실행 도우미

프로토콜 (UDP, 리틀엔디언, 꼬리표 = HMAC-SHA256(열쇠, 앞의 모든 바이트))
    장치 → 감시기  SENS  'S2SN' u32 n · u64 seq · f64 시각 · qa[n] · qb[n] · 힘 · 타코[n] · 설정속도[n] · u32 적용seq · 꼬리표
                    HOME  'S2HM' u32 n · u64 0 · f64 시각 · 원점자세[n] · 타코[n] · 꼬리표          (응답: seq 0 의 CMD)
                    BYE   'S2BY' u32 n · u64 seq · 꼬리표
    감시기 → 장치  CMD   'S2CM' u32 n · u64 seq(받은 SENS 의 seq) · u32 종류(0 제동 · 1 속도) · v[n] · 꼬리표
    조작 → 감시기  OP    'S2OP' u32 0 · u64 seq · u32 종류(1 비상정지 · 2 해제 · 3 목표) · f64 x · f64 y · 꼬리표
장치는 seq 가 맞고 꼬리표가 맞는 CMD 만 받는다 (재전송 방지). 감시기는 seq 가 커지는 SENS 만 받는다.
"""
# hashlib, hmac: 서명
import hashlib
import hmac
# json: 결과 요약 읽기
import json
# os: 경로
import os
# socket: 네트워크 (빈 포트 찾기)
import socket
# struct: 숫자 ↔ 바이트
import struct
# subprocess: gcc·장치 실행
import subprocess

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# gcc 옵션 (경고는 모두 오류)
플래그 = ["-std=c11", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Wno-sign-conversion", "-Werror"]
# MAG: 패킷 종류마다 앞에 붙는 4 바이트 표시 ('S2SN' 등을 숫자로 읽은 값)
MAG = {"SENS": 0x4E533253, "HOME": 0x4D483253, "CMD": 0x4D433253, "BYE": 0x59423253, "OP": 0x504F3253}


# _해시: 옵션과 소스 파일들의 해시 (바뀌면 다시 빌드)
def _해시(*경로):
    h = hashlib.sha256(" ".join(플래그).encode())
    for p in 경로:
        with open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


# 빌드: 장치.c 를 컴파일해 실행 파일 경로를 돌려준다
def 빌드(이름="장치"):
    """장치.c (또는 sha시험.c) 를 컴파일해 실행 파일 경로를 돌려준다 (소스 해시로 캐시)"""
    # 소스
    소스 = os.path.join(여기, f"{이름}.c")
    # 헤더 (SHA-256 구현)
    헤더 = os.path.join(여기, "sha256.h")
    # 빌드 폴더
    폴더 = os.path.join(여기, "_빌드")
    os.makedirs(폴더, exist_ok=True)
    # 실행 파일 이름에 해시를 붙인다
    exe = os.path.join(폴더, f"{이름}_{_해시(소스, 헤더)}")
    # 없으면
    if not os.path.exists(exe):
        # gcc 로 컴파일
        r = subprocess.run(["gcc", *플래그, "-o", exe + ".tmp", 소스, "-lm"], capture_output=True, text=True)
        # 실패하면
        if r.returncode != 0:
            # 오류
            raise RuntimeError(r.stderr[-1500:])
        # 진짜 이름으로
        os.replace(exe + ".tmp", exe)
    # 경로
    return exe


# 꼬리표: HMAC-SHA256 32 바이트
def 꼬리표(열쇠, 몸):
    return hmac.new(열쇠, 몸, hashlib.sha256).digest()


# 서명: 몸 + 꼬리표
def 서명(열쇠, 몸):
    return 몸 + 꼬리표(열쇠, 몸)


# 풀기: 받은 장치 패킷을 해석한다 (꼬리표가 틀리거나 모양이 이상하면 None)
def 풀기(열쇠, 데이터, n):
    """받은 장치 패킷 → (종류, dict) 또는 None (꼬리표·길이·형식이 틀리면)"""
    # 길이가 너무 짧거나 꼬리표가 틀리면 버린다
    if len(데이터) < 48 or not hmac.compare_digest(꼬리표(열쇠, 데이터[:-32]), 데이터[-32:]):
        return None
    # 앞부분: 표시, 관절 수, 순번
    mag, nn, seq = struct.unpack_from("<IIQ", 데이터, 0)
    # 관절 수가 다르면 버린다
    if nn != n:
        return None
    # SENS (센서 값) 패킷이고 길이가 맞으면
    if mag == MAG["SENS"] and len(데이터) == 16 + 8 + 8 * (4 * n + 1) + 4 + 32:
        # double 들을 읽는다
        f = struct.unpack_from(f"<{1 + 4 * n + 1}d", 데이터, 16)
        # 시각과 나머지
        t, 나머지 = f[0], f[1:]
        # 사전으로 (순번, 시각, 엔코더 A·B, 힘, 타코, 설정 속도, 적용 번호)
        return "SENS", {"seq": seq, "시각": t, "qa": 나머지[:n], "qb": 나머지[n:2 * n], "힘": 나머지[2 * n],
                        "타코": 나머지[2 * n + 1:3 * n + 1], "실행": 나머지[3 * n + 1:4 * n + 1],
                        "적용": struct.unpack_from("<I", 데이터, 16 + 8 * (4 * n + 2))[0]}
    # HOME (원점) 패킷
    if mag == MAG["HOME"] and len(데이터) == 16 + 8 + 16 * n + 32:
        f = struct.unpack_from(f"<{1 + 2 * n}d", 데이터, 16)
        # 순번, 시각, 원점 자세, 타코
        return "HOME", {"seq": seq, "시각": f[0], "q": f[1:n + 1], "타코": f[n + 1:]}
    # BYE (끝) 패킷
    if mag == MAG["BYE"] and len(데이터) == 16 + 32:
        return "BYE", {"seq": seq}
    # 모르는 패킷
    return None


# 명령: CMD 패킷 만들기 (v 가 None 이면 제동 신호)
def 명령(열쇠, n, seq, v=None):
    """CMD — v 가 None 이면 제동 신호"""
    # 표시·관절 수·순번·종류 + 속도들
    몸 = struct.pack("<IIQI", MAG["CMD"], n, seq, 0 if v is None else 1) + struct.pack(f"<{n}d", *(v or (0.0,) * n))
    # 서명해서
    return 서명(열쇠, 몸)


# 조작: OP 패킷 만들기 (비상정지·해제·목표)
def 조작(열쇠, n, seq, 종류, x=0.0, y=0.0):
    return 서명(열쇠, struct.pack("<IIQIdd", MAG["OP"], n, seq, {"비상정지": 1, "해제": 2, "목표": 3, "끝": 9}[종류], x, y))


# 빈포트: 쓰이지 않는 UDP 포트 번호 하나를 얻는다
def 빈포트():
    # 소켓을 만들고
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # 포트 0 에 묶으면 운영체제가 빈 포트를 준다
    s.bind(("127.0.0.1", 0))
    # 그 번호
    p = s.getsockname()[1]
    # 닫고
    s.close()
    # 돌려준다
    return p


# 실행파일: 다른 빌드(커버리지용 등)를 쓰고 싶을 때 덮어쓰는 자리
실행파일 = None      # 덮어쓰기 (커버리지용 빌드 등)


# 장치인자: 장치 실행 파일을 띄울 명령줄 인자 목록을 만든다
def 장치인자(env, q0, 포트, 상대포트, 열쇠, 주기수=600, 씨앗=1, 모드="lockstep", 기록=None, 고장들=()):
    # 환경 → 숫자 배열
    from 로봇.커널.커널2 import 환경배열
    # 실행 파일, 환경, 시작 자세
    a = [실행파일 or 빌드(), "--env", ",".join(repr(float(x)) for x in 환경배열(env)), "--q0", ",".join(repr(float(x)) for x in q0),
         # 포트, 상대 주소, 열쇠, 모드
         "--port", str(포트), "--peer", f"127.0.0.1:{상대포트}", "--key", 열쇠.hex(), "--mode", 모드,
         # 주기 수, 난수 씨앗
         "--cycles", str(주기수), "--seed", str(씨앗)]
    # 기록 파일
    if 기록:
        a += ["--log", 기록]
    # 고장 일정마다 --fault 인자
    for g in 고장들:
        a += ["--fault", ":".join(str(x) for x in g)]
    # 인자 목록
    return a


# 요약: 장치가 표준출력으로 낸 마지막 JSON 줄을 읽는다
def 요약(표준출력):
    줄 = [x for x in 표준출력.strip().splitlines() if x.startswith("{")]
    return json.loads(줄[-1]) if 줄 else None


# 장치인자3: 공간 장치(장치3.c) 실행 인자 — 환경 배열은 커널3 순서 (16 + 10n), 나머지는 장치인자 와 같다
def 장치인자3(env, q0, 포트, 상대포트, 열쇠, 주기수=600, 씨앗=1, 모드="lockstep", 기록=None, 고장들=()):
    # 공간 환경 배열
    from 로봇.커널.커널3 import 환경배열
    # 인자 목록
    a = [빌드("장치3"), "--env", ",".join(repr(float(x)) for x in 환경배열(env)), "--q0", ",".join(repr(float(x)) for x in q0),
         "--port", str(포트), "--peer", f"127.0.0.1:{상대포트}", "--key", 열쇠.hex(), "--mode", 모드,
         "--cycles", str(주기수), "--seed", str(씨앗)]
    # 참 기록
    if 기록:
        a += ["--log", 기록]
    # 고장 일정
    for g in 고장들:
        a += ["--fault", ":".join(str(x) for x in g)]
    return a
