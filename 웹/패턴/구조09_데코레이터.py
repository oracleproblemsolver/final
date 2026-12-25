# [초보 안내] 데코레이터(구조09): 본체를 고치지 않고 겉에 기능을 한 겹씩 덧입힌다. 웹틀에서는 응답의 머리를 덧붙이는 사슬.
#   보안머리(순서 10): 교차 출처 차단(COOP·CORP), 권한 정책 — 틀의 기본 보안 머리 위에 더 조인다
#   꼬리표(순서 20): ETag = 본문의 SHA-256. 브라우저가 같은 ETag 로 물으면 304(본문 없음) — 다시 받지 않는다 (효율)
#   캐시제어(순서 30): 정적 파일은 'no-cache'(ETag 로 확인 후 재사용), API 는 틀의 기본 'no-store'
# 데코레이터는 머리를 '더할' 수만 있다 — 틀이 마지막에 기본 보안 머리(CSP 등)를 다시 강제하므로 약하게 바꿀 수 없다.
# 출처: [S55] RFC 9110·9111 (ETag·If-None-Match·304·Cache-Control) — 출처.md
"""데코레이터 — 머리글 칸 (사슬): (요청, 웹응답) → 웹응답"""
import hashlib

from 웹.웹틀 import 웹응답, 웹패턴, 요청


# ▶ W19 머리글 칸 ① 교차 출처·권한 정책 — README「동작 순서」
class 보안머리(웹패턴):
    이름 = "보안머리"
    순서 = 10

    def 머리글(나, 요청, 응답):
        return 응답._replace(머리=응답.머리 + (("Cross-Origin-Opener-Policy", "same-origin"),
                                              ("Cross-Origin-Resource-Policy", "same-origin"),
                                              ("Permissions-Policy", "camera=(), microphone=(), geolocation=()")))

    def 명세_더하기만(나):
        """원래 머리는 그대로 두고 더하기만 한다"""
        r = 나.머리글(요청("GET", "/"), 웹응답(200, (("A", "1"),), b""))
        return r.머리[0] == ("A", "1") and dict(r.머리)["Cross-Origin-Opener-Policy"] == "same-origin"


# ▶ W19 머리글 칸 ② ETag · 304 — README「동작 순서」
class 꼬리표(웹패턴):
    이름 = "꼬리표"
    순서 = 20

    def 머리글(나, 요청, 응답):
        if 응답.상태 != 200 or 요청.방법 not in ("GET", "HEAD") or not 응답.본문:
            return 응답
        표 = '"' + hashlib.sha256(응답.본문).hexdigest()[:32] + '"'
        물음 = dict(요청.머리).get("if-none-match", "")
        if 표 in [x.strip() for x in 물음.split(",")]:
            return 웹응답(304, tuple((k, v) for k, v in 응답.머리 if k != "Content-Type") + (("ETag", 표),), b"")
        return 응답._replace(머리=응답.머리 + (("ETag", 표),))

    def 명세_같으면_304(나):
        """같은 ETag 로 물으면 304 와 빈 본문"""
        첫 = 나.머리글(요청("GET", "/x"), 웹응답(200, (), b"abc"))
        표 = dict(첫.머리)["ETag"]
        둘 = 나.머리글(요청("GET", "/x", 머리=(("if-none-match", 표),)), 웹응답(200, (), b"abc"))
        셋 = 나.머리글(요청("POST", "/x"), 웹응답(200, (), b"abc"))
        return 둘.상태 == 304 and 둘.본문 == b"" and "ETag" not in dict(셋.머리)


# ▶ W19 머리글 칸 ③ 정적 파일 no-cache — README「동작 순서」
class 캐시제어(웹패턴):
    이름 = "캐시제어"
    순서 = 30

    def 머리글(나, 요청, 응답):
        if 요청.종류 == "정적" and 응답.상태 in (200, 304):
            return 응답._replace(머리=응답.머리 + (("Cache-Control", "no-cache"),))
        return 응답

    def 명세_정적만(나):
        """정적 파일만 no-cache (API 는 틀의 no-store 그대로)"""
        a = 나.머리글(요청("GET", "/static/app.js", 종류="정적"), 웹응답(200, (), b"x"))
        b = 나.머리글(요청("GET", "/api/arms", 종류="처리"), 웹응답(200, (), b"x"))
        return dict(a.머리).get("Cache-Control") == "no-cache" and "Cache-Control" not in dict(b.머리)
