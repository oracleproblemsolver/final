# [초보 안내] 예외 금고 — 안성주 님의 구조 "try/except 를 DB key → value 로 상속시키고, value 에 보안 키를 이중으로 달고,
# key 는 DB 에, value 는 쪼개서 보관한다" 위에, 복호화는 사람이 하게(복호화 열쇠 S 를 여러 사람에게 조각으로) 하고,
# 모든 동작을 블록 사슬 장부에 엮은 것. 디자인 패턴 11 개가 보안 부품을 맡는다 (아래 '패턴 지도').
#
# ── 흐름 ───────────────────────────────────────────────────────────────────────────────────────────────
#   [넣기 — 서버가 혼자, 사람 없이]                     [열기 — 사람이: 관리인 k 명의 증표 + 사유]
#   except 가 예외 e 를 받음                             증표 k 개 → 샤미르로 S 되살림 (S 는 어디에도 저장 안 됨)
#    ① key  = 지문(e 의 상속 경로) : 사건 번호           KEK = HKDF(S, 패턴 봉인 측정값)
#    ② value = e.금고값() + 맥락 + 원래 오류             KEK 로 비밀열쇠 A·B 풀기 (열쇠 파일 안에 잠겨 있음)
#    ③ 1 겹 AES-GCM   ← 공개열쇠 A 로 (X25519)           조각 k 개 모아 합치기 (도장 확인)
#    ④ 2 겹 ChaCha20  ← 공개열쇠 B 로 (X25519)           2 겹 풀기 (B) → 1 겹 풀기 (A) → 갈래 지문 확인
#    ⑤ 샤미르 k-of-n 조각 → 조각 저장소들                장부에 '열기요청'·'열림' 블록
#    ⑥ DB 색인 + 장부 블록
#   서버는 공개열쇠만 갖는다 → 서버를 통째로 가져가도 S 가 없으면 아무 기록도 못 연다.
#
# ── 더한 것 ───────────────────────────────────────────────────────────────────────────────────────────
#   · 복호화 키 입력: 열 때 관리인 증표(S 의 조각) k 개를 넣는다 → S → 주열쇠 → 그 기록 시대의 A·B 비밀열쇠
#   · RSA-SHA256 대조: 넣을 때 그 시대의 RSA-2048 로 SHA-256(key ‖ AES 겹)을 서명(PSS) → 열 때 ChaCha 겹을 풀어 나온
#     AES 겹과 대조해서 맞아야 AES 겹을 푼다 (넣은 뒤 바뀐 기록·서명 바꿔치기를 거부)
#   · 시간 단위 열쇠 갱신: 시대길이(기본 1 시간)마다 사람 없이 새 X25519 A·B + 새 RSA. 새 시대의 A·B 비밀은 주열쇠 공개키로
#     봉해 두고(서버는 못 엶), 새 공개키는 앞 시대 RSA 로 서명해 사슬로 잇고, 지난 시대 RSA 비밀은 지운다
#   · 무인 관리자(지킴이): 금고 폴더를 ls 처럼 훑어(종류·주인·권한·모르는 파일·링크) + 열쇠 파일 바꿔치기 + 장부 사슬을 보고
#     경보 → 차단(잠금 + 모든 크레딧 취소 + 경보 파일) / 통과 → 시간 크레딧(기본 600 초). 관리 동작은 크레딧이 있어야 한다.
#     잠김을 푸는 '풀기' 만은 크레딧 없이 관리인 증표로 (가용성: 사람이 언제든 되살릴 길)
#   · 지킴이 오탐 방지: 금고가 스스로 바꿀 때마다 HMAC 서명 목록(열쇠 파일 해시·조각 파일들·장부 머리)을 갱신 → 지킴이는 그 목록과
#     맞춘다(금고 자신의 변화는 경보 없음) · 경보 등급(즉시 / 재확인 — 쓰는 도중의 일시 상태는 재확인초 뒤 다시 봄)
#   · 증표 수만큼 권한 (가용성): 증표마다 지문을 열쇠 파일에 적어 두어 S 없이도 '진짜 관리인의 증표인가' 를 하나씩 확인 →
#     낸 진짜 증표 수로 권한 단계: 1 보기(목록·점검·장부) · 2 풀기(잠김 해제) · k(=3) 열기·잊기·재봉인 · k+1(=4) 교체.
#     열기는 '가진 증표만큼' 열린다 — value 를 단계별로 쪼개 따로 잠갔기 때문:
#       단계 1 (증표 1 개): 종류·경로·상태코드      단계 2 (증표 2 개): + 본문(항목·사유)      단계 k (증표 k 개): + 자료·맥락·원인
#     가진 증표로 할당되지 않는 칸은 '세션만료' 로 채워 돌려준다 (그 칸의 열쇠가 이번 세션에 주어지지 않았다는 뜻).
#     단계마다 따로 비밀(S1: 1-of-n, S2: 2-of-n)과 X25519 열쇠쌍을 두고, 증표 하나에 세 단계의 조각(S·S2·S1)을 함께 담는다.
#     (Shamir 성질상 k 개 미만의 S 조각은 S 에 대해 아무것도 알려 주지 않으므로, 단계별 비밀이 따로 있어야 '부분 열기' 가 정직하게 된다)
#   · 합치기 직전 재점검: 열기에서 조각을 합치기 바로 전에 지킴이가 한 번 더 — 쪼개기와 합치기 사이의 마지막 관문
#
# ── 패턴 지도 (판정틀 27 패턴 중 보안에 쓰는 11 개) ────────────────────────────────────────────────────
#   템플릿 메서드  금고.넣기 / 금고관리._실행 — 보안 순서(검문 → 잠금 → 쪼개기 → 장부)를 틀이 고정
#   데코레이터     잠금겹 — AES겹(ChaCha겹(…)) 처럼 겹겹이 감싸기
#   책임 연쇄      검문 사슬 — 넣기: 크기 → 속도 / 열기: 상태 → 요청자 → 사유 → 증표 수
#   프록시         열람프록시 — 금고관리 앞의 문지기 (역할 확인)
#   커맨드         열기명령·잊기명령·재봉인명령·교체명령 — 요청을 객체로, 그 자체가 장부 기록
#   옵저버         장부(블록 사슬)·경보 — 금고 사건의 구독자
#   상태           금고상태 정상 → 잠김 (열기 실패가 쌓이면 잠김, 관리인 증표로만 풀림)
#   전략           열쇠보관 — 비밀열쇠를 S 로 감싸 파일에 / (시험용) 메모리에
#   어댑터         조각저장소 — SQLite 파일을 금고가 쓰는 모양으로 (다른 저장소로 갈아 끼울 자리)
#   메멘토         재봉인·교체 중 실패하면 열쇠 파일을 떠 둔 상태로 되돌림
#   퍼사드         금고(넣기만 — 서비스·패턴이 보는 문) / 금고관리(열기·잊기·재봉인 — 사람만)
#
# ── try/except 와의 연결 ───────────────────────────────────────────────────────────────────────────────
#   금고가 거부하는 경우도 판정예외의 자식(금고거부 아래)이다 → key·value 만드는 법을 그대로 물려받고, 장부에도 같은 꼴로 남는다.
#
# ── 증인·설정 서명 (방화벽: C 보유자·비-C 위조 대응) ───────────────────────────────────────────────────
#   · 증인 공동 서명: 장부 블록마다 다른 호스트의 Ed25519 비밀열쇠로 한 번 더 서명한다. 열쇠 C 를 가진 서버 장악자도
#     증인 서명은 못 만들어 장부 위조가 드러난다. 증인은 자기만의 append-only 머리 로그로 되돌림도 잡는다. (보안/입구.py·배치_방화벽.md)
#   · 설정 서명: 잠김·크레딧세대를 HMAC(C) 로 묶어 둔다 — C 없이 색인 DB 만 고쳐 잠김을 풀거나 크레딧 세대를 되돌리면
#     서명이 안 맞아 fail-closed(잠김 유지)·지킴이 즉시 경보.
#   · 서명 목록에 조각의 '논리 내용' 해시까지 → 이름만 같고 안을 바꾸는 변조를 지킴이가 본다.
# ── 정직한 한계 (코드만으로는 못 없애고 배치 방화벽으로 없앤다 — 보안/배치_방화벽.md) ─────────────────────
#   · C + 증인 비밀열쇠를 '함께' 쥔 공격자는 무결성을 위조할 수 있다 → 둘을 다른 호스트(서비스 A / 입구 B)로 떼어 놓는 것이 대책.
#   · 조각 폴더에 쓸 수 있으면 DoS(잠금)가 된다(fail-closed) → 조각 저장소를 서비스가 직접 못 쓰는 다른 호스트/계정에.
#   · 패턴 봉인은 '무결성·판본 고정' 장치다: 원래 코드의 지문은 공개 코드에서 누구나 계산할 수 있으므로, S 를 가진 사람이
#     직접 만든 도구까지 막지는 못한다 (그건 TPM 같은 하드웨어 측정이 필요). 비밀은 S 가, 분리는 조각·증표의 배치가 지킨다.
#   · 연 순간 그 기계의 메모리에는 S 와 평문이 있다 → 열기는 서비스 서버가 아닌 관리 기계에서.
# 출처: [S60] GCM·ChaCha20-Poly1305·HKDF·HMAC · [S61] Shamir 1979 · [S62] 블라인드 인덱스 · [S63] X25519(RFC 7748)·HPKE(RFC 9180) 꼴
#       · 해시 사슬 장부(Haber & Stornetta 1991, 블록체인의 시간 도장 사슬) — 출처.md
"""금고 — 예외(판정예외 계층)를 key(상속 경로 지문) → 공개열쇠 이중 잠금·조각 value 로 넣고, 사람(관리인 증표 k 개)만 연다"""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import traceback
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

import 틀
from 틀.결과 import 판정예외

# 색인 표 이름 (보안.저장소 허용 목록에도 있다)
색인표 = "예외금고"
장부표 = "금고장부"
여기 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ═══ 금고가 거부하는 경우 — 판정예외의 자식 (try/except 상속 구조 그대로) ═══
class 금고거부(판정예외):
    상태코드 = 403
    판정 = "거부"


class 증표부족(금고거부):        # 관리인 증표가 k 개보다 적거나, 틀린 증표가 섞임
    pass


class 봉인불일치(금고거부):      # 패턴 코드가 봉인 때와 다름 (재봉인 명령으로만 넘어감)
    상태코드 = 409


class 열람거부(금고거부):        # 요청자·역할·사유가 없음, 또는 금고가 잠김 상태
    pass


class 배치거부(금고거부):        # 운영 모드에서 열쇠·조각·색인이 한 저장 장치에 몰려 있음
    상태코드 = 500


class 기록손상(금고거부):        # 조각 모자람·도장 불일치·두 겹 잠금이 안 풀림·갈래 지문 불일치
    상태코드 = 409


class 사슬끊김(금고거부):        # 장부 블록 사슬이 끊기거나 지워짐
    상태코드 = 409


# 옛 이름 (다른 모듈·시험이 쓰던 것)
금고오류 = 금고거부



# ═══ GF(256) 와 샤미르 나눔 ═══
# GF(256): 바이트(0~255)끼리의 곱셈·나눗셈이 되는 수 체계 (AES 와 같은 다항식 x⁸ + x⁴ + x³ + x + 1)
_지수 = [0] * 512
_로그 = [0] * 256
_x = 1
for _i in range(255):
    _지수[_i] = _x
    _로그[_x] = _i
    # 생성원 3 을 곱한다: x·3 = x·2 ⊕ x
    _x2 = (_x << 1) ^ (0x11B if _x & 0x80 else 0)
    _x = _x2 ^ _x
for _i in range(255, 512):
    _지수[_i] = _지수[_i - 255]


# 곱(a, b): GF(256) 곱셈
def 곱(a, b):
    return 0 if a == 0 or b == 0 else _지수[_로그[a] + _로그[b]]


# 역(a): GF(256) 곱셈 역원 (a ≠ 0)
def 역(a):
    if a == 0:
        raise ZeroDivisionError("GF(256) 에서 0 의 역은 없음")
    return _지수[255 - _로그[a]]


