"""공격자 — 바깥망(outside)에 놓인 컨테이너 안에서 돈다. 닿을 수 있는 것은 edge 뿐이어야 한다.
결과를 JSON 한 줄로 찍는다 (실험.py 가 모은다). 비밀 원문(비밀번호 · 쿠키 · 이메일)은 '도둑 시험' 용으로 함께 넘긴다."""
import http.client
import json
import re
import socket
import ssl
import sys
import time

호스트, 이름 = "edge", "svc.example"
비번 = "Zq7!mPw2xLk#split"
결과 = []


def 검사(이름_, 조건, 설명=""):
    결과.append({"이름": 이름_, "통과": bool(조건), "설명": str(설명)[:200]})


def 맥락(최대=None):
    c = ssl.create_default_context()
    c.check_hostname, c.verify_mode = False, ssl.CERT_NONE                # 실험용 자체 서명 인증서
    if 최대:
        c.maximum_version = 최대
        c.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
        c.set_ciphers("ALL:@SECLEVEL=0")
    return c


class 손:
    def __init__(나):
        나.쿠키, 나.토큰 = None, ""

    def 요청(나, 방법, 길, 본문=None, 머리=None, host=이름):
        c = http.client.HTTPSConnection(호스트, 8443, context=맥락(), timeout=15)
        h = {"Host": host, "Origin": f"https://{이름}"}
        if 나.쿠키:
            h["Cookie"] = 나.쿠키
        if 방법 != "GET":
            h["X-Pangjeong-Token"] = 나.토큰
        b = json.dumps(본문).encode() if 본문 is not None else None
        if b:
            h["Content-Type"] = "application/json"
        h.update(머리 or {})
        try:
            c.request(방법, 길, b, h)
            r = c.getresponse()
            글 = r.read()
        finally:
            c.close()
        for k, v in r.getheaders():
            if k.lower() == "set-cookie":
                나.쿠키 = v.split(";", 1)[0]
        try:
            return r.status, json.loads(글)
        except ValueError:
            return r.status, 글.decode("utf-8", "replace")

    def 시작(나):
        st, 글 = 나.요청("GET", "/")
        m = re.search(r'name="pangjeong-token" content="([^"]+)"', 글 if isinstance(글, str) else "")
        나.토큰 = m.group(1) if m else ""
        return st


def 닿나(호, 포트, 초=3):
    try:
        with socket.create_connection((호, 포트), 초):
            return True
    except OSError:
        return False


def 정상():
    가 = 손()
    검사("바깥 → edge: 첫 화면 200 · 토큰", 가.시작() == 200 and 가.토큰)
    st1 = 가.요청("POST", "/api/auth/signup", {"아이디": "victim1", "이메일": "victim1@split.kr", "비밀번호": 비번})[0]
    st2 = 가.요청("POST", "/api/auth/login", {"아이디": "victim1", "비밀번호": 비번})[0]
    st3, 나 = 가.요청("GET", "/api/me")
    검사("바깥 → edge → app → 입구: 가입 · 로그인 · 내 정보 (금고는 입구에)", st1 == 201 and st2 == 200 and 나["사용자"]["이메일"] == "victim1@split.kr", (st1, st2, st3))
    검사("쿠키는 __Host- · Secure · HttpOnly 로 옴", 가.쿠키 and 가.쿠키.startswith("__Host-"), 가.쿠키[:12] if 가.쿠키 else None)
    return 가


def 망():
    검사("바깥 → app:8765 직접 안 닿음 (inside 망에 없음)", not 닿나("app", 8765))
    검사("바깥 → gateway:9443 안 닿음 (vault 망에 없음)", not 닿나("gateway", 9443))
    검사("바깥 → edge:8443 은 닿음 (유일한 문)", 닿나("edge", 8443))


def 문앞():
    try:
        c = http.client.HTTPSConnection(호스트, 8443, context=맥락(), timeout=5)
        c.request("GET", "/", headers={"Host": "evil.example"})
        st = c.getresponse().status
    except (http.client.RemoteDisconnected, ConnectionError, OSError):
        st = "끊김"
    검사("모르는 Host 는 대답 없이 끊음 (444)", st == "끊김", st)
    c = http.client.HTTPConnection(호스트, 8080, timeout=5)
    c.request("GET", "/x", headers={"Host": 이름})
    r = c.getresponse()
    검사("http → https 301", r.status == 301 and r.getheader("Location", "").startswith("https://"), r.status)
    try:
        with socket.create_connection((호스트, 8443), 5) as s, 맥락(ssl.TLSVersion.TLSv1_1).wrap_socket(s, server_hostname=이름):
            옛 = "됨"
    except (ssl.SSLError, OSError) as e:
        옛 = f"거부 ({type(e).__name__})"
    검사("TLS 1.1 거부", 옛.startswith("거부"), 옛)


def 속이기():
    가 = 손()
    가.시작()
    상태 = [가.요청("POST", "/api/auth/login", {"아이디": "victim1", "비밀번호": "wrongpass!!" + str(i)},
                  머리={"X-Forwarded-For": f"10.9.{i}.{i}"})[0] for i in range(8)]
    검사("X-Forwarded-For 로 주소를 바꿔도 같은 주소로 세어 잠김 (edge 가 새로 씀)", 429 in 상태, 상태)


def 폭주():
    가 = 손()
    가.시작()
    상태 = []
    for _ in range(40):
        상태.append(가.요청("POST", "/api/auth/reset-request", {"이메일": "ghost@x.kr"})[0])
    검사("인증 경로 폭주는 nginx 가 429 로 묶음", 상태.count(429) >= 10, f"429 × {상태.count(429)}")


def 느린연결():
    소켓들 = []
    for _ in range(30):
        try:
            k = socket.create_connection((호스트, 8080), 3)
            k.sendall(b"GET / HTTP/1.1\r\nHost: svc.example\r\n")
            소켓들.append(k)
        except OSError:
            break
    time.sleep(12)
    끊김 = 0
    for k in 소켓들:
        k.settimeout(1)
        try:
            끊김 += k.recv(1) == b""
        except (ConnectionResetError, BrokenPipeError):
            끊김 += 1
        except (TimeoutError, OSError):
            pass
        k.close()
    검사("느린 연결(slowloris)은 헤더 시간 상한(10초)에 끊김", 끊김 >= len(소켓들) - 2, f"{끊김}/{len(소켓들)}")


if __name__ == "__main__":
    단계 = sys.argv[1] if len(sys.argv) > 1 else "전부"
    if 단계 == "가입만":
        정상()
    elif 단계 == "가입시도":
        가 = 손()
        가.시작()
        st = 가.요청("POST", "/api/auth/signup", {"아이디": sys.argv[2], "이메일": sys.argv[2] + "@split.kr", "비밀번호": 비번})[0]
        검사("가입 시도", True, st)
    else:
        가 = 정상()
        망()
        문앞()
        속이기()
        폭주()
        느린연결()
        결과.append({"비밀": {"비밀번호": 비번, "쿠키": (가.쿠키 or "").split("=", 1)[-1], "이메일": "victim1@split.kr"}})
    print(json.dumps(결과, ensure_ascii=False))
