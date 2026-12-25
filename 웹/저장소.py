# [초보 안내] 웹 서비스의 데이터베이스 (SQLite 파일 웹.db). 표는 크게 넷으로 나뉜다:
#   계정   — 사용자 · 세션 · 로그인 시도 · 비밀번호 재설정 토큰            (웹/계정.py 가 씀)
#   로봇   — 팔 · 안전설정 · 시나리오 · 실행                               (이 파일)
#   게시판 — 게시글 · 댓글                                                  (웹/게시판.py)
#   서비스 — 파일(데이터 저장소) · 구독 · 결제                              (웹/자료실.py, 웹/구독.py)
# 로봇 자료에는 '주인_id' 가 있다. NULL 이면 모두가 보는 기본 자료(고칠 수 없음), 값이 있으면 그 사용자만 보고 고친다.
# 검증 증거 DB(판정.db)와는 따로 둔다 — 판정.db 는 시험이 쓰는 기록이라 화면에서 고치면 안 되기 때문.
# 출처: [S43] OWASP SQL 주입 방지 — 값은 늘 자리표시자(?)로 넘기고, 표·열 이름은 코드에 박아 둔 것만 쓴다 — 출처.md
"""웹.저장소 — 스키마와 연결, 로봇 자료(팔·안전설정·시나리오·실행) CRUD. 모든 함수는 '나'(현재 사용자)를 받아 권한을 본다."""
import json
import os
import sqlite3
import time

from 웹 import 이메일함 as 이메일함모듈

여기 = os.path.dirname(os.path.abspath(__file__))
기본경로 = os.path.join(여기, "웹.db")
# 스키마 판본 (표 모양이 바뀌면 올린다 — 옛 DB 를 열면 안내하고 멈춘다)
판본 = 4

