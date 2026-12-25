"""test_통신 — TCP·UDP 소켓 코드의 단위 시험과 공격 시험. DB 를 쓰지 않고, 이 컴퓨터(127.0.0.1) 안에서만 돈다."""
import os
import socket
import struct
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 통신.봉투 import 봉투, 봉투오류, 순서창  # noqa: E402
from 통신.tcp import TCP서버, TCP손님  # noqa: E402
from 통신.udp import UDP끝, 흔드는망  # noqa: E402

결과 = []
열쇠 = b"k" * 32


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'통과' if 조건 else '실패'}] {이름}" + (f"  ({설명})" if 설명 else ""), flush=True)


def 거부(f):
    try:
        f()
    except 봉투오류:
        return True
    return False


def 봉투시험():
    b = 봉투(열쇠)
    글 = b.싸기(7, 1, b"hello")
    검사("봉투: 싸고 풀면 그대로", b.풀기(글) == (7, 1, b"hello"))
    바뀐 = bytearray(글)
    바뀐[20] ^= 1
    검사("봉투: 한 비트만 바뀌어도 거부 (HMAC)", 거부(lambda: b.풀기(bytes(바뀐))))
    검사("봉투: 다른 열쇠의 봉투 거부", 거부(lambda: 봉투(b"x" * 32).풀기(글)))
    검사("봉투: 길이를 속인 봉투 거부", 거부(lambda: b.풀기(글[:-1])))
    검사("봉투: 너무 큰 본문은 싸지도 않음", 거부(lambda: b.싸기(1, 1, b"x" * (봉투.최대본문 + 1))))
    검사("봉투: 열쇠는 32바이트 이상", 거부(lambda: 봉투(b"short")))


def 순서창시험():
    창 = 순서창()
    답 = [창.받기(s) for s in (1, 2, 2, 5, 3, 4, 1)]
    검사("순서창: 새것·중복·뒤바뀜을 가림", 답 == ["새것", "새것", "중복", "새것", "새것", "새것", "중복"], 답)
    검사("순서창: 창(64)보다 오래된 번호는 거부", 순서창().받기(1) == "새것" and [창.받기(200), 창.받기(100)] == ["새것", "너무 오래됨"])
    검사("순서창: 마지막 번호는 한 칸(포인터)만 들고 다님", 창.마지막 == 200)


def tcp시험():
    받은 = []
    서 = TCP서버(열쇠, lambda 번호, 종류, 본문: 본문.upper(), 포트=0)
    threading.Thread(target=서.serve_forever, daemon=True).start()
    try:
        with TCP손님(열쇠, 서.포트) as 손:
            검사("TCP: 요청·응답 (길이 머리로 틀을 나눔)", 손.묻기(1, b"ping") == b"PING")
            검사("TCP: 한 연결에서 여러 번", [손.묻기(1, f"a{i}".encode()) for i in range(3)] == [b"A0", b"A1", b"A2"])
        # 다시 보내기(재전송 공격): 같은 번호의 봉투를 두 번
        s = socket.create_connection(("127.0.0.1", 서.포트), 3)
        글 = 봉투(열쇠).싸기(1, 1, b"once")
        s.sendall(글)
        첫 = s.recv(4096)
        s.sendall(글)
        s.settimeout(2)
        try:
            둘 = s.recv(4096)
        except (TimeoutError, ConnectionResetError):
            둘 = b""
        s.close()
        검사("TCP: 같은 봉투를 다시 보내면 거부하고 연결을 끊음", 첫 and not 둘)
        # 위조 봉투
        s = socket.create_connection(("127.0.0.1", 서.포트), 3)
        s.sendall(봉투(b"z" * 32).싸기(1, 1, b"evil"))
        s.settimeout(2)
        try:
            답 = s.recv(4096)
        except (TimeoutError, ConnectionResetError):
            답 = b""
        s.close()
        검사("TCP: 열쇠 없는 봉투는 대답 없이 끊음", 답 == b"")
        # 거대한 길이 머리
        s = socket.create_connection(("127.0.0.1", 서.포트), 3)
        s.sendall(봉투.표시 + struct.pack(">BBQI", 봉투.판, 1, 1, 0xFFFFFFFF))
        s.settimeout(2)
        try:
            답 = s.recv(4096)
        except (TimeoutError, ConnectionResetError):
            답 = b""
        s.close()
        검사("TCP: 4GB 라고 속인 길이 머리는 읽기 전에 끊음", 답 == b"")
        # 느린 연결 (slowloris): 머리 몇 바이트만 보내고 멈춤
        느린 = []
        for _ in range(서.주소연결한도 + 10):
            try:
                k = socket.create_connection(("127.0.0.1", 서.포트), 2)
                k.sendall(봉투.표시[:1])
                느린.append(k)
            except OSError:
                break
        t = time.time()
        try:
            with TCP손님(열쇠, 서.포트, 주소="127.0.0.2") as 손:
                살았 = 손.묻기(1, b"ok") == b"OK"
        except OSError:
            살았 = False
        검사("TCP: 느린 연결이 한도까지 차도 다른 주소는 이용", 살았, f"{time.time() - t:.2f}초")
        time.sleep(서.읽기초 + 1)
        끊김 = sum(1 for k in 느린 if _끊겼나(k))
        검사("TCP: 느린 연결은 읽기 시간 상한에서 끊김", 끊김 >= len(느린) - 1, f"{끊김}/{len(느린)}")
        for k in 느린:
            k.close()
    finally:
        서.shutdown()
        서.server_close()


def _끊겼나(k):
    k.settimeout(0.2)
    try:
        return k.recv(1) == b""
    except (ConnectionResetError, BrokenPipeError):
        return True
    except TimeoutError:
        return False


def udp시험():
    받음 = []
    망 = 흔드는망(잃음=0.3, 겹침=0.2, 뒤바뀜=0.3, 씨앗=4)
    가 = UDP끝(열쇠, 망=망)
    나 = UDP끝(열쇠, 받으면=lambda 번호, 본문: 받음.append(본문), 망=망)
    try:
        for i in range(200):
            가.믿고보내기(나.주소, f"m{i}".encode())
        끝 = time.time() + 15
        while len(받음) < 200 and time.time() < 끝:
            time.sleep(0.05)
        검사("UDP: 잃음 30% · 겹침 20% · 뒤바뀜 30% 에서도 200개가 정확히 한 번씩, 순서대로",
            받음 == [f"m{i}".encode() for i in range(200)], f"받은 {len(받음)}개, 다시 보냄 {가.다시보낸수}번, 버린 겹침 {나.버린수}개")
        # 위조 데이터그램
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.sendto(봉투(b"q" * 32).싸기(10_000, UDP끝.자료, b"evil"), 나.주소)
        s.sendto(b"\x00" * 50, 나.주소)
        time.sleep(0.3)
        검사("UDP: 열쇠 없는 데이터그램·쓰레기는 버림", b"evil" not in 받음 and 나.거부수 >= 2, f"거부 {나.거부수}")
    finally:
        가.닫기()
        나.닫기()


if __name__ == "__main__":
    봉투시험(); 순서창시험(); tcp시험(); udp시험()  # noqa: E702
    print(f"{sum(결과)}/{len(결과)} 통과")
    raise SystemExit(0 if all(결과) else 1)
