# [초보 안내] 게시판 — 글·댓글 CRUD, 분류·검색·쪽 나누기, 실행 결과 첨부(공유).
#   읽기는 누구나, 쓰기는 로그인한 사람만. 자기 글·댓글만 고치고 지운다 (관리자는 모두 지울 수 있음). 공지·고정은 관리자만.
#   본문은 '글' 로만 저장하고 화면도 글로만 보여 준다 (HTML 을 해석하지 않으므로 글 속 스크립트가 실행되지 않음).
#   실행 첨부: 내 실행 기록을 글에 붙이면, 그 글을 보는 사람은 그 실행을 읽기 전용으로 재생할 수 있다.
#   도배 막기: 한 사람이 1분에 글·댓글 10개까지.
"""웹.게시판 — 게시글·댓글 CRUD, 검색, 쪽, 실행 공유, 도배 제한"""
import time

from 웹.저장소 import 고칠수있음, 로그인필요, 실행읽기, 저장소오류

쪽크기 = 20
분당한도 = 10


def _도배확인(db, 나):
    지금 = time.time()
    n = db.execute("SELECT COUNT(*) FROM 글쓰기시도 WHERE 사용자_id = ? AND 시각 > ?", (나["id"], 지금 - 60)).fetchone()[0]
    if n >= 분당한도:
        raise 저장소오류(429, "너무 빨리 쓰고 있습니다 — 1분 뒤에 다시 해 주세요")
    with db:
        db.execute("INSERT INTO 글쓰기시도 (사용자_id, 시각) VALUES (?, ?)", (나["id"], 지금))
        db.execute("DELETE FROM 글쓰기시도 WHERE 시각 < ?", (지금 - 3600,))


# _like(글): LIKE 의 % _ \ 를 글자 그대로 찾게 바꾼다
def _like(글):
    return "%" + 글.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


