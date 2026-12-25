# [초보 안내] 웹틀 시험 — 웹 사이트가 정말 '디자인 패턴 27개 + 4단 구조' 위에 서 있는지, 그리고 그 덕을 보는지 잰다.
#   가. 구조: 27 패턴이 모두 있다 · 칸 패턴 22개는 정의 검사를 통과 · 명세 40개가 모두 참 · 표준 조합은 완전하다
#   나. 틀이 막는 실수 (같은 실수를 일부러 넣어 본다): 캐시 바꿔치기·약한 CSP·결함 숨기기·쓰기를 읽기 길로·결함 뒤 반쯤 쓴 DB·
#       파일을 여는 패턴·몰래 나눠 쓰는 전역·칸 겹침·차례 모호·쿠키 머리 주입·모르는 사건·상태적 처리 + 캐시·토큰 빼기
#   다. 효율: 같은 자료로 옛 서버(평범한 구현, 웹/옛서버.py)와 새 서버(웹틀)를 나란히 — 실행 기록 크기·재요청·긴 계산 중 읽기 지연
#   라. 캐시가 틀린 값을 주지 않는다: 쓰기 뒤 목록이 바로 바뀐다 · 남의 캐시는 안 보인다 · 모든 읽기 길이 읽기 전용 연결에서 돈다
"""test_웹틀 — 웹틀(네 번째 틀)의 구조·보장·효율 시험 (판정.db: 웹틀검증 · 웹비교 · 웹효율)"""
import gzip
import json
import os
import statistics
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 틀  # noqa: E402
from 보안 import 저장소 as 증거  # noqa: E402
from test_웹 import 손님  # noqa: E402
from 웹 import 서버 as 서  # noqa: E402
from 웹 import 실행 as 실  # noqa: E402
from 웹 import 옛서버  # noqa: E402
from 웹 import 저장소 as 저  # noqa: E402
from 웹.서비스 import 서비스  # noqa: E402
from 웹.패턴 import (HTTP어댑터, 개발군, 경로권한, 명령실행, 번호표, 요청일꾼, 요청저장점, 응답캐시, 점화식버킷,  # noqa: E402
                   표준, 표준사이트, 파일들)
from 웹.웹결과 import 웹거부  # noqa: E402
from 웹.웹틀 import 날요청, 명령, 웹빌더, 웹봉투, 웹패턴, 웹환경, 처리결과  # noqa: E402

결과, 비교, 효율 = [], [], []
비번 = "Zq7!mPw2xLk"


def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


# ═══ 일부러 틀린 패턴들 (같은 실수 실험) ═══
_몰래 = []                                             # 모듈 전역의 가변 목록 (패턴이 쓰면 정의 검사가 거부해야 한다)


class 게으른캐시(웹패턴):                                # 열쇠를 무시하고 마지막 봉투를 준다 → 남의 응답이 샐 수 있는 실수
    상태 = {"마지막": lambda: [None]}

    def 캐시(나, 키, 봉투):
        if 봉투 is None:
            return 나.마지막[0]
        나.마지막[0] = 봉투
        return 봉투


class 약한CSP(웹패턴):                                   # CSP 를 '*' 로 덮어쓰는 실수
    순서 = 99

    def 머리글(나, 요청, 응답):
        return 응답._replace(머리=응답.머리 + (("Content-Security-Policy", "default-src *"),))


class 결함숨김(웹패턴):                                  # 모든 거부·결함을 404 로 바꾸는 실수
    순서 = 1

    def 기각처리(나, 거부):
        return (404, {"오류": "없음"}, ())


class 결함처리(웹패턴):                                  # 처리 중 DB 에 쓰고 나서 터지는 결함
    필요 = ("퍼사드",)

    def 처리(나, 요청, 사람):
        return 나.퍼사드.부르기(명령("결함시험", 사람, {}))


class 저장점없음(웹패턴):                                # 메멘토를 '없음' 으로 — 결함이 나도 되돌리지 않음
    def 저장점(나, 차수):
        return "없음"


