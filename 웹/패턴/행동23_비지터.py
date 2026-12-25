# [초보 안내] 비지터(행동23): 결과의 '종류' 마다 다른 처리를 한 곳(방문자)에 모은다 — 틀의 기능 (틀.방문 · 웹틀.방문).
# 방문(결과, 방문자) 는 결과 클래스의 상속 경로를 따라 가장 가까운 '방문_<클래스 이름>' 을 부른다.
# 결과분류: 처리결과 → '성공', 웹거부 → '거부', 칸오류 → '결함', 캐시·정적 응답 → '캐시'·'정적'. 옵저버(지표관찰)가 쓴다.
"""비지터 — 틀 기능: 틀.방문(결과, 방문자) / 웹판정기.방문(...)"""


class 결과분류:
    """방문자: 결과 종류 → 분류 이름"""

    @staticmethod
    def 방문_처리결과(r):
        return "성공"

    @staticmethod
    def 방문_웹거부(r):
        return "거부"

    @staticmethod
    def 방문_칸오류(r):
        return "결함"

    @staticmethod
    def 방문_조합거부(r):
        return "조합"

    @staticmethod
    def 방문_str(r):
        return r                                         # '캐시' · '정적' (틀이 그 자리에 이름을 넣는다)

    @staticmethod
    def 방문_사건(r):
        return "없음"

    @staticmethod
    def 방문_통과(r):
        return "성공"

    @staticmethod
    def 방문_기타(r):
        return "기타"