_스키마 = """
CREATE TABLE IF NOT EXISTS 판본정보 (판본 INTEGER NOT NULL);

-- 계정 --------------------------------------------------------------
CREATE TABLE IF NOT EXISTS 사용자 (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    아이디      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    이메일      TEXT NOT NULL UNIQUE COLLATE NOCASE,          -- 지문 e1$HMAC(이메일) — 평문 아님 (웹/이메일함.py)
    이메일잠금  BLOB,                                -- AES-GCM(이메일), 열쇠는 DB 밖 — 메일 보내기 · 화면 표시
    비밀번호    TEXT NOT NULL,                       -- scrypt$N$r$p$소금$해시 (원문은 어디에도 남기지 않음)
    역할        TEXT NOT NULL DEFAULT '사용자' CHECK (역할 IN ('사용자', '관리자')),
    상태        TEXT NOT NULL DEFAULT '정상' CHECK (상태 IN ('정상', '정지')),
    요금제      TEXT NOT NULL DEFAULT '무료',
    금고key     TEXT,                                -- 가입 때 개인정보를 넣은 예외 금고 기록의 key (없으면 옛 사용자)
    개인지문    TEXT,                                -- 개인정보(아이디|이메일)의 블라인드 지문 — 세션 유지 대조용
    만든때      REAL NOT NULL,
    마지막로그인 REAL
);
CREATE TABLE IF NOT EXISTS 세션 (
    토큰해시    TEXT PRIMARY KEY,                     -- 쿠키 값의 SHA-256 (DB 가 새어도 세션을 훔칠 수 없게)
    사용자_id   INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE,
    만든때      REAL NOT NULL,
    마지막      REAL NOT NULL,
    만료        REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 로그인시도 (
    아이디      TEXT NOT NULL COLLATE NOCASE,
    주소        TEXT NOT NULL,
    시각        REAL NOT NULL,
    성공        INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS 로그인시도_아이디 ON 로그인시도(아이디, 시각);
CREATE INDEX IF NOT EXISTS 로그인시도_주소 ON 로그인시도(주소, 시각);
CREATE TABLE IF NOT EXISTS 재설정 (
    토큰해시    TEXT PRIMARY KEY,
    사용자_id   INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE,
    만료        REAL NOT NULL,
    씀          INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS 가입시도 (주소 TEXT NOT NULL, 시각 REAL NOT NULL);

-- 로봇 --------------------------------------------------------------
CREATE TABLE IF NOT EXISTS 팔 (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    주인_id INTEGER REFERENCES 사용자(id) ON DELETE CASCADE,
    이름    TEXT NOT NULL,
    설명    TEXT NOT NULL DEFAULT '',
    정의    TEXT NOT NULL,              -- JSON: 축·종류·링크·관절하한·관절상한·작업하한·작업상한·표면높이
    만든때  REAL NOT NULL,
    고친때  REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS 팔_이름 ON 팔(ifnull(주인_id, 0), 이름);
CREATE TABLE IF NOT EXISTS 안전설정 (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    주인_id INTEGER REFERENCES 사용자(id) ON DELETE CASCADE,
    이름    TEXT NOT NULL,
    설명    TEXT NOT NULL DEFAULT '',
    정의    TEXT NOT NULL,              -- JSON: 한계(환경) · 판정기 허용치 · 센서·장치 모델
    만든때  REAL NOT NULL,
    고친때  REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS 안전설정_이름 ON 안전설정(ifnull(주인_id, 0), 이름);
CREATE TABLE IF NOT EXISTS 시나리오 (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    주인_id     INTEGER REFERENCES 사용자(id) ON DELETE CASCADE,
    이름        TEXT NOT NULL,
    팔_id       INTEGER NOT NULL REFERENCES 팔(id) ON DELETE RESTRICT,
    안전설정_id INTEGER NOT NULL REFERENCES 안전설정(id) ON DELETE RESTRICT,
    정의        TEXT NOT NULL,          -- JSON: 시작·목표·주기수·고장·금지구·접촉·추적기·편향·씨앗
    메모        TEXT NOT NULL DEFAULT '',
    만든때      REAL NOT NULL,
    고친때      REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS 시나리오_이름 ON 시나리오(ifnull(주인_id, 0), 이름);
CREATE TABLE IF NOT EXISTS 실행 (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    주인_id     INTEGER REFERENCES 사용자(id) ON DELETE CASCADE,
    시나리오_id INTEGER NOT NULL REFERENCES 시나리오(id) ON DELETE CASCADE,
    시각        REAL NOT NULL,
    입력        TEXT NOT NULL,          -- JSON: 그 실행에 쓴 팔·안전설정·시나리오·해석된 환경·판정기 설정·코드 지문 전체
    요약        TEXT NOT NULL,          -- JSON: 위반·첫 정지·결과 종류 수·도달 거리·걸린 시간
    궤적        TEXT NOT NULL,          -- JSON: 장면 + 주기마다 한 줄 (받은 패킷·판정·참 상태)
    크기        INTEGER NOT NULL        -- 바이트 (저장 용량 계산용)
);
CREATE INDEX IF NOT EXISTS 실행_시나리오 ON 실행(시나리오_id);
CREATE INDEX IF NOT EXISTS 실행_주인 ON 실행(주인_id, 시각);

-- 게시판 ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS 게시글 (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    작성자_id INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE,
    분류      TEXT NOT NULL CHECK (분류 IN ('공지', '질문', '공유', '버그', '자유')),
    제목      TEXT NOT NULL,
    본문      TEXT NOT NULL,
    고정      INTEGER NOT NULL DEFAULT 0,
    실행_id   INTEGER REFERENCES 실행(id) ON DELETE SET NULL,
    조회수    INTEGER NOT NULL DEFAULT 0,
    만든때    REAL NOT NULL,
    고친때    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS 게시글_때 ON 게시글(고정 DESC, 만든때 DESC);
CREATE TABLE IF NOT EXISTS 댓글 (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    글_id     INTEGER NOT NULL REFERENCES 게시글(id) ON DELETE CASCADE,
    작성자_id INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE,
    본문      TEXT NOT NULL,
    만든때    REAL NOT NULL,
    고친때    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS 댓글_글 ON 댓글(글_id, 만든때);
CREATE TABLE IF NOT EXISTS 글쓰기시도 (사용자_id INTEGER NOT NULL, 시각 REAL NOT NULL);

-- 서비스 ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS 파일 (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    주인_id  INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE,
    이름     TEXT NOT NULL,
    종류     TEXT NOT NULL,
    크기     INTEGER NOT NULL,
    해시     TEXT NOT NULL,             -- SHA-256 (내려받을 때 깨지지 않았는지 확인)
    내용     BLOB NOT NULL,
    설명     TEXT NOT NULL DEFAULT '',
    만든때   REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS 파일_주인 ON 파일(주인_id);
CREATE TABLE IF NOT EXISTS 구독 (
    사용자_id INTEGER PRIMARY KEY REFERENCES 사용자(id) ON DELETE CASCADE,
    요금제    TEXT NOT NULL,
    상태      TEXT NOT NULL CHECK (상태 IN ('활성', '해지예정')),
    시작      REAL NOT NULL,
    끝        REAL NOT NULL               -- 이번 결제 기간이 끝나는 때
);
CREATE TABLE IF NOT EXISTS 결제 (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    사용자_id INTEGER REFERENCES 사용자(id) ON DELETE SET NULL,   -- 탈퇴해도 회계 기록은 남김
    주문번호  TEXT NOT NULL UNIQUE,
    종류      TEXT NOT NULL DEFAULT '요금제' CHECK (종류 IN ('요금제', '크레딧')),  -- 구독 요금제 결제 / 사용량 크레딧 충전
    요금제    TEXT NOT NULL,              -- 종류='요금제'면 요금제 이름, '크레딧'이면 크레딧 팩 이름
    크레딧    INTEGER NOT NULL DEFAULT 0, -- 종류='크레딧'일 때 충전되는 크레딧 수
    금액      INTEGER NOT NULL,
    상태      TEXT NOT NULL CHECK (상태 IN ('대기', '완료', '실패', '취소')),
    수단      TEXT NOT NULL,
    결제키    TEXT,
    응답      TEXT NOT NULL DEFAULT '{}',
    만든때    REAL NOT NULL,
    완료때    REAL
);
CREATE INDEX IF NOT EXISTS 결제_사용자 ON 결제(사용자_id, 만든때);

-- 사용량 크레딧 원장 (충전 +, 소비 −). 잔액은 줄마다 그 순간의 누적액을 함께 적어 감사·조회가 쉽다.
CREATE TABLE IF NOT EXISTS 크레딧원장 (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    사용자_id INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE,
    변화      INTEGER NOT NULL,          -- +충전 / −소비
    잔액      INTEGER NOT NULL,          -- 이 줄 적용 뒤 잔액 (0 이상)
    사유      TEXT NOT NULL,
    결제_id   INTEGER REFERENCES 결제(id) ON DELETE SET NULL,  -- 충전이면 그 결제
    시각      REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS 크레딧_사용자 ON 크레딧원장(사용자_id, id);

-- 계산 서비스 (연구 · 오라클 · Lean) -----------------------------------
CREATE TABLE IF NOT EXISTS 계산기록 (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    주인_id  INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE,
    종류     TEXT NOT NULL CHECK (종류 IN ('연구', '오라클', 'Lean')),
    요청     TEXT NOT NULL,             -- JSON
    결과     TEXT NOT NULL,             -- JSON
    성공     INTEGER NOT NULL,
    시각     REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS 계산기록_주인 ON 계산기록(주인_id, 시각);

-- 이중 인증 -----------------------------------------------------------
CREATE TABLE IF NOT EXISTS 이중인증 (
    사용자_id INTEGER PRIMARY KEY REFERENCES 사용자(id) ON DELETE CASCADE,
    비밀      BLOB NOT NULL,            -- AES-GCM 으로 잠근 TOTP 비밀 (열쇠는 DB 밖의 파일)
    켬        INTEGER NOT NULL,
    마지막칸  INTEGER NOT NULL          -- 마지막으로 쓴 시간 칸 (같은 코드를 두 번 못 쓰게)
);
CREATE TABLE IF NOT EXISTS 복구코드 (해시 TEXT PRIMARY KEY, 사용자_id INTEGER NOT NULL REFERENCES 사용자(id) ON DELETE CASCADE);
"""


