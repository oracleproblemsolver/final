# [초보 안내] 세션 보안 파이프라인 — 사람이 쓰는 조작 콘솔(비상정지·해제·목표 바꾸기)의 명령이 로봇 감시기에 닿기 전에 거치는 9 단계 관문.
# 비유: 콘솔이 낸 명령은 '봉인된 편지' 이고, 관문은 편지에 붙은 출입증(쿠키)·시각·도장을 차례로 확인한 뒤에야 감시기에 전달한다.
# 어느 단계에서든 위조·재전송·변조가 보이면 '관문거부(단계 번호, 이유)' 예외로 막는다.
# 과거값·현재값·미래값 = 비밀 씨앗에서 순서 k 마다 만들어지는 값 term(k−1), term(k), term(k+1).
# 출처: [S40] HMAC (RFC 2104), [S41] SHA-256 (FIPS 180-4), [S42] AES-GCM (FIPS 197·SP 800-38D)·HKDF (RFC 5869)·RSA-PSS (RFC 8017) — 출처.md
"""로봇.세션 — 칼럼 9장 「과거·현재·미래의 점화식 — 세션 보안 파이프라인」 을 로봇 조작 채널에 얹은 것

조작 콘솔(사람)이 실시간 감시기에 보내는 명령(비상정지·해제·목표)은 장치 링크와 다른 채널이다. 콘솔은 링크 열쇠를
모르고, 관문(이 파이프라인)만 조작 열쇠를 가진다. 명령은 9 단계를 모두 지나야 감시기로 가는 OP 패킷이 된다.

  층 (칼럼 2장): 전역 상수 = 해시·HMAC·HKDF·AES-GCM·RSA 의 정의와 비밀 씨앗(변하지 않음) ·
                 매개변수 = 순서 k, 콘솔 시각 격자, 질의 값 (그때그때 들어옴) ·
                 종속변수 = 쿠키·세션 ID·응답 키·OP 패킷 (위 둘에서 한 방향으로만 계산됨)

  1. 디자인 패턴 파악     콘솔 심장박동 시각을 격자점으로 모은다
  2. 점화식 이산화         격자에 u_(k+1) = a·u_k + b 를 유리수로 맞추고 (fit_recurrence), 다음 시각을 사다리 구간으로 예측
                           (ladder_interval) — 명령 시각이 그 구간 밖이면 '시각 패턴 어긋남' 으로 거부
  3. 과거값 → 쿠키         Oracle.term(k−1) 를 HMAC 로 서명한 쿠키 (make_cookie / verify_cookie)
  4. 프록시 진입           쿠키의 과거값이 맞고 순서가 앞으로만 가야 통과 (재생 막기)
  5. 현재값 → 세션 ID      HMAC(term(k), 요청) — 순서가 다르면 다른 세션 ID
  6. 미래값 → AES-GCM      응답 키 = HKDF(term(k+1), 세션 ID). 콘솔 명령은 이 키로 봉인되어 오고, 맞는 미래값으로만 풀린다
  7. 노드 접근             풀린 명령을 감시기 노드로 — UDP 조작 채널의 OP 패킷 (조작 열쇠 HMAC, 순번 단조)
  8. DB 점검               콘솔이 기록(판정.db)을 물을 때: 1차 매개변수화 질의, 2차 조건문 탐지 (query_has_conditional)
  9. RSA 스위칭 포인트     들여다볼 수 없는 불투명 경로(설정 묶음 올리기)는 RSA-2048 PSS 서명으로 다시 확인

값은 한 방향으로만 흐른다: 씨앗 → term(k) → 쿠키·세션 ID·키. 비밀 열쇠 아래 HMAC 이 PRF 로 동작하므로
쿠키·세션 ID 에서 씨앗이나 다른 순서의 값을 되돌릴 길이 없다 (다대일이어서가 아니라 PRF 이기 때문).
"""
# hashlib, hmac: 해시·서명
import hashlib
import hmac
# json: 설정 묶음
import json
# os: 난수
import os
# re: 정규식 (SQL 검사)
import re
# sqlite3: DB 질의
import sqlite3
# struct: 숫자를 바이트로 (패킷 만들기)
import struct
# Fraction: 정확한 분수 (점화식 맞추기)
from fractions import Fraction

# cryptography: 암호 라이브러리 — 서명 틀림·복호 실패 예외
from cryptography.exceptions import InvalidSignature, InvalidTag
# 해시 종류
from cryptography.hazmat.primitives import hashes
# RSA 서명 (padding = 서명 방식 PSS)
from cryptography.hazmat.primitives.asymmetric import padding, rsa
# AES-GCM: 암호화 + 변조 검사를 함께 하는 방식
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
# HKDF: 값 하나에서 암호 키를 뽑아내는 방법
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


