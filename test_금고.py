# [초보 안내] 예외 금고(보안/금고.py) 시험 — "try/except 를 DB key → value 로 상속, value 에 보안 키 둘, key 는 DB 에, value 는 쪼개서,
# 복호화는 사람이(관리인 증표), 모든 동작은 블록 사슬 장부에" 가 정말 그렇게 동작하는지, 그리고 막으려던 것을 막는지 본다.
"""test_금고 — 상속 key · HMAC 지문 · 공개열쇠 이중 잠금 · 샤미르 조각 · 관리인 증표 · 패턴 봉인 · 장부 사슬 · 검문 사슬 · 상태 · 연동"""
import json
import os
import random
import shutil
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 틀  # noqa: E402
from 보안 import 저장소  # noqa: E402
from 보안 import 금고 as G  # noqa: E402

결과 = []
관리자 = {"이름": "홍길동", "역할": "안전담당"}


def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


def _증표(폴더):
    with open(os.path.join(폴더, "증표_처음.txt")) as f:
        return [x for x in f.read().split("\n") if x.startswith("판정틀S-")]


class 크관리:
    """시험용: 금고관리 앞에서 무인 관리자의 시간 크레딧을 자동으로 붙여 준다 (크레딧 자체의 시험은 자_지킴이)"""

    def __init__(self, g):
        self.g, self._관 = g, G.금고관리(g)

    def __getattr__(self, 이름):
        f = getattr(self._관, 이름)
        if 이름 in ("풀기", "권한표", "진짜증표"):
            return f

        def 붙여(*a, **kw):
            kw.setdefault("크레딧", G.시간크레딧.발급(self.g, 600))
            return f(*a, **kw)
        return 붙여


def _거부(f, 종류=G.금고거부):
    try:
        f()
        return None
    except 종류 as e:
        return e


# ═══ 가. GF(256) 와 샤미르 ═══
def 가_샤미르():
    검사("GF(256): 모든 a ≠ 0 에 a·a⁻¹ = 1", all(G.곱(a, G.역(a)) == 1 for a in range(1, 256)))
    rng = random.Random(1)
    ok = True
    for _ in range(40):
        k, n = rng.choice([(1, 1), (2, 3), (3, 5), (2, 2), (4, 7)])
        s = os.urandom(rng.randint(1, 300))
        조 = G.나누기(s, k, n)
        for _ in range(5):
            ok &= G.합치기(rng.sample(조, k)) == s
    검사("샤미르 k-of-n: 아무 k 조각으로 되살아남 (40 비밀 × 5 고르기)", ok)
    x, y = 2, 0x5A
    검사("조각 하나로는 모름: 2-of-3 조각 하나가 256 가지 비밀 바이트 모두와 정확히 한 가지 계수로 어울림",
         all(len([a for a in range(256) if s ^ G.곱(a, x) == y]) == 1 for s in range(256)))


# ═══ 나. 상속 — 예외 클래스의 key·value 규칙, 금고거부도 판정예외의 자식 ═══
def 나_상속():
    from 로봇.결과 import 계산불일치, 센서고장
    from 웹.웹결과 import 웹거부
    종류들 = 틀.모든타입() + [센서고장, 계산불일치, 웹거부, G.증표부족, G.봉인불일치, G.사슬끊김]
    키들 = []
    for T in 종류들:
        try:
            e = T("항목", "사유")
        except TypeError:
            continue
        키들.append((T, e.금고키("abc"), e.금고값()))
    검사(f"상속 key: 판정예외 계층 {len(키들)} 종류(로봇·웹·금고거부 포함) 모두 '상속 경로:사건' · DB 키 형식 · 값에 경로",
         all(k == f"{T.경로()}:abc" and 저장소.키형식.match(k) and v["경로"] == T.경로() for T, k, v in 키들) and len(키들) >= 20)
    검사("금고키·금고값은 판정예외에만 정의 — 자식(금고거부 포함)은 모두 물려받음",
         all("금고키" not in T.__dict__ and "금고값" not in T.__dict__ for T, _, _ in 키들 if T is not 틀.판정예외))
    검사("금고가 거부하는 경우도 try/except 갈래: 증표부족 ⊂ 금고거부 ⊂ 판정예외 (except 판정예외 로 받힘)",
         issubclass(G.증표부족, G.금고거부) and issubclass(G.금고거부, 틀.판정예외) and G.증표부족.경로() == "판정예외.금고거부.증표부족")


# ═══ 다. 넣기 — 서버는 공개열쇠만, 색인·조각에 평문 없음 ═══
def 다_넣기(폴더):
    g = G.기본금고(폴더)
    e = 틀.칸오류("집계", "패턴 X: ValueError", 패턴="X", 환자="홍길동")
    try:
        raise ValueError("민감한 원래 오류 — 주민번호 900101")
    except ValueError as 원인:
        key = g.넣기(e, {"길": "/api/run", "사람": 7}, 원인=원인)
    with open(os.path.join(폴더, "열쇠.json")) as f:
        열쇠글 = f.read()
    자 = json.loads(열쇠글)
    검사("열쇠 파일: 주열쇠는 S·패턴 봉인으로 감싼 것만 · 시대 A·B 는 공개키 + 주열쇠로 봉한 비밀 · RSA 비밀은 지금 시대 하나 · S 는 없음 (0600)",
         "주감싼" in 자 and "S" not in 자 and all({"A", "B", "봉한", "RSA공개"} <= set(v) for v in 자["시대"].values())
         and list(자["RSA비밀"]) == [자["지금시대"]] and oct(os.stat(os.path.join(폴더, "열쇠.json")).st_mode & 0o777) == "0o600")
    with sqlite3.connect(g.색인경로) as db:
        색글 = " ".join(k + v for k, v in db.execute("SELECT key, value FROM 예외금고"))
        장부글 = " ".join(r[0] for r in db.execute("SELECT 내용 FROM 금고장부"))
    조각글 = b""
    for p in g.조각경로들:
        with sqlite3.connect(p) as db:
            조각글 += b"".join(bytes(r[0]) for r in db.execute("SELECT 조각 FROM 조각"))
    검사("색인·장부·조각 어디에도 평문(환자·주민번호·사유)과 예외 이름(칸오류·판정예외)이 없음",
         all(x not in 색글 + 장부글 for x in ("홍길동", "900101", "패턴 X", "칸오류", "판정예외"))
         and "홍길동".encode() not in 조각글 and b"900101" not in 조각글)
    # 서버만 가진 공격자: 열쇠 파일·색인·조각 전부 + 금고 코드, 그러나 증표 없음 → 열 길이 없다
    관 = 크관리(g)
    없음 = _거부(lambda: 관.열기(key, [], 관리자, "사고 조사"), G.증표부족)
    두개 = 관.열기(key, _증표(폴더)[:2], 관리자, "사고 조사")
    검사("서버를 통째로 가진 공격자(열쇠 파일·색인·조각·코드)도 증표 없이는 못 엶 · 증표 2 개면 본문까지만 — 자료(환자·주민번호)·맥락은 '세션만료'",
         없음 is not None and 두개["자료"] == "세션만료" and 두개["맥락"] == "세션만료"
         and "홍길동" not in json.dumps(두개, ensure_ascii=False) and 두개["본문"]["항목"])
    return g, key