# _곱표: 상수 c 를 곱하는 256 칸 표 (bytes.translate 로 한 번에 — 바이트마다 파이썬 반복을 돌지 않게)
_곱표들 = {}


def _곱표(c):
    t = _곱표들.get(c)
    if t is None:
        t = _곱표들[c] = bytes(곱(c, b) for b in range(256))
    return t


# _xor(a, b): 같은 길이 바이트열의 XOR (GF(256) 의 덧셈)
def _xor(a, b):
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")


# 나누기(비밀, k, n): 비밀 바이트열을 n 조각으로 — 아무 k 조각이면 되살아나고, k−1 조각으로는 아무것도 모른다
#   바이트마다 f(x) = s + a₁x + … + a_{k−1}x^{k−1} (a 는 무작위), 조각 i = f(i) (i = 1..n)
def 나누기(비밀, k, n):
    if not (1 <= k <= n <= 255):
        raise ValueError("1 ≤ k ≤ n ≤ 255 이어야 함")
    계수들 = [os.urandom(len(비밀)) for _ in range(k - 1)]
    조각들 = []
    for x in range(1, n + 1):
        # 호너법: ((a_{k−1}·x + a_{k−2})·x + …)·x + s
        y = bytes(len(비밀))
        for a in reversed(계수들):
            y = _xor(y, a).translate(_곱표(x))
        조각들.append((x, _xor(y, 비밀)))
    return 조각들


# 합치기(조각들): (x, y) 조각 k 개로 f(0) = 비밀 — 라그랑주 보간 (GF(256))
def 합치기(조각들):
    xs = [x for x, _ in 조각들]
    if len(set(xs)) != len(xs) or 0 in xs:
        raise ValueError("조각 번호가 겹치거나 0 임")
    길이 = len(조각들[0][1])
    s = bytes(길이)
    for i, (xi, yi) in enumerate(조각들):
        # L_i(0) = Π_{m≠i} x_m / (x_m − x_i)   (GF(256) 에서 뺄셈 = XOR)
        c = 1
        for m, xm in enumerate(xs):
            if m != i:
                c = 곱(c, 곱(xm, 역(xm ^ xi)))
        s = _xor(s, yi.translate(_곱표(c)))
    return s




# ═══ 작은 도구 ═══
def _글로(값):
    """JSON 으로 못 바꾸는 것은 repr 글자로 (금고 안은 사람이 읽는 기록)"""
    return json.dumps(값, ensure_ascii=False, allow_nan=False, default=repr, sort_keys=True)


def _뽑기(재료, 용도, 소금=b""):
    """HKDF-SHA256 으로 32 바이트 열쇠"""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=소금 or None, info=용도).derive(재료)


def _맥(열쇠, *조각):
    h = hmac.new(열쇠, digestmod=hashlib.sha256)
    for c in 조각:
        h.update(c if isinstance(c, bytes) else str(c).encode())
        h.update(b"\x00")
    return h.hexdigest()


# ═══ 패턴 봉인 측정 (템플릿 메서드가 강제) ═══
def 패턴측정(폴더=None):
    """디자인 패턴 27 개 소스의 지문을 이름 순으로 엮은 SHA-256 — 패턴 코드가 한 글자라도 바뀌면 달라진다"""
    폴더 = 폴더 or os.path.join(여기, "패턴들")
    h = hashlib.sha256()
    이름들 = sorted(f for f in os.listdir(폴더) if f.endswith(".py") and f != "__init__.py")
    for f in 이름들:
        with open(os.path.join(폴더, f), "rb") as fp:
            h.update(f.encode() + b"\x00" + hashlib.sha256(fp.read()).digest())
    return h.hexdigest(), len(이름들)


# ═══ 관리인 증표 (복호화 열쇠 S 를 사람에게 나눈 조각) ═══
def _증표글(묶음id, x, y):
    몸 = f"{묶음id}-{x}-{y.hex()}"
    return f"판정틀S-{몸}-{zlib.crc32(몸.encode()):08x}"


def _증표지문(묶음id, x, y):
    """증표 하나의 지문 — 열쇠 파일에 적어 두어 S 없이도 증표가 진짜인지 하나씩 확인 (증표 바이트는 32 바이트 난수라 지문에서 되짚을 수 없음)"""
    return hashlib.sha256(f"증표|{묶음id}|{x}|".encode() + y).hexdigest()


def _증표읽기(글):
    """증표 글 → (묶음 ID, x, y). 오타는 CRC 로 잡는다"""
    try:
        머리, 묶음id, x, y, crc = 글.strip().split("-")
        if 머리 != "판정틀S" or f"{zlib.crc32(f'{묶음id}-{x}-{y}'.encode()):08x}" != crc:
            raise ValueError
        return 묶음id, int(x), bytes.fromhex(y)
    except ValueError:
        raise 증표부족("증표", "증표 글이 깨졌거나 판정틀 증표가 아님") from None


# ═══ 잠금겹 (데코레이터) — 공개열쇠로 잠그고 비밀열쇠로 푼다 ═══
class 잠금겹:
    """X25519 로 그때그때 열쇠를 만들어(일회용 열쇠쌍) AEAD 로 잠그는 한 겹. 안쪽 겹을 감싼다."""
    이름 = "?"
    AEAD = None

    def __init__(self, 공개, 안쪽=None):
        self.공개, self.안쪽 = 공개, 안쪽

    def 잠그기(self, 평문, key):
        안 = self.안쪽.잠그기(평문, key) if self.안쪽 else 평문
        self.안쪽결과 = 안                                    # 감싼 안쪽 겹 (서명이 AES 겹을 대조하는 데 쓴다)
        일회 = X25519PrivateKey.generate()
        나눔 = 일회.exchange(self.공개)
        일회공개 = 일회.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        k = _뽑기(나눔, f"금고{self.이름}|".encode() + key.encode(), 일회공개)
        n = os.urandom(12)
        return 일회공개 + n + self.AEAD(k).encrypt(n, 안, key.encode())

    @classmethod
    def 풀기(cls, 덩어리, key, 비밀):
        일회공개, n, c = 덩어리[:32], 덩어리[32:44], 덩어리[44:]
        나눔 = 비밀.exchange(X25519PublicKey.from_public_bytes(일회공개))
        k = _뽑기(나눔, f"금고{cls.이름}|".encode() + key.encode(), 일회공개)
        return cls.AEAD(k).decrypt(n, c, key.encode())


class AES겹(잠금겹):
    이름, AEAD = "A", AESGCM


class ChaCha겹(잠금겹):
    이름, AEAD = "B", ChaCha20Poly1305


class 주봉함(잠금겹):
    """시대 열쇠(매시간 바뀌는 A·B 비밀열쇠)를 주열쇠 공개키로 봉한다 — 서버는 사람 없이 봉하기만, 여는 건 S 로 푼 주열쇠"""
    이름, AEAD = "주", AESGCM


# ═══ RSA-SHA256 서명 (시대마다 새 RSA 열쇠 — 서버가 AES 겹을 서명, 열 때 대조) ═══
from cryptography.hazmat.primitives.asymmetric import padding, rsa  # noqa: E402
from cryptography.exceptions import InvalidSignature  # noqa: E402

_PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH)


def _서명(rsa비밀pem, 자료):
    k = serialization.load_pem_private_key(rsa비밀pem.encode(), None)
    return k.sign(자료, _PSS, hashes.SHA256()).hex()


def _서명확인(rsa공개pem, 자료, 서명hex):
    try:
        serialization.load_pem_public_key(rsa공개pem.encode()).verify(bytes.fromhex(서명hex), 자료, _PSS, hashes.SHA256())
        return True
    except (InvalidSignature, ValueError):
        return False


def _새RSA():
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    비밀 = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    공개 = k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return 비밀, 공개


# ═══ 조각저장소 (어댑터) ═══
class 조각저장소:
    """SQLite 파일 하나를 '조각 넣기·읽기·지우기 + 장부 머리 적기' 모양으로. 다른 저장소는 같은 메서드로 갈아 끼운다."""

    def __init__(self, 경로):
        self.경로 = 경로
        d = os.path.dirname(os.path.abspath(경로))
        os.makedirs(d, mode=0o700, exist_ok=True)
        os.chmod(d, 0o700)
        if not os.path.exists(경로):
            os.close(os.open(경로, os.O_WRONLY | os.O_CREAT, 0o600))
        os.chmod(경로, 0o600)
        with self._열기() as db:
            db.execute("CREATE TABLE IF NOT EXISTS 조각 (key TEXT PRIMARY KEY, x INTEGER NOT NULL, 조각 BLOB NOT NULL, 꼬리표 TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS 머리 (칸 INTEGER PRIMARY KEY CHECK (칸 = 1), 번호 INTEGER, 지문 TEXT)")

    def _열기(self):
        return _연결(self.경로)

    def 넣기(self, key, x, y, 꼬리):
        with self._열기() as db:
            db.execute("INSERT OR REPLACE INTO 조각 VALUES (?, ?, ?, ?)", (key, x, y, 꼬리))

    def 읽기(self, key):
        try:
            with self._열기() as db:
                행 = db.execute("SELECT x, 조각, 꼬리표 FROM 조각 WHERE key = ?", (key,)).fetchone()
        except sqlite3.Error:
            return None
        return None if 행 is None else (행[0], bytes(행[1]), 행[2])

    def 지우기(self, key):
        with self._열기() as db:
            db.execute("DELETE FROM 조각 WHERE key = ?", (key,))

    def 머리적기(self, 번호, 지문):
        with self._열기() as db:
            db.execute("INSERT OR REPLACE INTO 머리 VALUES (1, ?, ?)", (번호, 지문))

    def 머리(self):
        try:
            with self._열기() as db:
                행 = db.execute("SELECT 번호, 지문 FROM 머리 WHERE 칸 = 1").fetchone()
        except sqlite3.Error:
            return None
        return 행

    def 내용지문(self):
        """조각 행들(key·x·조각·꼬리표)의 논리 내용 해시 — SQLite 파일 바이트가 읽기로 바뀌어도 안정적.
        이름만 같고 안을 바꾸는 변조를 지킴이가 보게 한다 (파일 해시는 SQLite 가 읽기만 해도 바뀌어 못 씀)."""
        h = hashlib.sha256()
        try:
            with self._열기() as db:
                for key, x, y, 꼬리 in db.execute("SELECT key, x, 조각, 꼬리표 FROM 조각 ORDER BY key"):
                    h.update(key.encode()); h.update(b"\x00")
                    h.update(bytes([x])); h.update(bytes(y)); h.update(꼬리.encode()); h.update(b"\x00")
        except sqlite3.Error:
            return ""
        return h.hexdigest()