# 글목록(db, 쪽, 찾기, 분류) → {글들, 전체, 쪽, 쪽수}
def 글목록(db, 쪽=1, 찾기="", 분류=None):
    조건, 인자 = ["1 = 1"], []
    if 분류:
        조건.append("g.분류 = ?")
        인자.append(분류)
    if 찾기:
        조건.append("(g.제목 LIKE ? ESCAPE '\\' OR g.본문 LIKE ? ESCAPE '\\')")
        인자 += [_like(찾기), _like(찾기)]
    w = " AND ".join(조건)
    전체 = db.execute(f"SELECT COUNT(*) FROM 게시글 g WHERE {w}", 인자).fetchone()[0]
    쪽 = max(1, 쪽)
    rows = db.execute(f"""SELECT g.id, g.분류, g.제목, g.고정, g.조회수, g.만든때, g.고친때, g.실행_id, u.아이디 AS 작성자,
                                (SELECT COUNT(*) FROM 댓글 WHERE 글_id = g.id) AS 댓글수
                         FROM 게시글 g JOIN 사용자 u ON u.id = g.작성자_id WHERE {w}
                         ORDER BY g.고정 DESC, g.만든때 DESC LIMIT ? OFFSET ?""", 인자 + [쪽크기, (쪽 - 1) * 쪽크기])
    return {"글들": [dict(r) for r in rows], "전체": 전체, "쪽": 쪽, "쪽수": max(1, -(-전체 // 쪽크기))}


# 글읽기(db, i, 나, 세기=True): 글 + 댓글 (볼 때마다 조회수 +1)
def 글읽기(db, i, 나, 세기=True):
    r = db.execute("SELECT g.*, u.아이디 AS 작성자 FROM 게시글 g JOIN 사용자 u ON u.id = g.작성자_id WHERE g.id = ?", (i,)).fetchone()
    if r is None:
        raise 저장소오류(404, f"글 {i} 없음")
    if 세기:
        with db:
            db.execute("UPDATE 게시글 SET 조회수 = 조회수 + 1 WHERE id = ?", (i,))
    댓글 = [dict(c, 내것=고칠수있음(나, c["작성자_id"])) for c in db.execute(
        "SELECT c.*, u.아이디 AS 작성자 FROM 댓글 c JOIN 사용자 u ON u.id = c.작성자_id WHERE 글_id = ? ORDER BY c.만든때", (i,))]
    d = dict(r)
    d["내것"] = 고칠수있음(나, r["작성자_id"])
    d["댓글"] = 댓글
    return d


def _첨부확인(db, 나, 실행_id):
    if 실행_id is None:
        return None
    if isinstance(실행_id, bool) or not isinstance(실행_id, int):
        raise 저장소오류(422, "실행_id: 정수여야 함")
    r = 실행읽기(db, 실행_id, 나)
    if r["주인_id"] is not None and r["주인_id"] != 나["id"]:
        raise 저장소오류(403, "내 실행만 첨부할 수 있습니다")
    return 실행_id


def 글쓰기(db, 나, 내용, 실행_id=None):
    로그인필요(나)
    _도배확인(db, 나)
    실행_id = _첨부확인(db, 나, 실행_id)
    지금 = time.time()
    with db:
        c = db.execute("INSERT INTO 게시글 (작성자_id, 분류, 제목, 본문, 고정, 실행_id, 만든때, 고친때) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (나["id"], 내용["분류"], 내용["제목"], 내용["본문"], int(내용["고정"]), 실행_id, 지금, 지금))
    return c.lastrowid


def 글고치기(db, i, 나, 내용, 실행_id=None):
    로그인필요(나)
    r = db.execute("SELECT * FROM 게시글 WHERE id = ?", (i,)).fetchone()
    if r is None:
        raise 저장소오류(404, f"글 {i} 없음")
    if r["작성자_id"] != 나["id"]:
        raise 저장소오류(403, "자기 글만 고칠 수 있습니다")
    실행_id = _첨부확인(db, 나, 실행_id)
    with db:
        db.execute("UPDATE 게시글 SET 분류 = ?, 제목 = ?, 본문 = ?, 고정 = ?, 실행_id = ?, 고친때 = ? WHERE id = ?",
                   (내용["분류"], 내용["제목"], 내용["본문"], int(내용["고정"]), 실행_id, time.time(), i))


def 글지우기(db, i, 나):
    로그인필요(나)
    r = db.execute("SELECT * FROM 게시글 WHERE id = ?", (i,)).fetchone()
    if r is None:
        raise 저장소오류(404, f"글 {i} 없음")
    if not 고칠수있음(나, r["작성자_id"]):
        raise 저장소오류(403, "자기 글만 지울 수 있습니다")
    with db:
        db.execute("DELETE FROM 게시글 WHERE id = ?", (i,))


def 댓글쓰기(db, 글_id, 나, 본문):
    로그인필요(나)
    if db.execute("SELECT 1 FROM 게시글 WHERE id = ?", (글_id,)).fetchone() is None:
        raise 저장소오류(404, f"글 {글_id} 없음")
    _도배확인(db, 나)
    지금 = time.time()
    with db:
        c = db.execute("INSERT INTO 댓글 (글_id, 작성자_id, 본문, 만든때, 고친때) VALUES (?, ?, ?, ?, ?)", (글_id, 나["id"], 본문, 지금, 지금))
    return c.lastrowid


def 댓글고치기(db, i, 나, 본문):
    로그인필요(나)
    r = db.execute("SELECT * FROM 댓글 WHERE id = ?", (i,)).fetchone()
    if r is None:
        raise 저장소오류(404, f"댓글 {i} 없음")
    if r["작성자_id"] != 나["id"]:
        raise 저장소오류(403, "자기 댓글만 고칠 수 있습니다")
    with db:
        db.execute("UPDATE 댓글 SET 본문 = ?, 고친때 = ? WHERE id = ?", (본문, time.time(), i))


def 댓글지우기(db, i, 나):
    로그인필요(나)
    r = db.execute("SELECT * FROM 댓글 WHERE id = ?", (i,)).fetchone()
    if r is None:
        raise 저장소오류(404, f"댓글 {i} 없음")
    if not 고칠수있음(나, r["작성자_id"]):
        raise 저장소오류(403, "자기 댓글만 지울 수 있습니다")
    with db:
        db.execute("DELETE FROM 댓글 WHERE id = ?", (i,))


# 공유실행(db, 글_id): 글에 붙은 실행을 (누구나) 읽기 전용으로
def 공유실행(db, 글_id):
    r = db.execute("SELECT 실행_id FROM 게시글 WHERE id = ?", (글_id,)).fetchone()
    if r is None or r["실행_id"] is None:
        raise 저장소오류(404, "이 글에 붙은 실행이 없습니다")
    return 실행읽기(db, r["실행_id"], None, 공유=True)