# ═══ 라. 열기 — 사람(증표 k)·요청자·사유, 조각·위조·분류 ═══
def 라_열기(폴더, g, key):
    증 = _증표(폴더)
    관 = 크관리(g)
    내 = 관.열기(key, 증[1:4], 관리자, "사고 조사")
    검사("관리인 증표 아무 3 개 + 요청자 + 사유 → 열림 (자료·맥락·원래 오류 문장까지)",
         내["자료"]["환자"] == "홍길동" and 내["맥락"]["사람"] == 7 and "주민번호" in 내["원인"]["문장"])
    검사("증표 순서·조합이 달라도 열림 (5 개 중 3 개: 0·2·4)", 관.열기(key, [증[0], 증[2], 증[4]], 관리자, "재확인")["자료"]["환자"] == "홍길동")
    틀린 = list(증[:3])
    틀린[1] = 틀린[1][:-12] + ("0" if 틀린[1][-12] != "0" else "1") + 틀린[1][-11:]
    다른묶음 = G.금고만들기(None, 5, 3)[1]
    검사("깨진 증표(CRC)·다른 금고의 증표는 수에 안 들어감 → 진짜 2 개 몫(단계 2)만 열리고 자료는 '세션만료' · 가짜만이면 거부",
         관.열기(key, 틀린, 관리자, "조사")["자료"] == "세션만료"
         and 관.열기(key, 증[:2] + 다른묶음[:1], 관리자, "조사")["_단계"]["증표"] == 2
         and _거부(lambda: 관.열기(key, [틀린[1]] + 다른묶음[:2], 관리자, "조사"), G.증표부족) is not None)
    검사("요청자 이름·역할이 없거나, 사유가 없으면 열기 전에 거부 (검문 사슬)",
         _거부(lambda: 관.열기(key, 증[:3], {"이름": "x", "역할": "손님"}, "조사"), G.열람거부) is not None
         and _거부(lambda: 관.열기(key, 증[:3], 관리자, ""), G.열람거부) is not None)
    프 = G.열람프록시(관, {"홍길동"})
    검사("열람프록시: 허용 목록 밖의 요청자는 금고관리에 닿기 전에 거부 · 허용된 사람은 통과",
         _거부(lambda: 프.열기(key, 증[:3], 요청자={"이름": "김몰래", "역할": "관리자"}, 사유="조사"), G.열람거부) is not None
         and 프.열기(key, 증[:3], 요청자=관리자, 사유="조사")["자료"]["환자"] == "홍길동")

    def 조각행(i, k=key):
        with sqlite3.connect(g.조각경로들[i]) as db:
            return db.execute("SELECT key, x, 조각, 꼬리표 FROM 조각 WHERE key = ?", (k,)).fetchone()

    def 조각쓰기(i, 행):
        with sqlite3.connect(g.조각경로들[i]) as db:
            db.execute("INSERT OR REPLACE INTO 조각 VALUES (?, ?, ?, ?)", 행)
    원 = [조각행(i) for i in range(3)]
    k_, x, y, t = 원[0]
    y = bytearray(y)
    y[50] ^= 1
    조각쓰기(0, (k_, x, bytes(y), t))
    한조각 = 관.열기(key, 증[:3], 관리자, "조사")["자료"]["환자"] == "홍길동"
    k_, x, y, t = 원[1]
    y = bytearray(y)
    y[50] ^= 1
    조각쓰기(1, (k_, x, bytes(y), t))
    두조각 = _거부(lambda: 관.열기(key, 증[:3], 관리자, "조사"), G.기록손상) is not None
    for i in range(3):
        조각쓰기(i, 원[i])
    검사("조각 하나가 바뀌면 버리고 남은 조각으로 엶 · 둘이 바뀌면 기록손상 (도장·지문)", 한조각 and 두조각)
    # 분류 위조: 같은 내용을 다른 갈래 지문 key 로 옮겨 적기 (조각·도장·색인 모두 공격자가 다시 쓴다고 가정 — C 를 가진 서버 장악자)
    가짜 = g.지문("판정예외.기각.입력거부.확률거부") + ":" + key.rsplit(":", 1)[1]
    with sqlite3.connect(g.색인경로) as db:
        v = db.execute("SELECT value FROM 예외금고 WHERE key = ?", (key,)).fetchone()[0]
        db.execute("INSERT INTO 예외금고 VALUES (?, ?)", (가짜, v))
    for i in range(3):
        _, x, y, _ = 원[i]
        조각쓰기(i, (가짜, x, y, G._맥(g._도장열쇠, 가짜, x, y.hex())))
    검사("분류 위조(칸오류 기록을 확률거부 갈래 key 로, 도장까지 다시 찍어도) → 두 겹 잠금의 AAD·갈래 지문이 거부",
         _거부(lambda: 관.열기(가짜, 증[:3], 관리자, "조사"), G.기록손상) is not None)
    with sqlite3.connect(g.색인경로) as db:
        db.execute("DELETE FROM 예외금고 WHERE key = ?", (가짜,))
    for p in g.조각경로들:
        with sqlite3.connect(p) as db:
            db.execute("DELETE FROM 조각 WHERE key = ?", (가짜,))
    return 관