# 관문거부: 어느 단계에서 왜 막혔는지 담는 예외
class 관문거부(Exception):
    """파이프라인 어느 단계에서 막혔는지 (단계 번호, 이유)"""

    # 단계 번호와 이유를 받아
    def __init__(self, 단계, 이유):
        # 예외 메시지
        super().__init__(f"{단계}단계: {이유}")
        # 속성으로 저장
        self.단계, self.이유 = 단계, 이유


# 아래는 1·2 단계: 콘솔 심장박동(주기적 신호) 시각에 점화식을 맞춰 다음 시각을 예측
# ── 1·2. 디자인 패턴 → 점화식 (유리수) ──
# fit_recurrence(격자): 시각 목록에 u_다음 = a·u_지금 + b 를 최소제곱으로 맞춘다 (정확한 분수로)
def fit_recurrence(격자):
    """u_(k+1) = a·u_k + b 를 최소제곱으로 — 유리수 정확 (격자 값은 float 그대로 유리수로)"""
    # 분수로
    u = [Fraction(x) for x in 격자]
    # x = 앞 값들, y = 다음 값들
    x, y = u[:-1], u[1:]
    # 쌍 개수
    n = len(x)
    # 둘 이상 있어야 맞출 수 있다
    if n < 2:
        raise ValueError("격자가 셋 이상 있어야 함")
    # 합들
    sx, sy = sum(x), sum(y)
    # x² 의 합
    sxx = sum(a * a for a in x)
    # x·y 의 합
    sxy = sum(a * b for a, b in zip(x, y))
    # 최소제곱 분모
    d = n * sxx - sx * sx
    # x 가 모두 같으면(분모 0) a = 1 로 두고 b 만
    if d == 0:
        return Fraction(1), (sy - sx) / n
    # 기울기 a
    a = (n * sxy - sx * sy) / d
    # (a, b)
    return a, (sy - a * sx) / n


# ladder_interval: 다음 값이 들어갈 구간 = 예측 ± (지금까지 잔차의 최대 + 허용)
def ladder_interval(격자, a, b, 허용):
    """다음 값의 사다리 구간: 점화식 예측 ± (지금까지 잔차의 최대 + 허용)"""
    # 분수로
    u = [Fraction(x) for x in 격자]
    # 지금까지 점화식과 실제의 최대 차이
    잔차 = max((abs(u[k + 1] - (a * u[k] + b)) for k in range(len(u) - 1)), default=Fraction(0))
    # 다음 값 예측
    예측 = a * u[-1] + b
    # 구간 폭
    폭 = 잔차 + Fraction(허용)
    # (아래, 위)
    return 예측 - 폭, 예측 + 폭


# e_ladder(n): e(자연상수)를 위아래로 묶는 구간 — 표시용 (1/0! + 1/1! + ... + 1/n! ≤ e ≤ 그 + 1/(n·n!))
def e_ladder(n):
    """칼럼의 나머지 사다리로 e 를 묶는 구간 (점화식 c_k = c_(k−1)/k) — 씨앗 섞기의 전역 상수 자리에 쓰지 않고 표시용"""
    # 항 c = 1/k!, 합 s
    c, s = Fraction(1), Fraction(1)
    # k = 1..n
    for k in range(1, n + 1):
        # c_k = c_(k−1) / k
        c = c / k
        # 합에 더하기
        s += c
    # (아래, 위)
    return s, s + c / n                        # Σ_(k≤n) 1/k! ≤ e ≤ 그 + 1/(n·n!)


# 아래는 3·5·6 단계의 재료: 비밀 씨앗에서 순서 k 의 값을 만드는 '오라클'
# ── 3·5·6. 오라클: 서버 비밀을 섞은 씨앗에서 순서 k 의 값 ──
# Oracle: 비밀을 받아 순서마다 값을 만드는 객체
class Oracle:
    def __init__(self, 비밀):
        # 비밀이 짧으면 거부
        if len(비밀) < 32:
            raise ValueError("비밀은 32 바이트 이상")
        # 씨앗 = HMAC(비밀, 고정 글) — 비밀을 모르면 씨앗을 알 수 없다
        self._씨앗 = hmac.new(비밀, b"seed|robot-op-session|v1", hashlib.sha256).digest()

    # term(k): 순서 k 의 값 (16 바이트) = HMAC(씨앗, k) 앞부분
    def term(self, k):
        # 음수 순서는 없음
        if k < 0:
            raise ValueError("순서는 0 이상")
        return hmac.new(self._씨앗, b"term|" + struct.pack("<Q", k), hashlib.sha256).digest()[:16]

    # triple(k): (과거값, 현재값, 미래값)
    def triple(self, k):
        return self.term(k - 1), self.term(k), self.term(k + 1)