# ═══ 열쇠보관 (전략) ═══
class 열쇠보관:
    """공개열쇠 A·B(서버가 넣기에 씀), S 로 감싼 비밀열쇠 A·B(사람이 열 때만 풀림), 열쇠 C(지문·도장·장부 — 서버)를 둔다.
    전략: 파일 (경로가 있으면, 0600) / 메모리 (시험). 비밀열쇠는 '열쇠 ID → 봉인 측정 → 감싼 바이트' 로 모두 보관 (교체·재봉인해도 옛 기록이 열림)."""

    def __init__(self, 경로=None):
        self.경로 = 경로
        self.자료 = None
        if 경로 and os.path.exists(경로):
            self.자료 = self._읽기()

    def 있는가(self):
        return self.자료 is not None

    def _읽기(self):
        if os.name == "posix":
            st = os.stat(self.경로)
            if st.st_uid != os.geteuid() or st.st_mode & 0o077:
                raise 열람거부("열쇠파일", f"{self.경로} 는 0600·내 소유여야 함")
        with open(self.경로) as f:
            return json.load(f)

    def 쓰기(self):
        if self.경로 is None:
            return
        임시 = f"{self.경로}.{os.getpid()}.새"
        fd = os.open(임시, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            os.write(fd, json.dumps(self.자료).encode())
        finally:
            os.close(fd)
        os.replace(임시, self.경로)

    # 메멘토: 떠 두기·되돌리기
    def 떠두기(self):
        return json.loads(json.dumps(self.자료))

    def 되돌리기(self, 떠둔):
        self.자료 = 떠둔
        self.쓰기()


# ═══ 증인 (방화벽: 서비스 밖의 공동 서명자 — 열쇠 C 를 가진 서버 장악자도 장부를 위조 못 하게) ═══
# 왜: 장부·서명 목록·도장은 전부 열쇠 C 로 지킨다. C 는 넣기 때문에 서비스 서버에 있어야 하므로, 서버를 통째로
#   가진 공격자는 C 로 이 무결성을 전부 다시 만들 수 있다 (기밀은 S 라 안전하지만, 무결성은 아니다).
# 어떻게: 장부 블록마다 '증인' 이 자기 Ed25519 비밀열쇠로 한 번 더 서명한다. 비밀열쇠는 서비스가 아닌 다른
#   계정·기계(입구 호스트)에만 있고, 서비스엔 공개키만 둔다. 증인은 자기만의 append-only 머리 기록(번호↑)을 들고
#   있어, 블록을 지우거나(되돌림) 가짜 블록을 끼우는 것(위조)이 둘 다 드러난다. → C 만으로는 장부를 못 고친다.
#   (남는 것: 증인 호스트까지 함께 장악 — 그건 방화벽 배치로 떼어 놓는 영역. README「배치 방화벽」)
class 증인:
    """장부 블록의 공동 서명자. 비밀열쇠·머리 로그는 증인 호스트에만, 서비스엔 공개키만.
    서명 대상 = f'{번호}|{앞}|{sha256(글)}'. 머리 로그는 번호가 꼭 올라가야 추가된다 (되돌림·중복 거부)."""

    def __init__(self, 키경로, 머리경로):
        self.키경로, self.머리경로 = 키경로, 머리경로
        if 키경로 and os.path.exists(키경로):
            if os.name == "posix":
                st = os.stat(키경로)
                if st.st_uid != os.geteuid() or st.st_mode & 0o077:
                    raise 열람거부("증인", f"{키경로} 는 0600·내 소유여야 함")
            with open(키경로) as f:
                self._k = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(json.load(f)["증인비밀"]))
        else:
            self._k = Ed25519PrivateKey.generate()
            if 키경로:
                fd = os.open(키경로, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                try:
                    os.write(fd, json.dumps({"증인비밀": _raw(self._k).hex()}).encode())
                finally:
                    os.close(fd)

    def 공개(self):
        return self._k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

    @staticmethod
    def _대상(번호, 앞, 글):
        return f"{번호}|{앞}|{hashlib.sha256(글.encode()).hexdigest()}".encode()

    def 서명(self, 번호, 앞, 글):
        끝 = self.머리()
        if 끝 is not None and 번호 <= 끝[0]:
            raise 사슬끊김("증인", f"증인 머리({끝[0]})보다 뒤거나 같은 번호({번호}) 는 서명 안 함 (되돌림·중복)")
        sig = self._k.sign(self._대상(번호, 앞, 글)).hex()
        if self.머리경로:                                        # append-only 머리 로그 (번호↑)
            fd = os.open(self.머리경로, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, f"{번호} {sig}\n".encode())
            finally:
                os.close(fd)
        else:
            self._메모리머리 = (번호, sig)
        return sig

    def 머리(self):
        if self.머리경로:
            try:
                with open(self.머리경로) as f:
                    줄 = [l for l in f.read().splitlines() if l.strip()]
            except OSError:
                return None
            if not 줄:
                return None
            번호, sig = 줄[-1].split()
            return (int(번호), sig)
        return getattr(self, "_메모리머리", None)

    @staticmethod
    def 확인(공개hex, 번호, 앞, 글, sig):
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(공개hex)).verify(bytes.fromhex(sig), 증인._대상(번호, 앞, 글))
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False


# ═══ 장부 (옵저버의 구독자 — 블록 사슬) ═══
class 장부:
    """블록 = (번호, 앞 블록 지문, 내용, 지문). 지문 = HMAC(장부 열쇠, 번호‖앞 지문‖내용) — 열쇠 C 에서 뽑은 열쇠라
    열쇠 없이는 지운 자리를 메운 새 사슬을 못 만든다. 마지막 블록(머리)은 조각 저장소마다 따로 적어, 꼬리를 잘라 내도 드러난다."""

    def __init__(self, 색인경로, 열쇠, 저장소들, 증인=None, 증인공개=None):
        self.색인경로, self.열쇠, self.저장소들 = 색인경로, 열쇠, 저장소들
        self.증인, self.증인공개 = 증인, 증인공개                   # 증인: 서명자(입구 호스트) / 증인공개: 검증용(서비스)
        with _연결(색인경로) as db:
            db.execute(f"CREATE TABLE IF NOT EXISTS {장부표} (번호 INTEGER PRIMARY KEY, 앞 TEXT NOT NULL, 내용 TEXT NOT NULL, 지문 TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS 증인서명 (번호 INTEGER PRIMARY KEY, 서명 TEXT NOT NULL)")

    def 사건(self, 내용):
        """옵저버 칸: 금고 사건 하나 → 블록 하나"""
        with _연결(self.색인경로) as db:
            마지막 = db.execute(f"SELECT 번호, 지문 FROM {장부표} ORDER BY 번호 DESC LIMIT 1").fetchone()
            번호, 앞 = (마지막[0] + 1, 마지막[1]) if 마지막 else (1, "0" * 64)
            글 = _글로(dict(내용, 시각=time.time()))
            지문 = _맥(self.열쇠, 번호, 앞, 글)
            db.execute(f"INSERT INTO {장부표} VALUES (?, ?, ?, ?)", (번호, 앞, 글, 지문))
            if self.증인 is not None:                             # 방화벽: 증인(다른 호스트)이 공동 서명
                db.execute("INSERT INTO 증인서명 VALUES (?, ?)", (번호, self.증인.서명(번호, 앞, 글)))
        for s in self.저장소들:
            try:
                s.머리적기(번호, 지문)
            except sqlite3.Error:
                pass
        return 번호

    def 블록들(self):
        with _연결(self.색인경로) as db:
            return db.execute(f"SELECT 번호, 앞, 내용, 지문 FROM {장부표} ORDER BY 번호").fetchall()

    def 점검(self):
        """(사슬 온전한가, 문제 목록)"""
        문제, 앞지문, 기대번호 = [], "0" * 64, 1
        블록 = self.블록들()
        증서 = {}
        if self.증인공개:
            with _연결(self.색인경로) as db:
                증서 = dict(db.execute("SELECT 번호, 서명 FROM 증인서명"))
        for 번호, 앞, 글, 지문 in 블록:
            if 번호 != 기대번호:
                문제.append(f"블록 {기대번호}~{번호 - 1} 사라짐")
            if 앞 != 앞지문:
                문제.append(f"블록 {번호}: 앞 지문이 사슬과 다름")
            if not hmac.compare_digest(지문, _맥(self.열쇠, 번호, 앞, 글)):
                문제.append(f"블록 {번호}: 지문 불일치 (내용이 바뀜)")
            if self.증인공개 and not 증인.확인(self.증인공개, 번호, 앞, 글, 증서.get(번호, "")):
                문제.append(f"블록 {번호}: 증인 서명 없음·불일치 (C 만으로 위조한 블록)")
            앞지문, 기대번호 = 지문, 번호 + 1
        마지막 = 블록[-1][0] if 블록 else 0
        if self.증인공개 and self.증인 is not None:                 # 증인의 독립 머리 ≥ 장부 머리 (되돌림·꼬리 자르기)
            증머리 = self.증인.머리()
            if 증머리 is not None and 증머리[0] > 마지막:
                문제.append(f"증인 머리({증머리[0]})가 장부({마지막})보다 앞 — 블록이 지워짐(되돌림)")
        for s in self.저장소들:
            h = s.머리()
            if h is not None and h[0] is not None and h[0] > 마지막:
                문제.append(f"꼬리 잘림: 조각 저장소의 머리는 블록 {h[0]}, 장부는 {마지막} 까지")
                break
            if h is not None and h[0] == 마지막 and 블록 and h[1] != 블록[-1][3]:
                문제.append("머리 지문이 장부 마지막 블록과 다름")
                break
        return not 문제, 문제


# ═══ 금고상태 (상태 패턴) ═══
class 금고상태:
    """정상 → (열기 실패가 창 안에 한도만큼, 또는 무인 관리자의 경보) → 잠김. 잠김에서는 열기 대신 '풀기'(관리인 증표 k 개)만 된다.
    잠김과 크레딧 세대는 색인 DB 의 금고설정 표에 남는다 (프로세스를 다시 켜도, 다른 프로세스에서도 같은 상태)."""

    def __init__(self, 색인경로, 한도=5, 창=600.0, 설정열쇠=None):
        self.색인경로, self.한도, self.창, self.실패 = 색인경로, 한도, 창, []
        self._설정열쇠 = 설정열쇠                                # HKDF(C,"설정") — 잠김·크레딧세대를 서명 (C 없는 공격자의 색인 DB 위조 차단)
        with _연결(색인경로) as db:
            db.execute("CREATE TABLE IF NOT EXISTS 금고설정 (이름 TEXT PRIMARY KEY, 값 TEXT NOT NULL)")
        if 설정열쇠 is not None and self._값("설정", None) is None:   # 서명본을 미리 써 둔다 (옛 개별 값 거둬들임)
            self._설정쓰기(bool(self._값("잠김", False)), int(self._값("크레딧세대", 0)))

    def _값(self, 이름, 기본):
        with _연결(self.색인경로) as db:
            행 = db.execute("SELECT 값 FROM 금고설정 WHERE 이름 = ?", (이름,)).fetchone()
        return json.loads(행[0]) if 행 else 기본

    def _쓰기(self, 이름, 값):
        with _연결(self.색인경로) as db:
            db.execute("INSERT OR REPLACE INTO 금고설정 VALUES (?, ?)", (이름, json.dumps(값)))

    # 잠김·크레딧세대는 한 덩이로 묶어 HMAC(설정열쇠) 서명해 둔다. 서명이 없거나 틀리면 fail-closed:
    #   잠김은 True 로(사람이 '풀기' 해야), 세대는 '서명 없음' 표시로 올려 모든 크레딧을 무효화한다.
    def _설정읽기(self):
        d = self._값("설정", None)
        if d is None:
            # 옛 판 호환: 서명 없는 개별 값이 있으면 한 번 거둬들여 서명본으로
            옛잠김, 옛세대 = bool(self._값("잠김", False)), int(self._값("크레딧세대", 0))
            if self._설정열쇠 is not None:
                self._설정쓰기(옛잠김, 옛세대)
            return 옛잠김, 옛세대
        if self._설정열쇠 is not None and not hmac.compare_digest(
                d.get("서명", ""), _맥(self._설정열쇠, "잠김", int(d["잠김"]), "세대", d["세대"])):
            return True, int(d["세대"]) + 1                      # 위조 → 잠김·세대 올림 (fail-closed)
        return bool(d["잠김"]), int(d["세대"])

    def _설정쓰기(self, 잠김, 세대):
        d = {"잠김": bool(잠김), "세대": int(세대)}
        if self._설정열쇠 is not None:
            d["서명"] = _맥(self._설정열쇠, "잠김", int(잠김), "세대", 세대)
        self._쓰기("설정", d)

    @property
    def 잠김(self):
        return self._설정읽기()[0]

    @잠김.setter
    def 잠김(self, v):
        self._설정쓰기(bool(v), self._설정읽기()[1])

    @property
    def 세대(self):
        return self._설정읽기()[1]

    def 크레딧취소(self):
        잠, 세 = self._설정읽기()
        self._설정쓰기(잠, 세 + 1)

    def 설정온전(self):
        """서명이 맞는가 (지킴이가 본다). 설정열쇠가 없으면(시험) 늘 참."""
        if self._설정열쇠 is None:
            return True
        d = self._값("설정", None)
        return d is not None and hmac.compare_digest(
            d.get("서명", ""), _맥(self._설정열쇠, "잠김", int(d["잠김"]), "세대", d["세대"]))

    def 실패기록(self):
        지금 = time.time()
        self.실패 = [t for t in self.실패 if 지금 - t < self.창] + [지금]
        if len(self.실패) >= self.한도:
            self.잠김 = True
        return self.잠김

    def 풀기(self):
        self.잠김, self.실패 = False, []


