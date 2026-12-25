# [초보 안내] 게임 손님 (UDP). 입력 한 단어만 믿고보내기로 보내고, 서버가 그냥보내기로 돌려주는 최신 상태만 들고 있는다.
#   날것(): 시험용 — 서버가 거부해야 할 메시지(피해·좌표를 직접 적은 핵)를 그대로 보낸다.
"""손님 — 게임손님(서버주소, 열쇠, 이름, 망).입력(단어) · 날것(사전) · 최신 · 닫기()"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from 통신.udp import UDP끝  # noqa: E402


class 게임손님:
    # ── 매개변수 (초기조건) ──
    def __init__(나, 서버주소, 열쇠, 이름, 망=None):
        나.서버주소, 나.이름 = 서버주소, 이름
        나.최신 = {}                                             # 서버가 보낸 가장 새 상태 (포인터 한 칸)
        나.끝 = UDP끝(열쇠, 망=망, 상태받으면=나._상태)
        나.입력("입장")

    def _상태(나, 주소, 번호, 본문):
        # 비교: 내가 접속한 서버에서 온 것만
        if 주소 == 나.서버주소:
            try:
                나.최신 = json.loads(본문)
            except ValueError:
                pass

    def 입력(나, 단어):
        나.끝.믿고보내기(나.서버주소, json.dumps({"입력": 단어, "이름": 나.이름}, ensure_ascii=False).encode())

    def 날것(나, 사전):
        나.끝.믿고보내기(나.서버주소, json.dumps(사전, ensure_ascii=False).encode())

    def 닫기(나):
        나.끝.닫기()
