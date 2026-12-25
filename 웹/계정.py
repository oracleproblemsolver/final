# [초보 안내] 회원가입·로그인·세션·비밀번호 재설정.
#   비밀번호: scrypt(메모리를 많이 쓰는 해시)로 바꿔 저장한다. 원문은 어디에도 남지 않는다. 사용자마다 다른 소금(salt).
#   세션: 로그인하면 무작위 32바이트 토큰을 쿠키로 준다. DB 에는 토큰의 SHA-256 만 둔다 (DB 가 새어도 세션을 못 훔침).
#         7일이 지나거나 24시간 동안 안 쓰면 끝난다. 비밀번호를 바꾸면 그 사용자의 다른 세션은 모두 끝난다.
#   잠금: 같은 주소에서 한 아이디를 15분에 5번 틀리면 그 주소만 잠금 (주인은 계속 들어옴), 한 주소에서 모두 20번 틀리면 잠금.
#   재설정: 이메일로 1시간짜리 일회용 토큰을 보낸다. 있는 이메일인지 없는지는 대답에서 드러나지 않는다.
# 출처: OWASP Password Storage / Session Management / Authentication Cheat Sheet (https://cheatsheetseries.owasp.org),
#       scrypt — C. Percival, RFC 7914 — 출처.md [S44]
"""웹.계정 — 비밀번호 해시, 사용자, 세션, 로그인 잠금, 재설정 토큰, 메일 발송기"""
import base64
import hashlib
import hmac
import os
import secrets
import sqlite3
import sys
import time

from 틀.결과 import 판정예외
from 웹.저장소 import 저장소오류
from 웹.경향감시 import 로그인경향
from 웹.이중인증 import 이중인증저장
from 웹.이메일함 import 이메일함

# scrypt 매개변수 (OWASP 권장 짝 N=2^15, r=8, p=3 → 약 32MB · 2코어에서 한 번에 수십 ms). 해시 글에 함께 적어 두어 나중에 올려도 옛 해시를 읽는다
_N, _R, _P = 2 ** 15, 8, 3
세션수명 = 7 * 24 * 3600
세션유휴 = 24 * 3600
잠금창 = 15 * 60
아이디실패한도 = 5
경향 = 로그인경향()
주소실패한도 = 20
아이디전체한도 = 50
아는주소기억 = 90 * 86400
가입한도 = 5            # 한 주소에서 한 시간에


# 해시(비밀번호) → 'scrypt$N$r$p$소금$해시'
def 해시(비밀번호, N=_N, r=_R, p=_P):
    소금 = os.urandom(16)
    h = hashlib.scrypt(비밀번호.encode(), salt=소금, n=N, r=r, p=p, maxmem=256 * 1024 * 1024, dklen=32)
    b = lambda x: base64.b64encode(x).decode()
    return f"scrypt${N}${r}${p}${b(소금)}${b(h)}"


# 맞나(비밀번호, 저장값): 같은 매개변수로 다시 계산해 상수 시간 비교
def 맞나(비밀번호, 저장값):
    try:
        종류, N, r, p, 소금, h = 저장값.split("$")
        if 종류 != "scrypt":
            return False
        다시 = hashlib.scrypt(비밀번호.encode(), salt=base64.b64decode(소금), n=int(N), r=int(r), p=int(p),
                            maxmem=256 * 1024 * 1024, dklen=32)
        return hmac.compare_digest(다시, base64.b64decode(h))
    except (ValueError, TypeError):
        return False


# 아이디가 없을 때도 같은 시간이 걸리게 쓰는 가짜 해시 (아이디가 있는지 시간으로 알아내지 못하게)
_가짜해시 = 해시("이 비밀번호로는 아무도 들어오지 못함 " + secrets.token_hex(8))


def 낡은해시(저장값):
    return not 저장값.startswith(f"scrypt${_N}${_R}${_P}$")


def _토큰해시(토큰):
    return hashlib.sha256(토큰.encode()).hexdigest()


# 공개사용자(row): 화면에 보내도 되는 칸만
def 공개사용자(r):
    return {"id": r["id"], "아이디": r["아이디"], "이메일": r["이메일"], "역할": r["역할"], "상태": r["상태"],
            "요금제": r["요금제"], "만든때": r["만든때"], "마지막로그인": r["마지막로그인"]}