# ═══ 마. 패턴 봉인 — 패턴 코드가 바뀌면 정식 도구는 거부, 재봉인으로 넘어감 ═══
def 마_봉인(폴더):
    패턴 = os.path.join(폴더, "패턴들")
    shutil.copytree(os.path.join(G.여기, "패턴들"), 패턴)
    측정0, 개수 = G.패턴측정(패턴)
    g = G.기본금고(os.path.join(폴더, "금고"), 패턴폴더=패턴)
    증 = _증표(os.path.join(폴더, "금고"))
    관 = 크관리(g)
    key = g.넣기(틀.칸오류("봉인", "x"))
    검사(f"패턴 봉인: 디자인 패턴 {개수} 개 소스의 지문으로 비밀열쇠를 감쌈 → 같은 판본이면 열림", 개수 == 27 and 관.열기(key, 증[:3], 관리자, "봉인 시험")["본문"]["항목"] == "봉인")
    with open(os.path.join(패턴, "행동21_전략.py"), "a") as f:
        f.write("\n# 한 줄 바꿈\n")
    측정1, _ = G.패턴측정(패턴)
    바뀜 = _거부(lambda: 관.열기(key, 증[:3], 관리자, "봉인 시험"), G.봉인불일치)
    검사("패턴 하나를 한 줄만 바꿔도 측정이 달라지고, 정식 도구는 열기를 거부 (봉인불일치)", 측정1 != 측정0 and 바뀜 is not None)
    새 = 관.재봉인(증[:3], 관리자, "전략 패턴 수정 반영", 측정0)
    검사("재봉인(관리인 증표 + 옛 판본 측정) 뒤 새 판본에서 열림 · 옛 판본 봉인도 남음 (되돌려도 열림)",
         새 == 측정1 and 관.열기(key, 증[:3], 관리자, "봉인 시험")["본문"]["항목"] == "봉인" and 측정0 in g.보관.자료["주감싼"])
    검사("재봉인은 단계 열쇠도 새 판본으로 감쌈 → 새 판본에서 증표 2 개 부분 열기도 됨",
         관.열기(key, 증[3:5], 관리자, "봉인 시험")["본문"]["항목"] == "봉인" and 측정1 in g.보관.자료["단계"]["2"]["감싼"])
    # 교체: 새 열쇠쌍, 옛 기록은 옛 열쇠(감싼 채 보관)로 — 몇 번을 바꿔도 손실 없음
    for _ in range(4):
        관.교체(증[:4], 관리자, "정기 교체")
    k2 = g.넣기(틀.칸오류("교체후", "y"))
    검사("열쇠 교체 4 번 뒤: 새 기록은 새 열쇠로, 맨 처음 기록도 여전히 열림 (옛 열쇠를 버리지 않음)",
         관.열기(key, 증[:3], 관리자, "확인")["본문"]["항목"] == "봉인" and 관.열기(k2, 증[:3], 관리자, "확인")["본문"]["항목"] == "교체후"
         and g.색인(k2)["시대"] != g.색인(key)["시대"] and len(g.보관.자료["시대"]) == 5)


# ═══ 바. 장부 (블록 사슬) — 지우기·바꾸기·꼬리 자르기가 드러남 ═══
def 바_장부(g, 관, 폴더):
    증 = _증표(폴더)
    온전, 문제, _ = g.점검()
    블록 = g.장부.블록들()
    동작들 = [json.loads(b[2]).get("동작") for b in 블록]
    검사(f"장부: 넣기·열기(요청·성공·거부)가 모두 블록으로 이어짐 ({len(블록)} 블록) · 사슬 온전", 온전 and not 문제
         and {"넣기", "열기"} <= set(동작들) and any(json.loads(b[2]).get("결과") == "거부" for b in 블록))
    # 기록 하나를 색인에서 몰래 지움 → 장부의 '넣기' 블록이 남아 드러남
    k = g.넣기(틀.칸오류("지울것", "z"))
    with sqlite3.connect(g.색인경로) as db:
        db.execute("DELETE FROM 예외금고 WHERE key = ?", (k,))
    _, 문제, _ = g.점검()
    검사("색인에서 기록을 몰래 지우면 점검이 '색인에서 사라진 기록' 으로 잡음", any("사라진 기록" in x for x in 문제))
    # 장부 블록 내용을 바꿈 → 지문 불일치
    with sqlite3.connect(g.색인경로) as db:
        번호, 글 = db.execute("SELECT 번호, 내용 FROM 금고장부 ORDER BY 번호 LIMIT 1 OFFSET 1").fetchone()
        db.execute("UPDATE 금고장부 SET 내용 = ? WHERE 번호 = ?", (글.replace("\"시각\": ", "\"시각\":  ", 1), 번호))
    온전, 문제, _ = g.점검()
    검사("장부 블록 하나의 내용을 바꾸면 그 블록 지문이 어긋남", not 온전 and any("지문 불일치" in x for x in 문제))
    with sqlite3.connect(g.색인경로) as db:
        db.execute("UPDATE 금고장부 SET 내용 = ? WHERE 번호 = ?", (글, 번호))
        db.execute("DELETE FROM 금고장부 WHERE 번호 = 3")
    온전, 문제, _ = g.점검()
    검사("장부 중간 블록을 지우면 사슬이 끊김", not 온전 and any("사라짐" in x for x in 문제))
    with sqlite3.connect(g.색인경로) as db:
        끝 = db.execute("SELECT MAX(번호) FROM 금고장부").fetchone()[0]
        db.execute("DELETE FROM 금고장부 WHERE 번호 = ?", (끝,))
    온전, 문제, _ = g.점검()
    검사("장부 꼬리(마지막 블록)를 잘라도 조각 저장소들에 따로 적힌 머리와 어긋나 드러남", any("꼬리 잘림" in x for x in 문제))


