# [초보 안내] 브리지(구조07): '무엇을 보낼지(추상)' 와 '어떻게 바이트로 만들지(구현)' 를 두 갈래로 나눠 따로 바꿀 수 있게 한다.
# 추상 쪽 = 응답 모양 (자료 응답 · 파일 응답), 구현 쪽 = 부호기 (JSON 부호기). 새 모양이나 새 부호기를 더해도 서로 고치지 않는다.
# 4단 구조의 'try 종속변수' 끝 — 종속변수(처리 결과)를 바이트로 바꾸는 곳.
"""브리지 — 응답 칸 (하나): 값 → (콘텐츠 종류, 본문 바이트, 덧붙일 머리)

    응답다리(추상)  ─ 값이 파일응답이면 파일 모양, 아니면 자료 모양
        파일 모양: attachment + RFC 5987 이름(filename*) + X-Pangjeong-SHA256 (틀이 CSP 를 sandbox 로 바꾼다)
        자료 모양: 부호기(구현)에게 맡긴다
    JSON부호기(구현) — NaN·무한 금지, 한글 그대로(UTF-8)
"""
import json

from 웹.웹틀 import 웹패턴, 파일응답

_안전 = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~/")


# _퍼센트(글): RFC 3986 방식으로 부호화 (urllib.parse.quote 와 같은 결과 — 글자·숫자·-._~/ 만 그대로)
def _퍼센트(글):
    b = 글.encode("utf-8")
    return "".join(b[i:i + 1].decode("ascii") if b[i] in _안전 else f"%{b[i]:02X}" for i in range(len(b)))


# JSON부호기: 브리지의 '구현' 쪽
class JSON부호기:
    종류 = "application/json; charset=utf-8"

    @staticmethod
    def 부호(값):
        return json.dumps(값, ensure_ascii=False, allow_nan=False).encode("utf-8")


class 응답다리(웹패턴):
    이름 = "응답다리"
    _부호기 = JSON부호기                               # 구현 쪽 (밑줄: 칸이 아닌 보조 이름)

    # ▶ W17 응답 칸: 파일 모양 / 자료 모양 × JSON 부호기 — README「동작 순서」
    def 응답(나, 값):
        if isinstance(값, 파일응답):
            점 = 값.이름.rfind(".")
            확장 = 값.이름[점:] if 점 > 0 else ""
            return ("application/octet-stream", 값.내용,
                    (("Content-Disposition", f"attachment; filename=\"download{확장}\"; filename*=UTF-8''{_퍼센트(값.이름)}"),
                     ("X-Pangjeong-SHA256", 값.해시)))
        return (나._부호기.종류, 나._부호기.부호(값), ())

    def 명세_자료는_JSON(나):
        """자료는 UTF-8 JSON (한글 그대로)"""
        종류, 본, 머리 = 나.응답({"이름": "팔"})
        return 종류.startswith("application/json") and json.loads(본) == {"이름": "팔"} and 머리 == () and "팔".encode() in 본

    def 명세_파일은_첨부(나):
        """파일은 첨부 + 한글 이름은 퍼센트 부호화 + 해시 머리"""
        종류, 본, 머리 = 나.응답(파일응답("센서 기록.csv", b"a", "h"))
        d = dict(머리)
        return (종류 == "application/octet-stream" and 본 == b"a" and d["X-Pangjeong-SHA256"] == "h"
                and "%EC%84%BC%EC%84%9C%20%EA%B8%B0%EB%A1%9D.csv" in d["Content-Disposition"])