# ═══ 토큰 버킷 (넣기 속도 — 갈래마다) ═══
class _버킷:
    def __init__(self, 용량, 초당):
        self.용량, self.초당, self.칸 = 용량, 초당, {}

    def 꺼내기(self, 이름):
        지금 = time.monotonic()
        양, 때 = self.칸.get(이름, (self.용량, 지금))
        양 = min(self.용량, 양 + (지금 - 때) * self.초당)
        if 양 < 1.0:
            self.칸[이름] = (양, 지금)
            return False
        self.칸[이름] = (양 - 1.0, 지금)
        return True


# ═══ 검문 사슬 (책임 연쇄) ═══
class 검문:
    """고리 하나: 통과면 None, 막으면 금고거부 예외를 던진다. 다음 고리로 넘긴다."""
    다음 = None

    def 이어(self, 다음):
        self.다음 = 다음
        return 다음

    def 검사(self, 일):
        self._검사(일)
        if self.다음:
            self.다음.검사(일)

    def _검사(self, 일):
        raise NotImplementedError


class 크기검문(검문):
    def __init__(self, 최대):
        self.최대 = 최대

    def _검사(self, 일):
        if len(일["평문"]) > self.최대:
            일["평문"] = 일["평문"][: self.최대]              # 자르고 표시 (거부하면 사건이 사라지므로)
            일["잘림"] = True


class 속도검문(검문):
    def __init__(self, 버킷):
        self.버킷 = 버킷

    def _검사(self, 일):
        if not self.버킷.꺼내기(일["갈래"]):
            일["묶음"] = True                                  # 이 갈래는 폭주 — 새 기록 대신 장부에 세기만


class 상태검문(검문):
    def __init__(self, 상태):
        self.상태 = 상태

    def _검사(self, 일):
        if self.상태.잠김 and 일.get("동작") != "풀기":
            raise 열람거부("상태", "금고가 잠김 — 관리인 증표로 '풀기' 를 먼저")


class 요청자검문(검문):
    def _검사(self, 일):
        누구 = 일.get("요청자") or {}
        if not 누구.get("이름") or 누구.get("역할") not in ("관리자", "안전담당"):
            raise 열람거부("요청자", "요청자 이름과 역할(관리자·안전담당)이 있어야 함")


class 사유검문(검문):
    def _검사(self, 일):
        if len((일.get("사유") or "").strip()) < 2:
            raise 열람거부("사유", "열람 사유를 적어야 함 (2 글자 이상)")


class 크레딧검문(검문):
    """무인 관리자가 '통과' 일 때 준 시간 크레딧이 있어야 (만료·취소·위조면 거부). 풀기는 예외 — 잠김을 사람이 푸는 길."""

    def __init__(self, 금고_):
        self.g = 금고_

    def _검사(self, 일):
        if 일.get("동작") == "풀기":
            return
        남은 = 시간크레딧.확인(self.g, 일.get("크레딧"))
        if 남은 is None:
            raise 열람거부("크레딧", "무인 관리자의 시간 크레딧이 없거나 만료·취소됨 — 지킴이 점검을 통과해야 함")
        일["크레딧남은초"] = 남은


class 증표검문(검문):
    """증표 수만큼 권한: 낸 증표 중 '진짜이고 서로 다른' 것의 수가 그 동작의 필요 수 이상이어야"""

    def __init__(self, 관리):
        self.관리 = 관리

    def _검사(self, 일):
        필요 = self.관리.권한표()[일["동작"]]
        if 일["동작"] == "열기" and self.관리.g.보관.자료.get("단계"):
            필요 = 1                                           # 열기는 가진 만큼 (단계별 부분 열기)
        진짜 = self.관리.진짜증표(일.get("증표") or ())
        일["진짜증표"] = 진짜
        if len(진짜) < 필요:
            raise 증표부족("증표", f"'{일['동작']}' 에는 진짜 관리인 증표 {필요} 개가 필요함 (확인된 것 {len(진짜)})")


# ═══ 증표 수 권한표 (기본) — 동작 → 필요한 진짜 증표 수. k 는 금고만들기의 증표 k ═══
def 기본권한표(k, n):
    표 = {"보기": 1, "풀기": min(2, k), "열기": k, "잊기": k, "재봉인": k, "교체": min(k + 1, n)}
    return 표


S필요 = frozenset({"열기", "재봉인"})
# value 단계: 그 단계에서 열리는 칸들 (k 단계는 나머지 전부). 할당 안 된 칸 → 세션만료
단계칸 = {1: ("종류", "경로", "상태코드"), 2: ("종류", "경로", "상태코드", "본문")}
세션만료 = "세션만료"


def _조각나눔(y):
    """증표 하나의 조각 바이트 → (S 조각, S2 조각, S1 조각). 옛 32 바이트 증표는 S 조각만"""
    return y[:32], y[32:64] or None, y[64:96] or None


def _단계감싸기(St, 측정, t, 날):
    kek = _뽑기(St, f"KEK|단계{t}".encode(), bytes.fromhex(측정))
    n = os.urandom(12)
    return {"n": n.hex(), "c": AESGCM(kek).encrypt(n, 날, f"tier{t}".encode()).hex()}


