# [초보 안내] 웹 서버 — 브라우저 화면(정적 파일)과 JSON API 를 내준다. 바깥 라이브러리 없이 파이썬 표준 http.server 만 쓴다.
# 실행:  python -m 웹.서버            → http://127.0.0.1:8765  (이 컴퓨터에서만 열림)
# 보안 (이 서버는 계정·결제·로봇 안전 판정 결과를 다루므로 기본을 단단히):
#   1. 127.0.0.1 에만 묶는다. --host 로 바꾸면 경고 (HTTPS 는 앞단 리버스 프록시가 맡고, 그때는 --secure-cookie)
#   2. Host 머리글이 우리 주소가 아니면 거부 (DNS 리바인딩 막기)
#   3. 바꾸는 요청(POST·PUT·DELETE)은 서버가 켤 때 만든 비밀 토큰을 X-Pangjeong-Token 으로 보내야 함 (CSRF 막기)
#   4. 로그인 세션은 HttpOnly·SameSite=Strict 쿠키 (스크립트가 못 읽고, 다른 사이트에서 온 요청에는 안 붙음)
#   5. 본문은 JSON 64KB (파일 올리기만 요금제 한도까지), NaN·Infinity 금지
#   6. CSP — 우리 서버의 파일만 실행·연결, 인라인 스크립트·스타일 금지, 다른 사이트에 끼워 넣기 금지
#   7. 내부 오류의 자세한 내용은 화면에 내보내지 않고 서버 콘솔에만 남긴다
"""웹.서버 — 계정·게시판·저장소·구독 + 로봇 자료(팔·안전설정·시나리오·실행) CRUD + 검증 읽기 + 정적 화면

    계정    POST /api/auth/signup  /login  /logout  /reset-request  /reset     GET /api/me
            PUT /api/me/password   DELETE /api/me
    로봇    /api/arms  /api/profiles  /api/scenarios  (GET 목록·POST 만들기, /<id> GET·PUT·DELETE)
            POST /api/scenarios/<id>/run     GET /api/runs?scenario=  /api/runs/<id>  DELETE /api/runs/<id>
            POST /api/runs/<id>/export (저장소로 내보내기)
    게시판  GET /api/posts?page=&q=&cat=   POST /api/posts   /api/posts/<id> GET·PUT·DELETE
            POST /api/posts/<id>/comments   PUT·DELETE /api/comments/<id>   GET /api/posts/<id>/run
    저장소  GET /api/files   POST /api/files (본문 = 파일, X-File-Name)   GET /api/files/<id>/download
            DELETE /api/files/<id>   POST /api/files/<id>/import (시나리오로 가져오기)
    구독    GET /api/plans   GET /api/billing   POST /api/billing/checkout  /confirm  /mock-pay  /cancel  /resume
    관리자  GET /api/admin/users   PUT /api/admin/users/<id>
    읽기    GET /api/meta  /api/verification  /api/requirements  /api/sources
"""
import argparse
import hmac
import json
import os
import secrets
import sys
import threading
import time
import traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from 로봇.공간 import 모델3 as M  # noqa: E402
from 로봇.고차.안전틀2 import _실수설정  # noqa: E402
from 웹 import 검사 as 검  # noqa: E402
from 웹 import 게시판 as 게  # noqa: E402
from 웹 import 계정 as 계  # noqa: E402
from 웹 import 구독  # noqa: E402
from 웹 import 실행 as 실  # noqa: E402
from 웹 import 자료실 as 자  # noqa: E402
from 웹 import 저장소 as 저  # noqa: E402

정적 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "정적")
정적파일 = {"/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
         "/static/style.css": ("style.css", "text/css; charset=utf-8")}
최대본문 = 64 * 1024
최대파일 = max(p["파일MB"] for p in 구독.요금제들.values()) * 1024 * 1024
쿠키이름 = "pj_sess"
보안머리글 = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                               "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
}



