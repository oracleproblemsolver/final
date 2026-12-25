# [초보 안내] 이메일을 DB 에 평문으로 두지 않는다 — '털어도 가져갈 게 없다' (웹/털이.py) 의 마지막 남은 칸.
#   사용자.이메일     = 지문  'e1$' + HMAC-SHA256(열쇠 앞 32바이트, 소문자·앞뒤 공백 없앤 이메일)  → 중복 확인 · 재설정 찾기 (같은 이메일 → 같은 지문)
#   사용자.이메일잠금 = AES-GCM(열쇠 뒤 32바이트, 원래 이메일), 덧붙임 = 지문  → 메일 보내기 · 화면 표시 (지문이 다른 행으로 옮기면 안 풀림)
#   열쇠 파일은 DB 밖: 판정틀_이메일열쇠 (배포: keys 볼륨) 또는 웹.db 옆 금고/이메일.열쇠 (0600).
#   위쪽 코드는 바뀌지 않는다: 연결의 행 공장(이메일행)이 r["이메일"] 을 읽을 때만 풀어 준다 (프록시). DB 바이트에는 지문과 암호문뿐.
#   옛 DB: 열 때 평문 칸을 지문 + 암호문으로 바꾼다 (이전 — 판본을 올리지 않으므로 기존 사용자가 그대로 남는다).
# 출처: 블라인드 색인 (CipherSweet 설계 문서의 'blind index'), RFC 2104 (HMAC), NIST SP 800-38D (GCM)
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""이메일함 — 이메일함.찾기(db경로).지문(이메일) · 잠그기(이메일) · 열기(통, 지문) / 이메일행 (행 공장) / 이전(db)"""
# hmac·hashlib: 지문 / os·threading: 열쇠 파일과 캐시 / sqlite3: 행 공장
import hashlib
import hmac
import os
import sqlite3
import threading

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class 이메일함:
    # ── 전역상수 (default) ──
    머리 = "e1$"                  # 지문 판 표시 (평문 이메일에는 '$' 로 시작하는 머리가 없다 — 이전 여부를 가림)
    열쇠길이 = 64                 # 앞 32: HMAC · 뒤 32: AES-256-GCM
    덧붙임길이 = 12
    _캐시 = {}
    _자물쇠 = threading.Lock()

    # ── 매개변수 (초기조건) ──
    def __init__(나, 경로=None):
        if 경로 is None:                                         # 메모리 DB (시험): 프로세스 안에서만 사는 열쇠
            열쇠 = os.urandom(나.열쇠길이)
        else:
            if not os.path.exists(경로):
                os.makedirs(os.path.dirname(경로) or ".", mode=0o700, exist_ok=True)
                try:
                    fd = os.open(경로, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    os.write(fd, os.urandom(나.열쇠길이))
                    os.close(fd)
                except FileExistsError:                          # 다른 연결이 먼저 만들었다
                    pass
            with open(경로, "rb") as f:
                열쇠 = f.read()
            if len(열쇠) != 나.열쇠길이:
                raise OSError(f"이메일 열쇠 파일 길이가 {나.열쇠길이} 가 아님: {경로}")
        나._맥, 나._잠금 = 열쇠[:32], AESGCM(열쇠[32:])

    # 찾기(db경로): DB 하나에 열쇠 하나 — 같은 DB 의 모든 연결이 같은 함을 쓴다
    @classmethod
    def 찾기(cls, db경로):
        if db경로 in (None, "", ":memory:"):
            경로 = None
        else:
            경로 = os.environ.get("판정틀_이메일열쇠") or os.path.join(os.path.dirname(os.path.abspath(db경로)), "금고", "이메일.열쇠")
        열쇠자리 = 경로 or "메모리"
        with cls._자물쇠:
            if 열쇠자리 not in cls._캐시:
                cls._캐시[열쇠자리] = cls(경로)
            return cls._캐시[열쇠자리]

    @staticmethod
    def 고르기(이메일):
        return 이메일.strip().lower()

    # ── 비교 (비교자료형) ──
    @classmethod
    def 지문인가(cls, 값):
        return isinstance(값, str) and 값.startswith(cls.머리)

    # ── 종속변수 → return ──
    def 지문(나, 이메일):
        return 나.머리 + hmac.new(나._맥, 나.고르기(이메일).encode(), hashlib.sha256).hexdigest()

    def 잠그기(나, 이메일, 지문=None):
        n = os.urandom(나.덧붙임길이)
        return n + 나._잠금.encrypt(n, 이메일.encode(), (지문 or 나.지문(이메일)).encode())

    def 열기(나, 통, 지문):
        """풀리지 않으면 None (변조 · 다른 행에서 옮겨 온 암호문 · 다른 열쇠) — 세션 지문 대조에서 어긋나 세션이 끊긴다"""
        if not 통 or not 지문:
            return None
        try:
            return 나._잠금.decrypt(bytes(통[:나.덧붙임길이]), bytes(통[나.덧붙임길이:]), 지문.encode()).decode()
        except (InvalidTag, ValueError):
            return None


class 이메일행(sqlite3.Row):
    """행 공장 — 사용자 행에서 r["이메일"] 을 읽으면 암호문을 풀어 원래 이메일을 돌려준다 (프록시). 다른 칸 · 다른 표는 그대로."""
    함 = None

    def __getitem__(나, k):
        v = super().__getitem__(k)
        if k == "이메일" and 이메일함.지문인가(v):
            try:
                통 = super().__getitem__("이메일잠금")
            except IndexError:
                return None                                      # 잠금 칸을 함께 고르지 않은 조회 — 지문을 내보내지 않는다
            return 나.함.열기(통, v)
        return v


def 행공장(db경로):
    함 = 이메일함.찾기(db경로)

    class _행(이메일행):
        pass
    _행.함 = 함
    return lambda 커서, 줄: _행(커서, 줄)


# 이전(db, 경로): 이메일잠금 칸이 없으면 더하고, 평문 이메일을 지문 + 암호문으로 바꾼다. 바꾼 줄 수를 return
def 이전(db, 경로):
    함 = 이메일함.찾기(경로)
    칸들 = [r[1] for r in db.execute('PRAGMA table_info("사용자")')]
    with db:
        if "이메일잠금" not in 칸들:
            db.execute("ALTER TABLE 사용자 ADD COLUMN 이메일잠금 BLOB")
        평문 = [(r[0], r[1]) for r in db.execute("SELECT id, 이메일 FROM 사용자 WHERE 이메일 NOT LIKE 'e1$%'")]
        for i, 메일 in 평문:
            지 = 함.지문(메일)
            db.execute("UPDATE 사용자 SET 이메일 = ?, 이메일잠금 = ? WHERE id = ?", (지, 함.잠그기(메일, 지), i))
    return len(평문)