# make_cookie: 3 단계 — 과거값 term(k−1) 과 순서 k 를 서버 서명으로 묶은 쿠키 (콘솔은 내용을 몰라도 들고 다니기만)
def make_cookie(oracle, 서명열쇠, k):
    """과거값(term(k−1)) 과 순서를 서버 서명 HMAC 으로 — 콘솔은 값을 몰라도 들고만 다닌다"""
    # 몸 = 순서(8 바이트) + 과거값(16 바이트)
    몸 = struct.pack("<Q", k) + oracle.term(k - 1)
    # 몸 + 서명(32 바이트) 을 16진수 글자로
    return (몸 + hmac.new(서명열쇠, b"cookie|" + 몸, hashlib.sha256).digest()).hex()


# verify_cookie: 쿠키를 검사하고 순서 k 를 돌려준다
def verify_cookie(oracle, 서명열쇠, 쿠키):
    try:
        # 16진수 글자를 바이트로
        b = bytes.fromhex(쿠키)
    # 형식이 틀리면 3 단계 거부
    except ValueError:
        raise 관문거부(3, "쿠키 형식")
    # 길이 검사
    if len(b) != 8 + 16 + 32:
        raise 관문거부(3, "쿠키 길이")
    # 몸과 서명 꼬리
    몸, 꼬리 = b[:24], b[24:]
    # 서명이 맞는지 (서버 서명 열쇠로 다시 계산해 비교)
    if not hmac.compare_digest(꼬리, hmac.new(서명열쇠, b"cookie|" + 몸, hashlib.sha256).digest()):
        # 틀리면 3 단계 거부 (위조)
        raise 관문거부(3, "쿠키 서명 불일치")
    # 순서 k
    k = struct.unpack("<Q", 몸[:8])[0]
    # 과거값이 그 순서의 진짜 과거값인지
    if k < 1 or not hmac.compare_digest(몸[8:], oracle.term(k - 1)):
        # 아니면 4 단계 거부
        raise 관문거부(4, "과거값 불일치")
    # 순서
    return k


# make_session_id: 5 단계 — 세션 ID = HMAC(현재값 term(k), 요청). 순서가 다르면 완전히 다른 ID
def make_session_id(oracle, k, 요청):
    return hmac.new(oracle.term(k), b"session|" + 요청, hashlib.sha256).hexdigest()


# 응답키: 6 단계 — 미래값 term(k+1) 에서 HKDF 로 32 바이트 AES 키를 뽑는다 (세션 ID 를 소금으로)
def 응답키(oracle, k, 세션ID):
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=bytes.fromhex(세션ID), info=b"robot-op-response").derive(oracle.term(k + 1))


# seal(아래 줄): AES-GCM 으로 암호화·봉인
def seal(키, 평문, 덧):
    # 12 바이트 무작위 nonce (같은 키로 같은 nonce 를 두 번 쓰면 안 되므로 매번 새로)
    n = os.urandom(12)
    # nonce + 암호문(변조 검사 태그 포함). 덧 = 함께 확인하는 추가 데이터(요청)
    return n + AESGCM(키).encrypt(n, 평문, 덧)


# unseal: 봉인 풀기 — 키가 틀리거나 한 비트라도 바뀌었으면 실패
def unseal(키, 봉인, 덧):
    try:
        # 앞 12 바이트 nonce, 나머지 암호문
        return AESGCM(키).decrypt(봉인[:12], 봉인[12:], 덧)
    # 실패하면
    except (InvalidTag, ValueError):
        # 6 단계 거부
        raise 관문거부(6, "복호 실패 (미래값·세션이 맞지 않거나 변조)")


# 아래는 8 단계: DB 점검
# ── 8. DB 점검 ──
# _조건토큰: SQL 주입에 흔히 쓰는 조각들 (or, and, --, ;, /*, union, 1=1 ...)
_조건토큰 = re.compile(r"(?i)(\bor\b|\band\b|--|;|/\*|\bunion\b|'\s*or|=\s*1\b|\b1\s*=\s*1\b)")