class 모두읽기길(웹패턴):                                # 쓰는 요청까지 읽기 길로 보내는 실수
    def 일꾼(나, 차수):
        return "읽기풀"


class 파일여는패턴(웹패턴):                              # 패턴이 파일을 연다
    def 처리(나, 요청, 사람):
        return open("/etc/passwd").read()


class 전역나눔(웹패턴):                                  # 패턴이 모듈 전역 가변 목록을 몰래 쓴다
    def 관찰(나, 기록):
        _몰래.append(기록)


class 둘째처리(웹패턴):                                  # 처리 칸을 하나 더 채운다
    def 처리(나, 요청, 사람):
        return 처리결과(200, {})


class 같은순서입력(웹패턴):                              # 어댑터와 같은 순서(10)의 입력 패턴 → 차례 모호
    순서 = 10

    def 입력(나, 요청):
        return 요청


class 쿠키주입(웹패턴):                                  # 쿠키 값에 줄바꿈을 넣어 머리를 끼워 넣는 실수
    def 처리(나, 요청, 사람):
        return 처리결과(200, {}, ("abc\r\nSet-Cookie: admin=1", 10))


class 엉뚱한사건(웹패턴):                                # 리액터가 모르는 처리기 이름을 낸다
    def 수신(나, 사건):
        return "폭발처리"


class 상태적처리(웹패턴):                                # 앞 요청에 따라 응답이 바뀌는 처리 + 캐시
    성질 = "상태적"
    상태 = {"n": lambda: [0]}
    필요 = ("퍼사드",)

    def 처리(나, 요청, 사람):
        나.n[0] += 1
        return 처리결과(200, {"n": 나.n[0]})


class 결함퍼사드(서비스):
    def 기능_결함시험(self, 나, a):
        self._db().execute("INSERT INTO 가입시도 (주소, 시각) VALUES ('결함', 0)")
        raise RuntimeError("처리 중 결함")


class 가짜중재자:
    def __init__(self):
        self.받은 = []

    def 알림(self, 사건, 사람, 자료):
        self.받은.append((사건, 사람, 자료))


# 사이트(…): 서버 없이 한 스레드에서 도는 웹판정기 (한줄실행기)
def 사이트(빼기=(), 더하기=(), 퍼사드클래스=서비스, 금고=None):
    폴더 = tempfile.mkdtemp(prefix="웹틀시험_")
    db경로 = os.path.join(폴더, "웹.db")
    db = 저.열기(db경로)
    실.기본채우기(db)
    퍼사드 = 퍼사드클래스(db경로)
    실행 = 서.한줄실행기(db, 퍼사드)
    cls = 웹빌더().패턴(*표준, 개발군).빼기(*빼기).패턴(*더하기).만들기()
    판정기 = cls(웹환경("T", {"h:1"}, 퍼사드, 실행, 가짜중재자(), False, 서.정적파일, 금고=금고))
    실행.판정기 = 판정기
    return 판정기, db


# 금고용_결함요청(금고): 처리 칸이 DB 에 쓰고 터지는 사이트에 요청 하나 → (상태, 응답 본문, 금고 key)  — test_금고 가 쓴다
def 금고용_결함요청(금):
    판, db = 사이트(빼기=(명령실행,), 더하기=(결함처리,), 퍼사드클래스=결함퍼사드, 금고=금)
    s, v, _, _ = 요(판, "POST", "/api/auth/login", {"아이디": "x", "비밀번호": "y"})
    키들 = [k for k, 색 in 금.목록() if v and k.endswith(":" + str(v.get("참조")))]
    return s, v, (키들[0] if 키들 else None)


