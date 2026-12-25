# [초보 안내] 데이터 저장소 — 내 파일(센서 기록·환경 설정·실행 결과 내보내기)을 올리고 내려받고 지운다.
#   받는 파일: .json .csv .txt .log (UTF-8 글자 파일만). .json 은 열어서 JSON 으로 읽혀야 받는다.
#   크기: 파일 하나는 요금제의 '파일MB', 모두 합쳐 '저장MB' 까지 (실행 기록과 같은 용량을 나눠 씀).
#   내려받기는 늘 '첨부 파일' 로 내준다 (브라우저가 HTML 로 열어 스크립트를 돌리지 못하게) + 무결성 해시 확인.
#   실행 내보내기: 실행 기록(입력 전체 + 주기별 패킷·판정)을 JSON 파일로 저장소에 넣는다.
#   시나리오 가져오기: 저장소의 JSON 파일(내보낸 실행 또는 시나리오 정의)로 내 시나리오를 만든다.
"""웹.자료실 — 파일 저장소 CRUD, 용량 한도, 실행 내보내기, 시나리오 가져오기"""
import hashlib
import json
import os
import re
import time

from 웹 import 구독
from 웹.저장소 import 로그인필요, 실행읽기, 저장소오류

종류표 = {".json": "application/json", ".csv": "text/csv", ".txt": "text/plain", ".log": "text/plain"}
_이름 = re.compile(r"^[\w가-힣 .\-()]{1,100}$")


def 이름검사(이름):
    if not isinstance(이름, str):
        raise 저장소오류(422, "파일 이름이 없습니다")
    이름 = os.path.basename(이름.replace("\\", "/")).strip()
    확장 = os.path.splitext(이름)[1].lower()
    if not _이름.match(이름) or 이름.startswith("."):
        raise 저장소오류(422, "파일 이름: 글자·숫자·한글·공백·.-() 로 1~100 글자")
    if 확장 not in 종류표:
        raise 저장소오류(415, f"받는 파일: {', '.join(종류표)}")
    return 이름, 종류표[확장]


# 올리기(db, 나, 이름, 내용 bytes, 설명) → id
def 올리기(db, 나, 이름, 내용, 설명=""):
    로그인필요(나)
    이름, 종류 = 이름검사(이름)
    h = 구독.한도(나)
    if len(내용) == 0:
        raise 저장소오류(422, "빈 파일입니다")
    if len(내용) > h["파일MB"] * 1024 * 1024:
        raise 저장소오류(413, f"파일 하나는 {h['파일MB']}MB 까지 ({나['요금제']} 요금제)")
    try:
        글 = 내용.decode("utf-8")
    except UnicodeDecodeError:
        raise 저장소오류(415, "UTF-8 글자 파일만 받습니다") from None
    if 종류 == "application/json":
        try:
            json.loads(글)
        except (ValueError, RecursionError):
            raise 저장소오류(422, "JSON 형식이 아닙니다") from None
    구독.확인(db, 나, "저장", len(내용))
    with db:
        c = db.execute("INSERT INTO 파일 (주인_id, 이름, 종류, 크기, 해시, 내용, 설명, 만든때) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (나["id"], 이름, 종류, len(내용), hashlib.sha256(내용).hexdigest(), 내용, 설명[:300], time.time()))
    return c.lastrowid


def 목록(db, 나):
    로그인필요(나)
    return [dict(r) for r in db.execute("SELECT id, 이름, 종류, 크기, 해시, 설명, 만든때 FROM 파일 WHERE 주인_id = ? ORDER BY 만든때 DESC", (나["id"],))]


def 읽기(db, i, 나):
    로그인필요(나)
    r = db.execute("SELECT * FROM 파일 WHERE id = ?", (i,)).fetchone()
    if r is None or (r["주인_id"] != 나["id"] and 나["역할"] != "관리자"):
        raise 저장소오류(404, f"파일 {i} 없음")
    if hashlib.sha256(r["내용"]).hexdigest() != r["해시"]:
        raise 저장소오류(500, "저장된 파일이 깨졌습니다 (해시 불일치)")
    return dict(r)


def 지우기(db, i, 나):
    읽기(db, i, 나)
    with db:
        db.execute("DELETE FROM 파일 WHERE id = ?", (i,))


# 실행내보내기(db, 나, 실행_id) → 파일 id
def 실행내보내기(db, 나, 실행_id):
    r = 실행읽기(db, 실행_id, 나)
    내용 = json.dumps({"형식": "판정틀-실행/1", "실행_id": r["id"], "시각": r["시각"], "입력": r["입력"], "요약": r["요약"],
                     "궤적": r["궤적"]}, ensure_ascii=False, allow_nan=False, indent=1).encode()
    이름 = f"실행_{r['id']}_{time.strftime('%Y%m%d_%H%M%S', time.localtime(r['시각']))}.json"
    return 올리기(db, 나, 이름, 내용, f"실행 {r['id']} 내보내기 · {r['요약'].get('시나리오', '')}")


# 시나리오자료(db, 나, 파일_id) → (팔 정의, 안전설정 정의, 시나리오 정의, 이름) — 내보낸 실행 또는 {"팔":…, "안전설정":…, "시나리오":…}
def 시나리오자료(db, 나, 파일_id):
    f = 읽기(db, 파일_id, 나)
    if f["종류"] != "application/json":
        raise 저장소오류(415, "JSON 파일만 시나리오로 가져올 수 있습니다")
    d = json.loads(f["내용"].decode("utf-8"))
    if not isinstance(d, dict):
        raise 저장소오류(422, "JSON 최상위가 객체가 아닙니다")
    if d.get("형식") == "판정틀-실행/1":
        d = d.get("입력") or {}
    try:
        return d["팔"], d["안전설정"], d["시나리오"], os.path.splitext(f["이름"])[0][:50]
    except (KeyError, TypeError):
        raise 저장소오류(422, "팔·안전설정·시나리오 정의가 들어 있지 않습니다") from None