# 메타(): 화면이 입력 칸을 그리는 데 쓰는 설명표 (고장 종류, 한계·판정기·센서 칸의 범위와 뜻, 결제 수단)
#   서버와 스냅샷이 같은 함수를 써서 두 화면이 똑같은 칸을 보이게 한다
def 메타():
    return {"고장종류": list(검.고장종류), "제약이름": list(M.제약이름), "분류": list(검.분류들),
            "한계칸": {k: list(v) for k, v in 검.한계칸.items()}, "센서칸": {k: list(v) for k, v in 검.센서칸.items()},
            "판정기칸": {k: [lo, hi, 검.판정기설명.get(k, "")] for k, (lo, hi) in _실수설정.items()},
            "자동칸": list(검.자동칸), "기본안전설정": 검.기본안전설정(), "결제수단": 구독.결제수단이름()}

class 요청오류(Exception):
    def __init__(self, 상태, 말):
        super().__init__(말)
        self.상태, self.말 = 상태, 말


def _nan거부(x):
    raise 요청오류(400, f"JSON 에 {x} 는 쓸 수 없음")


# 앱: 서버 하나의 상태 (DB·잠금·CSRF 토큰·메일 발송기·쿠키 설정)
class 앱:
    def __init__(self, db경로=None, 호스트="127.0.0.1", 포트=8765, 안전쿠키=False):
        self.db = 저.열기(db경로)
        실.기본채우기(self.db)
        self.잠금 = threading.Lock()
        self.토큰 = secrets.token_urlsafe(32)
        self.호스트, self.포트, self.안전쿠키 = 호스트, 포트, 안전쿠키
        self.메일 = 계.메일발송기()

    def 허용Host(self, 포트):
        return {f"{h}:{포트}" for h in {"127.0.0.1", "localhost", self.호스트}}