def 요(판정기, 방법, 경로, 본문=None, 쿠키=None, 토큰="T", 머리=()):
    경, _, 질 = 경로.partition("?")
    h = [("Host", "h:1"), ("Accept-Encoding", "identity")] + list(머리)
    if 토큰:
        h.append(("X-Pangjeong-Token", 토큰))
    if 쿠키:
        h.append(("Cookie", "pj_sess=" + 쿠키))
    몸 = None
    if 본문 is not None:
        h.append(("Content-Type", "application/json"))
        몸 = json.dumps(본문).encode()
    응 = 판정기.판정(날요청(방법, 경, 질, tuple(h), "9.9.9.9", time.time()),
                  (lambda 한도: 몸) if 몸 is not None else None)
    쿠 = next((v.split(";")[0].split("=", 1)[1] for k, v in 응.머리 if k == "Set-Cookie"), None)
    try:
        값 = json.loads(응.본문) if 응.본문 else None
    except ValueError:
        값 = 응.본문
    return 응.상태, 값, dict(응.머리), 쿠


def 가입(판정기, 아이디):
    s, v, h, 쿠 = 요(판정기, "POST", "/api/auth/signup", {"아이디": 아이디, "이메일": f"{아이디}@x.com", "비밀번호": 비번})
    return 쿠, v["사용자"]


def 가_구조():
    검사(f"번호표에 패턴 27개 · 파일 27개 (판정틀 패턴들 폴더와 같은 번호·이름)", sorted(번호표) == list(range(1, 28)) and len(파일들) == 27)
    클래스 = [P for v in 번호표.values() for P in v if isinstance(P, type)]
    기능 = [x for v in 번호표.values() for x in v if isinstance(x, str)]
    문제 = {P.이름: P.정의문제 for P in 클래스 if P.정의문제}
    검사(f"칸 패턴 {len({번 for 번, v in 번호표.items() if isinstance(v[0], type)})}종 ({len(클래스)} 클래스) 모두 정의 검사 통과 (바이트코드 허용 목록 포함) {문제 or ''}",
         not 문제 and len({번 for 번, v in 번호표.items() if isinstance(v[0], type)}) == 22)
    print("    틀 기능:", 기능)
    검사("틀 기능 5종이 실제로 있다: 웹빌더 · 복제 · 서비스(퍼사드) · 차례로 · 방문",
         callable(웹빌더) and all(callable(getattr(표준사이트(), m, None)) for m in ("복제", "차례로", "방문")) and callable(서비스))
    가짜퍼 = type("가짜퍼사드", (), {"부르기": lambda self, 명: 처리결과(200, {"기능": 명.기능, **명.인자})})
    명세수, 틀림 = 0, {}
    for P in 클래스:
        주입 = ({"퍼사드": 가짜퍼()} if "퍼사드" in P.필요 else {}) | ({"중재자": 가짜중재자()} if "중재자" in P.필요 else {})
        r = 틀.명세확인(P, **주입)
        명세수 += len(틀.명세들(P))
        if r:
            틀림[P.이름] = r
    검사(f"패턴 명세 {명세수}개가 모두 참 {틀림 or ''}", not 틀림 and 명세수 >= 40)
    S = 표준사이트()
    채운칸 = {k for P in S.패턴들 for k in P.칸구현}
    검사(f"표준 조합: 조합문제 없음 · 완전성 통과 · 칸 {len(채운칸)}/{len(S.칸표)} 모두 채움 · 패턴 {len(S.패턴들)}개",
         S.조합문제 == () and S.완전성() == [] and 채운칸 == set(S.칸표))
    단계 = {"입구": ("입력", "정적", "전역", "캐시"), "for 미분연산자": ("연산자",), "if 독립시행": ("허용",),
          "try 종속변수": ("저장점", "처리", "응답", "압축", "머리글", "관찰"), "except": ("기각처리",)}
    검사(f"4단 구조의 단계마다 패턴이 있다: " + ", ".join(f"{k} {sum(len(S._차례[c]) for c in v)}" for k, v in 단계.items()),
         all(sum(len(S._차례[c]) for c in v) >= 1 for v in 단계.values()))


