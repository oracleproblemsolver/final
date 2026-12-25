"""test_털이 — '절대 방어' 가 아니라 '털려도 가져갈 게 없다' 를 시험한다.
실제 서버를 띄워 피해자 계정(비밀번호 · 세션 · 이중 인증 · 복구 코드 · 금고 개인정보)을 만든 뒤, 도둑이 세 단계로 털어 간다고 치고
가져간 바이트로 무엇을 할 수 있는지 하나씩 해 본다. (임시 폴더, 이 컴퓨터 안에서만)
  1단  DB 파일만   (SQL 인젝션 · 백업 유출)
  2단  데이터 폴더 통째 (디스크 · 볼륨 탈취) — 열쇠 파일을 따로 둔 배치와 기본 배치를 둘 다
  3단  실행 중인 서버 장악 — 그때부터 들어오는 것은 보이지만, 지난 것은 여전히 못 연다 (금고 증표는 사람에게)
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_공격 import 손님, 비번  # noqa: E402
from 보안 import 금고 as G  # noqa: E402
from 웹 import 서버 as 서  # noqa: E402
from 웹 import 이중인증  # noqa: E402
from 웹.털이 import 최소보관, 털이분석  # noqa: E402

결과 = []
관리자 = {"이름": "도둑", "역할": "안전담당"}


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'가져갈 것 없음' if 조건 else '털림'}] {이름}" + (f"  ({설명})" if 설명 else ""), flush=True)


def 켜기(폴더):
    s, a = 서.서버만들기("127.0.0.1", 0, os.path.join(폴더, "w.db"))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, a


def 피해자(a):
    """피해자 계정을 실제 API 로 만든다. 도둑이 노릴 원문을 돌려준다 (시험만 안다)."""
    가 = 손님(a)
    assert 가.가입("victim1")[0] == 201
    assert 가.로그인("victim1")[0] == 200
    쿠키 = 가.쿠키
    비밀 = 가("POST", "/api/me/mfa/start", {"비밀번호": 비번})[1]["비밀"]
    켬 = 가("POST", "/api/me/mfa/enable", {"코드": 이중인증.시간코드.코드(비밀, int(time.time()) // 30)})[1]
    return 가, {"비밀번호": 비번, "세션 쿠키": 쿠키, "이중 인증 비밀": 비밀, "복구 코드": 켬["복구코드"][0], "이메일": "victim1@x.kr"}


def 분류시험(분석):
    표 = 분석.칸목록()
    검사("분류: DB 의 모든 칸이 분류표에 있음 (새 칸은 분류해야 통과 — fail-closed)", not 분석.미분류(), str(분석.미분류()))
    검사("분류: 분류표에만 있고 DB 에 없는 칸 없음 (표가 낡지 않음)", not 분석.없는칸(), str(분석.없는칸()))
    검사("분류: 칸마다 정해진 말(한방향·잠금·지문·가리킴·운영·공개·개인정보·사용자내용)", all(분 in 털이분석.분류들 for 분 in 분석.분류값()))
    남 = 분석.남는것()
    검사("분류: '남는 것' 은 개인정보·사용자내용 칸뿐이고 각각 보관 규칙이나 까닭이 적혀 있음",
        남 and all(x["분류"] in 털이분석.털어갈분류 and x["까닭"] for x in 남), f"{len(남)}칸 / 전체 {len(표)}칸")


def 일단(폴더, 원문, a):
    도 = 털이분석(폴더)
    db바이트 = 도.바이트(도.db파일들())
    for 이름 in ("비밀번호", "세션 쿠키", "이중 인증 비밀", "복구 코드", "이메일"):
        검사(f"1단 DB 만: {이름} 원문이 DB 파일(본·-wal·-shm) 어디에도 없음", 원문[이름].encode() not in db바이트)
    with sqlite3.connect(os.path.join(폴더, "w.db")) as db:
        토큰해시 = db.execute("SELECT 토큰해시 FROM 세션").fetchone()[0]
        비밀통 = db.execute("SELECT 비밀 FROM 이중인증").fetchone()[0]
        해시글 = db.execute("SELECT 비밀번호 FROM 사용자 WHERE 아이디 = 'victim1'").fetchone()[0]
    도둑 = 손님(a)
    도둑.쿠키 = 토큰해시
    상, 몸 = 도둑("GET", "/api/me")
    검사("1단 DB 만: 훔친 세션 해시를 쿠키로 넣어도 로그인 안 됨", 상 == 401 or (상 == 200 and 몸.get("사용자") is None), f"{상} {몸}")
    검사("1단 DB 만: 이중 인증 비밀은 다른 열쇠로 못 엶 (AES-GCM, 열쇠는 DB 밖)", 도.열쇠없이열기(비밀통, 1) is None)
    비용 = 도.추측비용(해시글)
    검사("1단 DB 만: 비밀번호 해시는 scrypt — 한 번 추측에 메모리 32MB 이상", 비용["메모리MB"] >= 32, f"{비용['메모리MB']:.0f}MB · {비용['초']*1000:.0f}ms/회")
    검사("1단 DB 만: 무작위 10글자 비밀번호는 코어 하나로 우주 나이보다 오래 걸림", 비용["무작위10년"] > 1.4e10, f"{비용['무작위10년']:.2g}년")
    검사("1단 DB 만: 흔한 비밀번호는 가입 때 막힘 (사전 공격의 몫을 줄임)", 손님(a).가입("victim2")[0] == 201 and
        손님(a)("POST", "/api/auth/signup", {"아이디": "victim3", "이메일": "v3@x.kr", "비밀번호": "password123"})[0] in (400, 422))
    with sqlite3.connect(os.path.join(폴더, "w.db")) as db:
        메일칸 = db.execute("SELECT 이메일, 이메일잠금 FROM 사용자 WHERE 아이디 = 'victim1'").fetchone()
        남통 = db.execute("SELECT 이메일잠금 FROM 사용자 WHERE 아이디 = 'victim2'").fetchone()[0]
    검사("1단 DB 만: 이메일 칸은 지문(e1$…)과 암호문뿐", 메일칸[0].startswith("e1$") and "@" not in 메일칸[0] and isinstance(메일칸[1], bytes))
    검사("1단 DB 만: 대소문자만 바꾼 같은 이메일로는 가입 못 함 (지문이 같음)",
        손님(a)("POST", "/api/auth/signup", {"아이디": "victim9", "이메일": "VICTIM1@X.KR ", "비밀번호": 비번})[0] == 409)
    from 웹.이메일함 import 이메일함
    함 = 이메일함.찾기(os.path.join(폴더, "w.db"))
    검사("1단: 다른 사람의 이메일 암호문을 이 행으로 옮겨 붙이면 안 풀림 (덧붙임 = 지문)", 함.열기(남통, 메일칸[0]) is None and 함.열기(메일칸[1], 메일칸[0]) == 원문["이메일"])
    무늬 = 도.위험무늬(db바이트)
    검사("1단 DB 만: 카드 번호(룬 검사)·주민등록번호·개인 열쇠 무늬가 DB 에 없음", not 무늬, str(무늬))


def 이단_기본배치(폴더, 원문):
    """기본 배치: 이중 인증 열쇠가 데이터 폴더 안(금고/이중인증.열쇠)에 있다 → 폴더째 털리면 TOTP 비밀이 풀린다. 정직하게 확인하고 남는 것으로 보고."""
    도 = 털이분석(폴더)
    with sqlite3.connect(os.path.join(폴더, "w.db")) as db:
        통 = db.execute("SELECT 비밀 FROM 이중인증").fetchone()[0]
    풀림 = 도.열쇠파일로열기(통, 1, os.path.join(폴더, "금고", "이중인증.열쇠"))
    검사("2단 기본 배치: 열쇠가 폴더 안이면 TOTP 비밀이 풀린다 — 보고서가 이 위험을 '남는 것' 으로 적음",
        풀림 == 원문["이중 인증 비밀"] and any("이중인증.열쇠" in x for x in 도.배치경고()), str(도.배치경고()))
    금고바이트 = 도.바이트(도.금고파일들())
    검사("2단: 금고 파일(색인·조각·장부)에 이메일 원문이 없음", 원문["이메일"].encode() not in 금고바이트)
    from 웹.이메일함 import 이메일함
    with sqlite3.connect(os.path.join(폴더, "w.db")) as db:
        지, 통 = db.execute("SELECT 이메일, 이메일잠금 FROM 사용자 WHERE 아이디='victim1'").fetchone()
    폴더함 = 이메일함(os.path.join(폴더, "금고", "이메일.열쇠"))
    검사("2단 기본 배치: 이메일 열쇠가 폴더 안이면 이메일이 풀린다 — 보고서가 경고함",
        폴더함.열기(통, 지) == 원문["이메일"] and any("이메일.열쇠" in x for x in 도.배치경고()))
    g = G.기본금고(os.path.join(폴더, "금고"))
    key = sqlite3.connect(os.path.join(폴더, "w.db")).execute("SELECT 금고key FROM 사용자 WHERE 아이디='victim1'").fetchone()[0]
    관 = G.금고관리(g)
    크 = G.시간크레딧.발급(g, 600)
    증표 = [x for x in open(os.path.join(폴더, "금고", "증표_처음.txt")).read().split("\n") if x.startswith("판정틀S-")]
    열림 = 관.열기(key, 증표[:3], 관리자, "도둑", 크레딧=크)
    검사("2단: 관리인 증표 파일(증표_처음.txt)을 안 지우면 금고도 열린다 — 보고서가 경고함",
        "victim1@x.kr" in json.dumps(열림, ensure_ascii=False) and any("증표_처음.txt" in x for x in 도.배치경고()))
    os.remove(os.path.join(폴더, "금고", "증표_처음.txt"))
    try:
        관.열기(key, [], 관리자, "도둑", 크레딧=G.시간크레딧.발급(g, 600))
        막힘 = False
    except G.증표부족:
        막힘 = True
    검사("2단: 증표 파일을 지운 뒤에는 열쇠·색인·조각·코드를 다 가져도 금고를 못 엶 (증표는 사람에게)", 막힘 and not any("증표_처음.txt" in x for x in 털이분석(폴더).배치경고()))


def 이단_분리배치(원문없음):
    """권장 배치: 판정틀_이중인증열쇠 로 열쇠를 다른 마운트에 둔다 → 데이터 폴더를 통째로 가져가도 TOTP 비밀이 안 풀린다."""
    폴더, 밖 = tempfile.mkdtemp(), tempfile.mkdtemp()
    os.chmod(밖, 0o700)
    os.environ["판정틀_이중인증열쇠"] = os.path.join(밖, "이중인증.열쇠")
    os.environ["판정틀_금고열쇠"] = os.path.join(밖, "열쇠.json")          # 배포/compose.yml 과 같은 배치 (keys 볼륨)
    os.environ["판정틀_이메일열쇠"] = os.path.join(밖, "이메일.열쇠")
    try:
        s, a = 켜기(폴더)                                                  # 예전에는 여기서 자가시험이 진짜 열쇠 자리를 건드려 실패했다
        _, 원문 = 피해자(a)
        s.shutdown(); s.server_close()  # noqa: E702
    finally:
        del os.environ["판정틀_이중인증열쇠"], os.environ["판정틀_금고열쇠"], os.environ["판정틀_이메일열쇠"]
    검사("2단 분리 배치: 두 열쇠(이중인증 · 금고)를 데이터 폴더 밖에 두고도 서버가 켜짐 (자가시험 통과)",
        sorted(os.listdir(밖)) == ["열쇠.json", "이메일.열쇠", "이중인증.열쇠"]
        and not os.path.exists(os.path.join(폴더, "금고", "이중인증.열쇠")) and not os.path.exists(os.path.join(폴더, "금고", "열쇠.json")))
    도 = 털이분석(폴더)
    with sqlite3.connect(os.path.join(폴더, "w.db")) as db:
        통 = db.execute("SELECT 비밀 FROM 이중인증").fetchone()[0]
    폴더바이트 = 도.바이트(도.모든파일())
    검사("2단 분리 배치: 폴더를 통째로 가져가도 TOTP 비밀 원문이 없고, 폴더 안 어떤 파일을 열쇠로 써도 안 풀림",
        원문["이중 인증 비밀"].encode() not in 폴더바이트 and all(도.열쇠파일로열기(통, 1, p) is None for p in 도.모든파일()))
    검사("2단 분리 배치: 폴더 어디에도 이메일 원문이 없음 (금고 · DB · 로그 포함)", 원문["이메일"].encode() not in 폴더바이트)
    경고 = 털이분석(폴더, 이중인증열쇠=os.path.join(밖, "이중인증.열쇠")).배치경고()
    검사("2단 분리 배치: 보고서에 열쇠 경고가 없고 이메일 열쇠도 폴더 밖",
        not any("열쇠" in x and "증표" not in x for x in 경고) and not os.path.exists(os.path.join(폴더, "금고", "이메일.열쇠")), str(경고))
    shutil.rmtree(폴더, ignore_errors=True)
    shutil.rmtree(밖, ignore_errors=True)


def 보관시험(폴더):
    with sqlite3.connect(os.path.join(폴더, "w.db")) as db:
        지금 = time.time()
        db.execute("INSERT INTO 가입시도 (주소, 시각) VALUES ('203.0.113.9', ?)", (지금 - 7200,))
        db.execute("INSERT INTO 가입시도 (주소, 시각) VALUES ('203.0.113.8', ?)", (지금 - 60,))
        db.execute("INSERT INTO 재설정 (토큰해시, 사용자_id, 만료, 씀) VALUES ('옛것', 1, ?, 0)", (지금 - 10,))
        db.execute("INSERT INTO 재설정 (토큰해시, 사용자_id, 만료, 씀) VALUES ('쓴것', 1, ?, 1)", (지금 + 600,))
        db.execute("INSERT INTO 재설정 (토큰해시, 사용자_id, 만료, 씀) VALUES ('새것', 1, ?, 0)", (지금 + 600,))
        db.commit()
        지운 = 최소보관().정리(db)
        남은주소 = [r[0] for r in db.execute("SELECT 주소 FROM 가입시도")]
        남은재설정 = [r[0] for r in db.execute("SELECT 토큰해시 FROM 재설정")]
    검사("최소 보관: 한 시간 넘은 가입 시도(IP)는 지우고 최근 것은 남김", "203.0.113.9" not in 남은주소 and "203.0.113.8" in 남은주소, str(지운))
    검사("최소 보관: 만료됐거나 이미 쓴 재설정 토큰은 지움", 남은재설정 == ["새것"], str(남은재설정))
    검사("최소 보관: 보관 규칙이 '남는 것' 의 운영 기록 칸을 모두 덮음", not 최소보관.덮지못한(털이분석.분류표), str(최소보관.덮지못한(털이분석.분류표)))


def 이전시험():
    """평문 이메일이 든 옛 DB 를 열면 지문 + 암호문으로 바뀌고, 로그인 · 재설정 찾기 · 표시가 그대로 된다"""
    from 웹 import 계정 as 계
    from 웹 import 저장소 as 저
    폴더 = tempfile.mkdtemp()
    p = os.path.join(폴더, "옛.db")
    db = 저.열기(p)
    db.execute("ALTER TABLE 사용자 DROP COLUMN 이메일잠금")
    db.execute("INSERT INTO 사용자 (아이디, 이메일, 비밀번호, 만든때) VALUES ('oldie1', 'Old@Mail.kr', ?, 0)", (계.해시(비번),))
    db.commit()
    db.close()
    전 = open(p, "rb").read()
    db = 저.열기(p)
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    db.execute("VACUUM")
    후 = b"".join(open(x, "rb").read() for x in (p, p + "-wal") if os.path.exists(x))
    r = db.execute("SELECT * FROM 사용자 WHERE 아이디='oldie1'").fetchone()
    보냄 = []

    class 메일:
        def 보내기(self, 받는이, 제목, 본문):
            보냄.append(받는이)
    계.재설정요청(db, "old@mail.kr", 메일(), "http://x")
    검사("이전: 옛 DB 의 평문 이메일이 지문 + 암호문으로 바뀌고 원문 바이트가 사라짐",
        b"Old@Mail.kr" in 전 and b"Old@Mail.kr" not in 후 and r["이메일"] == "Old@Mail.kr", f"표시={r['이메일']}")
    검사("이전: 바뀐 뒤에도 재설정은 이메일로 찾아 원래 주소로 보냄 (대소문자 무관)", 보냄 == ["Old@Mail.kr"], str(보냄))
    검사("이전: 다시 열어도 한 번만 바뀜", __import__("웹.이메일함", fromlist=["이전"]).이전(db, p) == 0)
    db.close()
    shutil.rmtree(폴더, ignore_errors=True)


def 보고서시험(폴더):
    보 = 털이분석(폴더).보고()
    검사("보고서: 단계별(1단·2단·3단) 표와 남는 것·배치 경고가 있음",
        {"분류", "단계", "남는것", "배치경고"} <= set(보) and len(보["단계"]) == 3, json.dumps(보["분류"], ensure_ascii=False))


if __name__ == "__main__":
    폴더 = tempfile.mkdtemp()
    s, a = 켜기(폴더)
    try:
        _, 원문 = 피해자(a)
        분류시험(털이분석(폴더))
        일단(폴더, 원문, a)
        보관시험(폴더)
        보고서시험(폴더)
        이전시험()
    finally:
        s.shutdown()
        s.server_close()
    이단_기본배치(폴더, 원문)
    이단_분리배치(None)
    shutil.rmtree(폴더, ignore_errors=True)
    print(f"{sum(결과)}/{len(결과)} 통과")
    raise SystemExit(0 if all(결과) else 1)
