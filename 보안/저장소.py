# [초보 안내] 이 파일은 데이터베이스(판정.db)에 결과를 안전하게 저장하고 읽는 도구.
# DB 의 표마다 'key(열쇠) → value(값)' 두 칸만 쓴다. 값은 JSON 글자로만 저장한다.
# SQL 주입(남이 글자에 SQL 명령을 섞어 넣는 공격)을 막으려고 표 이름은 허용 목록에서만 고르고, 값은 ? 자리로 넣는다.
# 출처: [S43] OWASP SQL 주입 방지 — 자리표시자 쿼리·표 이름 허용 목록 — 출처.md
"""저장소 — DB key → value 의 보안 조각 (판정.db)

  · 테이블 이름은 허용 목록에서만 (SQL에 문자열로 끼워 넣는 유일한 부분이므로)
  · 키는 형식 검사 (글자·숫자·한글·. + : / - _ , 길이 1~200)
  · 값은 JSON 만 (pickle 금지 — DB를 읽는 쪽이 임의 코드를 실행하지 않도록), NaN 거부
  · 모든 질의는 매개변수(?) 바인딩, 읽기는 읽기 전용 연결(mode=ro) 가능
잘못된 키·값은 raise 하지 않고 거부 목록으로 돌려준다.
"""
# json: 값을 JSON 글자로 바꾸기
import json
# re: 정규식 (키 모양 검사)
import re
# sqlite3: 파일 하나짜리 데이터베이스
import sqlite3

# 허용_테이블: 쓸 수 있는 표 이름 목록 (표 이름은 SQL 문 안에 글자로 들어가므로 정해진 것만 허용)
허용_테이블 = frozenset({"전체검증", "패턴검증", "틀검증", "위험변수", "예외목록", "비교실험", "확인", "인증구간", "가속",
                      "퍼징", "호환검증", "백엔드기록", "백엔드검증",
                      "로봇기록", "로봇위험변수", "로봇비교실험", "로봇퍼징", "로봇검증",
                      "로봇커널", "로봇변이", "로봇커버리지", "인증자료",
                      "로봇고차퍼징", "로봇고차검증", "장치특성", "로봇실시간", "로봇궤적비교", "로봇틀비교", "장치검증", "로봇증명", "로봇러스트변이", "로봇러스트검증", "로봇구간검증", "로봇변형검증", "로봇패턴검증", "로봇세션검증", "격리검증",
                      "로봇공간검증", "로봇공간증명", "로봇공간구간검증", "로봇공간퍼징", "로봇펌웨어검증", "로봇공간장치검증", "로봇공간HIL", "로봇공간틀비교", "로봇공간변이", "웹검증",
                      "예외금고", "금고검증", "로봇오계비교", "로봇오계검증", "로봇오계틀비교", "로봇오계러스트변이", "로봇오계러스트검증"})
# 키형식: 키는 글자·숫자·한글과 몇 가지 기호만, 길이 1~200
키형식 = re.compile(r"^[\w가-힣.+:/\-,()]{1,200}$")


# 열기(경로, 읽기전용): DB 파일을 연다
def 열기(경로, 읽기전용=False):
    # 읽기 전용이면
    if 읽기전용:
        # mode=ro (read only) 로 연다 — 실수로 써도 DB 가 막는다
        return sqlite3.connect(f"file:{경로}?mode=ro", uri=True)
    # 보통 연결
    return sqlite3.connect(경로)


# 저장(db, 테이블, 행들, 비우기): (키, 값) 목록을 저장한다. 문제 있는 행은 저장하지 않고 거부 목록으로 돌려준다.
def 저장(db, 테이블, 행들, 비우기=False):
    """행들: (key, value) 목록. 반환: 거부된 (key, 사유) 목록."""
    # 모르는 표 이름이면 전부 거부
    if 테이블 not in 허용_테이블:
        return [("*", f"허용되지 않은 테이블 {테이블!r}")]
    # 거부 목록, 통과 목록
    거부, 통과 = [], []
    # 행마다
    for k, v in 행들:
        # 키 모양이 틀리면
        if not (isinstance(k, str) and 키형식.match(k)):
            # 거부
            거부.append((k, "키 형식 위반"))
            continue
        # 값을 JSON 으로 바꿔 본다 (nan·무한대 금지)
        try:
            통과.append((k, json.dumps(v, ensure_ascii=False, allow_nan=False)))
        # JSON 으로 못 바꾸는 값이면 거부
        except (TypeError, ValueError) as e:
            거부.append((k, f"JSON 불가: {type(e).__name__}"))
    # 표가 없으면 만든다
    db.execute(f"CREATE TABLE IF NOT EXISTS {테이블} (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    # 비우기면 기존 행을 모두 지운다
    if 비우기:
        db.execute(f"DELETE FROM {테이블}")
    # 통과한 행들을 한꺼번에 저장 (? 자리에 값이 따로 들어간다)
    db.executemany(f"INSERT OR REPLACE INTO {테이블} VALUES (?, ?)", 통과)
    # 확정
    db.commit()
    # 거부 목록
    return 거부


# 접두지우기: 키가 어떤 글자로 시작하는 행만 지운다 (시험이 자기 기록만 새로 쓰도록)
def 접두지우기(테이블, 접두, 경로=None):
    """테이블에서 키가 접두로 시작하는 행을 지운다 (시험이 자기 몫만 새로 쓰도록). LIKE 의 특수문자는 이스케이프."""
    # os: 경로
    import os
    # 표 이름·접두 모양 검사
    if 테이블 not in 허용_테이블 or not (isinstance(접두, str) and 키형식.match(접두)):
        return False
    # DB 열기 (경로를 안 주면 프로젝트의 판정.db)
    db = 열기(경로 or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "판정.db"))
    try:
        # 표가 없으면 만든다
        db.execute(f"CREATE TABLE IF NOT EXISTS {테이블} (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        # LIKE 에서 특별한 뜻을 가진 글자(%, _, \)를 보통 글자로 바꾼다 (이스케이프)
        이스케이프 = 접두.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        # 그 접두로 시작하는 행 지우기
        db.execute(f"DELETE FROM {테이블} WHERE key LIKE ? ESCAPE '\\'", (이스케이프 + "%",))
        # 확정
        db.commit()
    # 반드시 닫는다
    finally:
        db.close()
    # 성공
    return True


# 읽기(db, 테이블, 키): 한 행의 값을 읽어 JSON 을 되살린다 (없으면 None)
def 읽기(db, 테이블, 키):
    # 표 이름·키 모양 검사
    if 테이블 not in 허용_테이블 or not (isinstance(키, str) and 키형식.match(키)):
        return None
    # ? 자리로 키를 넣어 찾는다
    행 = db.execute(f"SELECT value FROM {테이블} WHERE key = ?", (키,)).fetchone()
    # 없으면 None, 있으면 JSON 해석
    return None if 행 is None else json.loads(행[0])


# 기록(테이블, 행들): 판정.db 를 열어 저장하고 닫는 한 줄짜리 편의 함수 (시험 스크립트들이 쓴다)
def 기록(테이블, 행들, 비우기=True, 경로=None):
    """판정.db 에 한 번에 저장하고 닫는다 (테스트·확인 스크립트용). 반환: 거부 목록."""
    # os: 경로
    import os
    # DB 열기
    db = 열기(경로 or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "판정.db"))
    try:
        # 저장
        return 저장(db, 테이블, 행들, 비우기)
    finally:
        # 반드시 닫는다
        db.close()