# ═══ 사. 상태·속도·배치 ═══
def 사_상태(폴더):
    g = G.기본금고(폴더)
    증 = _증표(폴더)
    관 = 크관리(g)
    key = g.넣기(틀.칸오류("상태", "s"))
    for _ in range(5):
        _거부(lambda: 관.열기(key, [증[0][:-12] + "0" * 4 + 증[0][-8:]], 관리자, "추측"), G.금고거부)
    잠김 = g.상태.잠김
    막힘 = _거부(lambda: 관.열기(key, 증[:3], 관리자, "조사"), G.열람거부) is not None
    관.풀기(증[:3], 관리자, "잠김 해제")
    검사("열기 실패가 5 번 쌓이면 잠김 상태 → 올바른 증표로도 열기 거부 → 관리인 증표로 '풀기' 한 뒤 다시 열림",
         잠김 and 막힘 and 관.열기(key, 증[:3], 관리자, "조사")["본문"]["항목"] == "상태")
    # 속도: 같은 갈래 폭주 → 새 기록 대신 장부에 '묶음' 만, 다른 갈래는 그대로
    h = G.기본금고(os.path.join(폴더, "속도"))
    h._넣기검문.다음.버킷 = G._버킷(5, 0.0)
    키들 = [h.넣기(틀.칸오류("폭주", str(i))) for i in range(40)]
    다른 = h.넣기(틀.확률거부("p", "x"))
    묶음 = sum(1 for b in h.장부.블록들() if json.loads(b[2]).get("동작") == "묶음")
    검사(f"넣기 속도: 같은 갈래 40 번 폭주 → 기록 {len(set(키들))} 개 + 장부 '묶음' {묶음} 블록 (금고 채우기 막기) · 다른 갈래는 그대로 기록",
         len(set(키들)) == 5 and 묶음 == 35 and 다른 not in 키들)
    문제 = g.배치검사()
    운영 = _거부(lambda: G.기본금고(폴더, 운영=True), G.배치거부)
    검사(f"배치 검사: 열쇠·조각·색인이 한 저장 장치 → {문제} · 운영 모드면 켜지지 않음 (배치거부)", 문제 and 운영 is not None)


# ═══ 아. 연동 — 엔진·로봇·웹·판정 서버 ═══
def 아_연동(폴더):
    g = G.기본금고(폴더)
    증 = _증표(폴더)
    관 = 크관리(g)
    from 틀.엔진 import 칸틀

    class 가짜틀(칸틀):
        칸표 = {}
    판 = object.__new__(가짜틀)

    class 결함:
        이름 = "일부러결함"
        칸구현 = {"집계": lambda self, x: 1 / 0}
    판._인스턴스 = {결함: None}
    판.금고 = g
    ok = False
    try:
        칸틀._부름(판, "집계", 결함, 3, 칸오류=틀.칸오류, 판정예외=틀.판정예외)
    except 틀.칸오류 as e:
        ok = "division by zero" not in e.사유 and "division by zero" in 관.열기(e.자료["금고"], 증[:3], 관리자, "결함 조사")["원인"]["문장"]
    검사("엔진: 패턴 결함은 칸오류(타입 이름만) — 원래 오류 문장은 금고에만 (관리인이 열어 봄)", ok)
    from 로봇.고차 import 시뮬2 as S
    from 로봇.공간 import 모델3 as M3, 시뮬3 as S3, 안전틀3 as T3
    env = M3.기본환경3(6)
    판2 = T3.조합3(T3.끝비례제어3)()
    판2.금고 = g
    시작 = (0.0, -0.4, 0.9, 0.3, 0.2, 0.1)
    p = M3.끝위치(env, 시작)
    r = S3.에피소드(판2, 시작, (p[0], p[1] + 0.1, p[2]), 주기수=80, 고장들=(S.고장("고착", 20, 60),))
    래치 = [x for x in r["결과들"] if isinstance(x, 틀.판정예외) and "금고" in getattr(x, "자료", {})]
    ok2 = bool(래치) and "육하" in 관.열기(래치[0].자료["금고"], 증[:3], 관리자, "사고 조사")["자료"]
    검사(f"로봇: 래치 {len(래치)} 회 — 육하·값들은 금고에, 결과에는 key", ok2)
    import test_웹틀 as W
    상태, 본문, 웹키 = W.금고용_결함요청(G.기본금고(os.path.join(폴더, "웹")))
    웹증 = _증표(os.path.join(폴더, "웹"))
    웹내 = 크관리(G.기본금고(os.path.join(폴더, "웹"))).열기(웹키, 웹증[:3], 관리자, "500 조사") if 웹키 else {}
    검사(f"웹: 처리 칸 결함 → 500 · 응답 {본문} (참조만) · 금고에는 원래 오류·요청 길",
         상태 == 500 and set(본문) == {"오류", "참조"} and 웹내.get("원인", {}).get("문장") and 웹내["맥락"].get("길"))
    import io
    from 백엔드 import 서버 as 백
    db = os.path.join(폴더, "판정.db")
    h = G.기본금고(os.path.join(폴더, "백"), 색인경로=db)
    앱 = 백.앱만들기(db, 금고=h)
    앱.컨트롤러.처리 = lambda 요청: (_ for _ in ()).throw(KeyError("비밀 설정값 db_password"))
    받음 = {}
    바이트 = b"".join(앱({"REQUEST_METHOD": "POST", "PATH_INFO": "/판정".encode().decode("latin-1"), "CONTENT_LENGTH": "2",
                          "wsgi.input": io.BytesIO(b"{}")}, lambda s, hd: 받음.update(상태=s)))
    본 = json.loads(바이트)
    키 = [k for k, _ in h.목록() if k.endswith(":" + str(본.get("참조")))]
    내 = 크관리(h).열기(키[0], _증표(os.path.join(폴더, "백"))[:3], 관리자, "경계 오류 조사") if 키 else {}
    검사(f"판정 서버: 경계 오류 → 500 · 응답 {본} · 원래 문장은 금고에만 · key·장부는 판정.db",
         받음.get("상태", "").startswith("500") and "db_password" not in 바이트.decode() and "db_password" in 내.get("원인", {}).get("문장", ""))