def 나_틀이막는실수():
    기록 = []

    def 실수(번호, 이름, 결과글, 잡음):
        기록.append((번호, 이름, 결과글, bool(잡음)))
        print(f"    {'잡음' if 잡음 else '놓침'}  {번호} {이름}: {결과글}")

    # M1 캐시가 열쇠를 무시 → 남의 응답이 샐 뻔함
    판, db = 사이트(빼기=(응답캐시,), 더하기=(게으른캐시,))
    가쿠, _ = 가입(판, "alice")
    s1, 팔, _, _ = 요(판, "POST", "/api/arms", {"이름": "앨리스 비밀 팔", "설명": "", "정의": 요(판, "GET", "/api/arms")[1][0]["정의"]}, 쿠키=가쿠)
    요(판, "GET", f"/api/arms/{팔['id']}", 쿠키=가쿠)
    s, v, _, _ = 요(판, "GET", "/api/profiles")
    실수("M1", "캐시 패턴이 열쇠를 무시하고 마지막 응답을 줌", f"익명의 /api/profiles → {s} (앨리스의 팔이 아니라)",
         s == 500 and "앨리스" not in json.dumps(v, ensure_ascii=False))
    # M2 약한 CSP
    판, db = 사이트(더하기=(약한CSP,))
    s, v, h, _ = 요(판, "GET", "/api/meta")
    실수("M2", "데코레이터가 CSP 를 'default-src *' 로 덮어씀", f"최종 CSP = {h['Content-Security-Policy'][:24]}…",
         h["Content-Security-Policy"].startswith("default-src 'self'"))
    # M3 결함을 404 로 숨김 + M4 결함 뒤 반쯤 쓴 DB (메멘토)
    판, db = 사이트(빼기=(명령실행,), 더하기=(결함처리, 결함숨김), 퍼사드클래스=결함퍼사드)
    가쿠, _ = 가입(판, "bob") if False else (None, None)
    s, v, _, _ = 요(판, "POST", "/api/auth/login", {"아이디": "x", "비밀번호": "y"})
    남음 = db.execute("SELECT COUNT(*) FROM 가입시도 WHERE 주소 = '결함'").fetchone()[0]
    실수("M3", "기각처리가 처리 결함(칸오류)을 404 로 바꿈", f"상태 {s}", s == 500)
    실수("M4", "처리가 DB 에 쓰고 나서 터짐 (메멘토: 요청 시작으로 되돌림)", f"남은 행 {남음}", 남음 == 0)
    판, db = 사이트(빼기=(명령실행, 요청저장점), 더하기=(결함처리, 저장점없음), 퍼사드클래스=결함퍼사드)
    요(판, "POST", "/api/auth/login", {"아이디": "x", "비밀번호": "y"})
    남음없음 = db.execute("SELECT COUNT(*) FROM 가입시도 WHERE 주소 = '결함'").fetchone()[0]
    검사(f"대조: 메멘토를 '없음' 으로 바꾸면 결함 뒤에도 반쯤 쓴 행이 남는다 ({남음없음}행) — 되돌림은 메멘토 패턴의 몫", 남음없음 == 1)
    # M5 쓰는 요청을 읽기 길로
    판, db = 사이트(빼기=(요청일꾼,), 더하기=(모두읽기길,))
    전 = db.execute("SELECT COUNT(*) FROM 사용자").fetchone()[0]
    s, v, _, _ = 요(판, "POST", "/api/auth/signup", {"아이디": "carol", "이메일": "c@x.com", "비밀번호": 비번})
    후 = db.execute("SELECT COUNT(*) FROM 사용자").fetchone()[0]
    실수("M5", "작업자 풀이 가입(차수 1)을 읽기 길로 보냄", f"상태 {s} · 사용자 {전}→{후}", s == 500 and 전 == 후)
    # M6 파일을 여는 패턴 · M7 전역 가변 공유
    실수("M6", "처리 패턴이 open() 으로 파일을 읽음", f"정의문제 {파일여는패턴.정의문제[:1]}", bool(파일여는패턴.정의문제))
    실수("M7", "관찰 패턴이 모듈 전역 목록에 몰래 씀", f"정의문제 {전역나눔.정의문제[:1]}", bool(전역나눔.정의문제))
    S = 웹빌더().패턴(*표준, 개발군, 파일여는패턴).빼기(명령실행).만들기()
    검사(f"정의문제가 있는 패턴을 넣은 조합은 완전성 검사에서 막힌다 → 서버가 켜지지 않음 ({len(S.완전성())}건)", len(S.완전성()) >= 1)
    # M8 칸 겹침 · M9 차례 모호 · M12 상태적 처리 + 캐시
    S = 웹빌더().패턴(*표준, 개발군, 둘째처리).만들기()
    실수("M8", "처리 칸에 패턴 둘 (누가 처리할지 모호)", S.조합문제[0][:40] if S.조합문제 else "통과", bool(S.조합문제))
    S = 웹빌더().패턴(*표준, 개발군, 같은순서입력).만들기()
    실수("M9", "입력 사슬에 같은 순서의 패턴 둘 (차례 모호)", S.조합문제[0][:40] if S.조합문제 else "통과", bool(S.조합문제))
    S = 웹빌더().패턴(*표준, 개발군, 상태적처리).빼기(명령실행).만들기()
    실수("M10", "앞 요청에 따라 응답이 바뀌는 처리 + 응답 캐시", S.조합문제[0][:40] if S.조합문제 else "통과", bool(S.조합문제))
    # M11 쿠키 머리 주입
    판, db = 사이트(빼기=(명령실행,), 더하기=(쿠키주입,))
    s, v, h, _ = 요(판, "GET", "/api/arms")
    실수("M11", "처리가 줄바꿈 든 쿠키 값을 냄 (머리 주입)", f"상태 {s} · Set-Cookie {'있음' if 'Set-Cookie' in h else '없음'}",
         s == 500 and "Set-Cookie" not in h)
    # M12 리액터가 모르는 처리기
    판, db = 사이트(더하기=(엉뚱한사건,), 빼기=tuple(P for P in 표준 if P.이름 == "사건배분"))
    try:
        판.수신("요청")
        잡음 = False
    except 틀.칸오류:
        잡음 = True
    실수("M12", "리액터가 모르는 처리기 이름을 냄", "칸오류" if 잡음 else "통과", 잡음)
    # M13 허용 패턴을 모두 빼도 틀의 Host·토큰은 남는다
    판, db = 사이트(빼기=(경로권한, 점화식버킷))
    s토큰 = 요(판, "POST", "/api/auth/login", {"아이디": "x", "비밀번호": "y"}, 토큰=None)[0]
    s호스트 = 판.판정(날요청("GET", "/api/arms", "", (("Host", "evil:1"),), "1", 0.0)).상태
    실수("M13", "허용 패턴(권한·버킷)을 모두 뺀 조합", f"토큰 없음 {s토큰} · 낯선 Host {s호스트}", s토큰 == 403 and s호스트 == 421)
    # M14 기각처리 사슬을 통째로 빼도 상태 번호는 맞다
    판, db = 사이트(빼기=tuple(P for P in 표준 if "기각처리" in P.칸구현))
    s없음 = 요(판, "GET", "/api/nothing")[0]
    s로그인 = 요(판, "GET", "/api/files")[0]
    실수("M14", "기각처리 사슬(책임 연쇄)을 통째로 뺀 조합", f"없는 주소 {s없음} · 로그인 필요 {s로그인}", s없음 == 404 and s로그인 == 401)
    잡은 = sum(1 for x in 기록 if x[3])
    검사(f"같은 실수 {len(기록)}가지를 틀이 모두 잡거나 무력화 (조합·정의·계약·틀 강제·메멘토) — 잡음 {잡은}/{len(기록)}", 잡은 == len(기록))
    비교.extend(기록)


