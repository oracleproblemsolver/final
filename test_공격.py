"""test_공격 — 실제 서버를 띄우고 실제로 공격한다. 하나라도 뚫리면 실패. (임시 DB, 이 컴퓨터 안에서만)"""
import http.client
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 웹 import 관리, 이중인증  # noqa: E402
from 웹 import 서버 as 서  # noqa: E402

결과 = []
비번 = "Zq7!mPw2xLk"


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'막힘' if 조건 else '뚫림'}] {이름}" + (f"  ({설명})" if 설명 else ""), flush=True)


class 손님:
    def __init__(self, 앱, 호스트=None, 쿠키이름="pj_sess"):
        self.앱, self.호스트, self.쿠키이름, self.쿠키 = 앱, 호스트 or f"127.0.0.1:{앱.포트}", 쿠키이름, None

    def __call__(self, 방법, 경로, 본문=None, 머리=None, 날=None, 토큰=True, 초=60):
        c = http.client.HTTPConnection("127.0.0.1", self.앱.포트, timeout=초)
        h = {"Host": self.호스트}
        if 토큰:
            h["X-Pangjeong-Token"] = self.앱.토큰
        if self.쿠키:
            h["Cookie"] = f"{self.쿠키이름}={self.쿠키}"
        b = 날
        if 본문 is not None:
            b = json.dumps(본문).encode()
        if b is not None:
            h["Content-Type"] = "application/json"
        h.update(머리 or {})
        try:
            c.request(방법, 경로, b, h)
            r = c.getresponse()
            글 = r.read()
        finally:
            c.close()
        self.머리 = r.getheaders()
        for k, v in self.머리:
            if k == "Set-Cookie":
                self.쿠키 = re.match(r"[^=]+=([^;]*)", v).group(1) or None
        try:
            return r.status, json.loads(글)
        except ValueError:
            return r.status, 글

    def 가입(self, 아이디):
        return self("POST", "/api/auth/signup", {"아이디": 아이디, "이메일": 아이디 + "@x.kr", "비밀번호": 비번})

    def 로그인(self, 아이디, 비=비번, **더):
        return self("POST", "/api/auth/login", {"아이디": 아이디, "비밀번호": 비, **더})


def 날보내기(포트, 글, 초=4):
    with socket.create_connection(("127.0.0.1", 포트), 초) as s:
        s.sendall(글)
        s.settimeout(초)
        받 = b""
        try:
            while True:
                x = s.recv(65536)
                if not x:
                    break
                받 += x
        except (TimeoutError, ConnectionResetError):
            pass
        return 받


def 켜기(**kw):
    s, a = 서.서버만들기("127.0.0.1", 0, os.path.join(tempfile.mkdtemp(), "w.db"), **kw)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, a


