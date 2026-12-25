# [초보 안내] 서버 권위형 게임 서버 (UDP). 손님은 '무엇을 누르고 싶은가'(입력)만 보내고, 위치·피해·경험치는 서버만 계산한다.
#   그래서 손님이 피해 99,999,999 나 좌표를 직접 보내도 무시된다 (핵 방어의 기본: 손님을 믿지 않는다).
#   통신 배치:
#     손님 → 서버  입력      믿고보내기 (잃으면 다시 보냄, 순서 맞춤 — 누른 키가 사라지면 안 됨)
#     서버 → 손님  상태      그냥보내기 (최신 상태만 중요 — 늦게 온 옛 상태는 순서창이 버림)
#   검사 (비교자료형): 허용된 칸만 · 아는 입력만 · 틱당 입력 수 상한 · 틱당 이동 상한
#   열쇠: 데모는 서버가 만든 세션 열쇠를 손님에게 직접 건넨다. 실제로는 웹서비스의 로그인(HTTPS·2FA) 뒤에 세션마다 발급한다.
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""서버 — 게임서버(망).시작() · 상태() · 멈추기() / 거부 = {사유: 횟수}"""
# json: 메시지 / queue·threading·time: 틱 / secrets: 세션 열쇠
import json
import os
import queue
import secrets
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from 게임.규칙 import 몬스터, 성장, 피해  # noqa: E402
from 통신.udp import UDP끝  # noqa: E402


class 캐릭터:
    # ── 매개변수 (초기조건) ──
    def __init__(나, 이름):
        나.이름, 나.x, 나.y, 나.레벨, 나.경험치 = 이름, 0, 0, 1, 0
        나.공격, 나.숙련 = 40, 10
        나.사냥 = 나.준피해 = 0
        나.몹체력 = 몬스터.체력(1)

    def 표(나):
        return {"x": 나.x, "y": 나.y, "레벨": 나.레벨, "경험치": 나.경험치, "사냥": 나.사냥, "준피해": 나.준피해, "몹체력": 나.몹체력}


class 게임서버:
    # ── 전역상수 (default) ──
    틱초 = 1 / 30
    한틱최대이동 = 6              # 픽셀 — 속도 핵을 막는 기준
    한틱최대입력 = 8
    허용칸 = {"입력", "이름"}
    아는입력 = {"왼쪽", "오른쪽", "점프", "공격", "입장"}
    최대레벨 = 250
    최대인원 = 64

    # ── 매개변수 (초기조건) ──
    def __init__(나, 망=None):
        나.열쇠 = secrets.token_bytes(32)
        나._받은 = queue.Queue()
        나.끝 = UDP끝(나.열쇠, 망=망, 주소받으면=lambda 주소, 번호, 본문: 나._받은.put((주소, 본문)))   # 받은 입력은 틱 줄에 넣고, 틱에서만 계산
        나.주소 = 나.끝.주소
        나.캐릭터 = {}                                           # 주소 → 캐릭터
        나.거부 = {"모르는 입력": 0, "허용 안 된 칸": 0, "입력 폭주": 0, "깨진 메시지": 0, "인원 초과": 0}
        나._자물쇠 = threading.Lock()
        나._멈춤 = threading.Event()

    def 시작(나):
        threading.Thread(target=나._틱돌기, daemon=True).start()
        return 나

    def 멈추기(나):
        나._멈춤.set()
        나.끝.닫기()

    def 상태(나):
        with 나._자물쇠:
            return {c.이름: c.표() for c in 나.캐릭터.values()}

    # _검사(본문): 비교 (비교자료형) — 통과하면 입력 한 단어, 아니면 None 과 사유 기록
    def _검사(나, 본문):
        try:
            m = json.loads(본문)
        except (ValueError, UnicodeDecodeError):
            나.거부["깨진 메시지"] += 1
            return None
        if not isinstance(m, dict) or set(m) - 나.허용칸:
            나.거부["허용 안 된 칸"] += 1
            return None
        if m.get("입력") not in 나.아는입력:
            나.거부["모르는 입력"] += 1
            return None
        return m

    def _틱돌기(나):
        while not 나._멈춤.wait(나.틱초):
            묶음 = {}
            while True:
                try:
                    주소, 본문 = 나._받은.get_nowait()
                except queue.Empty:
                    break
                묶음.setdefault(주소, []).append(본문)
            with 나._자물쇠:
                for 주소, 본문들 in 묶음.items():
                    나._한사람(주소, 본문들)
            상 = json.dumps(나.상태(), ensure_ascii=False).encode()
            for 주소 in list(나.캐릭터):
                나.끝.그냥보내기(주소, 상[:60_000])

    # _한사람: 한 틱 동안 한 손님의 입력 → 종속변수(위치·피해·경험치) 갱신
    def _한사람(나, 주소, 본문들):
        if len(본문들) > 나.한틱최대입력:
            나.거부["입력 폭주"] += 1
            본문들 = 본문들[:나.한틱최대입력]
        움직임 = 0
        for 본문 in 본문들:
            m = 나._검사(본문)
            if m is None:
                continue
            c = 나.캐릭터.get(주소)
            if c is None:
                if len(나.캐릭터) >= 나.최대인원:
                    나.거부["인원 초과"] += 1
                    return
                c = 나.캐릭터[주소] = 캐릭터(str(m.get("이름", "손님"))[:12])
            입 = m["입력"]
            if 입 in ("왼쪽", "오른쪽"):
                움직임 = -1 if 입 == "왼쪽" else 1                # 한 틱에 여러 번 눌러도 한 칸 (이동 상한)
            elif 입 == "점프":
                c.y = 40
            elif 입 == "공격":
                나._공격(c)
        c = 나.캐릭터.get(주소)
        if c:
            c.x += 움직임 * 나.한틱최대이동
            c.y = max(0, c.y - 8)

    def _공격(나, c):
        d = 피해.계산(c.공격, c.숙련, c.레벨 * 2)
        c.준피해 += d
        c.몹체력 -= d
        # if: 몬스터가 쓰러졌나 → 경험치 → 레벨업 (점화식: 다음 필요치는 지금 레벨만 가리키면 됨)
        if c.몹체력 <= 0:
            c.사냥 += 1
            c.경험치 += 몬스터.경험치(c.레벨)
            while c.레벨 < 나.최대레벨 and c.경험치 >= 성장.필요(c.레벨):
                c.경험치 -= 성장.필요(c.레벨)
                c.레벨 += 1
                c.공격 = round(c.공격 * 1.08)
            c.몹체력 = 몬스터.체력(c.레벨)