def 다_효율():
    폴더 = tempfile.mkdtemp(prefix="웹효율_")
    줄 = []
    for 이름, 만들기 in (("옛 서버", 옛서버.서버만들기), ("웹틀", 서.서버만들기)):
        서버, 앱 = 만들기("127.0.0.1", 0, os.path.join(폴더, 이름 + ".db"))
        포트 = 서버.server_address[1]
        threading.Thread(target=서버.serve_forever, daemon=True).start()
        try:
            손 = 손님(포트, 앱.토큰)
            손.요청("POST", "/api/auth/signup", {"아이디": "speed", "이메일": "s@x.com", "비밀번호": 비번})
            with 앱.db:
                앱.db.execute("UPDATE 사용자 SET 요금제 = '팀' WHERE 아이디 = 'speed'")
            팔 = 손.값("GET", "/api/arms")[0]
            설정 = 손.값("GET", "/api/profiles")[0]
            시작 = [0.0, -0.4, 0.9, 0.3, 0.2, 0.1]
            정의 = {"시작": 시작, "목표": [0.5, 0.05, 0.05], "주기수": 1000, "고장": [], "금지구": [], "접촉": False, "추적기": False,
                  "편향": False, "씨앗": 1}
            시 = 손.값("POST", "/api/scenarios", {"이름": "긴 실행", "팔_id": 팔["id"], "안전설정_id": 설정["id"], "정의": 정의})
            s, r, _ = 손.요청("POST", f"/api/scenarios/{시['id']}/run")
            assert s == 201, (이름, s, r)
            # ① 실행 기록 다시 받기 (재생 화면)
            gz = {"Accept-Encoding": "gzip"}
            시간 = []
            for _ in range(20):
                t = time.perf_counter()
                st, 본, h = 손.요청("GET", f"/api/runs/{r['id']}", 토큰=False, 머리=gz)
                시간.append(time.perf_counter() - t)
            크기 = int(h.get("Content-Length", len(본) if isinstance(본, bytes) else 0)) if True else 0
            # ② 정적 파일 다시 받기 (ETag)
            _, _, h1 = 손.요청("GET", "/static/app.js", 토큰=False)
            태그 = h1.get("ETag")
            st2, _, h2 = 손.요청("GET", "/static/app.js", 토큰=False, 머리={"If-None-Match": 태그} if 태그 else {})
            # ③ 긴 계산(1000 주기 실행) 중의 읽기 지연
            지연 = []
            끝 = threading.Event()

            def 긴실행():
                손님(포트, 앱.토큰).요청 if False else None
                c = 손님(포트, 앱.토큰)
                c.쿠키 = 손.쿠키
                c.요청("POST", f"/api/scenarios/{시['id']}/run")
                끝.set()
            th = threading.Thread(target=긴실행)
            th.start()
            time.sleep(0.05)
            읽는이 = 손님(포트, 앱.토큰)
            while not 끝.is_set() and len(지연) < 200:
                t = time.perf_counter()
                읽는이.요청("GET", "/api/arms", 토큰=False)
                지연.append(time.perf_counter() - t)
            th.join()
            # ④ 전역 자료 반복 (검증 요약: 옛 서버는 매번 판정.db 를 읽음)
            t = time.perf_counter()
            for _ in range(30):
                손.요청("GET", "/api/verification", 토큰=False)
            전역ms = (time.perf_counter() - t) / 30 * 1000
            줄.append({"구현": 이름, "실행기록_ms": round(statistics.median(시간) * 1000, 2), "실행기록_바이트": 크기,
                      "정적_재요청": st2, "정적_재요청_바이트": int(h2.get("Content-Length", 0)),
                      "긴계산중_읽기_최대ms": round(max(지연) * 1000, 1) if 지연 else None, "긴계산중_읽기_횟수": len(지연),
                      "검증요약_ms": round(전역ms, 2)})
        finally:
            서버.shutdown()
            서버.server_close()
    옛, 새 = 줄
    for x in 줄:
        print("    ", x)
    효율.extend(줄)
    검사(f"실행 기록 전송 크기: 옛 {옛['실행기록_바이트']:,}B → 웹틀 {새['실행기록_바이트']:,}B (gzip 전략 + 캐시)",
         새["실행기록_바이트"] * 3 < 옛["실행기록_바이트"])
    검사(f"실행 기록 다시 받기 중앙값: 옛 {옛['실행기록_ms']}ms → 웹틀 {새['실행기록_ms']}ms (프록시 캐시)", 새["실행기록_ms"] < 옛["실행기록_ms"])
    검사(f"정적 파일 재요청: 옛 {옛['정적_재요청']} ({옛['정적_재요청_바이트']:,}B) → 웹틀 {새['정적_재요청']} ({새['정적_재요청_바이트']}B) (ETag 데코레이터)",
         새["정적_재요청"] == 304 and 새["정적_재요청_바이트"] == 0)
    검사(f"1000 주기 계산 중 읽기 요청 최대 지연: 옛 {옛['긴계산중_읽기_최대ms']}ms ({옛['긴계산중_읽기_횟수']}번 응답) → "
         f"웹틀 {새['긴계산중_읽기_최대ms']}ms ({새['긴계산중_읽기_횟수']}번) (작업열 + 읽기풀)",
         새["긴계산중_읽기_횟수"] > 옛["긴계산중_읽기_횟수"] and 새["긴계산중_읽기_최대ms"] < 옛["긴계산중_읽기_최대ms"])
    검사(f"검증 요약 반복: 옛 {옛['검증요약_ms']}ms → 웹틀 {새['검증요약_ms']}ms (싱글턴 전역 상수)", 새["검증요약_ms"] < 옛["검증요약_ms"])