# ═══ 금고 (퍼사드 1 — 넣기만. 서비스·틀이 보는 문) ═══
class 금고:
    """색인경로: key 와 장부를 두는 DB. 조각경로들: 조각 저장소 n 곳. 열쇠파일: 공개열쇠·감싼 비밀열쇠·열쇠 C (없으면 금고만들기로).
    운영=True 면 배치 검사(열쇠·조각·색인이 한 저장 장치에 몰렸는가)를 통과해야 켜진다."""

    최대평문 = 256 * 1024

    def __init__(self, 색인경로, 조각경로들, 열쇠파일=None, k=2, 운영=False, 보관=None, 패턴폴더=None, 넣기속도=(30, 5.0),
                 시대길이=3600.0, 증인키=None, 증인머리=None):
        self.색인경로 = 색인경로
        self.저장소들 = [조각저장소(p) for p in 조각경로들]
        self.조각경로들 = list(조각경로들)
        self.n, self.k = len(self.저장소들), k
        if not (1 <= k <= self.n):
            raise ValueError("1 ≤ k ≤ 조각 수")
        self.보관 = 보관 or 열쇠보관(열쇠파일)
        if not self.보관.있는가():
            raise 열람거부("열쇠", "열쇠 파일이 없음 — 금고만들기() 로 먼저 만들고 관리인 증표를 나눠 줄 것")
        self.패턴폴더 = 패턴폴더
        자 = self.보관.자료
        self._C = bytes.fromhex(자["C"])
        self._장부열쇠 = _뽑기(self._C, "장부".encode())
        self._도장열쇠 = _뽑기(self._C, "조각도장".encode())
        self._지문열쇠 = _뽑기(self._C, "갈래지문".encode())
        # 증인(방화벽): 증인 비밀열쇠가 있으면(입구 호스트) 공동 서명자로, 없으면 열쇠 파일의 공개키로 검증만 (서비스 호스트)
        증 = None
        증인공개 = 자.get("증인공개")
        if 증인키 is not None or 증인공개 is not None:
            증 = 증인(증인키, 증인머리) if 증인키 else None       # 증인 클래스가 없으면 비밀열쇠를 새로 만든다(입구 호스트)
            if 증 is not None and 증인공개 and 증.공개() != 증인공개:
                raise 열람거부("증인", "증인 비밀열쇠가 열쇠 파일의 증인공개와 다름")
            if 증 is not None and not 증인공개:                    # 처음: 공개키를 열쇠 파일에 적는다
                자["증인공개"] = 증인공개 = 증.공개()
                self.보관.쓰기()
        self.장부 = 장부(색인경로, self._장부열쇠, self.저장소들, 증인=증, 증인공개=증인공개)
        self.구독자 = [self.장부]                              # 옵저버
        self._자물쇠 = threading.Lock()
        self.상태 = 금고상태(색인경로, 설정열쇠=_뽑기(self._C, "설정".encode()))
        self.시대길이 = 시대길이                                 # 열쇠를 시간 단위로 바꾼다 (기본 1 시간)
        self._넣기검문 = 크기검문(self.최대평문)
        self._넣기검문.이어(속도검문(_버킷(*넣기속도)))
        self._마지막 = {}
        with _연결(색인경로) as db:
            db.execute(f"CREATE TABLE IF NOT EXISTS {색인표} (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self.지킴이 = None                                       # 무인관리자가 붙으면 열기 직전 재점검에 쓴다
        if self.상태._값("목록", None) is None:
            self.목록갱신()
        if 운영:
            문제 = self.배치검사()
            if 문제:
                raise 배치거부("배치", " / ".join(문제))

    # ── 배치 검사 ──
    def 배치검사(self):
        """열쇠 파일·조각 저장소·색인이 같은 저장 장치(st_dev)·같은 폴더에 몰려 있으면 문제로 (서버 하나가 털리면 다 털림)"""
        곳 = {"색인": self.색인경로}
        곳.update({f"조각{i + 1}": p for i, p in enumerate(self.조각경로들)})
        if self.보관.경로:
            곳["열쇠"] = self.보관.경로
        장치 = {}
        for 이름, p in 곳.items():
            d = os.path.dirname(os.path.abspath(p))
            장치.setdefault(os.stat(d).st_dev, []).append(이름)
        문제 = [f"한 저장 장치에 {', '.join(v)}" for v in 장치.values() if len([x for x in v if x.startswith("조각")]) >= self.k
               or ("열쇠" in v and any(x.startswith("조각") for x in v))]
        return 문제

    # ── 지문 ──
    def 지문(self, 경로):
        단계 = 경로.split(".")
        return ".".join(hmac.new(self._지문열쇠, ".".join(단계[: i + 1]).encode(), hashlib.sha256).hexdigest()[:12]
                        for i in range(len(단계)))

    def 경로풀기(self, key, 후보경로들):
        앞 = key.rsplit(":", 1)[0]
        return next((p for p in 후보경로들 if hmac.compare_digest(self.지문(p), 앞)), None)

    def 개인지문(self, 글):
        """개인정보(아이디·이메일 등) 한 덩이의 블라인드 지문 — 열쇠 C 로 HMAC. 복호화 없이 '세션의 개인정보가
        가입 때 금고에 넣은 것과 같은가' 를 대조하는 데 쓴다 (금고 열기는 증표가 필요하므로 지문으로 묶는다)."""
        return _맥(_뽑기(self._C, "개인정보".encode()), 글)

    def _알림(self, 내용):
        for 구독 in self.구독자:
            try:
                구독.사건(내용)
            except Exception:                                 # noqa: BLE001 — 구독자의 실패는 넣기와 격리
                pass

    # ── 넣기 (템플릿 메서드: 순서 고정) ──
    def 넣기(self, 예외, 맥락=None, 원인=None):
        """예외 하나 → key. ① key ② value ③④ 두 겹 잠금(공개열쇠) ⑤ 조각 ⑥ 색인·장부. 폭주하면 장부에 세기만 하고 마지막 key."""
        갈래 = self.지문(type(예외).경로())
        내용 = 예외.금고값()
        내용["맥락"] = 맥락 or {}
        if 원인 is not None:
            내용["원인"] = {"종류": type(원인).__name__, "문장": str(원인)[:2000],
                         "자리": traceback.format_exception(type(원인), 원인, 원인.__traceback__)[-6:]}
        일 = {"평문": _글로(내용).encode(), "갈래": 갈래}
        self._넣기검문.검사(일)
        if 일.get("묶음") and 갈래 in self._마지막:
            self._알림({"동작": "묶음", "갈래": 갈래})
            return self._마지막[갈래]
        key = 예외.금고키(secrets.token_hex(12), 지문=self.지문)
        with self._자물쇠:
            시대 = self.시대확인()
        자 = self.보관.자료
        대 = 자["시대"][시대]
        겹 = ChaCha겹(X25519PublicKey.from_public_bytes(bytes.fromhex(대["B"])),
                     안쪽=AES겹(X25519PublicKey.from_public_bytes(bytes.fromhex(대["A"]))))
        덩어리 = 겹.잠그기(일["평문"], key)
        # RSA-SHA256: 이 시대의 RSA 비밀열쇠로 (key ‖ AES 겹) 의 SHA-256 을 서명 — 열 때 풀어낸 AES 겹과 대조한다
        서명 = _서명(자["RSA비밀"][시대], hashlib.sha256(key.encode() + 겹.안쪽결과).digest())
        조각들 = 나누기(덩어리, self.k, self.n)
        지문들 = []
        with self._자물쇠:
            for 저장, (x, y) in zip(self.저장소들, 조각들):
                저장.넣기(key, x, y, _맥(self._도장열쇠, key, x, y.hex()))
                지문들.append(hashlib.sha256(bytes([x]) + y).hexdigest()[:32])
            색 = {"시각": time.time(), "k": self.k, "n": self.n, "시대": 시대, "서명": 서명, "조각지문": 지문들,
                 "잘림": bool(일.get("잘림"))}
            if 자.get("단계"):                                   # 단계별 부분 value — 단계 열쇠(공개)로 따로 잠금
                색["단계"] = {}
                for t, 칸들 in 단계칸.items():
                    부분 = {c: 내용[c] for c in 칸들 if c in 내용}
                    부분["칸"] = sorted(내용)
                    공개 = X25519PublicKey.from_public_bytes(bytes.fromhex(자["단계"][str(t)]["공개"]))
                    색["단계"][str(t)] = AES겹(공개).잠그기(_글로(부분).encode(), key).hex()
            with _연결(self.색인경로) as db:
                db.execute(f"INSERT OR REPLACE INTO {색인표} VALUES (?, ?)", (key, _글로(색)))
            self._마지막[갈래] = key
        self._알림({"동작": "넣기", "key": key, "조각지문": 지문들})
        self.목록갱신()
        return key

    # ── HMAC 서명 목록 (지킴이의 오탐 방지: 금고 자신의 정당한 변화를 알아보게) ──
    def _목록만들기(self):
        """지금 상태의 목록: 열쇠 파일 해시 · 조각 저장소마다 파일 이름들(일시 파일 빼고) · 장부 머리 번호"""
        열쇠해시 = ""
        if self.보관.경로 and os.path.exists(self.보관.경로):
            with open(self.보관.경로, "rb") as f:
                열쇠해시 = hashlib.sha256(f.read()).hexdigest()
        조각들, 조각해시 = [], []
        for p, 저장 in zip(self.조각경로들, self.저장소들):
            d = os.path.dirname(os.path.abspath(p))
            조각들.append(sorted(e.name for e in os.scandir(d) if not e.name.endswith(무인관리자.일시꼬리)))
            조각해시.append(저장.내용지문())                      # 행의 논리 내용 (이름만 같고 안을 바꾸는 변조 탐지)
        블록 = self.장부.블록들()
        return {"열쇠": 열쇠해시, "조각": 조각들, "조각해시": 조각해시, "장부머리": 블록[-1][0] if 블록 else 0}

    def 목록갱신(self):
        """금고가 스스로 바꾼 뒤 부른다 — 목록과 그 HMAC 서명(열쇠 C 에서 뽑은 열쇠: 금고만 만들 수 있음)을 금고설정에"""
        목록 = self._목록만들기()
        self.상태._쓰기("목록", {"목록": 목록, "서명": _맥(_뽑기(self._C, "목록".encode()), _글로(목록))})

    def 목록확인(self):
        """(서명이 맞는가, 서명된 목록) — 서명이 틀리면 누가 목록을 바꾼 것"""
        d = self.상태._값("목록", None)
        if d is None:
            return False, None
        return hmac.compare_digest(d["서명"], _맥(_뽑기(self._C, "목록".encode()), _글로(d["목록"]))), d["목록"]

    # ── 시간 단위 열쇠 갱신 ──
    def 시대확인(self, 지금=None):
        """지금 시대가 시대길이를 넘었으면 새 시대: 새 X25519 A·B (비밀은 주열쇠 공개키로 봉함) + 새 RSA-2048.
        새 시대의 공개열쇠들은 앞 시대 RSA 로 서명해 이어 붙이고(신뢰 사슬), 앞 시대 RSA 비밀열쇠는 지운다. 사람이 필요 없다."""
        자 = self.보관.자료
        지금 = time.time() if 지금 is None else 지금
        현 = 자["지금시대"]
        if 지금 - 자["시대"][현]["시작"] < self.시대길이:
            return 현
        떠둔 = self.보관.떠두기()                                  # 메멘토
        try:
            새 = _새시대(자, 지금, 앞=현)
            자["RSA비밀"].pop(현, None)
            self.보관.쓰기()
        except Exception:
            self.보관.되돌리기(떠둔)
            raise
        self.목록갱신()
        self._알림({"동작": "시대교대", "앞": 현, "새": 새,
                   "공개지문": hashlib.sha256((자["시대"][새]["A"] + 자["시대"][새]["B"] + 자["시대"][새]["RSA공개"]).encode()).hexdigest()[:32]})
        return 새

    # ── 색인·목록 ──
    def 색인(self, key):
        with _연결(self.색인경로) as db:
            행 = db.execute(f"SELECT value FROM {색인표} WHERE key = ?", (key,)).fetchone()
        return None if 행 is None else json.loads(행[0])

    def 목록(self, 경로접두=""):
        with _연결(self.색인경로) as db:
            행들 = db.execute(f"SELECT key, value FROM {색인표} ORDER BY key").fetchall()
        if not 경로접두:
            return [(k, json.loads(v)) for k, v in 행들]
        p = self.지문(경로접두)
        return [(k, json.loads(v)) for k, v in 행들 if k.rsplit(":", 1)[0] == p or k.startswith(p + ".")]

    def 점검(self):
        """(장부 사슬 온전한가, 문제들, {key: 믿을 수 있는 조각 수}) — 사람 없이 서버가 할 수 있는 무결성 점검"""
        좋은수 = {}
        for key, 색 in self.목록():
            if 색.get("잊음"):
                continue
            n = 0
            for 저장 in self.저장소들:
                r = 저장.읽기(key)
                if r and hmac.compare_digest(r[2], _맥(self._도장열쇠, key, r[0], r[1].hex())):
                    n += 1
            좋은수[key] = n
        온전, 문제 = self.장부.점검()
        # 장부에 '넣기' 가 있는데 색인에서 사라진 기록 (지운 흔적)
        색인키 = {k for k, _ in self.목록()}
        for _, _, 글, _ in self.장부.블록들():
            d = json.loads(글)
            if d.get("동작") == "넣기" and d["key"] not in 색인키:
                문제.append(f"색인에서 사라진 기록: {d['key'][-24:]}")
        return 온전 and not any("사라진" in x for x in 문제), 문제, 좋은수


# ═══ 명령 (커맨드) ═══
class 명령:
    동작 = "?"

    def __init__(self, 요청자, 사유, 증표, **인자):
        self.요청자, self.사유, self.증표, self.인자 = 요청자, 사유, list(증표 or ()), 인자

    def _묶음들(self):
        나온 = set()
        for 글 in self.증표:
            try:
                묶, x, _ = _증표읽기(글)
                나온.add(f"{묶}#{x}")
            except 증표부족:
                나온.add("깨진증표")
        return sorted(나온)

    def 기록(self):
        return {"동작": self.동작, "요청자": (self.요청자 or {}).get("이름"), "역할": (self.요청자 or {}).get("역할"),
                "사유": self.사유, "증표묶음": self._묶음들(),
                **{k: v for k, v in self.인자.items() if k in ("key", "옛측정")}}


class 열기명령(명령):
    동작 = "열기"


class 잊기명령(명령):
    동작 = "잊기"


class 재봉인명령(명령):
    동작 = "재봉인"


class 교체명령(명령):
    동작 = "교체"


class 풀기명령(명령):
    동작 = "풀기"


class 보기명령(명령):
    동작 = "보기"


# ═══ 금고관리 (퍼사드 2 — 사람만. 열기·잊기·재봉인·교체·풀기) ═══
class 금고관리:
    """모든 동작은 명령 객체 → 검문 사슬(상태 → 요청자 → 사유 → 증표) → 장부 '요청' 블록 → 실행 → 장부 '결과' 블록 (템플릿 메서드)"""

    def __init__(self, 금고_):
        self.g = 금고_
        사슬 = 상태검문(금고_.상태)
        사슬.이어(크레딧검문(금고_)).이어(요청자검문()).이어(사유검문()).이어(증표검문(self))
        self._검문 = 사슬

    def _증표k(self):
        return self.g.보관.자료["증표"]["k"]

    def 권한표(self):
        자 = self.g.보관.자료
        return 자.get("권한") or 기본권한표(자["증표"]["k"], 자["증표"]["n"])

    def 진짜증표(self, 증표들):
        """증표마다 지문(열쇠 파일에 적힌 SHA-256)과 맞춰 진짜인 것만 — 같은 사람(같은 x)은 한 번만. S 는 필요 없다."""
        자 = self.g.보관.자료
        지문표 = 자.get("증표지문", {})
        진짜 = {}
        for 글 in 증표들:
            try:
                묶음id, x, y = _증표읽기(글)
            except 증표부족:
                continue
            if 묶음id == 자["증표"]["묶음"] and hmac.compare_digest(지문표.get(str(x), ""), _증표지문(묶음id, x, y)):
                진짜[x] = 글
        return 진짜

    # 템플릿 메서드
    def _실행(self, 명):
        일 = {"동작": 명.동작, "요청자": 명.요청자, "사유": 명.사유, "증표": 명.증표, "크레딧": 명.인자.get("크레딧")}
        try:
            self._검문.검사(일)
        except 금고거부 as e:
            if isinstance(e, 증표부족) and self.g.상태.실패기록():   # 가짜·모자란 증표 = 추측 → 실패로 셈 (쌓이면 잠김)
                self.g._알림({"동작": "잠김", "까닭": type(e).__name__})
            self.g._알림(dict(명.기록(), 결과="거부", 종류=type(e).__name__))
            raise
        self.g._알림(dict(명.기록(), 결과="요청", 증표수=len(일["진짜증표"])))
        try:
            명.인자["진짜"] = 일["진짜증표"]
            S = (self._S되살리기(list(일["진짜증표"].values()))
                 if 명.동작 in S필요 and len(일["진짜증표"]) >= self._증표k() else None)
            나온 = getattr(self, "_" + 명.동작)(명, S)
        except 금고거부 as e:
            if self.g.상태.실패기록():
                self.g._알림({"동작": "잠김", "까닭": type(e).__name__})
            self.g._알림(dict(명.기록(), 결과="실패", 종류=type(e).__name__))
            raise
        finally:
            온전 = S is not None
            S = None                                           # noqa: F841 — 되도록 빨리 놓는다
        if 온전 or 명.동작 not in S필요:
            self.g.상태.실패 = []                                 # 성공 → 추측 실패 수를 비움 (부분 열기는 비우지 않음)
        self.g.목록갱신()                                        # 금고 자신의 변화 (재봉인·교체·잊기) → 서명 목록 갱신
        self.g._알림(dict(명.기록(), 결과="성공"))
        return 나온

    def _S되살리기(self, 증표들):
        자 = self.g.보관.자료["증표"]
        조각, 묶음 = {}, None
        for 글 in 증표들:
            묶음id, x, y = _증표읽기(글)
            if 묶음 not in (None, 묶음id) or 묶음id != 자["묶음"]:
                raise 증표부족("증표", "다른 묶음의 증표가 섞임")
            묶음 = 묶음id
            조각[x] = _조각나눔(y)[0]
        if len(조각) < 자["k"]:
            raise 증표부족("증표", f"서로 다른 관리인 증표 {자['k']} 개가 필요함 (받은 것 {len(조각)})")
        S = 합치기(list(조각.items())[: 자["k"]])
        if not hmac.compare_digest(hashlib.sha256(b"S" + S).hexdigest(), self.g.보관.자료["S지문"]):
            raise 증표부족("증표", "증표가 맞지 않음 (틀린 증표가 섞임)")
        return S

    def _주비밀(self, S, 측정):
        """S + 패턴 봉인 측정값 → 주열쇠 비밀 (X25519)"""
        감싼 = self.g.보관.자료["주감싼"].get(측정)
        if 감싼 is None:
            raise 봉인불일치("봉인", "이 패턴 판본으로 봉인된 주열쇠가 없음 — 패턴 코드가 바뀌었으면 '재봉인' 명령으로")
        kek = _뽑기(S, "KEK|주".encode(), bytes.fromhex(측정))
        try:
            날 = AESGCM(kek).decrypt(bytes.fromhex(감싼["n"]), bytes.fromhex(감싼["c"]), b"main")
        except InvalidTag:
            raise 봉인불일치("봉인", "S 와 패턴 봉인으로 주열쇠가 풀리지 않음") from None
        return X25519PrivateKey.from_private_bytes(날)

    def _시대비밀(self, 주, 시대):
        대 = self.g.보관.자료["시대"].get(시대)
        if 대 is None:
            raise 기록손상("시대", "없는 시대의 기록")
        try:
            d = json.loads(주봉함.풀기(bytes.fromhex(대["봉한"]), 시대, 주))
        except (InvalidTag, ValueError):
            raise 기록손상("시대", "시대 열쇠의 봉함이 풀리지 않음") from None
        return (X25519PrivateKey.from_private_bytes(bytes.fromhex(d["A"])),
                X25519PrivateKey.from_private_bytes(bytes.fromhex(d["B"])))

    # ── 공개 동작 ──
    def 열기(self, key, 증표, 요청자, 사유, 크레딧=None):
        return self._실행(열기명령(요청자, 사유, 증표, key=key, 크레딧=크레딧))

    def 잊기(self, key, 증표, 요청자, 사유, 크레딧=None):
        return self._실행(잊기명령(요청자, 사유, 증표, key=key, 크레딧=크레딧))

    def 재봉인(self, 증표, 요청자, 사유, 옛측정, 크레딧=None):
        return self._실행(재봉인명령(요청자, 사유, 증표, 옛측정=옛측정, 크레딧=크레딧))

    def 교체(self, 증표, 요청자, 사유, 크레딧=None):
        return self._실행(교체명령(요청자, 사유, 증표, 크레딧=크레딧))

    def 풀기(self, 증표, 요청자, 사유):
        return self._실행(풀기명령(요청자, 사유, 증표))

    def 보기(self, 증표, 요청자, 사유, 크레딧=None):
        """증표 1 개 단계: 목록(갈래 이름 되짚기)·점검·장부 요약 — 내용은 열지 않는다"""
        return self._실행(보기명령(요청자, 사유, 증표, 크레딧=크레딧))

    def _보기(self, 명, S):
        후보 = _알려진경로()
        온전, 문제, 좋은 = self.g.점검()
        return {"목록": [(k[-24:], self.g.경로풀기(k, 후보)) for k, _ in self.g.목록()],
                "장부온전": 온전, "문제": 문제, "열수없는기록": [k[-24:] for k, n in 좋은.items() if n < self.g.k]}

    # ── 동작 몸 ──
    def _지킴이직전(self):
        # 합치기 직전 관문: 구조만 본다 (권한·링크·모르는 파일·열쇠 바꿔치기·설정 서명). 조각 '내용' 변조는
        # 바로 뒤 도장 검증이 조각별로 더 정밀하게 걸러 n−k 까지 견디므로, 여기서 내용 비교로 막아 가용성을 깎지 않는다.
        if self.g.지킴이 is not None:
            결과, 문제 = self.g.지킴이.점검(발급=False, 구조만=True)
            if 결과 != "통과":
                raise 열람거부("지킴이", "합치기 직전 점검에서 경보: " + " / ".join(문제[:3]))

    def _단계비밀(self, t, 진짜, 측정):
        """증표 t 개 → 단계 t 비밀 St (t-of-n) → 단계 t 비밀열쇠"""
        if any(_조각나눔(_증표읽기(글)[2])[1] is None for 글 in 진짜.values()):
            raise 증표부족("증표", "단계 조각이 없는 옛 증표")
        St = self._단계S(t, 진짜)
        감싼 = self.g.보관.자료["단계"][str(t)]["감싼"].get(측정)
        if 감싼 is None:
            raise 봉인불일치("봉인", "이 패턴 판본으로 봉인된 단계 열쇠가 없음 — '재봉인' 으로")
        try:
            날 = AESGCM(_뽑기(St, f"KEK|단계{t}".encode(), bytes.fromhex(측정))).decrypt(
                bytes.fromhex(감싼["n"]), bytes.fromhex(감싼["c"]), f"tier{t}".encode())
        except InvalidTag:
            raise 증표부족("증표", "단계 조각이 맞지 않음") from None
        return X25519PrivateKey.from_private_bytes(날)

    def _단계S(self, t, 진짜):
        자리 = 1 if t == 2 else 2
        조각 = [(x, _조각나눔(_증표읽기(글)[2])[자리]) for x, 글 in list(진짜.items())[:t]]
        return 조각[0][1] if t == 1 else 합치기(조각)

    def _부분열기(self, key, 색, t, 진짜):
        """가진 증표 t 개(< k) 만큼만: 단계 t 의 칸은 보이고, 할당되지 않는 칸은 '세션만료'"""
        if not 색.get("단계"):
            raise 증표부족("증표", "단계가 없는 기록 — 증표 k 개가 필요")
        측정, _ = 패턴측정(self.g.패턴폴더)
        비 = self._단계비밀(t, 진짜, 측정)
        self._지킴이직전()
        try:
            부분 = json.loads(AES겹.풀기(bytes.fromhex(색["단계"][str(t)]), key, 비))
        except (InvalidTag, ValueError):
            raise 기록손상("잠금", f"단계 {t} 겹이 풀리지 않음") from None
        if not hmac.compare_digest(self.g.지문(부분.get("경로", "")), key.rsplit(":", 1)[0]):
            raise 기록손상("갈래", "key 의 갈래 지문이 안의 상속 경로와 맞지 않음 (분류 위조)")
        칸 = 부분.pop("칸")
        나온 = {c: 부분.get(c, 세션만료) for c in 칸}
        나온["_단계"] = {"증표": t, "k": self._증표k(), "세션만료칸": [c for c in 칸 if c not in 부분]}
        return 나온

    def _열기(self, 명, S):
        key = 명.인자["key"]
        색 = self.g.색인(key)
        if 색 is None or 색.get("잊음"):
            raise 기록손상("key", "없는 기록이거나 잊은 기록")
        if S is None:                                          # 가진 증표가 k 개 미만 → 가진 만큼만
            진짜 = 명.인자["진짜"]
            return self._부분열기(key, 색, min(len(진짜), max(단계칸)), 진짜)
        측정, _ = 패턴측정(self.g.패턴폴더)
        비A, 비B = self._시대비밀(self._주비밀(S, 측정), 색["시대"])
        # 쪼개기와 합치기 사이의 마지막 관문: 합치기 직전에 지킴이가 다시 점검 (경보면 차단하고 중단)
        self._지킴이직전()
        좋은 = []
        for 저장 in self.g.저장소들:
            r = 저장.읽기(key)
            if r is None:
                continue
            x, y, 꼬리 = r
            if (hmac.compare_digest(꼬리, _맥(self.g._도장열쇠, key, x, y.hex()))
                    and hashlib.sha256(bytes([x]) + y).hexdigest()[:32] in 색["조각지문"]):
                좋은.append((x, y))
        if len(좋은) < 색["k"]:
            raise 기록손상("조각", f"믿을 수 있는 조각 {len(좋은)} 개 < k = {색['k']}")
        덩어리 = 합치기(좋은[: 색["k"]])
        try:
            aes겹 = ChaCha겹.풀기(덩어리, key, 비B)
        except (InvalidTag, ValueError):
            raise 기록손상("잠금", "바깥 겹(ChaCha20)이 풀리지 않음 (바뀐 값이거나 다른 key 의 값)") from None
        # RSA-SHA256 대조: 풀어낸 AES 겹의 SHA-256 이 넣을 때 그 시대 RSA 로 서명한 것과 같은가
        if not _서명확인(self.g.보관.자료["시대"][색["시대"]]["RSA공개"], hashlib.sha256(key.encode() + aes겹).digest(), 색.get("서명", "")):
            raise 기록손상("서명", "RSA-SHA256 서명이 AES 겹과 맞지 않음 (넣은 뒤 바뀐 기록)")
        try:
            평문 = AES겹.풀기(aes겹, key, 비A)
        except (InvalidTag, ValueError):
            raise 기록손상("잠금", "안쪽 겹(AES-GCM)이 풀리지 않음") from None
        내용 = json.loads(평문)
        if not hmac.compare_digest(self.g.지문(내용.get("경로", "")), key.rsplit(":", 1)[0]):
            raise 기록손상("갈래", "key 의 갈래 지문이 안의 상속 경로와 맞지 않음 (분류 위조)")
        if 색.get("단계"):
            내용["_단계"] = {"증표": len(명.인자["진짜"]), "k": self._증표k(), "세션만료칸": []}
        return 내용

    def _잊기(self, 명, S):
        key = 명.인자["key"]
        for 저장 in self.g.저장소들:
            저장.지우기(key)
        색 = self.g.색인(key)
        if 색 is not None:
            색.update(잊음=time.time(), 조각지문=[])
            with _연결(self.g.색인경로) as db:
                db.execute(f"UPDATE {색인표} SET value = ? WHERE key = ?", (_글로(색), key))
        return True

    def _재봉인(self, 명, S):
        """옛 패턴 판본(옛측정)으로 감싼 주열쇠를 지금 판본으로 다시 감싼다 (기록·시대 열쇠는 그대로)"""
        옛 = 명.인자["옛측정"]
        새, _ = 패턴측정(self.g.패턴폴더)
        보관 = self.g.보관
        떠둔 = 보관.떠두기()                                     # 메멘토
        try:
            if 새 not in 보관.자료["주감싼"]:
                주 = self._주비밀(S, 옛)
                날 = 주.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
                보관.자료["주감싼"][새] = _주감싸기(S, 새, 날)
                보관.자료["봉인"]["측정"] = 새
            for t in (1, 2):                                    # 단계 열쇠도 새 판본으로 (증표 k 개면 S1·S2 도 되살릴 수 있음)
                단 = 보관.자료.get("단계", {}).get(str(t))
                if 단 is not None and 새 not in 단["감싼"]:
                    비 = self._단계비밀(t, 명.인자["진짜"], 옛)
                    St = self._단계S(t, 명.인자["진짜"])
                    단["감싼"][새] = _단계감싸기(St, 새, t, _raw(비))
            보관.쓰기()
        except Exception:
            보관.되돌리기(떠둔)
            raise
        return 새

    def _교체(self, 명, S):
        """지금 바로 새 시대로 (시간 단위 교대를 앞당김) — 옛 시대 열쇠는 주열쇠로 봉한 채 모두 남는다"""
        자 = self.g.보관.자료
        return self.g.시대확인(지금=자["시대"][자["지금시대"]]["시작"] + self.g.시대길이 + 1)

    def _풀기(self, 명, S):
        self.g.상태.풀기()
        return True


# ═══ 열람프록시 (프록시) ═══
class 열람프록시:
    """금고관리 앞의 문지기: 허용 목록에 있는 사람만 통과시키고, 나머지 요청은 금고관리에 닿기 전에 장부에 '거부' 로 남긴다"""

    def __init__(self, 관리, 허용이름들):
        self._관리, self._허용 = 관리, frozenset(허용이름들)

    def __getattr__(self, 이름):
        진짜 = getattr(self._관리, 이름)
        if 이름 not in ("열기", "잊기", "재봉인", "교체", "풀기"):
            raise AttributeError(이름)

        def 문지기(*a, 요청자=None, **kw):
            if (요청자 or {}).get("이름") not in self._허용:
                self._관리.g._알림({"동작": 이름, "결과": "프록시거부", "요청자": (요청자 or {}).get("이름")})
                raise 열람거부("프록시", "허용 목록에 없는 요청자")
            return 진짜(*a, 요청자=요청자, **kw)
        return 문지기


# ═══ 만들기 ═══
def _raw(k):
    return k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())