def 개발서버():
    s, a = 켜기()
    가, 나, 손 = 손님(a), 손님(a), 손님(a)
    검사("가입은 된다 (시험 준비)", 가.가입("alice1")[0] == 201 and 나.가입("bobby1")[0] == 201)
    # ── 서비스 거부 ──
    소켓들 = []
    for _ in range(300):
        try:
            k = socket.create_connection(("127.0.0.1", a.포트), 2)
            k.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n")
            소켓들.append(k)
        except OSError:
            break
    t = time.time()
    try:
        # 다른 주소의 손님은 영향이 없어야 한다 (127.0.0.2 에서 접속)
        c = http.client.HTTPConnection("127.0.0.1", a.포트, timeout=5, source_address=("127.0.0.2", 0))
        c.request("GET", "/api/meta", headers={"Host": f"127.0.0.1:{a.포트}"})
        산 = c.getresponse().status == 200
    except OSError:
        산 = False
    검사("느린 연결 300개(slowloris) 중에도 다른 사람은 이용", 산, f"{time.time() - t:.2f}초")
    for k in 소켓들:
        k.close()
    time.sleep(0.5)
    깊은 = b'{"a":' + b"[" * 60000 + b"]" * 60000 + b"}"
    검사("깊은 JSON 폭탄은 400 (500 아님)", 손("POST", "/api/auth/login", 날=깊은)[0] in (400, 413))
    r = 가("POST", "/api/files", 날=b"[" * 200000 + b"]" * 200000, 머리={"Content-Type": "application/octet-stream", "X-File-Name": "a.json"})
    검사("깊은 JSON 파일 올리기도 4xx", 400 <= r[0] < 500, r[0])
    받 = 날보내기(a.포트, f"POST /api/auth/login HTTP/1.1\r\nHost: 127.0.0.1:{a.포트}\r\nContent-Length: {30 << 20}\r\n\r\n".encode() + b"x" * 1000)
    검사("30MB 본문은 받기 전에 413", b" 413 " in 받[:20], 받[:35])
    # ── 로그인 ──
    공 = 손님(a)
    응답들 = [공.로그인("alice1", "wrong-" + str(i))[0] for i in range(8)]
    검사("비밀번호 찍기는 5번 뒤 잠김", 응답들[4:] and 응답들[-1] == 429, 응답들)
    c = 손님(a)
    # 피해자는 다른 주소에서 들어온다
    h = http.client.HTTPConnection("127.0.0.1", a.포트, timeout=20, source_address=("127.0.0.3", 0))
    h.request("POST", "/api/auth/login", json.dumps({"아이디": "alice1", "비밀번호": 비번}).encode(),
              {"Host": c.호스트, "X-Pangjeong-Token": a.토큰, "Content-Type": "application/json"})
    검사("남이 내 아이디를 잠가도 나는 들어올 수 있음", h.getresponse().status == 200)
    없, 틀 = 손님(a), 손님(a)
    검사("없는 아이디와 틀린 비밀번호의 대답이 같음", 없.로그인("nobody9", "x" * 12) == 틀.로그인("bobby1", "x" * 12))
    # ── 요청 위조 (CSRF) · 출처 ──
    검사("토큰 없는 쓰기 403", 가("POST", "/api/auth/logout", {}, 토큰=False)[0] == 403)
    검사("다른 사이트에서 온 쓰기 403 (Origin)", 가("POST", "/api/auth/logout", {}, 머리={"Origin": "https://evil.example"})[0] == 403)
    검사("다른 사이트에서 온 쓰기 403 (Sec-Fetch-Site)", 가("POST", "/api/auth/logout", {}, 머리={"Sec-Fetch-Site": "cross-site"})[0] == 403)
    검사("Host 바꿔치기 421", 손("GET", "/", 머리={"Host": "evil.example"})[0] == 421)
    # ── 남의 자료 (IDOR) ──
    st, 계 = 가("POST", "/api/oracle", {"층": "중앙값"})
    검사("오라클 실행은 된다 (시험 준비)", st == 201, (st, str(계)[:100]))
    번 = 계.get("id") if isinstance(계, dict) else 0
    검사("남의 계산 기록 읽기·지우기 404", 나("GET", f"/api/jobs/{번}")[0] == 404 and 나("DELETE", f"/api/jobs/{번}")[0] == 404
        and 가("GET", f"/api/jobs/{번}")[0] == 200)
    검사("로그인 안 하면 계산·Lean 실행 401", all(손("POST", p, b)[0] == 401 for p, b in
        (("/api/oracle", {"층": "계산"}), ("/api/lean/check", {"코드": "x"}), ("/api/research/1/run", {"실행": "빠른"}))))
    # ── 주입 ──
    for 글 in ("' OR 1=1 --", "x'; DROP TABLE 사용자; --", "%' UNION SELECT 비밀번호 FROM 사용자 --"):
        손("GET", "/api/posts?q=" + quote(글))
    검사("SQL 주입 뒤에도 자료 온전", 나("GET", "/api/me")[1]["사용자"]["아이디"] == "bobby1")
    검사("명령 주입 거부", 가("POST", "/api/oracle", {"층": "계산", "tol": "1; id"})[0] == 422
        and 가("POST", "/api/research/1/run", {"실행": "$(id)"})[0] == 422)
    길들 = ["/static/../서버.py", "/static/%2e%2e/%2e%2e/웹.db", "/..%2f..%2fetc/passwd", "/static//etc/passwd", "/웹.db", "/.git/config"]
    검사("경로 벗어나기 모두 404", all(손("GET", quote(p, safe="/%"))[0] == 404 for p in 길들))
    st, r = 가("POST", "/api/lean/check", {"코드": '#eval IO.FS.readFile "/etc/passwd"'})
    검사("Lean 으로 서버 파일 읽기", st == 201 and "root:" not in str(r), st)
    # ── 요청 밀수 ──
    머 = f"POST /api/auth/logout HTTP/1.1\r\nHost: 127.0.0.1:{a.포트}\r\n"
    받 = 날보내기(a.포트, (머 + "Content-Length: 4\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\nGET /api/admin/users HTTP/1.1\r\n\r\n").encode())
    검사("TE+CL 요청 밀수: 숨긴 요청이 자료를 내지 않음", "사용자".encode() not in 받 and 받.count(b" 200 ") == 0, 받[:30])
    받 = 날보내기(a.포트, (머 + "Content-Length: 4\r\nContent-Length: 40\r\n\r\nabcd").encode())
    검사("Content-Length 두 개 거부", b" 200 " not in 받[:20])
    받 = 날보내기(a.포트, b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nX-A: " + b"a" * 300000 + b"\r\n\r\n")
    검사("거대한 머리 거부", b" 200 " not in 받[:20], 받[:35])
    # ── 화면 · 저장된 스크립트 ──
    st, 글 = 가("POST", "/api/posts", {"분류": "자유", "제목": "<script>alert(1)</script>", "본문": "<img src=x onerror=alert(1)>"})
    머리 = dict(가.머리)
    검사("글은 JSON 으로만, nosniff · CSP 로 스크립트 실행 불가", st == 201 and 머리["Content-Type"].startswith("application/json")
        and 머리["X-Content-Type-Options"] == "nosniff" and "default-src 'self'" in 머리["Content-Security-Policy"]
        and "unsafe" not in 머리["Content-Security-Policy"])
    검사("서버 종류·판본을 드러내지 않음", not re.search(r"python|waitress|basehttp", str(머리), re.I), 머리.get("Server"))
    s.server_close()


def 분산대입():
    """여러 주소로 나눠 찍는 자격 증명 대입: 주소마다의 잠금에는 안 걸리지만 사이트 전체의 경향에 걸린다"""
    s, a = 켜기()
    손님(a).가입("dave01")
    지금 = time.time()
    with a.db:                                            # 지난 40분의 평소 기록 (분당 실패 3건)
        a.db.executemany("INSERT INTO 로그인시도 (아이디, 주소, 성공, 시각) VALUES (?, ?, 0, ?)",
                         [("x", "10.0.0.1", 지금 - 60 * m - k) for m in range(1, 41) for k in range(3)])
        a.db.execute("INSERT INTO 로그인시도 (아이디, 주소, 성공, 시각) VALUES ('dave01', '127.0.0.40', 1, ?)", (지금 - 3600,))

    def 찍기(주소, 비=비번 + "x"):
        c = http.client.HTTPConnection("127.0.0.1", a.포트, timeout=20, source_address=(주소, 0))
        c.request("POST", "/api/auth/login", json.dumps({"아이디": "dave01", "비밀번호": 비}).encode(),
                  {"Host": f"127.0.0.1:{a.포트}", "X-Pangjeong-Token": a.토큰, "Content-Type": "application/json"})
        return c.getresponse().status
    for i in range(12):                                   # 주소 12개 × 4번 = 48건 (주소마다 한도 5 아래)
        for _ in range(4):
            찍기(f"127.0.1.{i + 1}")
    time.sleep(5.5)                                       # 경향 판정의 기억 시간(5초)이 지나게
    새 = [찍기("127.0.2.1") for _ in range(4)]
    검사("분산 대입: 사이트 전체 경향이 '이상' 이면 처음 보는 주소는 3번 만에 잠김", 새[-1] == 429, 새)
    검사("분산 대입 중에도 전에 성공한 주소의 주인은 들어옴", 찍기("127.0.0.40", 비번) == 200)
    s.server_close()


def 공개서버():
    s, a = 켜기(공개=True, 공개호스트=("svc.example",))
    가, 관 = (손님(a, "svc.example", "__Host-pj_sess") for _ in range(2))
    가.가입("carol1")
    쿠 = dict(가.머리).get("Set-Cookie", "")
    검사("공개: 쿠키는 __Host- · Secure · HttpOnly · SameSite=Strict",
        쿠.startswith("__Host-pj_sess=") and all(x in 쿠 for x in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/")))
    검사("공개: HSTS", "max-age=" in dict(가.머리).get("Strict-Transport-Security", ""))
    검사("공개: http 출처의 쓰기 거부", 가("POST", "/api/auth/logout", {}, 머리={"Origin": "http://svc.example"})[0] == 403)
    _, 주 = 가("POST", "/api/billing/checkout", {"요금제": "팀"})
    r = 가("POST", "/api/billing/mock-pay", {"orderId": 주.get("주문번호"), "amount": 주.get("금액")})
    검사("공개: 모의 결제로 공짜 승급 불가", r[0] in (403, 503) and 가("GET", "/api/me")[1]["사용자"]["요금제"] == "무료", r[0])
    _, 주 = 가("POST", "/api/billing/checkout", {"요금제": "팀"})
    r = 가("POST", "/api/billing/confirm", {"paymentKey": "fake", "orderId": 주.get("주문번호"), "amount": 주.get("금액", 49000)})
    검사("공개: 가짜 결제키 승인으로 공짜 승급 불가", r[0] in (403, 404, 503) and 가("GET", "/api/me")[1]["사용자"]["요금제"] == "무료", r[0])
    관.가입("rootman")
    관리.main(["관리자", "rootman"], a.퍼사드.db경로)
    검사("공개: 관리자라도 이중 인증 전에는 관리 화면 403", 관("GET", "/api/admin/users")[0] == 403)
    st, m = 관("POST", "/api/me/mfa/start", {"비밀번호": 비번})
    비밀 = m["비밀"]
    st, 켬 = 관("POST", "/api/me/mfa/enable", {"코드": 이중인증.시간코드.코드(비밀, int(time.time()) // 30)})
    검사("이중 인증 켜기 (시험 준비)", st == 200 and len(켬["복구코드"]) == 8)
    검사("이중 인증 켠 뒤 관리 화면 200", 관("GET", "/api/admin/users")[0] == 200)
    새 = 손님(a, "svc.example", "__Host-pj_sess")
    검사("훔친 비밀번호만으로는 로그인 불가", 새.로그인("rootman")[0] == 401 and 새.쿠키 is None)
    검사("이미 쓴 코드 재사용 불가", 새.로그인("rootman", 코드=이중인증.시간코드.코드(비밀, int(time.time()) // 30))[0] == 401)
    검사("복구 코드로 로그인", 새.로그인("rootman", 코드=켬["복구코드"][0])[0] == 200)
    검사("복구 코드는 한 번만", 손님(a, "svc.example", "__Host-pj_sess").로그인("rootman", 코드=켬["복구코드"][0])[0] == 401)
    r = a.db.execute("SELECT 비밀 FROM 이중인증").fetchone()[0]
    검사("이중 인증 비밀은 DB 에 암호화되어 있음", 비밀 not in str(r))
    s.server_close()


if __name__ == "__main__":
    개발서버()
    분산대입()
    공개서버()
    print(f"{sum(결과)}/{len(결과)} 막힘")
    raise SystemExit(0 if all(결과) else 1)
