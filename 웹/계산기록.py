# [초보 안내] 연구·오라클·Lean 계산의 기록. 자기 것만 보고 지운다 (남의 번호는 '없음' 으로 대답).
"""계산기록 — 계산기록().한도확인 · 저장 · 목록 · 읽기 · 지우기 (한 시간 한도)"""
# json: 기록 글 / time: 한 시간 창
import json
import time

from 웹 import 구독
from 웹.저장소 import 저장소오류, 제이슨


class 계산기록:
    # ── 전역상수 (default · 미분연산자) ──
    시간한도 = {"무료": 30, "프로": 200, "팀": 600}
    Lean배수 = 8                  # Lean 은 고칠 때마다 다시 검사하므로 더 넉넉하게
    보관수 = 200                  # 한 사람이 남기는 기록 수 (넘으면 오래된 것부터 지움)
    창 = 3600

    def 한도(나, 사람, 종류):
        return 나.시간한도.get(사람["요금제"], 나.시간한도["무료"]) * (나.Lean배수 if 종류 == "Lean" else 1)

    def 한도확인(나, db, 사람, 종류):
        n = db.execute("SELECT COUNT(*) FROM 계산기록 WHERE 주인_id = ? AND 종류 = ? AND 시각 > ?",
                       (사람["id"], 종류, time.time() - 나.창)).fetchone()[0]
        if n >= 나.한도(사람, 종류):
            raise 저장소오류(429, f"{종류} 계산은 한 시간에 {나.한도(사람, 종류)}번까지입니다")

    def 저장(나, db, 사람, 종류, 요청, 결과):
        나.한도확인(db, 사람, 종류)
        요청글, 결과글 = 제이슨(요청), 제이슨(결과)
        구독.확인(db, 사람, "저장", len(결과글.encode()))
        with db:
            c = db.execute("INSERT INTO 계산기록 (주인_id, 종류, 요청, 결과, 성공, 시각) VALUES (?, ?, ?, ?, ?, ?)",
                           (사람["id"], 종류, 요청글, 결과글, int(결과["성공"]), time.time()))
            db.execute("""DELETE FROM 계산기록 WHERE 주인_id = ? AND 시각 < ? AND id NOT IN
                          (SELECT id FROM 계산기록 WHERE 주인_id = ? ORDER BY id DESC LIMIT ?)""",
                       (사람["id"], time.time() - 나.창, 사람["id"], 나.보관수))
        return c.lastrowid

    def 목록(나, db, 사람):
        return [dict(r) for r in db.execute(
            "SELECT id, 종류, substr(요청, 1, 120) AS 요청, 성공, 시각 FROM 계산기록 WHERE 주인_id = ? ORDER BY id DESC LIMIT 50",
            (사람["id"],))]

    def 읽기(나, db, i, 사람):
        r = db.execute("SELECT * FROM 계산기록 WHERE id = ? AND 주인_id = ?", (i, 사람["id"])).fetchone()
        if r is None:
            raise 저장소오류(404, f"계산 기록 {i} 없음")
        return {"id": r["id"], "종류": r["종류"], "요청": json.loads(r["요청"]), "시각": r["시각"], **json.loads(r["결과"])}

    def 지우기(나, db, i, 사람):
        나.읽기(db, i, 사람)
        with db:
            db.execute("DELETE FROM 계산기록 WHERE id = ?", (i,))