# ═══ 자. 시간 단위 열쇠 갱신 · RSA-SHA256 대조 ═══
def 자_시대(폴더):
    g = G.기본금고(폴더, 시대길이=0.3)
    증 = _증표(폴더)
    관 = 크관리(g)
    키들 = []
    for i in range(4):
        키들.append(g.넣기(틀.칸오류("시대", str(i))))
        time.sleep(0.35)
    시대들 = [g.색인(k)["시대"] for k in 키들]
    자 = g.보관.자료
    사슬 = all(G._서명확인(자["시대"][대["앞"]]["RSA공개"], __import__("hashlib").sha256((대["A"] + 대["B"] + 대["RSA공개"]).encode()).digest(), 대["앞서명"])
             for 대 in 자["시대"].values() if 대.get("앞"))
    검사(f"시간 단위 갱신: 시대 {len(set(시대들))} 개(사람 없이 교대) · 새 시대 공개키는 앞 시대 RSA 가 서명(사슬) · 지난 RSA 비밀은 지움 · 모든 시대 기록이 열림",
         len(set(시대들)) == 4 and 사슬 and list(자["RSA비밀"]) == [자["지금시대"]]
         and all(관.열기(k, 증[:3], 관리자, "시대 확인")["본문"]["사유"] == str(i) for i, k in enumerate(키들))
         and sum(1 for b in g.장부.블록들() if json.loads(b[2]).get("동작") == "시대교대") >= 3)
    # RSA-SHA256 대조: 색인의 서명을 바꾸면 (또는 다른 기록의 서명으로 바꾸면) 열기 거부
    k = 키들[0]
    색 = g.색인(k)
    다른 = g.색인(키들[1])["서명"]
    with sqlite3.connect(g.색인경로) as db:
        db.execute("UPDATE 예외금고 SET value = ? WHERE key = ?", (json.dumps(dict(색, 서명=다른)), k))
    e = _거부(lambda: 관.열기(k, 증[:3], 관리자, "서명 시험"), G.기록손상)
    with sqlite3.connect(g.색인경로) as db:
        db.execute("UPDATE 예외금고 SET value = ? WHERE key = ?", (json.dumps(색), k))
    검사("RSA-SHA256 대조: 풀어낸 AES 겹의 SHA-256 이 넣을 때의 서명과 다르면(서명 바꿔치기) 열기 거부 · 되돌리면 열림",
         e is not None and e.항목 == "서명" and 관.열기(k, 증[:3], 관리자, "서명 시험")["본문"]["사유"] == "0")


# ═══ 차. 무인 관리자 (지킴이) — ls 점검 → 경보면 차단, 통과면 시간 크레딧 ═══
def 차_지킴이(폴더):
    g = G.기본금고(폴더)
    증 = _증표(폴더)
    관 = G.금고관리(g)
    지 = G.무인관리자(g, 폴더, 크레딧초=300, 재확인초=0.2)
    key = g.넣기(틀.칸오류("지킴이", "w"))
    결과0, 크 = 지.점검()
    검사(f"지킴이 통과 → 시간 크레딧 (파일 0600) · 크레딧으로 열림 · 크레딧 없으면 거부",
         결과0 == "통과" and oct(os.stat(os.path.join(폴더, "크레딧")).st_mode & 0o777) == "0o600"
         and 관.열기(key, 증[:3], 관리자, "점검", 크)["본문"]["항목"] == "지킴이"
         and _거부(lambda: 관.열기(key, 증[:3], 관리자, "점검"), G.열람거부) is not None)
    만료 = G.시간크레딧.발급(g, -1)
    위조 = 크[:-4] + ("0000" if not 크.endswith("0000") else "1111")
    검사("만료된 크레딧·위조한 크레딧은 거부", _거부(lambda: 관.열기(key, 증[:3], 관리자, "점검", 만료), G.열람거부) is not None
         and _거부(lambda: 관.열기(key, 증[:3], 관리자, "점검", 위조), G.열람거부) is not None)
    조각 = g.조각경로들[0]
    사건들 = {}

    def 경보_후_복구(이름, 망치기, 고치기):
        망치기()
        r = 지.점검()
        잠김, 옛거부 = g.상태.잠김, _거부(lambda: 관.열기(key, 증[:3], 관리자, "점검", 크), G.열람거부) is not None
        고치기()
        관.풀기(증[:3], 관리자, f"{이름} 고침")
        r2 = 지.점검()
        사건들[이름] = (r[0] == "경보" and 잠김 and 옛거부 and r2[0] == "통과", r[1][:1])
        return r2[1]
    크 = 경보_후_복구("권한", lambda: os.chmod(조각, 0o644), lambda: os.chmod(조각, 0o600))
    모르는 = os.path.join(os.path.dirname(조각), "몰래.sh")
    크 = 경보_후_복구("모르는 파일", lambda: open(모르는, "w").close(), lambda: os.remove(모르는))
    링크 = os.path.join(os.path.dirname(조각), "조각.db-wal")
    크 = 경보_후_복구("심볼릭 링크", lambda: os.symlink("/etc/passwd", 링크), lambda: os.remove(링크))
    열쇠 = os.path.join(폴더, "열쇠.json")
    with open(열쇠) as f:
        원본 = f.read()

    def 바꿔치기():
        d = json.loads(원본)
        d["S지문"] = "0" * 64
        fd = os.open(열쇠 + ".x", os.O_WRONLY | os.O_CREAT, 0o600)
        os.write(fd, json.dumps(d).encode())
        os.close(fd)
        os.replace(열쇠 + ".x", 열쇠)

    def 되돌림():
        fd = os.open(열쇠 + ".x", os.O_WRONLY | os.O_CREAT, 0o600)
        os.write(fd, 원본.encode())
        os.close(fd)
        os.replace(열쇠 + ".x", 열쇠)
    크 = 경보_후_복구("열쇠 바꿔치기", 바꿔치기, 되돌림)
    검사(f"지킴이 경보 → 차단(잠김 + 이미 준 크레딧 취소) → 고치고 관리인 '풀기' → 다시 통과: "
         + ", ".join(f"{k} {'○' if v[0] else '✗'} {v[1]}" for k, v in 사건들.items()),
         all(v[0] for v in 사건들.values()))
    검사("복구 뒤 새 크레딧으로 다시 열림 · 장부에 경보·통과가 남음",
         관.열기(key, 증[:3], 관리자, "복구 확인", 크)["본문"]["항목"] == "지킴이"
         and sum(1 for b in g.장부.블록들() if json.loads(b[2]).get("결과") == "경보") == 4)
    운영지 = G.무인관리자(g, 폴더, 운영=True, 재확인초=0.2)
    r = 운영지.점검()
    관.풀기(증[:3], 관리자, "운영 점검 뒤")
    검사(f"운영 모드 지킴이: 한 장치에 몰린 배치·남아 있는 증표_처음.txt 를 경보로 → {r[1][:2]}",
         r[0] == "경보" and any("증표_처음" in x for x in r[1]) and any("한 저장 장치" in x for x in r[1]))