# 저장소오류: 화면에 그대로 보여 줄 수 있는 오류 (상태 코드 포함)
class 저장소오류(Exception):
    def __init__(self, 상태, 말):
        super().__init__(말)
        self.상태, self.말 = 상태, 말


# 열기(경로): DB 를 열고 표를 만든다. 외래 키 검사를 켠다 (SQLite 는 기본으로 꺼져 있음)
def 열기(경로=None):
    db = sqlite3.connect(경로 or 기본경로, check_same_thread=False)
    db.row_factory = 이메일함모듈.행공장(경로 or 기본경로)      # r["이메일"] 은 읽을 때만 풀림 (DB 에는 지문 + 암호문)
    db.execute("PRAGMA foreign_keys = ON")
    # 옛 판본(표 모양이 다른) DB 인지 먼저 본다
    옛 = db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = '팔'").fetchone()
    표판본 = db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = '판본정보'").fetchone()
    if 옛 and not 표판본:
        db.close()
        raise RuntimeError(f"옛 판본 웹 DB 입니다 ({경로 or 기본경로}). 지우고 다시 켜면 새로 만듭니다.")
    if db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name = '사용자'").fetchone():
        이메일함모듈.이전(db, 경로 or 기본경로)                  # 옛 DB: 이메일잠금 칸 더하기 + 평문 이메일 → 지문 + 암호문 (스키마보다 먼저)
    db.executescript(_스키마)
    r = db.execute("SELECT 판본 FROM 판본정보").fetchone()
    if r is None:
        with db:
            db.execute("INSERT INTO 판본정보 (판본) VALUES (?)", (판본,))
    elif r[0] != 판본:
        db.close()
        raise RuntimeError(f"웹 DB 판본 {r[0]} ≠ 코드 판본 {판본} — 지우고 다시 켜면 새로 만듭니다.")
    return db


