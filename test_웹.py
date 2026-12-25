# [초보 안내] 웹 서비스 전체 시험. 임시 DB 와 빈 포트로 서버를 띄워 실제 HTTP 요청을 보낸다.
# 보는 것:
#   · 보안 장치 (토큰·Host·본문 검사·머리글·정적 파일 허용 목록)
#   · 계정 (가입·로그인·세션 쿠키·로그아웃·잠금·비밀번호 재설정·비밀번호 바꾸기·탈퇴)
#   · 남의 자료는 안 보임 (404), 기본 자료는 못 바꿈 (403)
#   · 팔 · 안전설정 · 시나리오 CRUD 와 입력 검사 (관계식 위반·경고 포함)
#   · 웹에서 돌린 시나리오 = 시험 코드로 직접 돌린 것 (센서 잡음까지 같은 입력), 입력 전체가 DB 에 남음
#   · 요금제 한도 (402), 저장소 (올리기·내려받기·해시·종류·크기·내보내기·가져오기)
#   · 게시판 (글·댓글 CRUD·찾기·쪽·공지는 관리자만·도배 막기·실행 첨부)
#   · 구독 결제 (주문 → 모의 승인 → 요금제 바뀜, 금액 조작 거부, 해지·해지 취소), 관리자 API 와 명령줄
"""test_웹 — 웹 서비스(계정·로봇 CRUD·실행·저장소·게시판·구독·관리자·보안) 시험 (DB 웹검증)"""
# 내려받은 파일의 해시 확인
import hashlib
# HTTP 요청
import http.client
# JSON
import json
# 임시 폴더
import os
import sys
import tempfile
# 서버를 따로 돌릴 실
import threading
# 시각 (월 실행 수를 채울 때)
import time
# 한글 경로·파일 이름 부호화
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 로봇.공간 import 시뮬3 as S  # noqa: E402
from 로봇.고차 import 시뮬2 as S2  # noqa: E402
from 보안 import 저장소 as 증거  # noqa: E402
from 웹 import 계정 as 계  # noqa: E402
from 웹 import 관리  # noqa: E402
from 웹 import 구독  # noqa: E402
from 웹 import 서버 as 서  # noqa: E402
from 웹 import 실행 as 실  # noqa: E402

결과 = []
비번 = "Zq7!mPw2xLk"          # 시험용 비밀번호 (규칙: 10자 이상·흔하지 않음·아이디 안 들어감)


# 검사(이름, 조건): 하나 기록
def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


class 머리사전(dict):
    """HTTP 머리 이름은 대소문자를 가리지 않는다 (서버 소프트웨어마다 적는 모양이 다르다)"""
    def __getitem__(self, k):
        return dict.__getitem__(self, k.lower() if not k.startswith("_") else k)

    def get(self, k, 기본=None):
        return dict.get(self, k.lower(), 기본)

    def __contains__(self, k):
        return dict.__contains__(self, k.lower())


class 손님:
    """브라우저 한 개처럼 쿠키(세션)를 들고 다니는 HTTP 손님"""

    def __init__(self, 포트, 토큰):
        self.포트, self.토큰, self.쿠키 = 포트, 토큰, None

    # 요청(방법, 경로, 본문, ...): (상태, 값, 머리글)
    def 요청(self, 방법, 경로, 본문=None, 토큰=True, 머리=None, 날글=None):
        c = http.client.HTTPConnection("127.0.0.1", self.포트, timeout=300)
        h = {"Host": f"127.0.0.1:{self.포트}"}
        if 토큰 is True:
            h["X-Pangjeong-Token"] = self.토큰
        elif 토큰:
            h["X-Pangjeong-Token"] = 토큰
        if 본문 is not None:
            h["Content-Type"] = "application/json"
        if self.쿠키:
            h["Cookie"] = "pj_sess=" + self.쿠키
        h.update(머리 or {})
        몸 = 날글 if 날글 is not None else (json.dumps(본문, ensure_ascii=False).encode() if 본문 is not None else None)
        # 경로의 한글은 퍼센트 부호화 (HTTP 요청 줄은 ASCII 만)
        try:
            c.request(방법, quote(경로, safe="/?=&%"), body=몸, headers=h)
        except (BrokenPipeError, ConnectionResetError):
            pass        # 서버가 큰 본문을 다 읽기 전에 거절하고 끊은 경우 — 응답은 이미 와 있다
        r = c.getresponse()
        글 = r.read()
        머리글 = 머리사전({k.lower(): v for k, v in r.getheaders()})
        쿠키들 = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
        머리글["_쿠키들"] = 쿠키들
        for v in 쿠키들:
            if v.startswith("pj_sess="):
                self.쿠키 = v.split(";")[0].split("=", 1)[1] or None
        c.close()
        try:
            값 = json.loads(글)
        except (ValueError, UnicodeDecodeError):
            값 = 글
        return r.status, 값, 머리글

    def 상태(self, *a, **k):
        return self.요청(*a, **k)[0]

    def 값(self, *a, **k):
        return self.요청(*a, **k)[1]


# _직접실행: 웹을 거치지 않고 같은 정의로 판정기를 만들어 에피소드를 돌린다 (별도 프로세스에서 부른다 — 위 주석)
def _직접실행(팔, 설정, 시정, 시작):
    판정기, env, 구들, 풀린 = 실.판정기만들기(팔, 설정, 시정)
    센 = 설정["센서"]
    S.에피소드(실.판정기만들기(팔, 설정, 시정)[0], 시작, (0.5, 0.05, 0.05), 주기수=20, 씨앗=1, 구들=구들)   # 데우기
    직접 = S.에피소드(판정기, 시작, (0.5, 0.05, 0.05), 주기수=120, 고장들=(S2.고장("고착", 40, 120),), 씨앗=3, 구들=구들,
                   잡음=센["엔코더잡음"], 힘잡음=센["힘잡음"], 원점오차=센["원점오차"])
    return [type(x).__name__ if x is not None else "끊김" for x in 직접["결과들"]], 직접["위반"]


