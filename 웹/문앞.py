# [초보 안내] 소켓 앞의 문지기. 예전에는 파이썬 학습용 http.server 를 썼는데, 느린 연결 80개로 서버 전체가 멈췄다.
#   지금은 검증된 WSGI 서버(waitress)를 쓴다: 요청을 끝까지 다 받은 뒤에야 일꾼에게 넘기므로 느린 손님이 일꾼을 붙잡지 못한다.
#   여기서 더한 것은 하나 — 한 주소가 동시에 열 수 있는 연결 수. 판단은 모두 웹판정기가 한다.
"""웹.문앞 — WSGI 앱(environ → 날요청 → 웹판정기 → 응답)과 연결 수를 제한하는 서버"""
import ipaddress
import logging
import time
from urllib.parse import urlsplit

from waitress.adjustments import Adjustments
from waitress.channel import HTTPChannel
from waitress.server import TcpWSGIServer

from 웹.웹결과 import 너무큼, 요청거부
from 웹.웹틀 import 날요청

주소연결한도 = 40
상태글 = {200: "OK", 201: "Created", 304: "Not Modified"}


def 웹앱(판정기):
    # ▶ W2 문앞(waitress)이 요청을 끝까지 받은 뒤 일꾼 스레드에 넘긴다 (느린 연결은 일꾼을 붙잡지 못한다) — README「동작 순서」
    def 앱(환, 시작응답):
        머리 = [(k[5:].replace("_", "-").title(), v) for k, v in 환.items() if k.startswith("HTTP_")]
        for k in ("CONTENT_TYPE", "CONTENT_LENGTH"):
            if 환.get(k):
                머리.append((k.replace("_", "-").title(), 환[k]))
        주소 = urlsplit("http://x" + 환["REQUEST_URI"] if 환["REQUEST_URI"].startswith("/") else 환["REQUEST_URI"])
        # ▶ W3 날요청(방법·경로·질의·머리·주소·시각) + 본문읽기 함수 → 판정기.판정 — README「동작 순서」
        날 = 날요청(환["REQUEST_METHOD"], 주소.path or "/", 주소.query, tuple(머리), 환["REMOTE_ADDR"], time.time())

        def 본문읽기(한도):
            글 = 환.get("CONTENT_LENGTH") or "0"
            if not (글.isascii() and 글.isdigit()):
                raise 요청거부("본문", "Content-Length 가 숫자가 아님")
            if not 0 < int(글) <= 한도:
                raise 너무큼("본문", f"본문은 1 ~ {한도} 바이트")
            return 환["wsgi.input"].read(int(글))
        if 판정기.수신("요청") != "판정":                     # 리액터: '요청' 사건의 처리기를 패턴이 고른다
            시작응답("503 -", [("Content-Length", "0")])
            return [b""]
        응답 = 판정기.판정(날, 본문읽기)
        시작응답(f"{응답.상태} {상태글.get(응답.상태, '-')}", [*응답.머리, ("Content-Length", str(len(응답.본문)))])
        return [] if 날.방법 == "HEAD" else [응답.본문]
    return 앱


def _묶음(주소):
    """연결 수를 세는 단위: IPv4 는 주소 하나, IPv6 는 /64 (한 사람이 보통 /64 를 통째로 받는다)"""
    try:
        a = ipaddress.ip_address(주소)
    except ValueError:
        return 주소
    return str(a) if a.version == 4 else str(ipaddress.ip_network((a, 64), strict=False))


class 한정서버(TcpWSGIServer):
    """프록시 뒤가 아닐 때: 한 주소의 동시 연결이 한도를 넘으면 새 연결을 바로 끊는다 (프록시 뒤에서는 nginx 의 limit_conn 이 한다)"""
    # ▶ W1 연결: 한 주소의 동시 연결 수를 세고 받는다 — README「동작 순서」
    def handle_accept(self):
        try:
            v = self.accept()
        except OSError:
            return
        if v is None:
            return
        연결, 주소 = v
        if not self.adj.trusted_proxy:
            나 = _묶음(주소[0])
            if sum(_묶음(c.addr[0]) == 나 for c in self.active_channels.values()) >= 주소연결한도:
                연결.close()
                return
        self.set_socket_options(연결)
        HTTPChannel(self, 연결, 주소, self.adj, map=self._map)


def 서버(판정기, 호스트, 포트, 일꾼수, 최대본문, 믿는프록시=None):
    logging.getLogger("waitress").setLevel(logging.ERROR)
    설정 = {"listen": f"{f'[{호스트}]' if ':' in 호스트 else 호스트}:{포트}", "threads": 일꾼수, "ident": None, "connection_limit": 1000,
          "channel_timeout": 30, "cleanup_interval": 5, "max_request_header_size": 32 * 1024,
          "max_request_body_size": 최대본문, "asyncore_use_poll": True, "backlog": 512, "clear_untrusted_proxy_headers": True}
    if 믿는프록시:
        설정.update(trusted_proxy=믿는프록시, trusted_proxy_count=1, trusted_proxy_headers={"x-forwarded-for"})
    adj = Adjustments(**설정)
    return 한정서버(웹앱(판정기), adj=adj, sockinfo=adj.listen[0])