def _pub(k):
    return k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def _주감싸기(S, 측정, 날):
    kek = _뽑기(S, "KEK|주".encode(), bytes.fromhex(측정))
    n = os.urandom(12)
    return {"n": n.hex(), "c": AESGCM(kek).encrypt(n, 날, b"main").hex()}


def _새시대(자, 지금, 앞=None):
    """새 시대: X25519 A·B (비밀은 주열쇠 공개키로 봉함) + RSA-2048 (비밀은 서버 열쇠 파일에 — 다음 교대 때 지움)"""
    시대 = time.strftime("%Y%m%dT%H%M%S", time.gmtime(지금)) + "-" + secrets.token_hex(3)
    a, b = X25519PrivateKey.generate(), X25519PrivateKey.generate()
    rsa비밀, rsa공개 = _새RSA()
    봉 = 주봉함(X25519PublicKey.from_public_bytes(bytes.fromhex(자["주공개"])))
    봉한 = 봉.잠그기(json.dumps({"A": _raw(a).hex(), "B": _raw(b).hex()}).encode(), 시대)
    대 = {"시작": 지금, "A": _pub(a).hex(), "B": _pub(b).hex(), "봉한": 봉한.hex(), "RSA공개": rsa공개, "앞": 앞}
    if 앞 is not None and 앞 in 자["RSA비밀"]:
        대["앞서명"] = _서명(자["RSA비밀"][앞], hashlib.sha256((대["A"] + 대["B"] + rsa공개).encode()).digest())
    자["시대"][시대] = 대
    자["RSA비밀"][시대] = rsa비밀
    자["지금시대"] = 시대
    return 시대