# ═══ 카. 지킴이 오탐 방지 (HMAC 서명 목록 · 등급과 재확인) · 합치기 직전 재점검 ═══
def 카_오탐(폴더):
    import threading
    g = G.기본금고(폴더, 시대길이=0.2)
    증 = _증표(폴더)
    관 = G.금고관리(g)
    지 = G.무인관리자(g, 폴더, 재확인초=0.3)
    결과들 = []
    for i in range(12):                                     # 넣기 · 시간대 교대 · 재봉인 · 잊기 — 금고 자신의 정당한 변화
        g.넣기(틀.칸오류("정당", str(i)))
        if i % 3 == 2:
            time.sleep(0.25)
        결과들.append(지.점검()[0])
    크 = 지.점검()[1]
    측정 = G.패턴측정()[0]
    관.재봉인(증[:3], 관리자, "같은 판본 재봉인", 측정, 크)
    결과들.append(지.점검()[0])
    k = g.넣기(틀.칸오류("잊을것", "f"))
    관.잊기(k, 증[:3], 관리자, "보존 기한 끝", 지.점검()[1])
    결과들.append(지.점검()[0])
    교대 = sum(1 for b in g.장부.블록들() if json.loads(b[2]).get("동작") == "시대교대")
    검사(f"오탐 없음: 넣기 13 · 시간대 교대 {교대} · 재봉인 · 잊기 사이사이 점검 {len(결과들)} 번 모두 통과 (서명 목록이 금고 자신의 변화를 알아봄)",
         결과들 == ["통과"] * len(결과들) and 교대 >= 3)
    # 일시 파일: 재확인 시간 안에 사라지면 경보 아님
    d = os.path.dirname(g.조각경로들[0])
    잠깐 = os.path.join(d, "쓰는중.tmp")
    open(잠깐, "w").close()
    threading.Timer(0.1, os.remove, (잠깐,)).start()
    r = 지.점검()
    검사(f"일시 상태(쓰는 도중 잠깐 생긴 파일)는 재확인 뒤 사라져 통과 → {r[0]}", r[0] == "통과" and not g.상태.잠김)
    # 목록 위조: 서명은 그대로 두고 목록만 바꿈 → 즉시 경보 (재확인 없이)
    d목록 = g.상태._값("목록", None)
    g.상태._쓰기("목록", {"목록": dict(d목록["목록"], 장부머리=0), "서명": d목록["서명"]})
    t = time.perf_counter()
    r = 지.점검()
    걸린 = time.perf_counter() - t
    g.상태._쓰기("목록", d목록)
    관.풀기(증[:3], 관리자, "목록 위조 시험 뒤")
    검사(f"서명 목록을 위조하면 즉시 경보 (재확인 없이 {걸린:.2f} 초) → {r[1][:1]}",
         r[0] == "경보" and any("목록 서명" in x for x in r[1]) and 걸린 < 0.3)
    # 합치기 직전 재점검: 크레딧을 받은 뒤 조각 파일 권한을 바꾸면, 크레딧이 살아 있어도 합치기 직전에 차단
    key = g.넣기(틀.칸오류("직전", "j"))
    크 = 지.점검()[1]
    os.chmod(g.조각경로들[1], 0o644)
    e = _거부(lambda: 관.열기(key, 증[:3], 관리자, "직전 점검", 크), G.열람거부)
    잠김 = g.상태.잠김
    os.chmod(g.조각경로들[1], 0o600)
    관.풀기(증[:3], 관리자, "직전 점검 뒤")
    크 = 지.점검()[1]
    검사("합치기 직전 재점검: 크레딧을 받은 뒤 조각 폴더가 건드려지면 크레딧이 살아 있어도 합치기 전에 차단(잠김) · 고치고 풀면 다시 열림",
         e is not None and e.항목 == "지킴이" and 잠김 and 관.열기(key, 증[:3], 관리자, "직전 점검", 크)["본문"]["항목"] == "직전")


