# [초보 안내] 블랙박스 — 비행기 블랙박스처럼 안전 판정 기록을 남기되, 누가 몰래 고치면 드러나게 한다.
# 해시 사슬: 각 줄의 해시에 앞 줄의 해시를 섞는다. 한 줄을 고치면 그 뒤의 모든 해시가 어긋난다.
# HMAC 서명: 비밀 열쇠로 찍는 도장. 비밀 없이 사슬을 통째로 새로 만들어도 도장이 맞지 않는다.
"""블랙박스 — 안전 판정 기록을 고칠 수 없게(고치면 드러나게) 남긴다: 해시 사슬 + HMAC 서명, 판정.db 로봇기록 테이블

    줄 i:  해시_i = SHA-256(해시_{i−1} ‖ 기록_i 의 JSON)        (해시_{−1} = 세션 이름의 해시)
           서명_i = HMAC-SHA256(비밀, 해시_i)
    검증: 처음부터 다시 계산해 해시·서명이 맞지 않는 첫 줄을 돌려준다 (줄 하나를 고치면 그 줄부터, 지우거나 끼워 넣으면
          그 자리부터 어긋난다). 비밀 없이 사슬만 새로 만들면 서명이 맞지 않는다.
    저장: 보안.저장소 (테이블 허용 목록 · 키 형식 · JSON 만 · 매개변수 바인딩) 를 그대로 쓴다.
비밀은 기본으로 프로세스마다 새로 만든다 (틀.봉인과 같다). 장기 보관이면 바깥의 키 관리에서 받아 넘긴다.
"""
# hashlib: SHA-256 해시
import hashlib
# hmac: 비밀 열쇠 서명
import hmac
# json: 기록을 글자로
import json
# os: 난수·경로
import os

# DB 저장 도구
from 보안 import 저장소

# _비밀: 이 프로세스의 서명용 비밀 (실행할 때마다 새로)
_비밀 = os.urandom(32)


# _글(기록): 기록을 늘 같은 모양의 JSON 글자로 (열쇠 정렬, 공백 없음) — 같은 기록이면 같은 글자
def _글(기록):
    return json.dumps(기록, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))


# 사슬(기록들): 기록마다 해시와 서명을 붙인 줄 목록을 만든다
def 사슬(기록들, 세션="세션", 비밀=None):
    """기록들 (JSON 가능한 값) → 줄들 [(key, {"기록", "해시", "서명"})]"""
    # 비밀을 안 주면 프로세스 비밀
    비밀 = 비밀 or _비밀
    # 맨 처음 '앞 해시' 는 세션 이름의 해시
    앞 = hashlib.sha256(세션.encode()).hexdigest()
    # 줄 목록
    줄들 = []
    # 기록마다
    for i, r in enumerate(기록들):
        # 해시 = SHA-256(앞 해시 + 구분자 + 이번 기록)
        h = hashlib.sha256((앞 + "\x00" + _글(r)).encode()).hexdigest()
        # (키, {기록, 해시, 서명}) 줄을 만든다
        줄들.append((f"로봇기록.{세션}.{i:07d}", {"기록": r, "해시": h, "서명": hmac.new(비밀, h.encode(), hashlib.sha256).hexdigest()}))
        # 이번 해시가 다음 줄의 '앞 해시'
        앞 = h
    # 줄들
    return 줄들


# 검증(줄들): 처음부터 다시 계산해서 처음으로 어긋난 줄 번호를 돌려준다 (모두 맞으면 None)
def 검증(줄들, 세션="세션", 비밀=None):
    """첫 번째로 어긋난 줄 번호 (모두 맞으면 None)"""
    # 비밀
    비밀 = 비밀 or _비밀
    # 시작 해시
    앞 = hashlib.sha256(세션.encode()).hexdigest()
    # 줄마다
    for i, (키, v) in enumerate(줄들):
        try:
            # 해시를 다시 계산
            h = hashlib.sha256((앞 + "\x00" + _글(v["기록"])).encode()).hexdigest()
            # 키 번호·해시·서명이 모두 맞는가 (compare_digest = 시간차 공격을 막는 비교)
            맞음 = (키 == f"로봇기록.{세션}.{i:07d}" and hmac.compare_digest(h, v["해시"])
                  and hmac.compare_digest(v["서명"], hmac.new(비밀, h.encode(), hashlib.sha256).hexdigest()))
        # 모양이 깨진 줄
        except (KeyError, TypeError, ValueError):
            맞음 = False
        # 어긋났으면
        if not 맞음:
            # 그 줄 번호
            return i
        # 다음 줄로
        앞 = h
    # 모두 맞음
    return None


# 기록으로: 블랙박스기록 패턴이 모은 튜플들을 JSON 사전 목록으로
def 기록으로(블랙박스기록들):
    """블랙박스기록 패턴의 상태 (시각, q, 종류, 속도) → JSON 값"""
    return [{"시각": t, "q": list(q) if q else None, "결과": 종류, "속도": list(v)} for t, q, 종류, v in 블랙박스기록들]


# 봉인저장: 사슬을 만들어 DB 에 저장한다. 돌려줌: (줄 수, 거부 목록)
def 봉인저장(블랙박스기록들, 세션="세션", 경로=None, 비밀=None):
    """반환: (줄 수, 저장 거부 목록)"""
    # 사슬 만들기
    줄들 = 사슬(기록으로(블랙박스기록들), 세션, 비밀)
    # DB 열기
    db = 저장소.열기(경로 or _기본경로())
    # 같은 세션의 옛 줄을 먼저 지운다 (옛 꼬리가 남아 섞이지 않게)
    try:                                                     # 같은 세션의 옛 줄을 지우고 새 사슬을 (남은 꼬리가 섞이지 않게)
        # 표가 없으면 만들기
        db.execute("CREATE TABLE IF NOT EXISTS 로봇기록 (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        # 그 세션 줄 지우기 (? 자리 바인딩)
        db.execute("DELETE FROM 로봇기록 WHERE key LIKE ?", (f"로봇기록.{세션}.%",))
        # 저장
        거부 = 저장소.저장(db, "로봇기록", 줄들)
    # 반드시 닫기
    finally:
        db.close()
    # 결과
    return len(줄들), 거부


# _기본경로: 프로젝트의 판정.db
def _기본경로():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "판정.db")


# 읽어검증: DB 에서 그 세션의 줄을 순서대로 읽어 검증한다
def 읽어검증(세션="세션", 경로=None, 비밀=None):
    """DB 에서 그 세션의 줄을 순서대로 읽어 검증 → (줄 수, 첫 어긋난 줄 또는 None)"""
    # 읽기 전용으로 연다
    db = 저장소.열기(경로 or _기본경로(), 읽기전용=True)
    try:
        # 키 순서대로 읽기
        행들 = db.execute("SELECT key, value FROM 로봇기록 WHERE key LIKE ? ORDER BY key", (f"로봇기록.{세션}.%",)).fetchall()
    finally:
        # 닫기
        db.close()
    # (키, 값 사전) 목록
    줄들 = [(k, json.loads(v)) for k, v in 행들]
    # (줄 수, 첫 어긋난 줄)
    return len(줄들), 검증(줄들, 세션, 비밀)