# ── 세션거부 (except 칸 → 금고 상속 경로): 개인정보가 금고 기록과 어긋날 때 던진다. 판정예외를 상속하므로
#   금고키·금고값을 그대로 물려받아, 다른 예외처럼 key → value 로 금고에 기록된다 (try/except 상속 재사용). ──
class 세션거부(판정예외):
    상태코드 = 401
    판정 = "거부"


# ── 개인정보프록시 (if 독립시행 칸의 믹스인 — 프록시 패턴): 진짜 주체에 닿기 전 문지기.
#   개인정보 지문이 금고와 맞는지 '독립 시행' 으로 보고 참/거짓만 돌려준다. 지문 없는 옛 사용자·금고 없음은 참. ──
class 개인정보프록시:
    def __init__(self, 금고=None):
        self.금고 = 금고

    def 맞나(self, 아이디, 이메일, 지문):
        if self.금고 is None or not 지문:
            return True
        return hmac.compare_digest(지문, self.금고.개인지문(개인덩이(아이디, 이메일)))


# ── 세션주체결정: 판정 v3 '내 구조' 4단 — for 미분연산자 → if 독립시행 → try 종속변수 반환 → except ──
#   패턴 믹스인: if 독립시행 칸 = 개인정보프록시(프록시). except 칸 = 세션거부(상속으로 금고 key→value).
def 세션주체결정(r, 금고=None):
    문지기 = 개인정보프록시(금고)
    try:
        # ① for 미분연산자: 개인정보 필드를 훑어 대조할 한 덩이로 (상태 변화 없는 변환)
        필드 = {"아이디": r["아이디"], "이메일": r["이메일"]}
        # ② if 독립시행: 지문이 금고와 맞는가 — 독립적인 참/거짓 시행
        맞음 = 문지기.맞나(필드["아이디"], 필드["이메일"], r["개인지문"])
        if not 맞음:
            raise 세션거부("세션", "개인정보가 금고 기록과 어긋남")
        # ③ try 종속변수 반환: 통과하면 세션 주체(공개사용자)를 종속 변수로 반환
        return 공개사용자(r)
    except 세션거부 as e:
        # ④ except 예외 처리: 어긋남은 금고에 기록(상속된 key→value)하고 세션을 끊는다(None)
        if 금고 is not None:
            try:
                금고.넣기(e, {"아이디": r["아이디"], "사용자id": r["id"]})
            except Exception:                                  # noqa: BLE001 — 기록 실패가 세션 판정을 막지 않게
                pass
        return None


# ── 가입 ────────────────────────────────────────────────────────────
# _이메일함(db): 이 연결의 DB 파일에 딸린 이메일 열쇠 (웹/이메일함.py)
def _이메일함(db):
    파일 = db.execute("PRAGMA database_list").fetchone()[2]
    return 이메일함.찾기(파일 or None)


# 개인덩이(아이디, 이메일): 개인정보를 한 덩이 글로 (금고 넣기·지문 대조에 같은 문자열을 쓴다)
def 개인덩이(아이디, 이메일):
    return f"{아이디}|{이메일}"