# ═══ 타. 증표 수만큼 권한 (가용성) ═══
def 타_권한(폴더):
    g = G.기본금고(폴더)
    증 = _증표(폴더)
    관 = 크관리(g)
    key = g.넣기(틀.칸오류("단계", "t"))
    표 = 관.권한표()
    검사(f"권한표: {표}", 표 == {"보기": 1, "풀기": 2, "열기": 3, "잊기": 3, "재봉인": 3, "교체": 4})
    본 = 관.보기(증[:1], 관리자, "목록 확인")
    검사("증표 1 개 → 보기(목록·점검): 갈래 이름은 보이고 내용은 안 열림",
         본["장부온전"] and any(k == key[-24:] for k, _ in 본["목록"]) and "본문" not in json.dumps(본, ensure_ascii=False))
    한 = 관.열기(key, 증[3:4], 관리자, "열기")
    검사(f"증표 1 개 → 단계 1: 종류·경로·상태코드만, 본문·자료·맥락은 세션만료 ({한['_단계']['세션만료칸']})",
         한["종류"] == "칸오류" and 한["본문"] == 한["자료"] == 한["맥락"] == "세션만료")
    둘 = 관.열기(key, 증[1:3], 관리자, "열기")
    같은셋 = 관.열기(key, [증[0]] * 3, 관리자, "열기")
    검사("증표 2 개 → 단계 2: 본문(항목·사유)까지, 자료·맥락은 세션만료 · 같은 증표를 세 번 내도 1 개로 셈",
         둘["본문"]["항목"] == "단계" and 둘["자료"] == "세션만료" and 같은셋["_단계"]["증표"] == 1 and 같은셋["본문"] == "세션만료")
    for 조합 in ([0, 1], [0, 4], [2, 3], [1, 4]):
        if 관.열기(key, [증[i] for i in 조합], 관리자, "열기")["본문"]["항목"] != "단계":
            검사(f"단계 2 조합 {조합}", False)
    가짜 = 증[0][:-12] + ("0" if 증[0][-12] != "0" else "1") + 증[0][-11:]
    검사("가짜·깨진 증표는 수에 안 들어감 (진짜 2 + 가짜 1 → 단계 2 까지만, 자료는 세션만료)",
         관.열기(key, 증[:2] + [가짜], 관리자, "열기")["자료"] == "세션만료")
    검사("증표 3 개(아무 3 개) → 열기", 관.열기(key, [증[4], 증[1], 증[3]], 관리자, "열기")["본문"]["항목"] == "단계")
    검사("증표 3 개로 교체 거부 · 4 개면 교체", _거부(lambda: 관.교체(증[:3], 관리자, "교체"), G.증표부족) is not None
         and 관.교체(증[1:5], 관리자, "교체") is not None)
    for _ in range(5):
        try:
            관.열기(key, [가짜], 관리자, "추측")
        except G.금고거부:
            pass
    검사("잠김은 증표 2 개로 풀 수 있음 (가용성: 관리인 둘만 있어도 되살림)", g.상태.잠김 and 관.풀기(증[2:4], 관리자, "둘이 풀기") is not None and not g.상태.잠김)