class 처리기(BaseHTTPRequestHandler):
    server_version = "pangjeong"
    sys_version = ""
    앱: 앱 = None

    def log_message(self, 형식, *인자):
        sys.stderr.write("[웹] " + (형식 % 인자) + "\n")

    # ── 응답 ──────────────────────────────────────────────────────
    def _보내기(self, 상태, 본문, 종류, 캐시=False, 머리=None):
        self.send_response(상태)
        self.send_header("Content-Type", 종류)
        self.send_header("Content-Length", str(len(본문)))
        self.send_header("Cache-Control", "no-cache" if 캐시 else "no-store")
        머리 = 머리 or []
        덮을 = {k for k, _ in 머리}
        for k, v in 보안머리글.items():
            if k not in 덮을:
                self.send_header(k, v)
        for k, v in 머리:
            self.send_header(k, v)
        for c in getattr(self, "_쿠키들", []):
            self.send_header("Set-Cookie", c)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(본문)

    def _json(self, 상태, 값):
        self._보내기(상태, json.dumps(값, ensure_ascii=False, allow_nan=False).encode("utf-8"), "application/json; charset=utf-8")

    def _쿠키설정(self, 값, 수명):
        c = f"{쿠키이름}={값}; Path=/; HttpOnly; SameSite=Strict; Max-Age={수명}"
        if self.앱.안전쿠키:
            c += "; Secure"
        self._쿠키들 = getattr(self, "_쿠키들", []) + [c]

    # ── 요청 읽기 ─────────────────────────────────────────────────
    def _길이(self, 한도):
        try:
            길이 = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            raise 요청오류(400, "Content-Length 가 숫자가 아님") from None
        if not 0 < 길이 <= 한도:
            raise 요청오류(413, f"본문은 1 ~ {한도} 바이트")
        return 길이

    def _본문(self):
        종류 = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if 종류 != "application/json":
            raise 요청오류(415, "본문은 application/json 이어야 함")
        길이 = self._길이(최대본문)
        try:
            v = json.loads(self.rfile.read(길이).decode("utf-8"), parse_constant=_nan거부)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise 요청오류(400, "JSON 형식 오류") from None
        if not isinstance(v, dict):
            raise 요청오류(400, "JSON 최상위는 객체여야 함")
        return v

    def _세션토큰(self):
        try:
            c = SimpleCookie(self.headers.get("Cookie") or "")
        except Exception:                                   # noqa: BLE001 — 깨진 쿠키는 없는 것으로
            return None
        return c[쿠키이름].value if 쿠키이름 in c else None

    def _검문(self, 바꿈):
        if (self.headers.get("Host") or "") not in self.앱.허용Host(self.server.server_address[1]):
            raise 요청오류(421, "허용되지 않은 Host")
        if 바꿈:
            토큰 = self.headers.get("X-Pangjeong-Token") or ""
            if not hmac.compare_digest(토큰.encode(), self.앱.토큰.encode()):
                raise 요청오류(403, "토큰이 없거나 틀림 — 화면을 새로 고치세요")

    @staticmethod
    def _번호(조각):
        if not 조각.isdigit() or len(조각) > 12:
            raise 요청오류(404, "없는 주소")
        return int(조각)

    @staticmethod
    def _정수칸(b, 칸, 없어도=False):
        x = b.get(칸)
        if x is None and 없어도:
            return None
        if isinstance(x, bool) or not isinstance(x, int):
            raise 검.검사오류(f"{칸}: 정수여야 함")
        return x

    # ── 공통 입구 ─────────────────────────────────────────────────
    def _처리(self, 방법):
        self._쿠키들 = []
        try:
            주소 = urlsplit(self.path)
            self._검문(방법 in ("POST", "PUT", "DELETE"))
            조각 = [unquote(x) for x in 주소.path.split("/") if x]
            if 방법 in ("GET", "HEAD") and not 조각:
                return self._첫화면()
            if 방법 in ("GET", "HEAD") and 주소.path in 정적파일:
                return self._정적(주소.path)
            if 조각[:1] == ["api"] and len(조각) > 1:
                # DB 는 연결 하나를 잠금으로 차례대로 쓴다 (SQLite 쓰기는 어차피 한 번에 하나)
                with self.앱.잠금:
                    나 = 계.세션사용자(self.앱.db, self._세션토큰())
                    return self._api(방법, 조각[1:], parse_qs(주소.query), 나)
            raise 요청오류(404, "없는 주소")
        except 요청오류 as e:
            self._json(e.상태, {"오류": e.말})
        except 저.저장소오류 as e:
            self._json(e.상태, {"오류": e.말})
        except 검.검사오류 as e:
            self._json(422, {"오류": str(e)})
        except Exception:                                    # noqa: BLE001 — 끝 방어: 자세한 내용은 콘솔에만
            traceback.print_exc()
            self._json(500, {"오류": "서버 내부 오류 (서버 콘솔을 보세요)"})

    def _첫화면(self):
        with open(os.path.join(정적, "index.html"), encoding="utf-8") as f:
            글 = f.read().replace("{{토큰}}", self.앱.토큰).replace("{{모드}}", "서버")
        self._보내기(200, 글.encode("utf-8"), "text/html; charset=utf-8")

    def _정적(self, 경로):
        이름, 종류 = 정적파일[경로]
        with open(os.path.join(정적, 이름), "rb") as f:
            self._보내기(200, f.read(), 종류, 캐시=True)

    # ── API 길 찾기 ───────────────────────────────────────────────
    def _api(self, 방법, 조각, 질의, 나):
        머리, 나머지 = 조각[0], 조각[1:]
        길 = {"meta": self._읽기전용, "verification": self._읽기전용, "requirements": self._읽기전용, "sources": self._읽기전용,
             "plans": self._읽기전용, "auth": self._인증, "me": self._내계정, "arms": self._자원, "profiles": self._자원,
             "scenarios": self._시나리오, "runs": self._실행, "posts": self._글, "comments": self._댓글, "files": self._파일,
             "billing": self._구독, "admin": self._관리}
        if 머리 not in 길:
            raise 요청오류(404, "없는 주소")
        return 길[머리](방법, 머리, 나머지, 질의, 나)

    def _읽기전용(self, 방법, 머리, 나머지, 질의, 나):
        if 방법 not in ("GET", "HEAD") or 나머지:
            raise 요청오류(405, "읽기 전용 자료")
        if 머리 == "meta":
            값 = 메타()
        elif 머리 == "plans":
            값 = 구독.요금제들
        else:
            값 = {"verification": 실.검증요약, "requirements": 실.요구사항표, "sources": 실.출처표}[머리]()
        return self._json(200, 값)

    # 계정 ---------------------------------------------------------
    def _인증(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        if 방법 != "POST" or len(나머지) != 1:
            raise 요청오류(405, "허용되지 않은 방법")
        b = self._본문()
        일 = 나머지[0]
        주소 = self.client_address[0]
        if 일 == "signup":
            아이디 = 검.아이디검사(b.get("아이디"))
            계.가입(db, 아이디, 검.이메일검사(b.get("이메일")), 검.비밀번호검사(b.get("비밀번호"), 아이디), 주소)
            토큰, 사용자 = 계.로그인(db, 아이디, b["비밀번호"], 주소)
            self._쿠키설정(토큰, 계.세션수명)
            return self._json(201, {"사용자": 사용자})
        if 일 == "login":
            아이디, 비번 = b.get("아이디"), b.get("비밀번호")
            if not isinstance(아이디, str) or not isinstance(비번, str) or len(아이디) > 40 or len(비번) > 128:
                raise 요청오류(400, "아이디와 비밀번호를 넣으세요")
            토큰, 사용자 = 계.로그인(db, 아이디.strip().lower(), 비번, 주소)
            self._쿠키설정(토큰, 계.세션수명)
            return self._json(200, {"사용자": 사용자})
        if 일 == "logout":
            계.로그아웃(db, self._세션토큰())
            self._쿠키설정("", 0)
            return self._json(200, {"로그아웃": True})
        if 일 == "reset-request":
            이메일 = b.get("이메일")
            if isinstance(이메일, str) and len(이메일) <= 254:
                계.재설정요청(db, 이메일.strip(), self.앱.메일, f"http://{self.headers.get('Host')}")
            # 있는 이메일이든 없든 같은 대답 (가입 여부를 알아내지 못하게)
            return self._json(200, {"안내": "가입된 이메일이면 재설정 토큰을 보냈습니다"})
        if 일 == "reset":
            계.재설정(db, b.get("토큰"), b.get("새비밀번호"))
            return self._json(200, {"안내": "비밀번호를 바꿨습니다 — 새 비밀번호로 로그인하세요"})
        raise 요청오류(404, "없는 주소")

    def _내계정(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        if 방법 == "GET" and not 나머지:
            if 나 is None:
                return self._json(200, {"사용자": None})
            return self._json(200, {"사용자": 나, "구독": 구독.내구독(db, 나)})
        저.로그인필요(나)
        if 방법 == "PUT" and 나머지 == ["password"]:
            b = self._본문()
            계.비밀번호바꾸기(db, 나, b.get("지금비밀번호") or "", 검.비밀번호검사(b.get("새비밀번호"), 나["아이디"]), self._세션토큰())
            return self._json(200, {"안내": "비밀번호를 바꿨습니다 — 다른 기기의 로그인은 끊었습니다"})
        if 방법 == "DELETE" and not 나머지:
            b = self._본문()
            계.탈퇴(db, 나, b.get("비밀번호") or "")
            self._쿠키설정("", 0)
            return self._json(200, {"안내": "탈퇴했습니다. 내 자료는 모두 지웠습니다"})
        raise 요청오류(405, "허용되지 않은 방법")

    # 로봇 자료 ----------------------------------------------------
    def _자원(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        표 = "팔" if 머리 == "arms" else "안전설정"
        검사함수 = 검.팔정의검사 if 표 == "팔" else (lambda d: 검.안전설정정의검사(d)[0])
        if not 나머지 and 방법 == "GET":
            return self._json(200, 저.목록(db, 표, 나))
        if not 나머지 and 방법 == "POST":
            b = self._본문()
            i = 저.만들기(db, 표, 나, 검.이름검사(b.get("이름")), 검.글검사(b.get("설명"), "설명"), 검사함수(b.get("정의")))
            return self._json(201, self._자원응답(표, i, 나))
        if len(나머지) == 1:
            i = self._번호(나머지[0])
            if 방법 == "GET":
                return self._json(200, self._자원응답(표, i, 나))
            if 방법 == "PUT":
                b = self._본문()
                저.고치기(db, 표, i, 나, 검.이름검사(b.get("이름")), 검.글검사(b.get("설명"), "설명"), 검사함수(b.get("정의")))
                return self._json(200, self._자원응답(표, i, 나))
            if 방법 == "DELETE":
                저.지우기(db, 표, i, 나)
                return self._json(200, {"지움": i})
        raise 요청오류(405, "허용되지 않은 방법")

    def _자원응답(self, 표, i, 나):
        r = 저.읽기(self.앱.db, 표, i, 나)
        if 표 == "안전설정":
            r["경고"] = 검.안전설정정의검사(r["정의"])[1]
        return r

    def _시나리오(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        if not 나머지 and 방법 == "GET":
            return self._json(200, 저.시나리오목록(db, 나))
        if len(나머지) == 2 and 나머지[1] == "run" and 방법 == "POST":
            실행id, 요약 = 실.돌리기(db, 나, self._번호(나머지[0]))
            return self._json(201, {"id": 실행id, "요약": 요약})
        if 방법 in ("POST", "PUT") and len(나머지) <= 1:
            저.로그인필요(나)
            b = self._본문()
            팔 = 저.읽기(db, "팔", self._정수칸(b, "팔_id"), 나)
            설정 = 저.읽기(db, "안전설정", self._정수칸(b, "안전설정_id"), 나)
            정의 = 검.시나리오정의검사(b.get("정의"), 팔["정의"], 설정["정의"], 구독.한도(나)["최대주기"])
            인자 = (검.이름검사(b.get("이름")), 팔["id"], 설정["id"], 정의, 검.글검사(b.get("메모"), "메모"))
            if not 나머지 and 방법 == "POST":
                구독.확인(db, 나, "시나리오")
                i = 저.시나리오만들기(db, 나, *인자)
                return self._json(201, 저.시나리오읽기(db, i, 나))
            if len(나머지) == 1 and 방법 == "PUT":
                i = self._번호(나머지[0])
                저.시나리오고치기(db, i, 나, *인자)
                return self._json(200, 저.시나리오읽기(db, i, 나))
        if len(나머지) == 1:
            i = self._번호(나머지[0])
            if 방법 == "GET":
                return self._json(200, 저.시나리오읽기(db, i, 나))
            if 방법 == "DELETE":
                저.시나리오지우기(db, i, 나)
                return self._json(200, {"지움": i})
        raise 요청오류(405, "허용되지 않은 방법")

    def _실행(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        if not 나머지 and 방법 == "GET":
            s = 질의.get("scenario", [None])[0]
            return self._json(200, 저.실행목록(db, 나, self._번호(s) if s is not None else None))
        if len(나머지) == 1:
            i = self._번호(나머지[0])
            if 방법 == "GET":
                return self._json(200, 저.실행읽기(db, i, 나))
            if 방법 == "DELETE":
                저.실행지우기(db, i, 나)
                return self._json(200, {"지움": i})
        if len(나머지) == 2 and 나머지[1] == "export" and 방법 == "POST":
            f = 자.실행내보내기(db, 나, self._번호(나머지[0]))
            return self._json(201, {"파일_id": f})
        raise 요청오류(405, "허용되지 않은 방법")

    # 게시판 -------------------------------------------------------
    def _글(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        관리자 = bool(나 and 나["역할"] == "관리자")
        if not 나머지 and 방법 == "GET":
            try:
                쪽 = int(질의.get("page", ["1"])[0])
            except ValueError:
                쪽 = 1
            찾기 = (질의.get("q", [""])[0] or "")[:100]
            분류 = 질의.get("cat", [None])[0]
            if 분류 is not None and 분류 not in 검.분류들:
                분류 = None
            return self._json(200, 게.글목록(db, max(1, min(쪽, 100000)), 찾기, 분류))
        if not 나머지 and 방법 == "POST":
            저.로그인필요(나)
            b = self._본문()
            i = 게.글쓰기(db, 나, 검.글내용검사(b, 관리자), self._정수칸(b, "실행_id", 없어도=True))
            return self._json(201, 게.글읽기(db, i, 나, 세기=False))
        if len(나머지) >= 1:
            i = self._번호(나머지[0])
            if len(나머지) == 1 and 방법 == "GET":
                return self._json(200, 게.글읽기(db, i, 나))
            if len(나머지) == 1 and 방법 == "PUT":
                저.로그인필요(나)
                b = self._본문()
                게.글고치기(db, i, 나, 검.글내용검사(b, 관리자), self._정수칸(b, "실행_id", 없어도=True))
                return self._json(200, 게.글읽기(db, i, 나, 세기=False))
            if len(나머지) == 1 and 방법 == "DELETE":
                게.글지우기(db, i, 나)
                return self._json(200, {"지움": i})
            if 나머지[1:] == ["comments"] and 방법 == "POST":
                저.로그인필요(나)
                b = self._본문()
                게.댓글쓰기(db, i, 나, 검.글검사(b.get("본문"), "댓글", 2000, 1))
                return self._json(201, 게.글읽기(db, i, 나, 세기=False))
            if 나머지[1:] == ["run"] and 방법 == "GET":
                return self._json(200, 게.공유실행(db, i))
        raise 요청오류(405, "허용되지 않은 방법")

    def _댓글(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        if len(나머지) != 1:
            raise 요청오류(404, "없는 주소")
        i = self._번호(나머지[0])
        if 방법 == "PUT":
            저.로그인필요(나)
            b = self._본문()
            게.댓글고치기(db, i, 나, 검.글검사(b.get("본문"), "댓글", 2000, 1))
            return self._json(200, {"고침": i})
        if 방법 == "DELETE":
            게.댓글지우기(db, i, 나)
            return self._json(200, {"지움": i})
        raise 요청오류(405, "허용되지 않은 방법")

    # 저장소 -------------------------------------------------------
    def _파일(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        저.로그인필요(나)
        if not 나머지 and 방법 == "GET":
            return self._json(200, {"파일들": 자.목록(db, 나), "사용량": 구독.사용량(db, 나), "한도": 구독.한도(나)})
        if not 나머지 and 방법 == "POST":
            종류 = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if 종류 != "application/octet-stream":
                raise 요청오류(415, "파일은 application/octet-stream 으로 보내세요")
            # 요금제 한도보다 크면 본문을 읽기 전에 거절 (메모리를 지키려고)
            길이 = self._길이(min(최대파일, 구독.한도(나)["파일MB"] * 1024 * 1024))
            이름 = unquote(self.headers.get("X-File-Name") or "")
            설명 = unquote(self.headers.get("X-File-Desc") or "")[:300]
            i = 자.올리기(db, 나, 이름, self.rfile.read(길이), 설명)
            return self._json(201, {"id": i})
        if len(나머지) >= 1:
            i = self._번호(나머지[0])
            if 나머지[1:] == ["download"] and 방법 == "GET":
                f = 자.읽기(db, i, 나)
                # 늘 첨부 파일로 — 브라우저가 열어서 해석하지 않게. 이름은 RFC 5987 방식 (한글 이름)
                머리글 = [("Content-Disposition", f"attachment; filename=\"download{os.path.splitext(f['이름'])[1]}\"; "
                                               f"filename*=UTF-8''{quote(f['이름'])}"),
                       ("Content-Security-Policy", "sandbox"), ("X-Pangjeong-SHA256", f["해시"])]
                return self._보내기(200, f["내용"], "application/octet-stream", 머리=머리글)
            if len(나머지) == 1 and 방법 == "DELETE":
                자.지우기(db, i, 나)
                return self._json(200, {"지움": i})
            if 나머지[1:] == ["import"] and 방법 == "POST":
                return self._가져오기(i, 나)
        raise 요청오류(405, "허용되지 않은 방법")

    # _가져오기: 파일의 팔·안전설정·시나리오 정의를 검사해 '내' 팔·안전설정·시나리오로 만든다
    def _가져오기(self, 파일_id, 나):
        db = self.앱.db
        팔정, 설정정, 시정, 이름 = 자.시나리오자료(db, 나, 파일_id)
        팔정 = 검.팔정의검사(팔정)
        설정정, _ = 검.안전설정정의검사(설정정)
        시정 = 검.시나리오정의검사(시정, 팔정, 설정정, 구독.한도(나)["최대주기"])
        구독.확인(db, 나, "시나리오")
        꼬리 = time.strftime("%m%d-%H%M%S") + f"-{secrets.randbelow(1000):03d}"
        팔id = 저.만들기(db, "팔", 나, f"가져온 팔 {꼬리}", f"파일 {이름} 에서", 팔정)
        설정id = 저.만들기(db, "안전설정", 나, f"가져온 설정 {꼬리}", f"파일 {이름} 에서", 설정정)
        시id = 저.시나리오만들기(db, 나, f"가져옴 {꼬리}", 팔id, 설정id, 시정, f"파일 {이름} 에서 가져옴")
        return self._json(201, 저.시나리오읽기(db, 시id, 나))

    # 구독 ---------------------------------------------------------
    def _구독(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        저.로그인필요(나)
        if not 나머지 and 방법 == "GET":
            return self._json(200, 구독.내구독(db, 나))
        if 방법 != "POST" or len(나머지) != 1:
            raise 요청오류(405, "허용되지 않은 방법")
        b = self._본문()
        일 = 나머지[0]
        if 일 == "checkout":
            return self._json(201, 구독.주문(db, 나, b.get("요금제")))
        if 일 == "confirm":
            return self._json(200, 구독.승인(db, 나, b.get("paymentKey"), b.get("orderId"), b.get("amount")))
        if 일 == "mock-pay":
            # 모의 결제: 결제 수단이 '모의' 일 때만 — 실제 PG 가 켜져 있으면 막는다
            if 구독.결제수단이름() != "모의":
                raise 요청오류(403, "실제 결제가 켜져 있어 모의 결제를 쓸 수 없습니다")
            return self._json(200, 구독.승인(db, 나, "mock_" + secrets.token_hex(8), b.get("orderId"), b.get("amount"), 구독.모의결제()))
        if 일 == "cancel":
            return self._json(200, 구독.해지(db, 나))
        if 일 == "resume":
            return self._json(200, 구독.해지취소(db, 나))
        raise 요청오류(404, "없는 주소")

    # 관리자 -------------------------------------------------------
    def _관리(self, 방법, 머리, 나머지, 질의, 나):
        db = self.앱.db
        if 나머지 == ["users"] and 방법 == "GET":
            return self._json(200, 계.사용자목록(db, 나))
        if len(나머지) == 2 and 나머지[0] == "users" and 방법 == "PUT":
            b = self._본문()
            return self._json(200, 계.사용자고치기(db, 나, self._번호(나머지[1]), b.get("역할"), b.get("상태"), b.get("요금제")))
        raise 요청오류(404, "없는 주소")

    def do_GET(self):
        self._처리("GET")

    def do_HEAD(self):
        self._처리("HEAD")

    def do_POST(self):
        self._처리("POST")

    def do_PUT(self):
        self._처리("PUT")

    def do_DELETE(self):
        self._처리("DELETE")


def 서버만들기(호스트="127.0.0.1", 포트=8765, db경로=None, 안전쿠키=False):
    a = 앱(db경로, 호스트, 포트, 안전쿠키)
    처리 = type("처리기_묶음", (처리기,), {"앱": a})
    서버 = ThreadingHTTPServer((호스트, 포트), 처리)
    서버.daemon_threads = True
    a.포트 = 서버.server_address[1]
    return 서버, a


def main():
    p = argparse.ArgumentParser(description="판정틀 웹 서비스 (계정·게시판·저장소·구독 + 로봇 시나리오 CRUD·시각화)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--db", default=None, help="웹 DB 파일 (기본 웹/웹.db)")
    p.add_argument("--secure-cookie", action="store_true", help="HTTPS 리버스 프록시 뒤에서 돌릴 때 (쿠키에 Secure)")
    a = p.parse_args()
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        print("경고: 이 컴퓨터 밖에서도 열리는 주소입니다. HTTPS 리버스 프록시 뒤에서 --secure-cookie 와 함께 쓰세요.", file=sys.stderr)
    서버, _ = 서버만들기(a.host, a.port, a.db, a.secure_cookie)
    print(f"판정틀 웹: http://{a.host}:{서버.server_address[1]}  (결제 수단: {구독.결제수단이름()} · 끄려면 Ctrl+C)")
    try:
        서버.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        서버.server_close()


if __name__ == "__main__":
    main()