def 가입(db, 아이디, 이메일, 비밀번호, 주소="?", 역할="사용자", 금고=None, 계산된=None):
    지금 = time.time()
    n = db.execute("SELECT COUNT(*) FROM 가입시도 WHERE 주소 = ? AND 시각 > ?", (주소, 지금 - 3600)).fetchone()[0]
    if n >= 가입한도:
        raise 저장소오류(429, "가입 시도가 너무 많습니다 — 한 시간 뒤에 다시 해 주세요")
    with db:
        db.execute("INSERT INTO 가입시도 (주소, 시각) VALUES (?, ?)", (주소, 지금))
        db.execute("DELETE FROM 가입시도 WHERE 시각 < ?", (지금 - 3600,))   # 최소 보관: 한도를 셀 한 시간만 IP 를 둔다 (웹/털이.py)
    h = 계산된 or 해시(비밀번호)
    try:
        with db:
            함 = _이메일함(db)                                   # 이메일은 지문(찾기·중복) + 암호문(메일·표시)으로만 — 평문 칸 없음
            지 = 함.지문(이메일)
            c = db.execute("INSERT INTO 사용자 (아이디, 이메일, 이메일잠금, 비밀번호, 역할, 만든때) VALUES (?, ?, ?, ?, ?, ?)",
                           (아이디, 지, 함.잠그기(이메일, 지), h, 역할, 지금))
    except sqlite3.IntegrityError:
        # 아이디인지 이메일인지 구분해 알려 준다 (가입 화면에서는 어느 쪽을 고칠지 알아야 하므로)
        if db.execute("SELECT 1 FROM 사용자 WHERE 아이디 = ?", (아이디,)).fetchone():
            raise 저장소오류(409, "이미 쓰는 아이디입니다") from None
        raise 저장소오류(409, "이 이메일로는 가입할 수 없습니다") from None
    # 에러가 없어도 가입 자체를 예외 금고 경로로 태운다: 개인정보(value)를 금고에 넣고(이중 잠금·조각),
    #   그 개인정보의 블라인드 지문을 사용자 행에 둔다 — 세션은 이 지문이 지금 개인정보와 맞을 때만 유지된다.
    if 금고 is not None:
        import 틀
        덩이 = 개인덩이(아이디, 이메일)
        지문 = 금고.개인지문(덩이)                              # 순수 계산(열쇠 C HMAC) — DB 경합 없음, 세션 대조의 핵심
        key = None
        try:                                                   # 개인정보 value 를 금고에 넣기 — 별도 연결이라 경합하면 건너뛴다(최선 노력)
            key = 금고.넣기(틀.칸오류("가입", 아이디), {"아이디": 아이디, "이메일": 이메일})
        except Exception:                                      # noqa: BLE001 — 금고가 잠깐 막혀도 가입·지문 저장은 막지 않는다
            pass
        with db:                                               # 지문은 늘 저장한다(같은 연결) — 금고 넣기 성공 여부와 무관
            db.execute("UPDATE 사용자 SET 금고key = ?, 개인지문 = ? WHERE id = ?", (key, 지문, c.lastrowid))
    return c.lastrowid


# ── 로그인 ──────────────────────────────────────────────────────────
def _잠김(db, 아이디, 주소, 지금):
    # 잠금은 (아이디, 주소) 짝마다 — 아이디만 보고 잠그면 남이 일부러 틀려서 주인을 내쫓을 수 있다
    a = db.execute("SELECT COUNT(*) FROM 로그인시도 WHERE 아이디 = ? AND 주소 = ? AND 성공 = 0 AND 시각 > ?",
                   (아이디, 주소, 지금 - 잠금창)).fetchone()[0]
    # 여러 주소로 나눠 찍는 공격: 아이디 전체 실패가 많으면, 이 아이디로 들어온 적이 있는 주소만 계속 받는다
    모두 = db.execute("SELECT COUNT(*) FROM 로그인시도 WHERE 아이디 = ? AND 성공 = 0 AND 시각 > ?", (아이디, 지금 - 잠금창)).fetchone()[0]
    if 모두 >= 아이디전체한도 and not db.execute("SELECT 1 FROM 로그인시도 WHERE 아이디 = ? AND 주소 = ? AND 성공 = 1", (아이디, 주소)).fetchone():
        return True
    b = db.execute("SELECT COUNT(*) FROM 로그인시도 WHERE 주소 = ? AND 성공 = 0 AND 시각 > ?", (주소, 지금 - 잠금창)).fetchone()[0]
    # 사이트 전체 실패가 평소보다 크게 튀면(통계적 경향, 웹/경향감시.py) 처음 보는 주소만 더 빨리 잠근다
    if 경향.상태(db, 지금) == "이상" and not db.execute("SELECT 1 FROM 로그인시도 WHERE 주소 = ? AND 성공 = 1", (주소,)).fetchone():
        return a >= 경향.낮춘아이디한도 or b >= 경향.낮춘주소한도
    return a >= 아이디실패한도 or b >= 주소실패한도


# 로그인(db, 아이디, 비밀번호, 주소) → (세션 토큰, 사용자). 실패 이유는 하나로 뭉뚱그려 말한다
def 비밀번호확인(db, 아이디, 비밀번호, 주소):
    """쓰기 줄 밖에서 미리 하는 느린 계산 → (그때의 저장값, 맞나). 잠겼으면 계산하지 않는다."""
    if _잠김(db, 아이디, 주소, time.time()):
        raise 저장소오류(429, "로그인 실패가 많아 15분 동안 잠겼습니다")
    r = db.execute("SELECT 비밀번호 FROM 사용자 WHERE 아이디 = ?", (아이디,)).fetchone()
    저장값 = r["비밀번호"] if r else None
    return 저장값, 맞나(비밀번호, 저장값 or _가짜해시) and r is not None


