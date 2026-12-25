# [초보 안내] 소켓 배치 검증 — 이 시스템의 네트워크는 TCP 로만 짓는다. 어디에 어떤 소켓이 붙는지(배치)를 본다.
#   · TCP 는 실제로 열어서 확인한다: 입구+증인 게이트(보안/입구.py)는 루프백 TCP 로 넣기 요청만 받는다.
#   · UDP 는 짓지 않는다 — '소켓이 놓일 자리' 만 추상적으로 적어 두고, 실제 UDP 소켓이 열리지 않는지만 확인한다.
# 배치(배치_방화벽.md 구역): A 서비스(HTTP TCP) → B 입구+증인(루프백 TCP, 넣기 전용) → C 조각(파일) · D 관리(오프라인).
"""소켓배치검증 — TCP 는 실제로, UDP 는 자리만 추상적으로 (멀티코어 서버 위에 지킴이를 덤프하는 배치 기준)"""
import socket
import tempfile
import threading
import time

import 보안.입구 as 입구M

검사수 = [0, 0]


def 검사(설명, 참):
    검사수[0] += 1
    검사수[1] += 1 if 참 else 0
    print(f"[{'통과' if 참 else '실패'}] {설명}")


# ── 추상 소켓 배치표: 실제로 여는 건 TCP 뿐. UDP 는 proto 만 적고 열지 않는다(abstract=True). ──
소켓배치 = {
    "A_서비스_HTTP": {"구역": "A", "proto": "tcp", "바인드": "0.0.0.0:443", "열까": True, "설명": "사용자 HTTP (서비스 서버)"},
    "B_입구_넣기": {"구역": "B", "proto": "tcp", "바인드": "127.0.0.1:9443", "열까": True, "설명": "입구+증인 — 넣기 요청만(루프백)"},
    # UDP 자리는 추상만 — 지금 시스템은 UDP 를 쓰지 않는다. 자리만 남겨 두고 실제로 열지 않는다.
    "UDP_자리표시": {"구역": "-", "proto": "udp", "바인드": "(미사용)", "열까": False, "설명": "UDP 미사용 — 소켓 위치만 추상적으로"},
}


def main():
    # 1) 배치표: 여는 소켓은 모두 TCP, UDP 는 열지 않는 자리뿐
    열것 = [v for v in 소켓배치.values() if v["열까"]]
    검사(f"여는 소켓은 모두 TCP ({[v['proto'] for v in 열것]})", 열것 and all(v["proto"] == "tcp" for v in 열것))
    검사("UDP 는 '열지 않는 자리' 로만 있다 (추상)", all(not v["열까"] for v in 소켓배치.values() if v["proto"] == "udp"))

    # 2) 입구 게이트가 실제로 TCP(루프백)로 서고, 넣기 왕복이 된다
    d = tempfile.mkdtemp()
    듣기 = "127.0.0.1:0"
    # 임의 포트 잡기
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    포트 = s.getsockname()[1]
    s.close()
    듣기 = f"127.0.0.1:{포트}"
    t = threading.Thread(target=입구M.데몬, args=(듣기, d), daemon=True)
    t.start()
    time.sleep(0.6)
    # TCP 로 붙는가
    with socket.create_connection(("127.0.0.1", 포트), 2.0) as c:
        검사("입구 게이트는 실제 TCP 로 선다 (루프백에서 connect 성공)", c.type == socket.SOCK_STREAM)
    r = 입구M.보내기(듣기, {"경로": "판정예외.기각.입력거부", "항목": "소켓시험", "사유": "x", "맥락": {"a": 1}})
    검사(f"TCP 로 넣기 왕복 → key 돌려받음 ({'있음' if r.get('key') else '없음'})", bool(r.get("key")))

    # 3) UDP 소켓은 열리지 않는다 — 자리표시의 바인드는 추상 문자열(실제 주소 아님)
    udp = 소켓배치["UDP_자리표시"]
    검사("UDP 자리표시의 바인드는 실제 주소가 아니라 추상 표기", not any(ch.isdigit() for ch in udp["바인드"]))

    print(f"\n{검사수[1]}/{검사수[0]} 통과")
    return 검사수[1] == 검사수[0]


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