# ═══ 파. 방화벽 밖 공격(비-C) 차단 · C 보유자/DoS 의 경계 ═══
def 파_방화벽(폴더):
    g = G.기본금고(폴더, 시대길이=9999)
    증 = _증표(폴더)
    key = g.넣기(틀.칸오류("방화벽", "민감"), {"환자": "홍길동"}, 원인=ValueError("원본"))
    지 = G.무인관리자(g, 폴더, 재확인초=0.1)

    # (1) C 없이 색인 DB 만 건드려 잠김 해제·크레딧 세대 되돌리기 → 설정 서명이 fail-closed 로 막음
    g.상태.잠김 = True
    세대0 = g.상태.세대
    g.상태.크레딧취소()
    with sqlite3.connect(g.색인경로) as db:
        db.execute("INSERT OR REPLACE INTO 금고설정 VALUES ('설정', ?)",
                   (json.dumps({"잠김": False, "세대": 세대0}),))        # 서명 없이 덮어씀
    검사("C 없이 색인 DB 로 잠김 해제 시도 → 설정 서명이 맞지 않아 fail-closed(잠김 유지) · 지킴이가 즉시 경보",
         g.상태.잠김 and g.상태.세대 > 세대0 and not g.상태.설정온전()
         and 지.점검(발급=False)[0] == "경보" and any("설정 서명" in x for x in 지.마지막[1]))
    관 = 크관리(g)
    관.풀기(증[:3], 관리자, "설정 복구")

    # (2) 조각 '내용' 을 이름 그대로 두고 변조 → 배경 지킴이가 서명 목록의 내용 해시로 탐지
    g.목록갱신()
    전 = 지.점검(발급=False)[0]
    with sqlite3.connect(g.조각경로들[0]) as db:
        k_, x, y, t = db.execute("SELECT key,x,조각,꼬리표 FROM 조각 LIMIT 1").fetchone()
        y = bytearray(bytes(y)); y[10] ^= 1
        db.execute("UPDATE 조각 SET 조각=? WHERE key=?", (bytes(y), k_))
    r = 지.점검(발급=False)
    검사("조각 이름은 그대로 두고 안의 블롭만 변조 → 배경 지킴이가 '조각 내용이 서명 목록과 다름' 으로 탐지",
         전 == "통과" and r[0] == "경보" and any("조각 내용" in x for x in r[1]))
    관.풀기(증[:3], 관리자, "조각 복구")
    with sqlite3.connect(g.조각경로들[0]) as db:
        db.execute("UPDATE 조각 SET 조각=? WHERE key=?", (bytes(y[:10]) + bytes([y[10] ^ 1]) + bytes(y[11:]), k_))
    g.목록갱신()

    # (3) 증인(방화벽): 열쇠 C 만 가진 서버 장악자가 장부를 위조하면 증인 공동 서명이 없어 탐지된다.
    #     (열기 시도를 먼저 해 두고 — 블록이 이어지므로 — 그다음 '현재 마지막 블록'만 위조/복구한다)
    C = bytes.fromhex(g.보관.자료["C"])
    자료못읽음 = _거부(lambda: 크관리(g).열기(key, [], 관리자, "증표 없이"), G.금고거부) is not None
    증 = g.장부.증인

    def 마지막블록():
        with sqlite3.connect(g.색인경로) as db:
            return db.execute(f"SELECT 번호,앞,내용,지문 FROM {G.장부표} ORDER BY 번호 DESC LIMIT 1").fetchone()

    def 장부덮기(번호, 앞, 새글, 증서명=None, 머리도=False):
        지문 = G._맥(G._뽑기(C, "장부".encode()), 번호, 앞, 새글)
        with sqlite3.connect(g.색인경로) as db:
            db.execute(f"UPDATE {G.장부표} SET 내용=?, 지문=? WHERE 번호=?", (새글, 지문, 번호))
            db.execute("DELETE FROM 증인서명 WHERE 번호=?", (번호,))
            if 증서명 is not None:
                db.execute("INSERT INTO 증인서명 VALUES (?, ?)", (번호, 증서명))
        if 머리도:
            for s_ in g.저장소들:
                s_.머리적기(번호, 지문)
        return 지문

    번호, 앞, 글, _ = 마지막블록()
    장부덮기(번호, 앞, json.dumps({**json.loads(글), "사유": "인멸"}, ensure_ascii=False, sort_keys=True))  # C 만 — 증인 서명 그대로(옛 글 기준)
    온전, 문제 = g.장부.점검()
    검사("증인: 열쇠 C 만으로 장부를 위조하면 증인 공동 서명이 없어 탐지 (C 는 서비스에, 증인 비밀열쇠는 다른 호스트에) · 자료는 S 없이 못 읽음",
         (not 온전) and any("증인" in x for x in 문제) and 자료못읽음)
    장부덮기(번호, 앞, 글, 증서명=증._k.sign(G.증인._대상(번호, 앞, 글)).hex(), 머리도=True)              # 복구

    # (3b) 경계: C + 증인 비밀열쇠를 함께 장악하면 위조가 통과 — 이 둘을 다른 호스트로 떼어 놓는 것이 방화벽 배치의 몫
    번호, 앞, 글, _ = 마지막블록()
    w2 = json.dumps({**json.loads(글), "사유": "둘다장악"}, ensure_ascii=False, sort_keys=True)
    장부덮기(번호, 앞, w2, 증서명=증._k.sign(G.증인._대상(번호, 앞, w2)).hex(), 머리도=True)
    검사("경계: C 와 증인 비밀열쇠를 함께 장악하면 장부 위조가 통과 — 이 둘을 다른 호스트로 떼어 놓는 것이 방화벽 배치의 몫",
         g.장부.점검()[0])
    장부덮기(번호, 앞, 글, 증서명=증._k.sign(G.증인._대상(번호, 앞, 글)).hex(), 머리도=True)              # 복구

    # (4) DoS(가용성의 뒷면): 조각 폴더에 파일을 떨구면 합치기 직전 구조 점검이 경보 → fail-closed 로 잠금
    g2 = G.기본금고(os.path.join(폴더, "..", "dos"), 시대길이=9999)
    증2 = _증표(os.path.join(폴더, "..", "dos"))
    key2 = g2.넣기(틀.칸오류("dos", "x"))
    지2 = G.무인관리자(g2, os.path.join(폴더, "..", "dos"), 재확인초=0.1)
    관2 = G.금고관리(g2)
    크2 = 지2.점검()[1]
    open(os.path.join(os.path.dirname(g2.조각경로들[0]), "침입.txt"), "w").close()
    막음 = _거부(lambda: 관2.열기(key2, 증2[:3], 관리자, "정상 열람", 크2), G.열람거부) is not None
    검사("DoS/fail-closed: 조각 폴더 쓰기 권한만으로 합치기 직전 구조 점검을 경보로 만들어 잠금 (방화벽으로 막아야 할 영역)",
         막음 and g2.상태.잠김)


# ═══ 하. 입구(gateway) — 넣기 전용, 증인 공동 서명 ═══
def 하_입구(폴더):
    import 보안.입구 as 입구M
    gw = 입구M.입구(폴더)
    r = gw.처리({"경로": "판정예외.기각.입력거부", "항목": "입구", "사유": "x",
                "맥락": {"환자": "홍길동"}, "원인": "원본 오류"})
    검사("입구: 넣기 요청 → key 를 돌려주고, 장부는 증인 공동 서명으로 온전",
         r.get("key") and gw.금.장부.점검()[0] and gw.금.장부.증인 is not None)
    증 = [l for l in open(os.path.join(폴더, "증표_처음.txt")).read().splitlines() if l.startswith("판정틀S")]
    관 = 크관리(gw.금)
    열림 = 관.열기(r["key"], 증[:3], 관리자, "입구 넣은 것 확인")
    검사("입구로 넣은 기록도 관리인 증표 k 개로 평소처럼 열림",
         열림["맥락"]["환자"] == "홍길동" and 열림["_단계"]["세션만료칸"] == [])


def main():
    폴더 = tempfile.mkdtemp(prefix="금고시험_")
    t = time.perf_counter()
    try:
        가_샤미르()
        나_상속()
        g, key = 다_넣기(os.path.join(폴더, "가"))
        관 = 라_열기(os.path.join(폴더, "가"), g, key)
        마_봉인(os.path.join(폴더, "봉인"))
        바_장부(g, 관, os.path.join(폴더, "가"))
        사_상태(os.path.join(폴더, "상태"))
        아_연동(os.path.join(폴더, "연동"))
        자_시대(os.path.join(폴더, "시대"))
        차_지킴이(os.path.join(폴더, "지킴이"))
        카_오탐(os.path.join(폴더, "오탐"))
        타_권한(os.path.join(폴더, "권한"))
        파_방화벽(os.path.join(폴더, "방화벽"))
        하_입구(os.path.join(폴더, "입구"))
    finally:
        shutil.rmtree(폴더, ignore_errors=True)
    통과 = sum(ok for _, ok in 결과)
    저장소.기록("금고검증", [("요약", {"통과": 통과 == len(결과), "시험": len(결과), "초": round(time.perf_counter() - t, 1),
                                    "항목": [n for n, _ in 결과]})])
    print(f"{통과}/{len(결과)} 통과")
    return 통과 == len(결과)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