def 로그인(db, 아이디, 비밀번호, 주소="?", 확인된=None, 둘째=None):
    지금 = time.time()
    if _잠김(db, 아이디, 주소, 지금):
        raise 저장소오류(429, "로그인 실패가 많아 15분 동안 잠겼습니다")
    r = db.execute("SELECT * FROM 사용자 WHERE 아이디 = ?", (아이디,)).fetchone()
    if 확인된 is not None and 확인된[0] == (r["비밀번호"] if r else None):   # 그 사이 비밀번호가 바뀌었으면 다시 계산
        ok = 확인된[1]
    else:
        ok = 맞나(비밀번호, r["비밀번호"] if r else _가짜해시) and r is not None
    비번맞음 = ok
    if ok and 둘째 is not None:                            # 이중 인증: 틀린 코드도 실패 횟수에 센다
        ok = 둘째(db, r["id"])
    with db:
        db.execute("INSERT INTO 로그인시도 (아이디, 주소, 시각, 성공) VALUES (?, ?, ?, ?)", (아이디, 주소, 지금, int(ok)))
        # 오래된 시도 기록은 지운다 (하루 넘은 것)
        db.execute("DELETE FROM 로그인시도 WHERE 시각 < ? AND (성공 = 0 OR 시각 < ?)", (지금 - 86400, 지금 - 아는주소기억))
    if 비번맞음 and not ok:
        raise 저장소오류(401, "이중 인증 코드가 필요합니다")
    if not ok:
        raise 저장소오류(401, "아이디 또는 비밀번호가 맞지 않습니다")
    if r["상태"] != "정상":
        raise 저장소오류(403, "정지된 계정입니다 — 관리자에게 문의하세요")
    토큰 = secrets.token_urlsafe(32)
    with db:
        db.execute("INSERT INTO 세션 (토큰해시, 사용자_id, 만든때, 마지막, 만료) VALUES (?, ?, ?, ?, ?)",
                   (_토큰해시(토큰), r["id"], 지금, 지금, 지금 + 세션수명))
        db.execute("UPDATE 사용자 SET 마지막로그인 = ? WHERE id = ?", (지금, r["id"]))
        if 낡은해시(r["비밀번호"]):                         # 예전 세기로 만든 해시는 이때 새 세기로 바꾼다
            db.execute("UPDATE 사용자 SET 비밀번호 = ? WHERE id = ?", (해시(비밀번호), r["id"]))
        db.execute("DELETE FROM 세션 WHERE 만료 < ? OR 마지막 < ?", (지금, 지금 - 세션유휴))
    return 토큰, 공개사용자(db.execute("SELECT * FROM 사용자 WHERE id = ?", (r["id"],)).fetchone())


# 세션사용자(db, 토큰) → 사용자 사전 또는 None (만료·유휴·정지면 None)
# 세션사용자(db, 토큰, 고치기): 쿠키 토큰 → 사용자 (없거나 만료면 None)
#   고치기 = '마지막 사용' 갱신을 맡길 함수 (웹틀은 쓰기 액터에 비동기로 맡겨, 읽기 요청이 DB 에 쓰지 않게 한다)
def 세션사용자(db, 토큰, 고치기=None, 금고=None):
    if not 토큰 or len(토큰) > 200:
        return None
    지금 = time.time()
    r = db.execute("""SELECT 사용자.*, 세션.마지막 AS 세션마지막, 세션.만료 AS 세션만료 FROM 세션 JOIN 사용자 ON 사용자.id = 세션.사용자_id
                      WHERE 세션.토큰해시 = ?""", (_토큰해시(토큰),)).fetchone()
    if r is None or r["세션만료"] < 지금 or r["세션마지막"] < 지금 - 세션유휴 or r["상태"] != "정상":
        return None
    # 4단 구조(세션주체결정): for 미분연산자 → if 독립시행(개인정보프록시) → try 종속변수 반환 → except(세션거부→금고)
    주체 = 세션주체결정(r, 금고)
    if 주체 is None:
        return None
    # 1분에 한 번만 '마지막 사용' 을 고친다 (요청마다 쓰지 않게)
    if 지금 - r["세션마지막"] > 60:
        if 고치기 is not None:
            고치기(_토큰해시(토큰), 지금)
        else:
            세션갱신(db, _토큰해시(토큰), 지금)
    return dict(공개사용자(r), 이중인증=이중인증저장.켜짐(db, r["id"]))