# 읽기연결(경로): 읽기만 하는 연결 (웹틀의 '읽기풀' 일꾼마다 하나). query_only 라 실수로 쓰려 하면 오류가 난다.
def 읽기연결(경로=None):
    db = sqlite3.connect(경로 or 기본경로, check_same_thread=False)
    db.row_factory = 이메일함모듈.행공장(경로 or 기본경로)
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 5000")
    db.execute("PRAGMA query_only = ON")
    return db


# 쓰기연결(경로): 쓰기 액터가 쓰는 연결 하나. WAL(읽기와 쓰기가 서로 막지 않음) + 트랜잭션은 직접 연다(BEGIN/COMMIT).
def 쓰기연결(경로=None):
    db = 열기(경로)
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("PRAGMA synchronous = NORMAL")
    db.execute("PRAGMA busy_timeout = 5000")
    db.isolation_level = None
    return db


class 묶음연결:
    """한 요청 = 한 트랜잭션. 도메인 함수 안의 'with db:' 는 아무것도 하지 않고(중간 커밋 없음), 틀이 요청 끝에 COMMIT/ROLLBACK 한다.
    (메멘토: 요청 시작이 저장점 — 패턴의 결함(칸오류)이면 요청이 바꾼 것을 모두 되돌린다)"""

    def __init__(self, db):
        self._db = db

    def execute(self, *a):
        return self._db.execute(*a)

    def executemany(self, *a):
        return self._db.executemany(*a)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


# 제이슨(값): DB 에 넣을 JSON 글 (NaN·무한 금지)
def 제이슨(값):
    return json.dumps(값, ensure_ascii=False, allow_nan=False)


# _행(row, 펼칠): sqlite3.Row → 사전. JSON 칸은 되살린다
def _행(row, 펼칠=("정의",)):
    d = dict(row)
    for k in 펼칠:
        if k in d and isinstance(d[k], str):
            d[k] = json.loads(d[k])
    return d


# ── 권한 도우미 ─────────────────────────────────────────────────────
# 볼수있음(나, 주인_id): 기본 자료(주인 없음) · 내 것 · 관리자
def 볼수있음(나, 주인_id):
    return 주인_id is None or (나 is not None and (나["id"] == 주인_id or 나["역할"] == "관리자"))


# 고칠수있음(나, 주인_id): 내 것 · 관리자 (기본 자료는 관리자도 고치지 않는다 — 시험과 같은 기준이라서)
def 고칠수있음(나, 주인_id):
    return 주인_id is not None and 나 is not None and (나["id"] == 주인_id or 나["역할"] == "관리자")


# 로그인필요(나)
def 로그인필요(나):
    if 나 is None:
        raise 저장소오류(401, "로그인이 필요합니다")


# ── 공통 CRUD (팔 · 안전설정) ───────────────────────────────────────
# 표 이름은 이 목록에 있는 것만 SQL 에 들어간다
_자원표 = {"팔": "팔", "안전설정": "안전설정"}


def 목록(db, 표, 나):
    t = _자원표[표]
    if 나 is None:
        rows = db.execute(f"SELECT * FROM {t} WHERE 주인_id IS NULL ORDER BY 이름")
    elif 나["역할"] == "관리자":
        rows = db.execute(f"SELECT * FROM {t} ORDER BY 주인_id IS NOT NULL, 이름")
    else:
        rows = db.execute(f"SELECT * FROM {t} WHERE 주인_id IS NULL OR 주인_id = ? ORDER BY 주인_id IS NOT NULL, 이름", (나["id"],))
    return [dict(_행(r), 기본=r["주인_id"] is None) for r in rows]