def main():
    폴더 = tempfile.mkdtemp(prefix="웹시험_")
    db경로 = os.path.join(폴더, "웹.db")
    서버, 앱 = 서.서버만들기("127.0.0.1", 0, db경로)
    포트 = 서버.server_address[1]
    threading.Thread(target=서버.serve_forever, daemon=True).start()
    T = 앱.토큰
    db = 앱.db

    def 손():
        return 손님(포트, T)

    try:
        # ── 1. 기본 자료 · 정적 화면 · 보안 장치 ─────────────────
        익명 = 손()
        팔들 = 익명.값("GET", "/api/arms")
        설정들 = 익명.값("GET", "/api/profiles")
        시들 = 익명.값("GET", "/api/scenarios")
        검사(f"기본 자료: 팔 {len(팔들)} · 안전설정 {len(설정들)} · 시나리오 {len(시들)} (모두 '기본')",
             len(팔들) == 3 and len(설정들) == 3 and len(시들) == 6 and all(x["기본"] for x in 팔들 + 설정들 + 시들))
        s, 첫, h = 익명.요청("GET", "/", 토큰=False)
        첫 = 첫.decode() if isinstance(첫, bytes) else 첫
        검사("첫 화면에 토큰이 들어가고 보안 머리글이 붙음 (CSP·nosniff·frame-ancestors)",
             s == 200 and T in 첫 and "{{토큰}}" not in 첫 and "default-src 'self'" in h.get("Content-Security-Policy", "")
             and "frame-ancestors 'none'" in h["Content-Security-Policy"] and h.get("X-Content-Type-Options") == "nosniff")
        경로들 = [익명.상태("GET", p, 토큰=False) for p in ("/static/app.js", "/static/style.css", "/static/../서버.py",
                                                         "/static/%2e%2e/서버.py", "/웹.db", "/api/nothing", "/api/arms/abc")]
        검사(f"정적 파일은 허용 목록만 (200·200 후 경로 조작·DB·없는 주소 404): {경로들}", 경로들 == [200, 200, 404, 404, 404, 404, 404])
        로그인본 = {"아이디": "x", "비밀번호": "y"}
        보안 = [익명.상태("POST", "/api/auth/login", 로그인본, 토큰=False),
              익명.상태("POST", "/api/auth/login", 로그인본, 토큰="wrong"),
              익명.상태("POST", "/api/auth/login", 로그인본, 머리={"Host": "evil.example:80"}),
              익명.상태("POST", "/api/auth/login", 머리={"Content-Type": "text/plain"}, 날글=b"x"),
              익명.상태("POST", "/api/auth/login", 머리={"Content-Type": "application/json"}, 날글=b"{" + b" " * 70000 + b"}"),
              익명.상태("POST", "/api/auth/login", 머리={"Content-Type": "application/json"}, 날글=b'{"a": NaN}'),
              익명.상태("GET", "/api/arms", 머리={"Host": "evil.example"})]
        검사(f"보안: 토큰 없음 403 · 틀린 토큰 403 · 낯선 Host 421 · JSON 아님 415 · 64KB 초과 413 · NaN 400 · 읽기도 낯선 Host 421 → {보안}",
             보안 == [403, 403, 421, 415, 413, 400, 421])
        비로그인 = [익명.상태("POST", "/api/arms", {"이름": "a", "설명": "", "정의": 팔들[0]["정의"]}),
                익명.상태("POST", f"/api/scenarios/{시들[0]['id']}/run"), 익명.상태("GET", "/api/files"),
                익명.상태("GET", "/api/billing"), 익명.상태("POST", "/api/posts", {"분류": "자유", "제목": "a", "본문": "b"}),
                익명.상태("GET", "/api/admin/users")]
        검사(f"로그인 안 하면 만들기·실행·저장소·구독·글쓰기는 401, 관리자 API 는 403 → {비로그인}", 비로그인 == [401, 401, 401, 401, 401, 403])

        # ── 2. 계정 ───────────────────────────────────────────
        가 = 손()
        s, v, h = 가.요청("POST", "/api/auth/signup", {"아이디": "Alice_01", "이메일": "alice@example.com", "비밀번호": 비번})
        쿠키글 = " ".join(h["_쿠키들"])
        검사(f"가입 201 → 바로 로그인 · 아이디는 소문자로 ({v['사용자']['아이디'] if s == 201 else v}) · 쿠키 HttpOnly·SameSite=Strict · 무료 요금제",
             s == 201 and v["사용자"]["아이디"] == "alice_01" and "HttpOnly" in 쿠키글 and "SameSite=Strict" in 쿠키글
             and v["사용자"]["요금제"] == "무료" and "비밀번호" not in v["사용자"])
        행 = db.execute("SELECT 비밀번호 FROM 사용자 WHERE 아이디='alice_01'").fetchone()[0]
        세션행 = db.execute("SELECT 토큰해시 FROM 세션").fetchall()
        검사("DB 에 비밀번호는 scrypt 해시로만, 세션은 토큰의 SHA-256 으로만 저장 (원문 없음)",
             행.startswith("scrypt$") and 비번 not in 행 and all(가.쿠키 not in r[0] for r in 세션행) and len(세션행) == 1)
        나쁜가입 = [손().상태("POST", "/api/auth/signup", b) for b in (
            {"아이디": "alice_01", "이메일": "a2@example.com", "비밀번호": 비번},          # 같은 아이디 409
            {"아이디": "bob", "이메일": "bob@example.com", "비밀번호": "password12"},       # 흔한 비밀번호 422
            {"아이디": "bob", "이메일": "bob@example.com", "비밀번호": "short"},            # 짧음 422
            {"아이디": "b<o>b", "이메일": "bob@example.com", "비밀번호": 비번},              # 아이디 글자 422
            {"아이디": "bob", "이메일": "not-an-email", "비밀번호": 비번})]                  # 이메일 422
        검사(f"가입 검사: 같은 아이디 409 · 흔한/짧은 비밀번호 422 · 나쁜 아이디·이메일 422 → {나쁜가입}", 나쁜가입 == [409, 422, 422, 422, 422])
        넘침 = [손().상태("POST", "/api/auth/signup", {"아이디": f"carol{i}", "이메일": f"c{i}@example.com", "비밀번호": 비번}) for i in range(6)]
        검사(f"가입 시도는 IP 당 한 시간 5번 (넘으면 429) → {넘침}", 넘침[-1] == 429 and 429 in 넘침)
        # 나머지 사용자는 다른 주소에서 온 것으로 직접 만든다
        for 아이디, 주소 in (("bob", "10.0.0.2"), ("admin", "10.0.0.3"), ("dave", "10.0.0.4")):
            계.가입(db, 아이디, f"{아이디}@example.com", 비번, 주소)
        나 = 가.값("GET", "/api/me")
        검사(f"/api/me: 내 정보와 구독 정보 ({나['사용자']['아이디']}, {나['구독']['요금제']})", 나["사용자"]["아이디"] == "alice_01" and 나["구독"]["요금제"] == "무료")
        # 개인정보 금고 바인딩: 가입이 개인정보를 금고에 넣고(금고key), 세션은 개인정보 지문이 맞을 때만 유지
        지문행 = db.execute("SELECT 금고key, 개인지문 FROM 사용자 WHERE 아이디='alice_01'").fetchone()
        # 이메일은 지문 + 암호문으로만 저장된다 (웹/이메일함.py). 개인정보를 몰래 바꾸는 것 = 열쇠를 가진 내부자가 암호문을 바꿔치기
        from 웹.이메일함 import 이메일함
        메일지문, 원래통 = db.execute("SELECT 이메일, 이메일잠금 FROM 사용자 WHERE 아이디='alice_01'").fetchone()
        with db:
            db.execute("UPDATE 사용자 SET 이메일잠금=? WHERE 아이디='alice_01'",
                       (이메일함.찾기(db경로).잠그기("tampered@example.com", 메일지문),))                 # 개인정보 몰래 바꾸기
        변조me = 가.값("GET", "/api/me")                                                            # 세션 끊김 → 사용자 없음
        보호변조 = 가.상태("POST", "/api/arms", {"이름": "x"})     # 세션 없음 → 인증이 먼저라 401
        with db:
            db.execute("UPDATE 사용자 SET 이메일잠금=? WHERE 아이디='alice_01'", (b"\0" * 40,))     # 쓰레기 암호문 → 풀리지 않음
        쓰레기me = 가.값("GET", "/api/me")
        with db:
            db.execute("UPDATE 사용자 SET 이메일잠금=? WHERE 아이디='alice_01'", (원래통,))           # 되돌리면
        복구me = 가.값("GET", "/api/me")                                                            # 같은 쿠키로 다시 유지
        검사(f"가입이 개인정보를 금고에 넣음(금고key·지문 있음) · 개인정보를 몰래 바꾸면 지문이 어긋나 세션 끊김(me 사용자={변조me.get('사용자')}, 보호자원 {보호변조}) · 되돌리면 같은 쿠키로 다시 유지({복구me.get('사용자', {}).get('아이디') if 복구me.get('사용자') else None})",
             지문행[0] and 지문행[1] and 변조me.get("사용자") is None and 보호변조 == 401 and 쓰레기me.get("사용자") is None
             and (복구me.get("사용자") or {}).get("아이디") == "alice_01" and 복구me["사용자"]["이메일"] == "alice@example.com")

        # 로그인 · 로그아웃 · 잠금
        밥 = 손()
        s1 = 밥.상태("POST", "/api/auth/login", {"아이디": "bob", "비밀번호": "틀린비밀번호입니다"})
        s2 = 밥.상태("POST", "/api/auth/login", {"아이디": "nobody", "비밀번호": "틀린비밀번호입니다"})
        s3 = 밥.상태("POST", "/api/auth/login", {"아이디": "BOB", "비밀번호": 비번})
        검사(f"로그인: 틀린 비밀번호 401 · 없는 아이디도 똑같이 401 · 대문자 아이디로도 로그인 200 → {[s1, s2, s3]}", [s1, s2, s3] == [401, 401, 200])
        밥쿠키 = 밥.쿠키
        s나감 = 밥.상태("POST", "/api/auth/logout", {})
        옛쿠키 = 손()
        옛쿠키.쿠키 = 밥쿠키
        검사("로그아웃 뒤 옛 세션 쿠키는 무효 (me → 사용자 없음) · 쿠키 지움", s나감 == 200 and 옛쿠키.값("GET", "/api/me")["사용자"] is None and 밥.쿠키 is None)
        잠금 = [손().상태("POST", "/api/auth/login", {"아이디": "dave", "비밀번호": f"틀림{i}번째비밀번호"}) for i in range(5)]
        잠김 = 손().상태("POST", "/api/auth/login", {"아이디": "dave", "비밀번호": 비번})
        검사(f"같은 아이디로 5번 틀리면 15분 잠김 (맞는 비밀번호도 429) → {잠금 + [잠김]}", 잠금 == [401] * 5 and 잠김 == 429)
        밥.요청("POST", "/api/auth/login", {"아이디": "bob", "비밀번호": 비번})

        # 비밀번호 재설정 (메일은 콘솔 발송기의 보낸편지함에서 꺼낸다)
        r1 = 손().값("POST", "/api/auth/reset-request", {"이메일": "bob@example.com"})
        r2 = 손().값("POST", "/api/auth/reset-request", {"이메일": "ghost@example.com"})
        편지 = 앱.메일.보낸편지함[-1]
        재토큰 = 편지[2].split("토큰: ")[1].split()[0]
        새비번 = "Nw8#qRt5vYp"
        s재 = 손().상태("POST", "/api/auth/reset", {"토큰": 재토큰, "새비밀번호": 새비번})
        s재2 = 손().상태("POST", "/api/auth/reset", {"토큰": 재토큰, "새비밀번호": 새비번 + "x"})
        s옛 = 손().상태("POST", "/api/auth/login", {"아이디": "bob", "비밀번호": 비번})
        s새 = 손().상태("POST", "/api/auth/login", {"아이디": "bob", "비밀번호": 새비번})
        검사(f"재설정: 있는/없는 이메일에 같은 대답 · 메일 1통 · 토큰으로 바꿈 200 · 같은 토큰 재사용 400 · 옛 비밀번호 401 · 새 비밀번호 200 · 기존 세션 끊김 → {[s재, s재2, s옛, s새]}",
             r1 == r2 and len(앱.메일.보낸편지함) == 1 and 편지[0] == "bob@example.com" and [s재, s재2, s옛, s새] == [200, 400, 401, 200]
             and 밥.값("GET", "/api/me")["사용자"] is None)
        밥.요청("POST", "/api/auth/login", {"아이디": "bob", "비밀번호": 새비번})
        밥2 = 손()
        밥2.요청("POST", "/api/auth/login", {"아이디": "bob", "비밀번호": 새비번})
        s틀 = 밥.상태("PUT", "/api/me/password", {"지금비밀번호": "틀림틀림틀림틀림", "새비밀번호": 비번})
        s바 = 밥.상태("PUT", "/api/me/password", {"지금비밀번호": 새비번, "새비밀번호": 비번})
        검사(f"비밀번호 바꾸기: 지금 비밀번호 틀림 403 · 맞으면 200 · 이 기기 로그인 유지 · 다른 기기 세션 끊김 → {[s틀, s바]}",
             [s틀, s바] == [403, 200] and 밥.값("GET", "/api/me")["사용자"] is not None and 밥2.값("GET", "/api/me")["사용자"] is None)

        # ── 3. 팔 · 안전설정 CRUD (주인·기본 자료) ────────────────
        기팔, 기설정 = 팔들[0], 설정들[0]
        s, 내팔, _ = 가.요청("POST", "/api/arms", {"이름": "앨리스 팔", "설명": "", "정의": 기팔["정의"]})
        s중복 = 가.상태("POST", "/api/arms", {"이름": "앨리스 팔", "설명": "", "정의": 기팔["정의"]})
        s남이름 = 밥.상태("POST", "/api/arms", {"이름": "앨리스 팔", "설명": "", "정의": 기팔["정의"]})
        s기본고침 = 가.상태("PUT", f"/api/arms/{기팔['id']}", {"이름": "x", "설명": "", "정의": 기팔["정의"]})
        s기본지움 = 가.상태("DELETE", f"/api/arms/{기팔['id']}")
        남읽기 = [밥.상태("GET", f"/api/arms/{내팔['id']}"), 밥.상태("PUT", f"/api/arms/{내팔['id']}", {"이름": "탈취", "설명": "", "정의": 기팔["정의"]}),
               밥.상태("DELETE", f"/api/arms/{내팔['id']}"), 익명.상태("GET", f"/api/arms/{내팔['id']}")]
        밥목록 = [a["id"] for a in 밥.값("GET", "/api/arms")]
        검사(f"팔: 만들기 201 · 내 안에서 같은 이름 409 · 남은 같은 이름 가능 201 · 기본 고치기/지우기 403 · 남의 팔 읽기/고치기/지우기/익명 모두 404 · 남의 목록에 안 보임 → "
             f"{[s, s중복, s남이름, s기본고침, s기본지움] + 남읽기}",
             [s, s중복, s남이름, s기본고침, s기본지움] == [201, 409, 201, 403, 403] and 남읽기 == [404] * 4 and 내팔["id"] not in 밥목록)
        g = 기팔["정의"]
        나쁜들 = {"축 개수 0": dict(g, 축=[]), "관절 9개": dict(g, 축=[2] * 9),
               "하한 ≥ 상한": dict(g, 관절하한=[3.0] + g["관절하한"][1:], 관절상한=[2.0] + g["관절상한"][1:]),
               "축 영벡터": dict(g, 축=[[0, 0, 0]] + g["축"][1:]), "참거짓을 수로": dict(g, 표면높이=True),
               "작업 공간 뒤집힘": dict(g, 작업하한=[1, 1, 1], 작업상한=[0, 0, 0]), "정의가 목록": [1, 2]}
        거부 = {k: 가.상태("POST", "/api/arms", {"이름": f"나쁜 {i}", "설명": "", "정의": v}) for i, (k, v) in enumerate(나쁜들.items())}
        이름거부 = [가.상태("POST", "/api/arms", {"이름": n, "설명": "", "정의": g}) for n in ("", "<script>", "a" * 61, 7)]
        검사(f"팔 입력 검사: 나쁜 정의 {len(나쁜들)}가지 422 ({[k for k, v in 거부.items() if v != 422] or '어긋남 없음'}) · 나쁜 이름 4가지 422",
             all(v == 422 for v in 거부.values()) and 이름거부 == [422] * 4)

        m = 익명.값("GET", "/api/meta")
        검사(f"meta 에 입력 칸 설명: 한계 {len(m['한계칸'])} · 판정기 {len(m['판정기칸'])} · 센서 {len(m['센서칸'])} · 자동 {m['자동칸']} · 결제 {m['결제수단']}",
             len(m["한계칸"]) == 9 and len(m["판정기칸"]) == 18 and len(m["센서칸"]) == 3 and set(m["자동칸"]) == {"끝허용", "힘잔차허용"} and m["결제수단"] == "모의")
        정의7 = json.loads(json.dumps(기설정["정의"]))
        정의7["한계"]["최대힘"] = 7.0
        s, 내설정, _ = 가.요청("POST", "/api/profiles", {"이름": "힘 7N", "설명": "낮은 힘 한계", "정의": 정의7})
        나쁜설정 = {}
        for 이름, (묶음, 칸, 값) in {"주기예산 > 주기": ("판정기", "주기예산", 0.5), "범위 밖 강성": ("한계", "강성", 1e9),
                                  "모르는 칸": ("한계", "모름", 1.0), "음수 잡음": ("센서", "엔코더잡음", -1.0),
                                  "자동 아닌 칸에 null": ("판정기", "채널허용", None), "제동가속 > 최대가속": ("한계", "제동가속", 20.0)}.items():
            d = json.loads(json.dumps(기설정["정의"]))
            d[묶음][칸] = 값
            나쁜설정[이름] = 가.요청("POST", "/api/profiles", {"이름": f"나쁜 설정 {len(나쁜설정)}", "설명": "", "정의": d})
        검사(f"안전설정: 만들기 201 · 나쁜 값 {len(나쁜설정)}가지 422 ({[k for k, v in 나쁜설정.items() if v[0] != 422] or '어긋남 없음'}) · 관계식 위반은 이유를 말함",
             s == 201 and 내설정["정의"]["한계"]["최대힘"] == 7.0 and all(v[0] == 422 for v in 나쁜설정.values())
             and "관계식" in 나쁜설정["주기예산 > 주기"][1]["오류"])
        잡음 = json.loads(json.dumps(기설정["정의"]))
        잡음["센서"]["엔코더잡음"] = 잡음["판정기"]["잡음한계"] * 2
        s경, 경, _ = 가.요청("POST", "/api/profiles", {"이름": "잡음 큼", "설명": "", "정의": 잡음})
        검사(f"센서 잡음이 판정기 가정보다 크면 저장은 하되 경고를 돌려줌 ({경.get('경고')})", s경 == 201 and len(경["경고"]) >= 1)

        # ── 4. 시나리오 + 실행 (웹 = 직접) ────────────────────────
        시작 = [0.0, -0.4, 0.9, 0.3, 0.2, 0.1]
        시정 = {"시작": 시작, "목표": [0.5, 0.05, 0.05], "주기수": 120, "고장": [{"종류": "고착", "시작": 40, "끝": 120}], "금지구": [],
              "접촉": False, "추적기": False, "편향": False, "씨앗": 3}
        본 = {"이름": "앨리스 시나리오", "팔_id": 내팔["id"], "안전설정_id": 내설정["id"], "정의": 시정, "메모": ""}
        s, 내시, _ = 가.요청("POST", "/api/scenarios", 본)
        남것써 = [밥.상태("POST", "/api/scenarios", dict(본, 이름="밥 시")),
                가.상태("POST", "/api/scenarios", dict(본, 이름="없는 설정", 안전설정_id=99999)),
                가.상태("POST", "/api/scenarios", dict(본, 이름="긴 것", 정의=dict(시정, 주기수=500))),
                가.상태("POST", "/api/scenarios", dict(본, 이름="모르는 고장", 정의=dict(시정, 고장=[{"종류": "폭발", "시작": 1, "끝": 2}]))),
                가.상태("POST", "/api/scenarios", dict(본, 이름="금지구 안", 정의=dict(시정, 금지구=[{"x": 0.4624, "y": 0.0111, "z": 0.0081, "r": 0.05}])))]
        기본으로 = 가.상태("POST", "/api/scenarios", dict(본, 이름="기본 자료로", 팔_id=기팔["id"], 안전설정_id=기설정["id"]))
        검사(f"시나리오: 만들기 201 · 남의 팔·설정 404 · 없는 설정 404 · 무료 요금제 주기 500 422 · 나쁜 고장 422 · 시작이 금지구 안 422 · 기본 팔·설정으로 만들기 201 → "
             f"{[s] + 남것써 + [기본으로]}", s == 201 and 남것써 == [404, 404, 422, 422, 422] and 기본으로 == 201)
        s지움설정 = 가.상태("DELETE", f"/api/profiles/{내설정['id']}")
        검사(f"시나리오가 쓰는 안전설정은 지울 수 없음 (409) → {s지움설정}", s지움설정 == 409)
        # 웹 실행: 계산 프로세스가 막 깨어난 첫 실행은 벽시계로 주기 예산을 넘을(시간초과) 수 있다 — 그러면 한 번 더 돌린다
        for _ in range(3):
            s, r, _ = 가.요청("POST", f"/api/scenarios/{내시['id']}/run")
            if s != 201 or r["요약"]["첫정지"] is None or r["요약"]["첫정지"]["결과"] != "시간초과":
                break
        기록 = 가.값("GET", f"/api/runs/{r['id']}")
        판정기, env, 구들, 풀린 = 실.판정기만들기(내팔["정의"], 내설정["정의"], 내시["정의"])
        센 = 내설정["정의"]["센서"]
        # 직접 실행은 깨끗한 별도 프로세스에서 (spawn): 같은 프로세스의 서버 스레드와 GIL 을 나누면 벽시계 주기 예산(10 ms)을
        #   넘어 시간초과가 끼는데, 시간초과는 재현되지 않으므로 비교를 흐린다. 그래도 끼면 새 프로세스로 다시 (최대 4 번)
        import multiprocessing
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn")) as 풀:
            for _ in range(4):
                종류직접, 위반직접 = 풀.submit(_직접실행, 내팔["정의"], 내설정["정의"], 내시["정의"], tuple(시작)).result(timeout=600)
                if "시간초과" not in 종류직접:
                    break
        주 = 기록["궤적"]["주기"]
        다른 = [(i, x["결과"], y) for i, (x, y) in enumerate(zip(주, 종류직접)) if x["결과"] != y][:4]
        if 다른:
            print("    (웹 / 직접) 다른 주기:", 다른)
        검사(f"웹 실행 = 직접 실행 (같은 센서 잡음): 주기 {len(주)} · 결과 종류 줄 같음 · 위반 {r['요약']['위반합']} · 첫 정지 {r['요약']['첫정지']['결과']} · 환경 최대힘 {env.최대힘}",
             s == 201 and len(주) == 120 and [x["결과"] for x in 주] == 종류직접 and r["요약"]["위반"] == 위반직접
             and r["요약"]["첫정지"]["결과"] == "센서고장" and env.최대힘 == 7.0)
        입 = 기록["입력"]
        검사(f"실행 입력이 DB 에 전부 남음: 팔·안전설정·시나리오 정의, 풀린 판정기 설정(자동 끝허용 {입['판정기설정']['끝허용']:.5f}), 패턴 {len(입['패턴'])}개, 코드 지문 {len(입['코드지문'])}개 · 주기마다 패킷",
             입["안전설정"] == 내설정["정의"] and 입["팔"] == 내팔["정의"] and 입["시나리오"] == 내시["정의"] and 입["환경"]["최대힘"] == 7.0
             and 입["판정기설정"]["끝허용"] == 풀린["끝허용"] and 입["판정기설정"]["끝허용"] is not None and len(입["코드지문"]) == 5
             and all(len(v) == 16 for v in 입["코드지문"].values()) and 주[0]["입력"] is not None and set(주[0]["입력"]) >= {"qa", "qb", "타코", "힘"})
        남실행 = [밥.상태("GET", f"/api/runs/{r['id']}"), 밥.상태("DELETE", f"/api/runs/{r['id']}"), 밥.상태("POST", f"/api/scenarios/{내시['id']}/run")]
        검사(f"남의 실행 읽기/지우기·남의 시나리오 실행 모두 404 → {남실행}", 남실행 == [404, 404, 404])
        기본실행 = 가.요청("POST", f"/api/scenarios/{시들[-1]['id']}/run")
        검사(f"기본 시나리오도 로그인하면 실행 가능 — 실행은 내 것으로 남음 ({기본실행[0]})",
             기본실행[0] == 201 and 가.값("GET", f"/api/runs/{기본실행[1]['id']}")["주인_id"] == 나["사용자"]["id"])

        # ── 5. 요금제 한도 (402) ───────────────────────────────────
        알id = 나["사용자"]["id"]
        with db:
            db.executemany("INSERT INTO 실행 (주인_id, 시나리오_id, 시각, 입력, 요약, 궤적, 크기) VALUES (?, ?, ?, '{}', '{}', '{}', 0)",
                           [(알id, 내시["id"], time.time())] * 28)
        s월 = 가.상태("POST", f"/api/scenarios/{내시['id']}/run")
        시나리오들 = [가.상태("POST", "/api/scenarios", dict(본, 이름=f"채움 {i}")) for i in range(9)]
        검사(f"무료 한도: 이번 달 실행 30회 다 쓰면 402 ({s월}) · 시나리오 10개 넘으면 402 (마지막 {시나리오들[-1]})",
             s월 == 402 and 시나리오들[:8] == [201] * 8 and 시나리오들[8] == 402)
        with db:
            db.execute("DELETE FROM 실행 WHERE 주인_id = ? AND 크기 = 0", (알id,))
        # 채운 시나리오를 지워 자리를 돌려 놓는다 (뒤의 가져오기·긴 시나리오 시험에 필요)
        지운 = [가.상태("DELETE", f"/api/scenarios/{x['id']}") for x in 가.값("GET", "/api/scenarios") if x["이름"].startswith("채움 ")]
        검사(f"내 시나리오 지우기 200 × {len(지운)}", 지운 == [200] * 8)

        # ── 6. 저장소 ─────────────────────────────────────────────
        def 올리기(손님_, 이름, 내용, 설명=""):
            return 손님_.요청("POST", "/api/files", 머리={"Content-Type": "application/octet-stream", "X-File-Name": quote(이름), "X-File-Desc": quote(설명)}, 날글=내용)
        s올, f올, _ = 올리기(가, "센서 기록.csv", "t,q\n0,0.1\n".encode(), "첫 파일")
        s받, 내용, h받 = 가.요청("GET", f"/api/files/{f올['id']}/download", 토큰=False)
        검사("파일 올리기 201 · 내려받기는 첨부(attachment)·한글 이름 RFC 5987·CSP sandbox·SHA-256 머리글이 내용과 같음",
             s올 == 201 and s받 == 200 and 내용 == "t,q\n0,0.1\n".encode() and "attachment" in h받["Content-Disposition"]
             and quote("센서 기록.csv") in h받["Content-Disposition"] and h받["Content-Security-Policy"] == "sandbox"
             and h받["X-Pangjeong-SHA256"] == hashlib.sha256(내용).hexdigest())
        경로이름 = 올리기(가, "../../etc/a.txt", b"x")
        경로이름 = (경로이름[0], [f["이름"] for f in 가.값("GET", "/api/files")["파일들"] if f["id"] == 경로이름[1].get("id")])
        가.상태("DELETE", f"/api/files/{가.값('GET', '/api/files')['파일들'][0]['id']}")
        나쁜파일 = [올리기(가, "a.exe", b"MZ")[0], 올리기(가, "a.html", b"<b>")[0], 올리기(가, ".hidden.txt", b"x")[0], 올리기(가, "a.json", b"{bad")[0],
                올리기(가, "a.txt", b"\xff\xfe\x00")[0], 올리기(가, "큰.txt", b"a" * (2 * 1024 * 1024 + 1))[0],
                가.상태("POST", "/api/files", 머리={"Content-Type": "text/plain", "X-File-Name": "a.txt"}, 날글=b"x")]
        검사(f"나쁜 파일: 실행 파일·HTML 415 · 점으로 시작 422 · 깨진 JSON 422 · UTF-8 아님 415 · 무료 2MB 초과 413 · octet-stream 아님 415 → {나쁜파일} · "
             f"경로가 붙은 이름은 파일 이름만 남김 {경로이름}",
             나쁜파일 == [415, 415, 422, 422, 415, 413, 415] and 경로이름 == (201, ["a.txt"]))
        남파일 = [밥.상태("GET", f"/api/files/{f올['id']}/download", 토큰=False), 밥.상태("DELETE", f"/api/files/{f올['id']}")]
        검사(f"남의 파일 내려받기·지우기 404 → {남파일}", 남파일 == [404, 404])
        s내, 내보낸, _ = 가.요청("POST", f"/api/runs/{r['id']}/export")
        파일들 = 가.값("GET", "/api/files")
        _, 낸, _ = 가.요청("GET", f"/api/files/{내보낸['파일_id']}/download", 토큰=False)
        s가, 가져온, _ = 가.요청("POST", f"/api/files/{내보낸['파일_id']}/import")
        s가csv = 가.상태("POST", f"/api/files/{f올['id']}/import")
        검사(f"실행 내보내기 201 (형식 {낸.get('형식')}) · 저장소 목록·사용량 갱신 · 가져오기로 내 팔·설정·시나리오 생김 ({가져온.get('이름')}) · CSV 가져오기 415",
             s내 == 201 and 낸["형식"] == "판정틀-실행/1" and len(파일들["파일들"]) == 2 and 파일들["사용량"]["파일바이트"] > 0
             and s가 == 201 and 가져온["정의"] == 내시["정의"] and s가csv == 415)
        for _ in range(3):                           # 벽시계 시간초과가 끼면 (재현 불가) 다시 돌린다
            s재실행, r재, _ = 가.요청("POST", f"/api/scenarios/{가져온['id']}/run")
            if s재실행 != 201 or "시간초과" not in r재["요약"]["결과종류"]:
                break
        검사("가져온 시나리오를 다시 돌리면 같은 판정 (위반·결과 종류 같음)", s재실행 == 201 and r재["요약"]["결과종류"] == r["요약"]["결과종류"] and r재["요약"]["위반"] == r["요약"]["위반"])

        # ── 7. 게시판 ─────────────────────────────────────────────
        s글, 글, _ = 가.요청("POST", "/api/posts", {"분류": "공유", "제목": "힘 7N 실행", "본문": "<script>alert(1)</script> 그대로", "실행_id": r["id"]})
        s공지 = 가.상태("POST", "/api/posts", {"분류": "공지", "제목": "공지", "본문": "내용"})
        s남실행 = 밥.상태("POST", "/api/posts", {"분류": "자유", "제목": "남의 실행", "본문": "내용", "실행_id": r["id"]})
        공유 = 밥.요청("GET", f"/api/posts/{글['id']}/run")
        검사(f"글쓰기 {s글} · 공지는 관리자만 ({s공지}) · 남의 실행 첨부는 있는지도 안 알려줌 {s남실행} · 첨부 실행은 다른 사람도 재생 가능 ({공유[0]}) · 본문은 그대로 저장 (화면은 textContent)",
             s글 == 201 and s공지 == 422 and s남실행 == 404 and 공유[0] == 200 and 공유[1]["id"] == r["id"] and "<script>" in 글["본문"])
        s댓, 댓글, _ = 밥.요청("POST", f"/api/posts/{글['id']}/comments", {"본문": "좋네요"})
        댓id = 댓글["댓글"][0]["id"]
        권한 = [밥.상태("PUT", f"/api/posts/{글['id']}", {"분류": "자유", "제목": "탈취", "본문": "내용"}), 밥.상태("DELETE", f"/api/posts/{글['id']}"),
              가.상태("PUT", f"/api/comments/{댓id}", {"본문": "탈취"}), 밥.상태("PUT", f"/api/comments/{댓id}", {"본문": "고침"})]
        검사(f"댓글 201 · 남의 글 고치기/지우기 403 · 남의 댓글 고치기 403 · 내 댓글 고치기 200 → {[s댓] + 권한}", s댓 == 201 and 권한 == [403, 403, 403, 200])
        # 1분에 10개까지 (첫 글 1 + 질문 9 = 10), 11번째는 막힘
        for i in range(9):
            가.요청("POST", "/api/posts", {"분류": "질문", "제목": f"질문 {i} 100%_특수", "본문": "본문"})
        s도배 = 가.상태("POST", "/api/posts", {"분류": "질문", "제목": "도배", "본문": "내용"})
        찾기 = 익명.값("GET", "/api/posts?q=100%25_")
        질문 = 익명.값("GET", "/api/posts?cat=" + quote("질문"))
        첫쪽 = 익명.값("GET", "/api/posts?page=1")
        검사(f"1분에 10개 넘게 쓰면 429 ({s도배}) · 찾기에서 % _ 는 글자 그대로 ({찾기['전체']}건) · 분류 거르기 ({질문['전체']}건) · 익명도 목록 읽기 ({첫쪽['전체']}건)",
             s도배 == 429 and 찾기["전체"] == 9 and 질문["전체"] == 9 and 첫쪽["전체"] == 10)
        본글 = 익명.값("GET", f"/api/posts/{글['id']}")
        조회 = 익명.값("GET", f"/api/posts/{글['id']}")["조회수"]
        검사(f"글 읽기마다 조회수 +1 ({본글['조회수']} → {조회}) · 댓글 1개 함께", 조회 == 본글["조회수"] + 1 and len(본글["댓글"]) == 1)

        # ── 8. 구독 · 결제 ────────────────────────────────────────
        s주, 주문, _ = 가.요청("POST", "/api/billing/checkout", {"요금제": "프로"})
        s조작 = 가.상태("POST", "/api/billing/mock-pay", {"orderId": 주문["주문번호"], "amount": 100})
        s다시 = 가.상태("POST", "/api/billing/mock-pay", {"orderId": 주문["주문번호"], "amount": 주문["금액"]})
        상태들 = [x[0] for x in db.execute("SELECT 상태 FROM 결제 WHERE 주문번호 = ?", (주문["주문번호"],))]
        검사(f"주문 201 (주문번호 {len(주문['주문번호'])}자, {주문['금액']}원) · 금액 조작 400 → 주문 실패 처리 · 같은 주문 다시 승인 409 → {[s주, s조작, s다시]} {상태들}",
             s주 == 201 and len(주문["주문번호"]) == 26 and 주문["금액"] == 9900 and [s조작, s다시] == [400, 409] and 상태들 == ["실패"])
        주문 = 가.값("POST", "/api/billing/checkout", {"요금제": "프로"})
        s남주문 = 밥.상태("POST", "/api/billing/mock-pay", {"orderId": 주문["주문번호"], "amount": 주문["금액"]})
        s승인, 구, _ = 가.요청("POST", "/api/billing/mock-pay", {"orderId": 주문["주문번호"], "amount": 주문["금액"]})
        검사(f"남의 주문 승인 404 ({s남주문}) · 모의 승인 200 → 프로 요금제 · 30일 구독 · 결제 기록 '완료'",
             s남주문 == 404 and s승인 == 200 and 구["요금제"] == "프로" and 구["구독"]["상태"] == "활성"
             and 29.9 * 86400 < 구["구독"]["끝"] - 구["구독"]["시작"] < 30.1 * 86400 and 구["결제"][0]["상태"] == "완료")
        s긴 = 가.상태("POST", "/api/scenarios", dict(본, 이름="긴 시나리오", 정의=dict(시정, 주기수=800)))
        s해, 해, _ = 가.요청("POST", "/api/billing/cancel", {})
        s취, 취, _ = 가.요청("POST", "/api/billing/resume", {})
        s다시취 = 가.상태("POST", "/api/billing/resume", {})
        s무주문 = 가.상태("POST", "/api/billing/checkout", {"요금제": "무료"})
        검사(f"프로가 되면 주기 800 시나리오 가능 ({s긴}) · 해지 → 해지예정 · 해지 취소 → 활성 · 두 번 취소 409 · 무료는 주문 불가 422",
             s긴 == 201 and 해["구독"]["상태"] == "해지예정" and 취["구독"]["상태"] == "활성" and s다시취 == 409 and s무주문 == 422 and s해 == s취 == 200)
        with db:
            db.execute("UPDATE 구독 SET 끝 = ? WHERE 사용자_id = ?", (time.time() - 1, 알id))
        만료 = 가.값("GET", "/api/me")
        긴id = [x for x in 가.값("GET", "/api/scenarios") if x["이름"] == "긴 시나리오"][0]["id"]
        s긴실행 = 가.상태("POST", f"/api/scenarios/{긴id}/run")
        검사(f"기간이 끝나면 자동으로 무료로 돌아감 ({만료['사용자']['요금제']}) · 무료로는 주기 800 실행 402 ({s긴실행}) — 자동 갱신 없음",
             만료["사용자"]["요금제"] == "무료" and 만료["구독"]["구독"] is None and s긴실행 == 402)

        # ── 8b. 사용량 크레딧 (충전형) ─────────────────────────────
        s크주, 크주문, _ = 가.요청("POST", "/api/billing/credits", {"팩": "중형"})
        s크조작 = 가.상태("POST", "/api/billing/mock-pay", {"orderId": 크주문["주문번호"], "amount": 999})   # 조작 → 이 주문 실패
        크주문2 = 가.값("POST", "/api/billing/credits", {"팩": "중형"})                                   # 새 주문으로 정상 결제
        크 = 가.값("POST", "/api/billing/mock-pay", {"orderId": 크주문2["주문번호"], "amount": 크주문2["금액"]})
        검사(f"크레딧 주문 201 (팩 {크주문.get('대상')}, {크주문['크레딧']}개, {크주문['금액']}원) · 금액 조작 400 · 모의 승인 → 잔액 {크.get('크레딧')} · 요금제는 무료 그대로",
             s크주 == 201 and 크주문["크레딧"] == 600 and s크조작 == 400 and 크["크레딧"] == 600 and 크["요금제"] == "무료")
        # 무료 월 한도(30회) 소진 → 크레딧으로 넘어가는지
        with db:
            db.executemany("INSERT INTO 실행 (주인_id, 시나리오_id, 시각, 입력, 요약, 궤적, 크기) VALUES (?, ?, ?, '{}', '{}', '{}', 0)",
                           [(알id, 내시["id"], time.time())] * 30)
        주기 = 가.값("GET", f"/api/scenarios/{내시['id']}")["정의"]["주기수"]
        전잔액 = 가.값("GET", "/api/billing")["크레딧"]
        s크실행 = 가.상태("POST", f"/api/scenarios/{내시['id']}/run")
        후잔액 = 가.값("GET", "/api/billing")["크레딧"]
        검사(f"월 한도(무료 30회)를 다 써도 크레딧이 있으면 실행됨 (201={s크실행}) · 잔액이 실행비용({구독.실행비용(주기)})만큼 줆 ({전잔액}→{후잔액})",
             s크실행 == 201 and 전잔액 - 후잔액 == 구독.실행비용(주기))
        # 크레딧을 바닥내면: 월 한도도 넘고 크레딧도 없어 402
        with db:
            db.execute("INSERT INTO 크레딧원장 (사용자_id, 변화, 잔액, 사유, 시각) VALUES (?, ?, 0, '시험: 비우기', ?)",
                       (알id, -후잔액, time.time()))
        s크없 = 가.상태("POST", f"/api/scenarios/{내시['id']}/run")
        검사(f"크레딧이 바닥나고 월 한도도 넘으면 402 ({s크없}) · 잔액 0",
             s크없 == 402 and 가.값("GET", "/api/billing")["크레딧"] == 0)
        with db:                                               # 뒤 시험을 위해 채운 실행을 지운다
            db.execute("DELETE FROM 실행 WHERE 주인_id = ? AND 크기 = 0", (알id,))

        # ── 9. 관리자 ─────────────────────────────────────────────
        가관리 = 가.상태("GET", "/api/admin/users")
        관리.main(["관리자", "admin"], db경로)
        관 = 손()
        관.요청("POST", "/api/auth/login", {"아이디": "admin", "비밀번호": 비번})
        사용자들 = 관.값("GET", "/api/admin/users")
        밥id = [u for u in 사용자들 if u["아이디"] == "bob"][0]["id"]
        관id = [u for u in 사용자들 if u["아이디"] == "admin"][0]["id"]
        s팀 = 관.상태("PUT", f"/api/admin/users/{밥id}", {"요금제": "팀"})
        s정지 = 관.상태("PUT", f"/api/admin/users/{밥id}", {"상태": "정지"})
        밥끊김 = 밥.값("GET", "/api/me")["사용자"]
        s정지로그인 = 손().상태("POST", "/api/auth/login", {"아이디": "bob", "비밀번호": 비번})
        s자기 = 관.상태("PUT", f"/api/admin/users/{관id}", {"역할": "사용자"})
        s모름 = 관.상태("PUT", f"/api/admin/users/{밥id}", {"요금제": "황금"})
        s공지2 = 관.상태("POST", "/api/posts", {"분류": "공지", "제목": "점검 안내", "본문": "내용", "고정": True})
        s마지막 = 관.상태("DELETE", "/api/me", {"비밀번호": 비번})
        검사(f"관리자: 일반 사용자는 403 ({가관리}) · 명령줄로 관리자 지정 · 사용자 {len(사용자들)}명 · 요금제 바꾸기 200 · 정지 200 → 정지된 사람 세션 끊김·로그인 403 · "
             f"자기 권한 빼기 409 · 모르는 요금제 422 · 공지 쓰기 201 · 마지막 관리자 탈퇴 409 → {[s팀, s정지, s정지로그인, s자기, s모름, s공지2, s마지막]}",
             가관리 == 403 and len(사용자들) >= 4 and [s팀, s정지, s정지로그인, s자기, s모름, s공지2, s마지막] == [200, 200, 403, 409, 422, 201, 409]
             and 밥끊김 is None)

        # ── 10. 탈퇴 (내 자료·글·댓글을 모두 지움) ─────────────────
        s틀탈 = 가.상태("DELETE", "/api/me", {"비밀번호": "틀린비밀번호12"})
        s탈 = 가.상태("DELETE", "/api/me", {"비밀번호": 비번})
        남은 = {표: db.execute(f"SELECT COUNT(*) FROM {표} WHERE 주인_id = ?", (알id,)).fetchone()[0] for 표 in ("팔", "안전설정", "시나리오", "실행", "파일")}
        글남음 = 익명.상태("GET", f"/api/posts/{글['id']}")
        로그인 = 손().상태("POST", "/api/auth/login", {"아이디": "alice_01", "비밀번호": 비번})
        검사(f"탈퇴: 비밀번호 틀림 403 · 맞으면 200 → 내 팔·설정·시나리오·실행·파일 모두 지움 {남은} · 다시 로그인 401 · 내가 쓴 글도 지움 ({글남음})",
             s틀탈 == 403 and s탈 == 200 and sum(남은.values()) == 0 and 로그인 == 401 and 글남음 == 404)

        # ── 11. 읽기 전용 자료 ────────────────────────────────────
        검_ = 익명.값("GET", "/api/verification")
        요_ = 익명.값("GET", "/api/requirements")
        출_ = 익명.값("GET", "/api/sources")
        요금 = 익명.값("GET", "/api/plans")
        s바꿈 = 익명.상태("POST", "/api/verification", {"a": 1})
        검사(f"읽기 전용 자료: 요구사항 {len(요_['요구사항'])}개 · 출처 {len(출_['기존'])}건 + 고유 구성 {len(출_['고유'])}건 · 요금제 {list(요금)} · 바꾸기 405",
             len(요_["요구사항"]) >= 41 and len(출_["기존"]) >= 25 and len(출_["고유"]) >= 5 and "요약" in 검_ and list(요금) == ["무료", "프로", "팀"] and s바꿈 == 405)
    finally:
        서버.shutdown()
        서버.server_close()
    통과 = sum(ok for _, ok in 결과)
    증거.기록("웹검증", [("요약", {"통과": 통과 == len(결과), "시험": len(결과), "통과수": 통과})])
    print(f"{통과}/{len(결과)} 통과")
    return 통과 == len(결과)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