# 세션갱신(db, 토큰해시, 시각): 세션의 '마지막 사용' 시각을 고친다
def 세션갱신(db, 토큰해시, 시각):
    with db:
        db.execute("UPDATE 세션 SET 마지막 = ? WHERE 토큰해시 = ?", (시각, 토큰해시))


def 로그아웃(db, 토큰):
    with db:
        db.execute("DELETE FROM 세션 WHERE 토큰해시 = ?", (_토큰해시(토큰 or ""),))


# ── 내 계정 ─────────────────────────────────────────────────────────
def 비밀번호바꾸기(db, 나, 지금비번, 새비번, 지금토큰):
    r = db.execute("SELECT * FROM 사용자 WHERE id = ?", (나["id"],)).fetchone()
    if not 맞나(지금비번, r["비밀번호"]):
        raise 저장소오류(403, "지금 비밀번호가 맞지 않습니다")
    with db:
        db.execute("UPDATE 사용자 SET 비밀번호 = ? WHERE id = ?", (해시(새비번), 나["id"]))
        # 지금 쓰는 세션만 남기고 나머지는 끝낸다 (다른 곳에서 훔친 세션이 있었다면 끊김)
        db.execute("DELETE FROM 세션 WHERE 사용자_id = ? AND 토큰해시 != ?", (나["id"], _토큰해시(지금토큰 or "")))


def 탈퇴(db, 나, 비밀번호):
    r = db.execute("SELECT * FROM 사용자 WHERE id = ?", (나["id"],)).fetchone()
    if not 맞나(비밀번호, r["비밀번호"]):
        raise 저장소오류(403, "비밀번호가 맞지 않습니다")
    if r["역할"] == "관리자" and db.execute("SELECT COUNT(*) FROM 사용자 WHERE 역할 = '관리자'").fetchone()[0] <= 1:
        raise 저장소오류(409, "마지막 관리자는 탈퇴할 수 없습니다 — 다른 관리자를 먼저 지정하세요")
    with db:
        # 외래 키 ON DELETE CASCADE 로 세션·팔·안전설정·시나리오·실행·글·댓글·파일·구독이 함께 지워진다 (결제 기록은 익명으로 남음)
        db.execute("DELETE FROM 사용자 WHERE id = ?", (나["id"],))


# ── 비밀번호 재설정 ─────────────────────────────────────────────────
class 콘솔메일:
    """메일 발송기 (개발용): 보낼 메일을 서버 콘솔에 찍고 보낸편지함에 쌓는다. 실제 SMTP 는 SMTP메일 을 쓴다."""
    def __init__(self):
        self.보낸편지함 = []
        self.본문찍기 = True                                 # 공개 서버에서는 끈다 (재설정 토큰이 로그에 남지 않게)

    def 보내기(self, 받는이, 제목, 본문):
        self.보낸편지함.append((받는이, 제목, 본문))
        del self.보낸편지함[:-50]
        if self.본문찍기:
            print(f"[메일] 받는이 {받는이} · {제목}\n{본문}", file=sys.stderr)


class SMTP메일:
    """실제 메일 발송 (환경 변수 판정틀_SMTP_주소·포트·사용자·비밀번호·보내는이). TLS(STARTTLS) 필수."""
    def __init__(self, 주소, 포트, 사용자, 비밀번호, 보내는이):
        self.설정 = (주소, int(포트), 사용자, 비밀번호, 보내는이)

    def 보내기(self, 받는이, 제목, 본문):
        import smtplib
        import ssl
        from email.message import EmailMessage
        주소, 포트, 사용자, 비밀번호, 보내는이 = self.설정
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = 보내는이, 받는이, 제목
        m.set_content(본문)
        with smtplib.SMTP(주소, 포트, timeout=20) as s:
            s.starttls(context=ssl.create_default_context())
            s.login(사용자, 비밀번호)
            s.send_message(m)


# 메일발송기(): 환경 변수가 있으면 SMTP, 없으면 콘솔
def 메일발송기():
    e = os.environ
    if e.get("판정틀_SMTP_주소"):
        return SMTP메일(e["판정틀_SMTP_주소"], e.get("판정틀_SMTP_포트", "587"), e.get("판정틀_SMTP_사용자", ""),
                       e.get("판정틀_SMTP_비밀번호", ""), e.get("판정틀_SMTP_보내는이", "noreply@localhost"))
    return 콘솔메일()