def 읽기(db, 표, i, 나):
    t = _자원표[표]
    r = db.execute(f"SELECT * FROM {t} WHERE id = ?", (i,)).fetchone()
    # 남의 자료는 '없음' 과 똑같이 대답한다 (있는지조차 알려 주지 않음)
    if r is None or not 볼수있음(나, r["주인_id"]):
        raise 저장소오류(404, f"{표} {i} 없음")
    return dict(_행(r), 기본=r["주인_id"] is None)


def 만들기(db, 표, 나, 이름, 설명, 정의, 공용=False):
    t = _자원표[표]
    if not 공용:
        로그인필요(나)
    지금 = time.time()
    try:
        with db:
            c = db.execute(f"INSERT INTO {t} (주인_id, 이름, 설명, 정의, 만든때, 고친때) VALUES (?, ?, ?, ?, ?, ?)",
                           (None if 공용 else 나["id"], 이름, 설명, 제이슨(정의), 지금, 지금))
    except sqlite3.IntegrityError:
        raise 저장소오류(409, f"이름 '{이름}' 인 {표}이(가) 이미 있음") from None
    return c.lastrowid


def 고치기(db, 표, i, 나, 이름, 설명, 정의):
    t = _자원표[표]
    r = 읽기(db, 표, i, 나)
    if not 고칠수있음(나, r["주인_id"]):
        raise 저장소오류(403, f"기본 {표}은(는) 고칠 수 없음 — 복사해서 새로 만드세요")
    try:
        with db:
            db.execute(f"UPDATE {t} SET 이름 = ?, 설명 = ?, 정의 = ?, 고친때 = ? WHERE id = ?", (이름, 설명, 제이슨(정의), time.time(), i))
    except sqlite3.IntegrityError:
        raise 저장소오류(409, f"이름 '{이름}' 인 {표}이(가) 이미 있음") from None


def 지우기(db, 표, i, 나):
    t = _자원표[표]
    r = 읽기(db, 표, i, 나)
    if not 고칠수있음(나, r["주인_id"]):
        raise 저장소오류(403, f"기본 {표}은(는) 지울 수 없음")
    try:
        with db:
            db.execute(f"DELETE FROM {t} WHERE id = ?", (i,))
    except sqlite3.IntegrityError:
        raise 저장소오류(409, f"이 {표}을(를) 쓰는 시나리오가 있어 지울 수 없음 — 시나리오를 먼저 지우세요") from None


# ── 시나리오 ────────────────────────────────────────────────────────
_시나리오질의 = """SELECT s.*, 팔.이름 AS 팔이름, 안전설정.이름 AS 안전설정이름,
                  (SELECT COUNT(*) FROM 실행 WHERE 실행.시나리오_id = s.id) AS 실행수
                  FROM 시나리오 s JOIN 팔 ON 팔.id = s.팔_id JOIN 안전설정 ON 안전설정.id = s.안전설정_id"""


def 시나리오목록(db, 나):
    if 나 is None:
        rows = db.execute(_시나리오질의 + " WHERE s.주인_id IS NULL ORDER BY s.고친때 DESC")
    elif 나["역할"] == "관리자":
        rows = db.execute(_시나리오질의 + " ORDER BY s.주인_id IS NOT NULL, s.고친때 DESC")
    else:
        rows = db.execute(_시나리오질의 + " WHERE s.주인_id IS NULL OR s.주인_id = ? ORDER BY s.주인_id IS NOT NULL, s.고친때 DESC", (나["id"],))
    return [dict(_행(r), 기본=r["주인_id"] is None) for r in rows]


def 시나리오읽기(db, i, 나):
    r = db.execute(_시나리오질의 + " WHERE s.id = ?", (i,)).fetchone()
    if r is None or not 볼수있음(나, r["주인_id"]):
        raise 저장소오류(404, f"시나리오 {i} 없음")
    return dict(_행(r), 기본=r["주인_id"] is None)


def 시나리오수(db, 나):
    return db.execute("SELECT COUNT(*) FROM 시나리오 WHERE 주인_id = ?", (나["id"],)).fetchone()[0]