def 금고만들기(열쇠파일=None, 관리인=5, k=3, 패턴폴더=None):
    """새 열쇠 묶음 → (열쇠보관, 관리인 증표 글 목록).
    S(32 바이트)는 만들자마자 k-of-관리인 증표로만 내보내고 어디에도 쓰지 않는다. 열쇠 파일에는
    주열쇠 공개키 · S 와 패턴 봉인으로 감싼 주열쇠 비밀 · 시대들(공개 A·B, 주열쇠로 봉한 비밀, RSA 공개) · 지금 시대 RSA 비밀 · 열쇠 C · S 의 지문."""
    if 열쇠파일 and os.path.exists(열쇠파일):
        raise 열람거부("열쇠", f"{열쇠파일} 가 이미 있음 — 덮어쓰지 않는다")
    S = os.urandom(32)
    측정, 개수 = 패턴측정(패턴폴더)
    주 = X25519PrivateKey.generate()
    묶음 = secrets.token_hex(4)
    보관 = 열쇠보관(열쇠파일)
    보관.자료 = {"판본": 3, "C": os.urandom(32).hex(), "주공개": _pub(주).hex(), "주감싼": {측정: _주감싸기(S, 측정, _raw(주))},
               "시대": {}, "RSA비밀": {}, "지금시대": None, "봉인": {"측정": 측정, "패턴수": 개수},
               "증표": {"묶음": 묶음, "k": k, "n": 관리인}, "S지문": hashlib.sha256(b"S" + S).hexdigest()}
    _새시대(보관.자료, time.time())
    # 단계 비밀: S1 은 1-of-n (관리인 누구나 같은 값), S2 는 2-of-n — 단계마다 X25519 열쇠쌍, 비밀은 St + 패턴 봉인으로 감쌈
    S1, S2 = os.urandom(32), os.urandom(32)
    보관.자료["단계"] = {}
    for t, St in ((1, S1), (2, S2)):
        tk = X25519PrivateKey.generate()
        보관.자료["단계"][str(t)] = {"공개": _pub(tk).hex(), "감싼": {측정: _단계감싸기(St, 측정, t, _raw(tk))}}
    S조각 = 나누기(S, k, 관리인)
    S2조각 = dict(나누기(S2, min(2, k), 관리인))
    조각들 = [(x, y + S2조각[x] + S1) for x, y in S조각]
    보관.자료["증표지문"] = {str(x): _증표지문(묶음, x, y) for x, y in 조각들}
    보관.자료["권한"] = 기본권한표(k, 관리인)
    보관.쓰기()
    증표 = [_증표글(묶음, x, y) for x, y in 조각들]
    del S, S1, S2, 주
    return 보관, 증표


# ═══ 시간 크레딧 ═══
class 시간크레딧:
    """무인 관리자가 '통과' 때 주는 시간 한정 권한. 글 = 번호.만료.세대.HMAC(열쇠 C 에서 뽑은 열쇠).
    만료가 지나거나, 경보로 세대가 올라가면(모두 취소) 쓸 수 없다."""

    @staticmethod
    def _열쇠(g):
        return _뽑기(g._C, "크레딧".encode())

    @classmethod
    def 발급(cls, g, 초):
        번호, 만료, 세대 = secrets.token_hex(6), int(time.time() + 초), g.상태.세대
        return f"{번호}.{만료}.{세대}.{_맥(cls._열쇠(g), 번호, 만료, 세대)}"

    @classmethod
    def 확인(cls, g, 글):
        """남은 초 (못 쓰면 None)"""
        try:
            번호, 만료, 세대, 맥 = (글 or "").split(".")
            만료, 세대 = int(만료), int(세대)
        except ValueError:
            return None
        if not hmac.compare_digest(맥, _맥(cls._열쇠(g), 번호, 만료, 세대)) or 세대 != g.상태.세대:
            return None
        남은 = 만료 - time.time()
        return 남은 if 남은 > 0 else None


# ═══ 무인 관리자 (지킴이) — 금고 폴더를 ls 처럼 살펴 경보면 차단, 통과면 시간 크레딧 ═══
class 무인관리자:
    """사람 없이 도는 리눅스 관리자. 점검 한 번:
      ① ls(디렉터리 훑기): 열쇠 파일·조각 저장소의 종류(심볼릭 링크 금지)·주인(나)·권한(0600·0700)·모르는 파일
      ② 열쇠 파일 고정값(주열쇠 공개키·S 지문·증표 묶음)이 처음과 같은가 (바꿔치기)
      ③ 장부 사슬·사라진 기록 · ④ 금고 잠김 · ⑤ (운영) 배치 검사 · 증표_처음.txt 가 남아 있는가
    경보 → 차단: 금고 잠금 + 모든 크레딧 취소(세대 올림) + 장부 '경보' 블록 + 경보 파일
    통과 → 시간 크레딧 발급 (크레딧초 동안 관리 동작 가능) + 크레딧 파일(0600)"""

    조각파일 = frozenset({"조각.db", "조각.db-journal", "조각.db-wal", "조각.db-shm"})
    일시꼬리 = ("-journal", "-wal", "-shm")
    # 오탐 방지 — 경보 등급: 즉시(바로 차단) / 재확인(재확인초 뒤 다시 보고 그대로면 경보 — 쓰는 도중의 일시 상태를 거름)
    즉시 = ("심볼릭 링크", "주인이 다름", "열쇠 파일의 주열쇠", "장부:", "목록 서명", "설정 서명", "열쇠 파일을 읽을 수 없음", "금고가 잠김", "한 저장 장치", "증표_처음")

    def __init__(self, 금고_, 폴더=None, 크레딧초=600, 운영=False, 경보받이=None, 재확인초=2.0):
        self.g, self.폴더, self.크레딧초, self.운영 = 금고_, 폴더, 크레딧초, 운영
        self.경보받이 = 경보받이 or []
        self.재확인초 = 재확인초
        금고_.지킴이 = self
        자 = 금고_.보관.자료
        self._고정 = (자["주공개"], 자["S지문"], 자["증표"]["묶음"])
        self.마지막 = None

    def _ls(self, 경로, 파일권한=0o600, 폴더권한=0o700, 허용=None):
        문제 = []
        try:
            st = os.lstat(경로)
        except FileNotFoundError:
            return [f"없음: {경로}"]
        import stat as S_
        if S_.S_ISLNK(st.st_mode):
            return [f"심볼릭 링크: {경로}"]
        if os.name == "posix" and st.st_uid != os.geteuid():
            문제.append(f"주인이 다름: {경로}")
        if S_.S_ISDIR(st.st_mode):
            if st.st_mode & 0o777 & ~폴더권한:
                문제.append(f"폴더 권한 {oct(st.st_mode & 0o777)}: {경로}")
            for e in os.scandir(경로):                       # ls
                if 허용 is not None and e.name not in 허용:
                    문제.append(f"모르는 파일: {os.path.join(경로, e.name)}")
                elif e.is_symlink():
                    문제.append(f"심볼릭 링크: {os.path.join(경로, e.name)}")
                elif e.is_file():
                    문제 += self._ls(e.path, 파일권한, 폴더권한)
        elif st.st_mode & 0o777 & ~파일권한:
            문제.append(f"파일 권한 {oct(st.st_mode & 0o777)}: {경로}")
        return 문제

    def 점검(self, 발급=True, 구조만=False):
        """경보·통과 두 값 중 하나. 재확인 등급만 있으면 재확인초 뒤 한 번 더 보고, 그대로일 때만 경보.
        구조만=True (합치기 직전 관문): 조각 내용·장부 내용 비교는 빼고 구조(권한·링크·모르는 파일·열쇠·설정 서명)만 — 재확인 대기도 없다."""
        문제 = self._살피기(구조만)
        if not 구조만 and 문제 and not any(x.startswith(self.즉시) for x in 문제):
            time.sleep(self.재확인초)
            문제 = self._살피기(구조만)
        if 문제:
            self.차단(문제)
            self.마지막 = ("경보", 문제)
            return self.마지막
        return self._통과(발급)

    def _살피기(self, 구조만=False):
        g, 문제 = self.g, []
        if g.보관.경로:
            문제 += self._ls(g.보관.경로)
            try:
                with open(g.보관.경로) as f:
                    자 = json.load(f)
                if (자["주공개"], 자["S지문"], 자["증표"]["묶음"]) != self._고정:
                    문제.append("열쇠 파일의 주열쇠·S 지문·증표 묶음이 바뀜 (바꿔치기)")
            except (OSError, ValueError, KeyError):
                문제.append("열쇠 파일을 읽을 수 없음")
        for p in g.조각경로들:
            문제 += self._ls(os.path.dirname(os.path.abspath(p)), 허용=self.조각파일)
        if not 구조만:
            온전, 장부문제, _ = g.점검()
            if not 온전:
                문제 += ["장부: " + x for x in 장부문제]
        # HMAC 서명 목록: 서명이 틀리면 즉시 경보, 서명은 맞는데 지금 상태와 다르면 재확인 (쓰는 도중일 수 있음)
        맞음, 목록 = g.목록확인()
        if not 맞음:
            문제.append("목록 서명이 맞지 않음 (금고가 아닌 누가 목록을 바꿈)")
        else:
            지금 = g._목록만들기()
            if 지금["열쇠"] != 목록["열쇠"]:
                문제.append("열쇠 파일이 서명 목록과 다름")
            if 지금["조각"] != 목록["조각"]:
                문제.append("조각 저장소 파일이 서명 목록과 다름")
            if not 구조만 and 지금.get("조각해시") != 목록.get("조각해시"):
                문제.append("조각 내용이 서명 목록과 다름 (이름은 같고 안이 바뀜)")
            if 지금["장부머리"] < 목록["장부머리"]:
                문제.append("장부: 머리가 서명 목록보다 뒤로 감 (되돌림)")
        if not g.상태.설정온전():
            문제.append("설정 서명이 맞지 않음 (잠김·크레딧세대를 C 없이 바꿈)")
        if g.상태.잠김:
            문제.append("금고가 잠김 상태")
        if self.운영:
            문제 += g.배치검사()
            if self.폴더 and os.path.exists(os.path.join(self.폴더, "증표_처음.txt")):
                문제.append("증표_처음.txt 가 남아 있음 (관리인에게 나눠 준 뒤 지울 것)")
        return 문제

    def _통과(self, 발급):
        g = self.g
        if not 발급:
            return ("통과", None)
        크 = 시간크레딧.발급(g, self.크레딧초)
        if self.폴더:
            p = os.path.join(self.폴더, "크레딧")
            fd = os.open(p + ".새", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                os.write(fd, 크.encode())
            finally:
                os.close(fd)
            os.replace(p + ".새", p)
        if self.마지막 is None or self.마지막[0] != "통과":
            g._알림({"동작": "지킴이", "결과": "통과", "크레딧초": self.크레딧초})
        self.마지막 = ("통과", 크)
        return self.마지막

    def 차단(self, 문제):
        g = self.g
        if not g.상태.잠김:
            g.상태.잠김 = True
        g.상태.크레딧취소()
        g._알림({"동작": "지킴이", "결과": "경보", "문제": 문제[:20]})
        if self.폴더:
            try:
                os.remove(os.path.join(self.폴더, "크레딧"))
            except FileNotFoundError:
                pass
            p = os.path.join(self.폴더, "경보")
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, (time.strftime("%Y-%m-%d %H:%M:%S ") + " / ".join(문제) + "\n").encode())
            finally:
                os.close(fd)
        for 받이 in self.경보받이:
            try:
                받이(문제)
            except Exception:                                 # noqa: BLE001
                pass

    def 돌기(self, 주기=60.0, 횟수=None):
        """데몬: 주기마다 점검 (systemd 가 띄운다 — 보안/판정틀-금고지킴이.service)"""
        n = 0
        while 횟수 is None or n < 횟수:
            self.점검()
            n += 1
            if 횟수 is None or n < 횟수:
                time.sleep(주기)