def 라_캐시정확성():
    판, db = 사이트()
    가쿠, 가 = 가입(판, "alice")
    나쿠, 나 = 가입(판, "bob2x")
    기팔 = 요(판, "GET", "/api/arms")[1][0]
    전 = len(요(판, "GET", "/api/arms", 쿠키=가쿠)[1])
    요(판, "GET", "/api/arms", 쿠키=가쿠)                                     # 캐시에 들어감
    요(판, "POST", "/api/arms", {"이름": "새 팔", "설명": "", "정의": 기팔["정의"]}, 쿠키=가쿠)
    후 = len(요(판, "GET", "/api/arms", 쿠키=가쿠)[1])
    밥 = len(요(판, "GET", "/api/arms", 쿠키=나쿠)[1])
    지표 = 판.패턴(응답캐시).적중
    검사(f"쓰기 뒤 목록이 바로 바뀜 (앨리스 {전}→{후}) · 같은 주소라도 밥에게는 밥의 목록 ({밥}) · 캐시 적중 {지표[0]} 놓침 {지표[1]}",
         후 == 전 + 1 and 밥 == 전 and 지표[0] >= 1)
    # 시나리오를 지우면 그 실행도 목록에서 사라진다 (컴포지트가 Δ 를 펼쳐 실행의 세대도 올림)
    시 = 요(판, "POST", "/api/scenarios", {"이름": "s", "팔_id": 기팔["id"], "안전설정_id": 요(판, "GET", "/api/profiles")[1][0]["id"],
                                         "정의": {"시작": [0.0, -0.4, 0.9, 0.3, 0.2, 0.1], "목표": [0.5, 0.05, 0.05], "주기수": 50,
                                                "고장": [], "금지구": [], "접촉": False, "추적기": False, "편향": False, "씨앗": 1}},
          쿠키=가쿠)[1]
    s실, 실행, _, _ = 요(판, "POST", f"/api/scenarios/{시['id']}/run", 쿠키=가쿠)
    목1 = len(요(판, "GET", "/api/runs", 쿠키=가쿠)[1])
    요(판, "GET", "/api/runs", 쿠키=가쿠)
    요(판, "DELETE", f"/api/scenarios/{시['id']}", 쿠키=가쿠)
    목2 = len(요(판, "GET", "/api/runs", 쿠키=가쿠)[1])
    검사(f"시나리오를 지우면 실행 목록 캐시도 무효 ({목1} → {목2}) — 차분 나무(컴포지트)가 '실행 지우기' 를 펼침", s실 == 201 and 목1 == 목2 + 1)
    # 모든 GET 길이 읽기 전용 연결에서 돌아도 되는가 (서버: 차수 0 = 읽기풀 = query_only)
    폴더 = tempfile.mkdtemp(prefix="웹읽기_")
    서버, 앱 = 서.서버만들기("127.0.0.1", 0, os.path.join(폴더, "w.db"))
    포트 = 서버.server_address[1]
    threading.Thread(target=서버.serve_forever, daemon=True).start()
    try:
        c = 손님(포트, 앱.토큰)
        c.요청("POST", "/api/auth/signup", {"아이디": "reader", "이메일": "r@x.com", "비밀번호": 비번})
        with 앱.db:
            앱.db.execute("UPDATE 사용자 SET 역할 = '관리자' WHERE 아이디 = 'reader'")
        시들 = c.값("GET", "/api/scenarios")
        s, r, _ = c.요청("POST", f"/api/scenarios/{시들[-1]['id']}/run")
        파 = c.값("POST", f"/api/runs/{r['id']}/export")
        글 = c.값("POST", "/api/posts", {"분류": "공유", "제목": "글 하나", "본문": "내용입니다", "실행_id": r["id"]})
        계산 = c.값("POST", "/api/oracle", {"층": "곡선"})
        from 웹.패턴.행동15_인터프리터 import 문법표
        상태들 = {}
        for 방법, 문법, 길, 종류, 권한, 본문 in 문법표:
            if 방법 != "GET":
                continue
            번호 = {"/api/arms/": c.값("GET", "/api/arms")[0]["id"], "/api/profiles/": c.값("GET", "/api/profiles")[0]["id"],
                  "/api/scenarios/": 시들[0]["id"], "/api/runs/": r["id"], "/api/posts/": 글["id"], "/api/files/": 파["파일_id"],
                  "/api/research/": 1, "/api/jobs/": 계산["id"]}
            경로 = 문법
            for 앞, n in 번호.items():
                if 문법.startswith(앞):
                    경로 = 문법.replace("{번호}", str(n))
            상태들[경로] = c.상태("GET", 경로, 토큰=False)
        나쁜 = {k: v for k, v in 상태들.items() if v >= 400}
        m = c.값("GET", "/api/admin/metrics")
        검사(f"GET 길 {len(상태들)}개를 모두 불러 4xx·5xx 없음 (읽기 전용 연결에서 쓰기를 시도하는 길 없음) {나쁜 or ''} · 지표 500 = {m['상태'].get('500', 0)}",
             not 나쁜 and m["상태"].get("500", 0) == 0)
        검사(f"관리자 지표: 요청 {m['요청']} · 차수별 {m['차수']} · 캐시 {m['캐시']} · 분류 {m['분류']}", m["요청"] > 0 and "0" in m["차수"])
    finally:
        서버.shutdown()
        서버.server_close()


def main():
    import 동작순서
    검사("README 「동작 순서」 표의 위치(파일:줄)가 코드의 '# ▶' 단계 주석과 같음", 동작순서.main(검사만=True))
    가_구조()
    나_틀이막는실수()
    라_캐시정확성()
    다_효율()
    통과 = sum(ok for _, ok in 결과)
    증거.기록("웹비교", [(번호, {"실수": 이름, "결과": 글, "잡음": 잡음}) for 번호, 이름, 글, 잡음 in 비교])
    증거.기록("웹효율", [(x["구현"], x) for x in 효율])
    증거.기록("웹틀검증", [("요약", {"통과": 통과 == len(결과), "시험": len(결과), "통과수": 통과,
                                  "실수": len(비교), "잡은실수": sum(1 for x in 비교 if x[3])})])
    print(f"{통과}/{len(결과)} 통과")
    return 통과 == len(결과)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
