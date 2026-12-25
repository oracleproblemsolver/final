# [초보 안내] 이중 인증(TOTP): 비밀번호 + 휴대폰 앱의 6자리 숫자. 비밀번호가 새어도 들어오지 못한다.
#   비밀은 DB 에 암호화해 두고(AES-GCM), 여는 열쇠는 DB 밖의 파일에 둔다. 열쇠는 관리 명령으로 조각 내 보관할 수 있다
#   (python -m 웹.관리 열쇠나누기 — 금고의 GF(256) 샤미르를 그대로 씀). 복구 코드는 해시로만.
#   과거·현재·미래의 점화식: 시간 칸 c−1, c, c+1 만 받고, 한 번 쓴 칸(마지막칸)보다 앞으로는 돌아가지 못한다 (일방향).
# 출처: RFC 6238 (TOTP), RFC 4226 (HOTP)
"""이중인증 — 시간코드(코드·맞나) · 비밀함(잠그기·열기) · 이중인증저장(켜짐·시작·켜기·확인·끄기)"""
# base64·hashlib·hmac·struct: TOTP 계산 / os·secrets: 무작위 / time: 지금 칸 / quote: 앱 등록 주소
import base64
import hashlib
import hmac
import os
import secrets
import struct
import time
from urllib.parse import quote

# AES-GCM: 비밀을 DB 에 잠가 둠 (사용자 번호를 덧붙인 자료로 묶어 다른 사람 칸으로 옮기면 안 풀림)
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from 웹.저장소 import 저장소오류


# ═══ 계산 (DB 없음) ═══
class 시간코드:
    # ── 전역상수 (default · 미분연산자) ──
    칸초 = 30                    # 한 칸 = 30초
    자릿수 = 1_000_000           # 6자리
    앞뒤 = (-1, 0, 1)            # 과거 · 현재 · 미래 칸 (시계가 조금 어긋나도 받음)

    @staticmethod
    def 코드(비밀, 칸):
        h = hmac.new(base64.b32decode(비밀), struct.pack(">Q", 칸), hashlib.sha1).digest()
        i = h[-1] & 15
        return f"{(struct.unpack('>I', h[i:i + 4])[0] & 0x7FFFFFFF) % 시간코드.자릿수:06d}"

    # 맞나(비밀, 받은, 마지막칸, 지금): 맞으면 그 칸 번호, 아니면 None. 이미 쓴 칸(≤ 마지막칸)은 거부
    @staticmethod
    def 맞나(비밀, 받은, 마지막칸, 지금=None):
        칸 = int((time.time() if 지금 is None else 지금) // 시간코드.칸초)
        for c in (칸 + d for d in 시간코드.앞뒤):
            if c > 마지막칸 and hmac.compare_digest(시간코드.코드(비밀, c).encode(), str(받은).encode()):
                return c
        return None


# ═══ 비밀 보관 ═══
class 비밀함:
    열쇠길이 = 256
    덧붙임길이 = 12

    def __init__(나, 경로):
        if not os.path.exists(경로):
            os.makedirs(os.path.dirname(경로), exist_ok=True)
            fd = os.open(경로, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.write(fd, AESGCM.generate_key(나.열쇠길이))
            os.close(fd)
        with open(경로, "rb") as f:
            나._열쇠 = AESGCM(f.read())

    def 잠그기(나, 글, 사용자id):
        n = os.urandom(나.덧붙임길이)
        return n + 나._열쇠.encrypt(n, 글.encode(), str(사용자id).encode())

    def 열기(나, 통, 사용자id):
        try:
            return 나._열쇠.decrypt(통[:나.덧붙임길이], 통[나.덧붙임길이:], str(사용자id).encode()).decode()
        except InvalidTag:
            raise 저장소오류(500, "이중 인증 비밀이 손상되었습니다") from None


# ═══ DB 와 이어지는 부분 (서비스 계층이 부른다) ═══
class 이중인증저장:
    복구개수 = 8
    발급자 = "판정틀"

    def __init__(나, 함):
        나.함 = 함

    @staticmethod
    def _해시(x):
        return hashlib.sha256(x.encode()).hexdigest()

    @staticmethod
    def 켜짐(db, 사용자id):
        r = db.execute("SELECT 켬 FROM 이중인증 WHERE 사용자_id = ?", (사용자id,)).fetchone()
        return bool(r and r["켬"])

    def 시작(나, db, 사람):
        if 나.켜짐(db, 사람["id"]):
            raise 저장소오류(409, "이미 이중 인증을 쓰고 있습니다")
        비밀 = base64.b32encode(secrets.token_bytes(20)).decode()
        with db:
            db.execute("INSERT OR REPLACE INTO 이중인증 (사용자_id, 비밀, 켬, 마지막칸) VALUES (?, ?, 0, 0)",
                       (사람["id"], 나.함.잠그기(비밀, 사람["id"])))
        return {"비밀": 비밀, "주소": f"otpauth://totp/{quote(나.발급자 + ':' + 사람['아이디'])}?secret={비밀}&issuer={quote(나.발급자)}"}

    def 켜기(나, db, 사람, 받은):
        r = db.execute("SELECT * FROM 이중인증 WHERE 사용자_id = ? AND 켬 = 0", (사람["id"],)).fetchone()
        칸 = 시간코드.맞나(나.함.열기(r["비밀"], 사람["id"]), 받은, r["마지막칸"]) if r else None
        if 칸 is None:
            raise 저장소오류(422, "코드가 맞지 않습니다 — 앱의 여섯 자리를 다시 넣으세요")
        복구 = [secrets.token_hex(5) for _ in range(나.복구개수)]
        with db:
            db.execute("UPDATE 이중인증 SET 켬 = 1, 마지막칸 = ? WHERE 사용자_id = ?", (칸, 사람["id"]))
            db.execute("DELETE FROM 복구코드 WHERE 사용자_id = ?", (사람["id"],))
            db.executemany("INSERT INTO 복구코드 (해시, 사용자_id) VALUES (?, ?)", [(나._해시(x), 사람["id"]) for x in 복구])
        return {"복구코드": 복구}

    # 확인: 켜 둔 사람이면 코드(또는 복구 코드)를 확인하고 써 버린다 → 참/거짓. 안 켠 사람은 늘 참
    def 확인(나, db, 사용자id, 받은):
        r = db.execute("SELECT * FROM 이중인증 WHERE 사용자_id = ? AND 켬 = 1", (사용자id,)).fetchone()
        if r is None:
            return True
        if not isinstance(받은, str):
            return False
        받은 = 받은.strip().lower()
        칸 = 시간코드.맞나(나.함.열기(r["비밀"], 사용자id), 받은, r["마지막칸"])
        with db:
            if 칸 is not None:
                db.execute("UPDATE 이중인증 SET 마지막칸 = ? WHERE 사용자_id = ?", (칸, 사용자id))
                return True
            return db.execute("DELETE FROM 복구코드 WHERE 해시 = ? AND 사용자_id = ?", (나._해시(받은), 사용자id)).rowcount == 1

    def 끄기(나, db, 사람):
        with db:
            db.execute("DELETE FROM 이중인증 WHERE 사용자_id = ?", (사람["id"],))
            db.execute("DELETE FROM 복구코드 WHERE 사용자_id = ?", (사람["id"],))