# 재설정요청(db, 이메일, 메일, 주소창): 있는 이메일이면 메일을 보낸다. 대답은 늘 같다
def 재설정요청(db, 이메일, 메일, 기본주소):
    r = db.execute("SELECT * FROM 사용자 WHERE 이메일 = ? AND 상태 = '정상'", (_이메일함(db).지문(이메일),)).fetchone()   # 지문으로 찾고, 보낼 때만 풀어 씀
    if r is None:
        return
    토큰 = secrets.token_urlsafe(32)
    with db:
        db.execute("DELETE FROM 재설정 WHERE 사용자_id = ?", (r["id"],))
        db.execute("INSERT INTO 재설정 (토큰해시, 사용자_id, 만료) VALUES (?, ?, ?)", (_토큰해시(토큰), r["id"], time.time() + 3600))
    메일.보내기(r["이메일"], "판정틀 비밀번호 재설정",
             f"{r['아이디']} 님, 아래 토큰으로 1시간 안에 비밀번호를 다시 정하세요.\n\n토큰: {토큰}\n\n"
             f"화면: {기본주소}/#reset\n요청하지 않았다면 이 메일을 무시하세요.")


def 재설정(db, 토큰, 새비번):
    r = db.execute("""SELECT 재설정.*, 사용자.아이디 FROM 재설정 JOIN 사용자 ON 사용자.id = 재설정.사용자_id
                      WHERE 토큰해시 = ?""", (_토큰해시(토큰 or ""),)).fetchone()
    if r is None or r["씀"] or r["만료"] < time.time():
        raise 저장소오류(400, "토큰이 틀렸거나 만료되었습니다")
    from 웹.검사 import 비밀번호검사
    비밀번호검사(새비번, r["아이디"])
    with db:
        db.execute("UPDATE 재설정 SET 씀 = 1 WHERE 토큰해시 = ?", (_토큰해시(토큰),))
        db.execute("UPDATE 사용자 SET 비밀번호 = ? WHERE id = ?", (해시(새비번), r["사용자_id"]))
        db.execute("DELETE FROM 세션 WHERE 사용자_id = ?", (r["사용자_id"],))


# ── 관리자 ──────────────────────────────────────────────────────────
def 사용자목록(db, 나):
    if 나 is None or 나["역할"] != "관리자":
        raise 저장소오류(403, "관리자만 볼 수 있습니다")
    return [dict(공개사용자(r), 시나리오수=r["시나리오수"], 실행수=r["실행수"]) for r in db.execute(
        """SELECT u.*, (SELECT COUNT(*) FROM 시나리오 WHERE 주인_id = u.id) AS 시나리오수,
                  (SELECT COUNT(*) FROM 실행 WHERE 주인_id = u.id) AS 실행수 FROM 사용자 u ORDER BY u.id""")]


def 사용자고치기(db, 나, i, 역할=None, 상태=None, 요금제=None):
    if 나 is None or 나["역할"] != "관리자":
        raise 저장소오류(403, "관리자만 할 수 있습니다")
    r = db.execute("SELECT * FROM 사용자 WHERE id = ?", (i,)).fetchone()
    if r is None:
        raise 저장소오류(404, f"사용자 {i} 없음")
    if i == 나["id"] and (역할 == "사용자" or 상태 == "정지"):
        raise 저장소오류(409, "자기 자신의 관리자 권한을 빼거나 정지할 수 없습니다")
    with db:
        if 역할 in ("사용자", "관리자"):
            db.execute("UPDATE 사용자 SET 역할 = ? WHERE id = ?", (역할, i))
        if 상태 in ("정상", "정지"):
            db.execute("UPDATE 사용자 SET 상태 = ? WHERE id = ?", (상태, i))
            if 상태 == "정지":
                db.execute("DELETE FROM 세션 WHERE 사용자_id = ?", (i,))
        if 요금제 is not None:
            from 웹.구독 import 요금제들
            if 요금제 not in 요금제들:
                raise 저장소오류(422, "모르는 요금제")
            db.execute("UPDATE 사용자 SET 요금제 = ? WHERE id = ?", (요금제, i))
    return 공개사용자(db.execute("SELECT * FROM 사용자 WHERE id = ?", (i,)).fetchone())
