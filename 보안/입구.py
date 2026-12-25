# [초보 안내] 입구(gateway) — 넣기와 증인 공동 서명'만' 하는 작은 전용 데몬. (배치_방화벽.md 의 구역 B)
#   왜 따로 두나: 열쇠 C·증인 비밀열쇠를 서비스(웹/백엔드)에서 떼어 이 작은 프로세스에만 둔다. 그러면 서비스가
#   통째로 털려도 장부·도장·크레딧·증인 서명을 위조 못 하고, 조각에 직접 쓰지도 못한다 (C-위조·DoS 가 사라진다).
#   면적을 작게: 여기엔 사용자 입력·웹 스택을 두지 않는다. 받는 것은 '넣을 예외 한 건' 뿐이고, 돌려주는 것은 key 뿐.
#
#   프로토콜: 루프백 TCP, 한 줄 = JSON 요청. 요청 {"경로","항목","사유","맥락","원인"} → 응답 {"key"} 또는 {"오류"}.
#     경로: 판정예외 상속 경로(예 "판정예외.기각.입력거부"). 모르면 칸오류로.  맥락: 넣을 맥락 dict.  원인: 원래 오류 문장.
#   서비스(구역 A)는 이 포트로만 넣기 요청을 보낸다. 입구는 밖으로 나가지 않는다 (systemd: IPAddressDeny=any 외 루프백).
import json
import socket
import socketserver

import 틀
from 틀.결과 import 판정예외
from 보안.금고 import 기본금고


def _예외만들기(경로, 항목, 사유):
    """상속 경로로 판정예외 자식 클래스를 찾아 그 예외를, 못 찾으면 칸오류(패턴 결함)를 만든다."""
    자리, 할일 = {판정예외.경로(): 판정예외}, [판정예외]
    while 할일:
        T = 할일.pop()
        for C in T.__subclasses__():
            자리[C.경로()] = C
            할일.append(C)
    T = 자리.get(경로)
    if T is None or T is 판정예외:
        return 틀.칸오류(항목 or "입구", 사유 or "")
    try:
        return T(항목 or "입구", 사유 or "")
    except TypeError:
        return 틀.칸오류(항목 or "입구", 사유 or "")


class 입구:
    """넣기 요청 한 건 → key. 금고 하나를 쥐고 공유한다 (C·증인 비밀열쇠는 이 프로세스에만)."""

    def __init__(self, 폴더, 색인경로=None):
        self.금 = 기본금고(폴더, 색인경로=색인경로)                # 증인=True (기본) — 여기서 공동 서명

    # 할일 (허용 목록 — 이 밖의 요청은 거부): 넣기(기본) · 지문(열쇠 C 로 개인정보 지문만 계산, 평문을 남기지 않음) · 점검(장부·잠김·설정 무결성)
    #   열기 · 잊기 · 재봉인은 없다 — 그건 구역 D(관리, 증표를 든 사람)의 일이다.
    할일들 = ("넣기", "지문", "점검")

    def 처리(self, 요청):
        할일 = 요청.get("할일", "넣기") if isinstance(요청, dict) else None
        if 할일 not in self.할일들:
            return {"오류": "허용 안 된 할일"}
        if 할일 == "지문":
            덩이 = 요청.get("덩이")
            if not isinstance(덩이, str) or len(덩이) > 600:
                return {"오류": "덩이"}
            return {"지문": self.금.개인지문(덩이)}
        if 할일 == "점검":
            from 보안.금고 import 자가시험
            통과, 문제 = 자가시험(self.금)
            return {"통과": 통과, "문제": 문제}
        try:
            e = _예외만들기(요청.get("경로", ""), 요청.get("항목", ""), 요청.get("사유", ""))
            원인 = 요청.get("원인")
            key = self.금.넣기(e, 요청.get("맥락") or {},
                              원인=ValueError(str(원인)) if 원인 else None)
            return {"key": key}
        except Exception as 오류:                                 # noqa: BLE001 — 입구는 오류를 삼키고 응답만 (면적 작게)
            return {"오류": type(오류).__name__}


def 데몬(듣기, 폴더, 색인경로=None):
    """루프백 TCP 한 줄 JSON 서버. 듣기 = 'ip:port'."""
    g = 입구(폴더, 색인경로)
    host, port = 듣기.rsplit(":", 1)

    class 핸들러(socketserver.StreamRequestHandler):
        def handle(self):
            for 줄 in self.rfile:
                try:
                    요청 = json.loads(줄.decode())
                except ValueError:
                    self.wfile.write(b'{"\xec\x98\xa4\xeb\xa5\x98":"JSON"}\n')
                    continue
                self.wfile.write((json.dumps(g.처리(요청), ensure_ascii=False) + "\n").encode())

    class 서버(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        address_family = socket.AF_INET

    with 서버((host, int(port)), 핸들러) as s:
        s.serve_forever()


def 보내기(듣기, 요청, 제한초=5.0):
    """서비스(구역 A)가 입구로 넣기 요청을 보내는 작은 클라이언트 — 돌려받는 건 key 뿐."""
    host, port = 듣기.rsplit(":", 1)
    with socket.create_connection((host, int(port)), 제한초) as c:
        c.sendall((json.dumps(요청, ensure_ascii=False) + "\n").encode())
        with c.makefile() as f:
            return json.loads(f.readline())


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="예외 금고 입구 (넣기·증인 공동 서명 전용)")
    p.add_argument("--듣기", default="127.0.0.1:9443")
    p.add_argument("--폴더", required=True)
    p.add_argument("--색인", default=None)
    p.add_argument("--자가시험", action="store_true")
    a = p.parse_args()
    if a.자가시험:
        import tempfile
        import threading
        import time
        폴더 = tempfile.mkdtemp()
        t = threading.Thread(target=데몬, args=(a.듣기, 폴더), daemon=True)
        t.start()
        time.sleep(0.5)
        r = 보내기(a.듣기, {"경로": "판정예외.기각.입력거부", "항목": "입구시험", "사유": "x",
                        "맥락": {"환자": "홍길동"}, "원인": "원본 오류"})
        print("자가시험:", "성공" if r.get("key") else "실패", r)
    else:
        데몬(a.듣기, a.폴더, a.색인)