def 시나리오만들기(db, 나, 이름, 팔_id, 안전설정_id, 정의, 메모="", 공용=False):
    if not 공용:
        로그인필요(나)
    읽기(db, "팔", 팔_id, 나)
    읽기(db, "안전설정", 안전설정_id, 나)
    지금 = time.time()
    try:
        with db:
            c = db.execute("INSERT INTO 시나리오 (주인_id, 이름, 팔_id, 안전설정_id, 정의, 메모, 만든때, 고친때) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                           (None if 공용 else 나["id"], 이름, 팔_id, 안전설정_id, 제이슨(정의), 메모, 지금, 지금))
    except sqlite3.IntegrityError:
        raise 저장소오류(409, f"이름 '{이름}' 인 시나리오가 이미 있음") from None
    return c.lastrowid


def 시나리오고치기(db, i, 나, 이름, 팔_id, 안전설정_id, 정의, 메모=""):
    s = 시나리오읽기(db, i, 나)
    if not 고칠수있음(나, s["주인_id"]):
        raise 저장소오류(403, "기본 시나리오는 고칠 수 없음 — 복사해서 새로 만드세요")
    읽기(db, "팔", 팔_id, 나)
    읽기(db, "안전설정", 안전설정_id, 나)
    try:
        with db:
            db.execute("UPDATE 시나리오 SET 이름 = ?, 팔_id = ?, 안전설정_id = ?, 정의 = ?, 메모 = ?, 고친때 = ? WHERE id = ?",
                       (이름, 팔_id, 안전설정_id, 제이슨(정의), 메모, time.time(), i))
    except sqlite3.IntegrityError:
        raise 저장소오류(409, f"이름 '{이름}' 인 시나리오가 이미 있음") from None


def 시나리오지우기(db, i, 나):
    s = 시나리오읽기(db, i, 나)
    if not 고칠수있음(나, s["주인_id"]):
        raise 저장소오류(403, "기본 시나리오는 지울 수 없음")
    with db:
        db.execute("DELETE FROM 시나리오 WHERE id = ?", (i,))


# ── 실행 ────────────────────────────────────────────────────────────
# 실행저장(db, 나, 시나리오_id, 입력, 요약, 궤적) → id. 실행은 '돌린 사람' 의 것 (기본 시나리오를 돌려도)
def 실행저장(db, 나, 시나리오_id, 입력, 요약, 궤적, 공용=False):
    입력글, 요약글, 궤적글 = 제이슨(입력), 제이슨(요약), 제이슨(궤적)
    크기 = len(입력글.encode()) + len(요약글.encode()) + len(궤적글.encode())
    with db:
        c = db.execute("INSERT INTO 실행 (주인_id, 시나리오_id, 시각, 입력, 요약, 궤적, 크기) VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (None if 공용 else 나["id"], 시나리오_id, time.time(), 입력글, 요약글, 궤적글, 크기))
    return c.lastrowid


def 실행목록(db, 나, 시나리오_id=None):
    q = "SELECT id, 주인_id, 시나리오_id, 시각, 요약, 크기 FROM 실행 WHERE "
    if 나 is None:
        q += "주인_id IS NULL"
        인자 = []
    elif 나["역할"] == "관리자":
        q += "1 = 1"
        인자 = []
    else:
        q += "(주인_id IS NULL OR 주인_id = ?)"
        인자 = [나["id"]]
    if 시나리오_id is not None:
        q += " AND 시나리오_id = ?"
        인자.append(시나리오_id)
    return [_행(r, ("요약",)) for r in db.execute(q + " ORDER BY 시각 DESC LIMIT 200", 인자)]


# 실행읽기(db, i, 나, 공유=False): 공유=True 는 게시판 첨부로 남이 볼 때 (게시판이 첨부 여부를 먼저 확인)
def 실행읽기(db, i, 나, 공유=False):
    r = db.execute("SELECT * FROM 실행 WHERE id = ?", (i,)).fetchone()
    if r is None or not (공유 or 볼수있음(나, r["주인_id"])):
        raise 저장소오류(404, f"실행 {i} 없음")
    return _행(r, ("입력", "요약", "궤적"))


def 실행지우기(db, i, 나):
    r = 실행읽기(db, i, 나)
    if not 고칠수있음(나, r["주인_id"]):
        raise 저장소오류(403, "기본 실행 기록은 지울 수 없음")
    with db:
        db.execute("DELETE FROM 실행 WHERE id = ?", (i,))
