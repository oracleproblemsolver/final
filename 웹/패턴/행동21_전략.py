# [초보 안내] 전략(행동21): 같은 일을 하는 여러 방법 중 하나를 골라 끼운다. 여기서는 '응답을 압축할까' 의 전략.
# 글자 응답(JSON·HTML·JS·CSS)이 1KB 이상이고 브라우저가 gzip 을 받는다고 했으면 gzip. 파일(내려받기)은 그대로.
# 실행 기록 JSON(수백 KB)이 몇십 KB 로 줄어 재생 화면이 빨리 열린다. 압축 자체는 틀이 한다(zlib) — 패턴은 고르기만.
"""전략 — 압축 칸 (하나): (콘텐츠 종류, 크기, Accept-Encoding) → 'gzip' 또는 '그대로'"""
from 웹.웹틀 import 웹패턴

압축할종류 = ("application/json", "text/", "application/javascript")


class 글자압축(웹패턴):
    이름 = "글자압축"
    최소 = 1024

    # ▶ W19 압축 칸: gzip 할지 고르기 (압축은 틀이) — README「동작 순서」
    def 압축(나, 종류, 크기, 받음):
        if 크기 < 나.최소 or "gzip" not in 받음.lower():
            return "그대로"
        return "gzip" if any(종류.startswith(x) for x in 압축할종류) else "그대로"

    def 명세_글자만(나):
        """큰 글자 응답만 gzip, 파일·작은 응답·gzip 못 받는 브라우저는 그대로"""
        return (나.압축("application/json; charset=utf-8", 5000, "gzip, br") == "gzip"
                and 나.압축("application/octet-stream", 5000, "gzip") == "그대로"
                and 나.압축("text/css", 100, "gzip") == "그대로" and 나.압축("text/css", 5000, "") == "그대로")