# query_has_conditional: 값에 그런 조각이 있는가
def query_has_conditional(값):
    return bool(_조건토큰.search(값))


# safe_query: 안전한 DB 질의
def safe_query(db, 표, 열쇠값):
    """1차: 매개변수화 질의 (값과 명령 분리). 2차: 들어온 값에 조건문이 있으면 거부 (주입 시도 기록용)"""
    # 값에 조건문 조각이 있으면
    if query_has_conditional(열쇠값):
        # 8 단계 거부
        raise 관문거부(8, "query 에 조건문 감지")
    # 표 이름은 글자·숫자·_ 만
    if not re.fullmatch(r"[가-힣A-Za-z0-9_]+", 표):
        raise 관문거부(8, "표 이름 형식")
    # 매개변수화 질의 — 값은 ? 자리에 따로 들어가 SQL 명령으로 해석되지 않는다
    return db.execute(f'SELECT key, value FROM "{표}" WHERE key = ?', (열쇠값,)).fetchall()


# 아래는 9 단계: RSA 스위칭 포인트 (속을 들여다볼 수 없는 경로는 RSA 서명으로 확인)
# ── 9. RSA 스위칭 포인트 ──
# RSASwitchPoint: RSA-2048 열쇠 한 쌍
class RSASwitchPoint:
    def __init__(self):
        # 비밀 열쇠 만들기
        self._비밀 = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        # 공개 열쇠
        self.공개 = self._비밀.public_key()

    # 서명(묶음): 비밀 열쇠로 PSS 서명
    def 서명(self, 묶음):
        return self._비밀.sign(묶음, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH), hashes.SHA256())

    # 확인(묶음, 서명): 공개 열쇠로 확인
    def 확인(self, 묶음, 서명):
        try:
            # 서명 확인 (틀리면 InvalidSignature)
            self.공개.verify(서명, 묶음, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
                           hashes.SHA256())
        # 틀리면
        except InvalidSignature:
            # 9 단계 거부
            raise 관문거부(9, "RSA 스위칭 포인트 서명 불일치")
        # 맞음
        return True


# 아래는 '관문' — 9 단계를 한 곳에 모은 클래스
# ── 관문: 9 단계를 한 줄로 ──
# MAG_OP: 감시기가 알아보는 조작 패킷 표시 번호
MAG_OP = 0x504F3253
# 명령 종류 → 번호
명령종류 = {"비상정지": 1, "해제": 2, "목표": 3}


