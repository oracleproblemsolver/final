# [초보 안내] TCP 소켓 서버와 손님. 연결(3-way handshake: SYN → SYN-ACK → ACK)은 운영체제가 맺는다 — 앱이 SYN 을 다룰 일은 없다.
#   앱이 할 일은 셋: ① 바이트 흐름을 봉투 단위로 나누기(길이 머리) ② 봉투의 도장·번호 확인 ③ 시간·크기·연결 수 상한.
#   공격과 막는 곳:
#     느린 연결(slowloris)     → 읽기 시간 상한(읽기초), 한 주소의 동시 연결 수(주소연결한도)
#     거대한 길이 머리          → 머리만 먼저 읽고, 상한을 넘으면 본문을 읽기 전에 끊음
#     위조·변조                 → HMAC 도장이 틀리면 대답 없이 끊음
#     다시 보내기(재전송 공격)  → 연결마다 번호가 늘어나야 함 (순서창)
#   기본은 127.0.0.1 — 밖으로 열려면 앞에 TLS 프록시(nginx)를 둔다 (배포/nginx.conf).
"""tcp — TCP서버(열쇠, 처리, 포트).serve_forever() · TCP손님(열쇠, 포트).묻기(종류, 본문) → 본문"""
# socket·socketserver: 소켓 / threading: 연결 수 세기
import socket
import socketserver
import threading

from 통신.봉투 import 봉투, 봉투오류, 순서창


class _처리기(socketserver.BaseRequestHandler):
    """연결 하나: 봉투를 읽고 → 처리 → 답장. 규칙을 어기면 그 자리에서 끊는다."""

    def _정확히(나, n):
        조각 = bytearray()
        while len(조각) < n:
            받음 = 나.request.recv(n - len(조각))
            if not 받음:
                raise ConnectionError("상대가 끊음")
            조각 += 받음
        return bytes(조각)

    def handle(나):
        서 = 나.server
        나.request.settimeout(서.읽기초)
        창 = 순서창()
        try:
            for _ in range(서.연결당최대):
                머리 = 나._정확히(봉투.머리길이)
                종류, 번호, 길이 = 서.봉투.머리읽기(머리)          # 길이가 상한을 넘으면 여기서 끊김
                번호, 종류, 본문 = 서.봉투.풀기(머리 + 나._정확히(길이 + 봉투.도장길이))
                if 창.받기(번호) != "새것":
                    raise 봉투오류("다시 보낸 봉투")
                답 = 서.처리(번호, 종류, 본문)
                나.request.sendall(서.봉투.싸기(번호, 종류, 답))
        except (봉투오류, ConnectionError, TimeoutError, OSError):
            return                                               # 대답 없이 끊는다 (무엇이 틀렸는지 알려 주지 않음)


class TCP서버(socketserver.ThreadingTCPServer):
    # ── 전역상수 (default) ──
    읽기초 = 5.0                  # 봉투 하나를 이 시간 안에 다 보내야 함
    주소연결한도 = 20             # 한 주소의 동시 연결 (배포/nginx.conf 의 limit_conn 과 같은 값)
    연결당최대 = 10_000           # 한 연결에서 주고받는 봉투 수
    daemon_threads = True
    allow_reuse_address = True

    # ── 매개변수 (초기조건) ──
    def __init__(나, 열쇠, 처리, 호스트="127.0.0.1", 포트=0):
        나.봉투, 나.처리 = 봉투(열쇠), 처리
        나._연결 = {}
        나._자물쇠 = threading.Lock()
        super().__init__((호스트, 포트), _처리기)
        나.포트 = 나.server_address[1]

    # 비교 (비교자료형): 한 주소의 연결 수가 한도 안인가 → 아니면 받자마자 닫음
    def verify_request(나, request, client_address):
        with 나._자물쇠:
            n = 나._연결.get(client_address[0], 0)
            if n >= 나.주소연결한도:
                return False
            나._연결[client_address[0]] = n + 1
        return True

    def shutdown_request(나, request):
        try:
            주소 = request.getpeername()[0]
        except OSError:
            주소 = None
        with 나._자물쇠:
            if 주소 in 나._연결:
                나._연결[주소] -= 1
                if not 나._연결[주소]:
                    del 나._연결[주소]
        super().shutdown_request(request)


class TCP손님:
    # ── 매개변수 (초기조건) ──
    def __init__(나, 열쇠, 포트, 호스트="127.0.0.1", 주소=None, 초=5.0):
        나.봉투 = 봉투(열쇠)
        나.소켓 = socket.create_connection((호스트, 포트), 초, source_address=(주소, 0) if 주소 else None)
        나.번호 = 0                                              # 보낼 때마다 하나씩 (포인터)

    def __enter__(나):
        return 나

    def __exit__(나, *a):
        나.소켓.close()

    def 묻기(나, 종류, 본문):
        나.번호 += 1
        나.소켓.sendall(나.봉투.싸기(나.번호, 종류, 본문))
        머리 = 나._정확히(봉투.머리길이)
        _, _, 길이 = 나.봉투.머리읽기(머리)
        번호, _, 답 = 나.봉투.풀기(머리 + 나._정확히(길이 + 봉투.도장길이))
        # 비교 (비교자료형): 내가 보낸 번호의 답인가
        if 번호 != 나.번호:
            raise 봉투오류("다른 요청의 답")
        return 답

    def _정확히(나, n):
        조각 = bytearray()
        while len(조각) < n:
            받음 = 나.소켓.recv(n - len(조각))
            if not 받음:
                raise ConnectionError("서버가 끊음")
            조각 += 받음
        return bytes(조각)