# _연결: 확정·닫기를 함께 하는 with 용 연결
class _연결:
    def __init__(self, 경로):
        self.경로 = 경로

    def __enter__(self):
        self.db = sqlite3.connect(self.경로, timeout=10)
        return self.db

    def __exit__(self, 종류, 값, 자리):
        try:
            if 종류 is None:
                self.db.commit()
        finally:
            self.db.close()
        return False


# 기본금고(폴더): 폴더 아래 열쇠.json(0600)·조각1~3. 열쇠 파일이 없으면 새로 만들고, 관리인 증표를 폴더의 '증표_처음.txt'(0600)에
#   한 번 적는다 — 운영에서는 이 파일의 증표를 관리인들에게 나눠 주고 파일을 지워야 한다 (README). 환경변수로 경로를 따로 둘 수 있다:
#   판정틀_금고열쇠(열쇠 파일), 판정틀_금고조각(조각 폴더들을 ':' 로).
def 기본금고(폴더, k=2, n=3, 색인경로=None, 운영=False, 관리인=5, 증표k=3, 패턴폴더=None, 시대길이=3600.0, 증인=True, 환경=True):
    # 환경=False: 환경변수 경로를 보지 않고 모두 폴더 안에 둔다 (자가시험의 임시 금고 — 진짜 열쇠 자리를 건드리지 않게)
    환 = os.environ if 환경 else {}
    os.makedirs(폴더, mode=0o700, exist_ok=True)
    열쇠 = 환.get("판정틀_금고열쇠") or os.path.join(폴더, "열쇠.json")
    조각폴더들 = (환.get("판정틀_금고조각") or "").split(":") if 환.get("판정틀_금고조각") else \
        [os.path.join(폴더, f"조각{i}") for i in range(1, n + 1)]
    if not os.path.exists(열쇠):
        _, 증표 = 금고만들기(열쇠, 관리인, 증표k, 패턴폴더)
        처음 = os.path.join(폴더, "증표_처음.txt")
        fd = os.open(처음, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, ("# 관리인 증표 — 한 사람에 하나씩 나눠 주고 이 파일은 지울 것. 아무 "
                          f"{증표k} 개로 금고를 연다.\n" + "\n".join(증표) + "\n").encode())
        finally:
            os.close(fd)
    # 증인(방화벽): 비밀열쇠·머리 로그는 입구 호스트에 둔다. 기본은 폴더 안이지만, 환경변수로 다른 곳에:
    #   판정틀_증인(비밀열쇠 파일), 판정틀_증인머리(append-only 머리 로그). 서비스 호스트에서는 둘 다 없이 돌리면
    #   열쇠 파일의 증인공개로 검증만 한다.
    증인키 = 증인머리 = None
    if 증인:
        증인키 = 환.get("판정틀_증인") or os.path.join(폴더, "증인.json")
        증인머리 = 환.get("판정틀_증인머리") or os.path.join(폴더, "증인머리.log")
    return 금고(색인경로 or os.path.join(폴더, "색인.db"), [os.path.join(p, "조각.db") for p in 조각폴더들], 열쇠, k, 운영,
              패턴폴더=패턴폴더, 시대길이=시대길이, 증인키=증인키, 증인머리=증인머리)


# 자가시험(진짜금고=None): 부팅 때 도는 보안 자가시험. 임시 금고에 넣기→열기 왕복을 끝까지 돌려(두 겹 잠금·조각·증인·증표로 열기)
#   금고 알고리즘 전체가 건강한지 보고, 넘겨준 진짜 금고가 있으면 그 무결성(장부·증인·조각)도 함께 본다.
#   돌려주는 값: (통과?, 문제 목록). 서버는 통과해야만 회원가입·로그인을 연다 (fail-closed).
def 자가시험(진짜금고=None):
    import shutil
    import tempfile
    문제 = []
    d = tempfile.mkdtemp(prefix="금고자가시험_")
    try:
        g = 기본금고(d, 환경=False)                              # 임시 금고 (증인·조각·증표 모두 새로, 환경변수 경로 무시)
        증표 = [l for l in open(os.path.join(d, "증표_처음.txt"), encoding="utf-8").read().splitlines()
               if l.startswith("판정틀S")]
        key = g.넣기(틀.칸오류("자가시험", "부팅"), {"표식": "자가시험"}, 원인=ValueError("왕복 확인"))
        온전, _, 좋은 = g.점검()
        if not 온전 or 좋은.get(key, 0) < g.k:
            문제.append("임시 금고: 넣은 뒤 무결성·조각 수 이상")
        if not g.장부.점검()[0]:
            문제.append("임시 금고: 장부(증인 포함) 점검 실패")
        관 = 금고관리(g)
        무인관리자(g, d, 재확인초=0.1)
        크 = g.지킴이.점검()[1]
        나온 = 관.열기(key, 증표[:3], {"이름": "자가시험", "역할": "안전담당"}, "부팅 왕복", 크)
        if 나온.get("맥락", {}).get("표식") != "자가시험":
            문제.append("임시 금고: 넣은 내용과 열어 나온 내용이 다름")
    except Exception as e:                                       # noqa: BLE001 — 자가시험은 어떤 실패든 '막힘' 으로
        문제.append(f"임시 금고 왕복 실패: {type(e).__name__}: {str(e)[:120]}")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if 진짜금고 is not None:                                     # 진짜 금고는 열지 않고(증표 없음) 무결성만
        try:
            if not 진짜금고.장부.점검()[0]:
                문제.append("운영 금고: 장부 점검 실패 (변조·되돌림 의심)")
            if 진짜금고.상태.잠김:
                문제.append("운영 금고: 잠김 상태 (지킴이 경보 뒤 — 관리인 풀기 필요)")
            if not 진짜금고.상태.설정온전():
                문제.append("운영 금고: 설정 서명 불일치")
        except Exception as e:                                   # noqa: BLE001
            문제.append(f"운영 금고 점검 실패: {type(e).__name__}")
    return (not 문제), 문제


# _알려진경로(): 지문을 되짚을 후보 — 판정예외 계층 전체
def _알려진경로():
    for 모듈 in ("로봇.결과", "웹.웹결과", "보안.금고"):
        try:
            __import__(모듈)
        except ImportError:
            pass
    모두, 할일 = set(), [판정예외]
    while 할일:
        T = 할일.pop()
        if T not in 모두:
            모두.add(T)
            할일 += T.__subclasses__()
    return sorted(T.경로() for T in 모두)


# 명령줄 (관리 기계에서):
#   python -m 보안.금고 --폴더 웹/금고 --색인 웹/웹.db 목록 [상속 경로]
#   python -m 보안.금고 --폴더 … 열기 <참조> --증표 <증표1> <증표2> <증표3> --이름 홍길동 --역할 안전담당 --사유 "사고 조사"
#   python -m 보안.금고 --폴더 … 점검 | 장부 | 재봉인 --옛측정 <hex> … | 교체 … | 잊기 <참조> … | 풀기 …
def main(인자=None):
    import argparse
    p = argparse.ArgumentParser(description="예외 금고 — 관리 (열기는 관리인 증표 k 개 + 요청자 + 사유)")
    p.add_argument("--폴더", required=True)
    p.add_argument("--색인", default=None)
    p.add_argument("동작", choices=("목록", "열기", "점검", "장부", "잊기", "교체", "재봉인", "풀기", "측정", "지킴이", "보기"))
    p.add_argument("--크레딧", default=None, help="없으면 폴더의 크레딧 파일(지킴이가 씀)")
    p.add_argument("--주기", type=float, default=60.0)
    p.add_argument("--크레딧초", type=int, default=600)
    p.add_argument("--운영", action="store_true")
    p.add_argument("대상", nargs="?", default="")
    p.add_argument("--증표", nargs="*", default=[])
    p.add_argument("--이름", default="")
    p.add_argument("--역할", default="")
    p.add_argument("--사유", default="")
    p.add_argument("--옛측정", default="")
    a = p.parse_args(인자)
    if a.동작 == "측정":
        print(패턴측정()[0])
        return
    g = 기본금고(a.폴더, 색인경로=a.색인)
    if a.동작 == "지킴이":
        무인관리자(g, a.폴더, a.크레딧초, a.운영).돌기(a.주기)
        return
    관 = 금고관리(g)
    누구 = {"이름": a.이름, "역할": a.역할}
    크 = a.크레딧
    if 크 is None and os.path.exists(os.path.join(a.폴더, "크레딧")):
        with open(os.path.join(a.폴더, "크레딧")) as f:
            크 = f.read().strip()

    def 한key():
        키들 = [k for k, _ in g.목록() if k == a.대상 or k.endswith(":" + a.대상)]
        if len(키들) != 1:
            raise SystemExit(f"key 를 하나로 못 정함: {len(키들)} 개")
        return 키들[0]
    if a.동작 == "목록":
        후보 = _알려진경로()
        for k, 색 in g.목록(a.대상):
            print(k[-24:], g.경로풀기(k, 후보) or "?", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(색["시각"])),
                  "잊음" if 색.get("잊음") else "")
    elif a.동작 == "점검":
        온전, 문제, 좋은 = g.점검()
        print("장부 사슬:", "온전" if 온전 else "문제 있음", *문제, sep="\n  ")
        for k, n in 좋은.items():
            if n < g.k:
                print("  열 수 없는 기록:", k[-24:], n)
    elif a.동작 == "장부":
        for 번호, _, 글, 지문 in g.장부.블록들()[-50:]:
            print(번호, 지문[:12], 글)
    elif a.동작 == "보기":
        print(json.dumps(관.보기(a.증표, 누구, a.사유, 크), ensure_ascii=False, indent=2))
    elif a.동작 == "열기":
        print(json.dumps(관.열기(한key(), a.증표, 누구, a.사유, 크), ensure_ascii=False, indent=2))
    elif a.동작 == "잊기":
        관.잊기(한key(), a.증표, 누구, a.사유, 크)
    elif a.동작 == "교체":
        print(관.교체(a.증표, 누구, a.사유, 크))
    elif a.동작 == "재봉인":
        print(관.재봉인(a.증표, 누구, a.사유, a.옛측정, 크))
    else:
        관.풀기(a.증표, 누구, a.사유)


if __name__ == "__main__":
    main()