# 관문: 콘솔과 감시기 사이. 감시기와 나눠 가진 조작 열쇠는 여기에만 있다
class 관문:
    """조작 콘솔 ↔ 감시기 사이. 조작 열쇠(감시기와 나눔)는 여기에만 있다"""

    # 조작열쇠(감시기와 같은 것), 관절 수 n, 심장박동 주기, 시각 허용
    def __init__(self, 조작열쇠, n, 박동주기, 허용=0.02):
        # 오라클 (비밀 씨앗은 무작위)
        self._oracle = Oracle(os.urandom(32))
        # 쿠키 서명 열쇠
        self._쿠키열쇠 = os.urandom(32)
        # 조작 열쇠
        self._조작열쇠 = 조작열쇠
        # 관절 수
        self.n = n
        # 박동 주기
        self.박동주기 = 박동주기
        # 시각 허용 폭
        self.허용 = 허용
        # 지금 순서 k (앞으로만 간다)
        self._순서 = 0                       # 앞으로만
        # OP 패킷 순번
        self._op순번 = 0
        # 최근 박동 시각들
        self._박동 = []
        # RSA
        self.rsa = RSASwitchPoint()
        # 감사 기록
        self.기록 = []                        # (단계, 결과) — 감사 기록

    # 1 단계: 심장박동
    # 1. 심장박동 (콘솔 시각 격자)
    # 박동(시각): 최근 16 개만 기억
    def 박동(self, 시각):
        self._박동 = (self._박동 + [float(시각)])[-16:]

    # 3 단계: 쿠키 발급
    # 3. 새 쿠키 (콘솔 로그인 뒤 한 번, 그 뒤 명령마다 새로 받음)
    # 쿠키발급(): 순서를 하나 올리고 그 순서의 쿠키
    def 쿠키발급(self):
        self._순서 += 1
        return make_cookie(self._oracle, self._쿠키열쇠, self._순서)

    # 세션열기: 3·4·5 단계
    def 세션열기(self, 쿠키, 요청):
        """3·4·5: 쿠키 확인 → 프록시 진입 (순서가 지금 것이어야 — 옛 쿠키 재생 막기) → 세션 ID"""
        # 쿠키 확인 (3·4 단계)
        k = verify_cookie(self._oracle, self._쿠키열쇠, 쿠키)
        # 쿠키의 순서가 지금 순서가 아니면 (옛 쿠키 재사용)
        if k != self._순서:
            # 4 단계 거부
            raise 관문거부(4, "순서가 지금 것이 아님 (재생·옛 쿠키)")
        # 세션 ID (5 단계)
        세션 = make_session_id(self._oracle, k, 요청)
        # (순서, 세션 ID, 응답 키)
        return k, 세션, 응답키(self._oracle, k, 세션)

    # 명령: 콘솔 명령 하나를 9 단계로 검사하고 감시기용 OP 패킷을 만든다
    def 명령(self, 쿠키, 요청, 봉인, 시각):
        """콘솔 명령 하나: 2 (시각 패턴) → 3·4·5 → 6 (복호) → 7 (OP 패킷). 반환 OP 바이트"""
        # 박동이 4 개 이상 모였으면
        if len(self._박동) >= 4:
            # 점화식 맞추기
            a, b = fit_recurrence(self._박동)
            # 다음 시각 구간
            lo, hi = ladder_interval(self._박동, a, b, self.허용 + self.박동주기)
            # 명령 시각이 그 구간 밖이면
            if not (lo <= Fraction(float(시각)) <= hi):
                # 2 단계 거부
                raise 관문거부(2, "명령 시각이 점화식 사다리 구간 밖 (콘솔 시각 패턴 어긋남)")
        # 3·4·5 단계
        k, 세션, 키 = self.세션열기(쿠키, 요청)
        # 6 단계: 봉인을 풀어 명령 내용(JSON)
        평 = json.loads(unseal(키, 봉인, 요청).decode())
        # 명령 종류
        종류 = 평.get("종류")
        # 모르는 종류면
        if 종류 not in 명령종류:
            # 6 단계 거부
            raise 관문거부(6, "모르는 명령")
        # 목표 좌표
        x, y = float(평.get("x", 0.0)), float(평.get("y", 0.0))
        # 범위·nan 검사
        if not all(abs(v) < 10 and v == v for v in (x, y)):
            raise 관문거부(6, "목표 값 범위")
        # 이 쿠키는 다 썼다 (한 번만 쓸 수 있게 순서를 올림)
        self._순서 += 1                                         # 이 쿠키는 다 썼다 (한 번만)
        # OP 순번 +1
        self._op순번 += 1
        # 7 단계: OP 패킷 몸 (표시, 관절 수, 순번, 종류, x, y)
        몸 = struct.pack("<IIQIdd", MAG_OP, self.n, self._op순번, 명령종류[종류], x, y)
        # 몸 + 조작 열쇠 HMAC 서명
        op = 몸 + hmac.new(self._조작열쇠, 몸, hashlib.sha256).digest()
        # 감사 기록
        self.기록.append((7, 종류, self._op순번))
        # 패킷
        return op

    # 묻기: 8 단계 DB 질의
    def 묻기(self, db, 표, 열쇠값):
        return safe_query(db, 표, 열쇠값)

    # 불투명경로: 9 단계 RSA 확인
    def 불투명경로(self, 묶음, 서명):
        return self.rsa.확인(묶음, 서명)


# 콘솔: 사람이 쓰는 조작 화면 쪽 (시험용 흉내)
class 콘솔:
    """조작 콘솔 쪽 (사람이 쓰는 화면). 쿠키를 받고, 미래값 키는 관문이 세션을 열 때 준 것을 쓴다"""

    def __init__(self, 관):
        # 관문
        self.관 = 관

    # 보냄: 명령 하나를 (쿠키, 요청, 봉인) 으로 만든다
    def 보냄(self, 종류, 시각, x=0.0, y=0.0):
        # 쿠키 받기
        쿠키 = self.관.쿠키발급()
        # 요청 내용
        요청 = json.dumps({"콘솔": "A", "시각": 시각}).encode()
        # 세션을 열어 응답 키 받기 (실제로는 안전한 통신 위에서 받는다)
        _, _, 키 = self.관.세션열기(쿠키, 요청)          # 실제로는 TLS 위에서 세션 열기 응답으로 받는 키
        # 명령을 응답 키로 봉인
        봉인 = seal(키, json.dumps({"종류": 종류, "x": x, "y": y}).encode(), 요청)
        # 세 가지를 돌려준다 (관문.명령 에 넘김)
        return 쿠키, 요청, 봉인
