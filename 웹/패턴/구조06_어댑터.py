# [초보 안내] 어댑터(구조06): 모양이 다른 것을 맞춰 끼우는 변환기. 웹틀 입구(매개변수 층)의 첫 칸.
# 서버가 받은 '날요청'(HTTP 그대로: 퍼센트로 부호화된 경로·질의글·머리 목록)을 틀이 쓰는 '요청' 모양으로 바꾼다.
# 경로와 질의의 %XX 를 풀고, 쿠키 머리를 사전으로 나누고, 머리 이름을 소문자로 맞춘다. 바깥 라이브러리(urllib)는 쓰지 않는다
# — 패턴은 바이트코드 검사 때문에 허용 목록 밖의 모듈을 쓸 수 없어서, 풀기는 여기서 직접 한다.
# 출처: [S55] RFC 3986 (퍼센트 부호화)·RFC 6265 (쿠키) — 출처.md
"""어댑터 — 입력 칸 (사슬, 순서 10): 날요청 → 요청"""
from 웹.웹틀 import 날요청, 요청, 웹패턴


# _풀기(글, 더하기공백): %XX 를 바이트로 풀고 UTF-8 로 읽는다 (깨진 글자는 대체 문자 — 길이 맞지 않아 404 가 된다)
def _풀기(글, 더하기공백=False):
    if 더하기공백:
        글 = 글.replace("+", " ")
    if "%" not in 글:
        return 글
    b = 글.encode("utf-8")
    나온 = []                                                  # 바이트 조각들 (bytes·bytearray 는 패턴의 허용 내장이 아니라서 조각으로)
    i = 0
    while i < len(b):
        두 = b[i + 1:i + 3]
        if b[i] == 37 and len(두) == 2 and all(c in b"0123456789abcdefABCDEF" for c in 두):
            나온.append(int(두, 16).to_bytes(1, "big"))
            i += 3
        else:
            나온.append(b[i:i + 1])
            i += 1
    return b"".join(나온).decode("utf-8", "replace")


# _질의(글): "a=1&b=2&a=3" → {"a": ["1", "3"], "b": ["2"]}
def _질의(글):
    나온 = {}
    for 조각 in 글.split("&"):
        if not 조각:
            continue
        k, _, v = 조각.partition("=")
        나온.setdefault(_풀기(k, True), []).append(_풀기(v, True))
    return 나온


# _쿠키(글): "a=1; pj_sess=xyz" → {"a": "1", "pj_sess": "xyz"} (모양이 이상한 조각은 버린다)
def _쿠키(글):
    나온 = {}
    for 조각 in 글.split(";"):
        k, 같음, v = 조각.strip().partition("=")
        if 같음 and k and len(k) <= 64 and len(v) <= 400:
            나온[k] = v.strip('"')
    return 나온


class HTTP어댑터(웹패턴):
    이름 = "HTTP어댑터"
    순서 = 10

    # ▶ W6 입력 칸 ① 날 HTTP → 요청 (%XX 풀기·쿠키·질의) — README「동작 순서」
    def 입력(나, 요청값):
        if not isinstance(요청값, 날요청):
            return 요청값                                    # 이미 바뀐 요청이면 그대로 (사슬의 뒤에 와도 안전)
        머리 = tuple((k.lower(), v) for k, v in 요청값.머리)
        쿠키글 = "; ".join(v for k, v in 머리 if k == "cookie")
        return 요청(요청값.방법.upper(), _풀기(요청값.경로), None, (), _질의(요청값.질의글), 머리, _쿠키(쿠키글),
                  요청값.주소, 요청값.시각)

    def 명세_풀기(나):
        """퍼센트 부호화된 한글 경로·질의·쿠키를 푼다"""
        r = 나.입력(날요청("get", "/api/%ED%8C%94", "q=100%25_&cat=%EC%A7%88%EB%AC%B8&q=2",
                          (("Cookie", "pj_sess=abc; x=1"), ("Host", "h")), "1.2.3.4", 5.0))
        return (r.경로 == "/api/팔" and r.질의 == {"q": ["100%_", "2"], "cat": ["질문"]} and r.쿠키 == {"pj_sess": "abc", "x": "1"}
                and r.방법 == "GET" and ("host", "h") in r.머리)

    def 명세_조작경로는_그대로(나):
        """%2e%2e 는 '..' 로 풀릴 뿐 — 길 표에 없으니 뒤에서 404 가 된다 (풀기가 경로를 고치지 않는다)"""
        return 나.입력(날요청("GET", "/static/%2e%2e/x", "", (), "", 0.0)).경로 == "/static/../x"
