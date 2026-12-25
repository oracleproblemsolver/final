# [초보 안내] 인터프리터(행동15): 작은 언어의 문장을 해석한다. 여기서의 언어 = 경로 문법 "/api/arms/{번호}".
# 문법 표 한 줄 = (방법, 문법, 길, 종류, 권한, 본문 종류). 경로가 문법과 맞으면 그 줄의 길·권한·본문 종류가 요청에 붙는다.
# {번호} 는 숫자 1~12 자리만. 경로는 맞는데 방법이 다르면 405, 어떤 문법과도 안 맞으면 404.
# 문법이 곧 사이트 지도라서, 화면·시험·문서가 모두 이 표 하나를 보면 된다.
"""인터프리터 — 입력 칸 (사슬, 순서 20): 요청 → 요청 (+ 길·인자·종류·권한·본문종류)

    종류  처리 (커맨드로) · 전역 (싱글턴, 읽기 전용) · 정적 (플라이웨이트)
    권한  누구나 · 로그인 · 관리자 (템플릿 메서드가 검사)      본문  없음 · json · 파일
"""
import re

from 웹.웹결과 import 방법없음, 없음
from 웹.웹틀 import 날요청, 요청, 웹패턴
from 웹.패턴.생성01_팩토리메서드 import 차분표
from 웹.패턴.행동14_커맨드 import 기능들

_N = "{번호}"
문법표 = (
    ("GET", "/", "첫화면", "정적", "누구나", "없음"),
    ("GET", "/static/app.js", "앱", "정적", "누구나", "없음"),
    ("GET", "/static/style.css", "모양", "정적", "누구나", "없음"),
    ("GET", "/lean", "린편집기", "정적", "누구나", "없음"),
    ("GET", "/static/lean.js", "린앱", "정적", "누구나", "없음"),
    ("GET", "/static/lean-bridge.js", "린다리", "정적", "누구나", "없음"),
    ("GET", "/static/lean.css", "린모양", "정적", "누구나", "없음"),
    ("GET", "/static/compute.js", "계산앱", "정적", "누구나", "없음"),
    ("GET", "/game", "게임", "정적", "누구나", "없음"),
    ("GET", "/static/game.js", "게임앱", "정적", "누구나", "없음"),
    ("GET", "/static/game.css", "게임모양", "정적", "누구나", "없음"),
    ("GET", "/api/meta", "메타", "전역", "누구나", "없음"),
    ("GET", "/api/plans", "요금제", "전역", "누구나", "없음"),
    ("GET", "/api/verification", "검증", "전역", "누구나", "없음"),
    ("GET", "/api/requirements", "요구사항", "전역", "누구나", "없음"),
    ("GET", "/api/sources", "출처", "전역", "누구나", "없음"),
    ("GET", "/api/compute", "계산차림", "전역", "누구나", "없음"),
    ("GET", "/api/research/map", "연구지도", "처리", "누구나", "없음"),
    ("GET", "/api/research/" + _N, "연구읽기", "처리", "누구나", "없음"),
    ("POST", "/api/research/" + _N + "/run", "연구실행", "처리", "로그인", "json"),
    ("POST", "/api/oracle", "오라클실행", "처리", "로그인", "json"),
    ("POST", "/api/lean/check", "린검사", "처리", "로그인", "json"),
    ("GET", "/api/jobs", "계산목록", "처리", "로그인", "없음"),
    ("GET", "/api/jobs/" + _N, "계산읽기", "처리", "로그인", "없음"),
    ("DELETE", "/api/jobs/" + _N, "계산지우기", "처리", "로그인", "없음"),
    ("POST", "/api/me/mfa/start", "이중인증시작", "처리", "로그인", "json"),
    ("POST", "/api/me/mfa/enable", "이중인증켜기", "처리", "로그인", "json"),
    ("POST", "/api/me/mfa/disable", "이중인증끄기", "처리", "로그인", "json"),
    ("POST", "/api/auth/signup", "가입", "처리", "누구나", "json"),
    ("POST", "/api/auth/login", "로그인", "처리", "누구나", "json"),
    ("POST", "/api/auth/logout", "로그아웃", "처리", "누구나", "json"),
    ("POST", "/api/auth/reset-request", "재설정요청", "처리", "누구나", "json"),
    ("POST", "/api/auth/reset", "재설정", "처리", "누구나", "json"),
    ("GET", "/api/me", "내정보", "처리", "누구나", "없음"),
    ("PUT", "/api/me/password", "비밀번호바꾸기", "처리", "로그인", "json"),
    ("DELETE", "/api/me", "탈퇴", "처리", "로그인", "json"),
    ("GET", "/api/arms", "팔목록", "처리", "누구나", "없음"),
    ("POST", "/api/arms", "팔만들기", "처리", "로그인", "json"),
    ("GET", "/api/arms/" + _N, "팔읽기", "처리", "누구나", "없음"),
    ("PUT", "/api/arms/" + _N, "팔고치기", "처리", "로그인", "json"),
    ("DELETE", "/api/arms/" + _N, "팔지우기", "처리", "로그인", "없음"),
    ("GET", "/api/profiles", "설정목록", "처리", "누구나", "없음"),
    ("POST", "/api/profiles", "설정만들기", "처리", "로그인", "json"),
    ("GET", "/api/profiles/" + _N, "설정읽기", "처리", "누구나", "없음"),
    ("PUT", "/api/profiles/" + _N, "설정고치기", "처리", "로그인", "json"),
    ("DELETE", "/api/profiles/" + _N, "설정지우기", "처리", "로그인", "없음"),
    ("GET", "/api/scenarios", "시나리오목록", "처리", "누구나", "없음"),
    ("POST", "/api/scenarios", "시나리오만들기", "처리", "로그인", "json"),
    ("GET", "/api/scenarios/" + _N, "시나리오읽기", "처리", "누구나", "없음"),
    ("PUT", "/api/scenarios/" + _N, "시나리오고치기", "처리", "로그인", "json"),
    ("DELETE", "/api/scenarios/" + _N, "시나리오지우기", "처리", "로그인", "없음"),
    ("POST", "/api/scenarios/" + _N + "/run", "실행", "처리", "로그인", "없음"),
    ("GET", "/api/runs", "실행목록", "처리", "누구나", "없음"),
    ("GET", "/api/runs/" + _N, "실행읽기", "처리", "누구나", "없음"),
    ("DELETE", "/api/runs/" + _N, "실행지우기", "처리", "로그인", "없음"),
    ("POST", "/api/runs/" + _N + "/export", "내보내기", "처리", "로그인", "없음"),
    ("GET", "/api/posts", "글목록", "처리", "누구나", "없음"),
    ("POST", "/api/posts", "글쓰기", "처리", "로그인", "json"),
    ("GET", "/api/posts/" + _N, "글읽기", "처리", "누구나", "없음"),
    ("PUT", "/api/posts/" + _N, "글고치기", "처리", "로그인", "json"),
    ("DELETE", "/api/posts/" + _N, "글지우기", "처리", "로그인", "없음"),
    ("POST", "/api/posts/" + _N + "/comments", "댓글쓰기", "처리", "로그인", "json"),
    ("GET", "/api/posts/" + _N + "/run", "공유실행", "처리", "누구나", "없음"),
    ("PUT", "/api/comments/" + _N, "댓글고치기", "처리", "로그인", "json"),
    ("DELETE", "/api/comments/" + _N, "댓글지우기", "처리", "로그인", "없음"),
    ("GET", "/api/files", "파일목록", "처리", "로그인", "없음"),
    ("POST", "/api/files", "파일올리기", "처리", "로그인", "파일"),
    ("GET", "/api/files/" + _N + "/download", "내려받기", "처리", "로그인", "없음"),
    ("DELETE", "/api/files/" + _N, "파일지우기", "처리", "로그인", "없음"),
    ("POST", "/api/files/" + _N + "/import", "가져오기", "처리", "로그인", "없음"),
    ("GET", "/api/billing", "구독정보", "처리", "로그인", "없음"),
    ("POST", "/api/billing/checkout", "주문", "처리", "로그인", "json"),
    ("POST", "/api/billing/credits", "크레딧주문", "처리", "로그인", "json"),
    ("POST", "/api/billing/confirm", "승인", "처리", "로그인", "json"),
    ("POST", "/api/billing/mock-pay", "모의결제", "처리", "로그인", "json"),
    ("POST", "/api/billing/cancel", "해지", "처리", "로그인", "json"),
    ("POST", "/api/billing/resume", "해지취소", "처리", "로그인", "json"),
    ("GET", "/api/admin/users", "사용자목록", "처리", "관리자", "없음"),
    ("PUT", "/api/admin/users/" + _N, "사용자고치기", "처리", "관리자", "json"),
    ("GET", "/api/admin/metrics", "지표", "처리", "관리자", "없음"),
)


# _정규식(문법): "/api/arms/{번호}" → r"/api/arms/([0-9]{1,12})" (나머지 글자는 그대로 — re.escape)
def _정규식(문법):
    return re.escape(문법).replace(re.escape(_N), "([0-9]{1,12})")


class 경로문법(웹패턴):
    이름 = "경로문법"
    순서 = 20

    # ▶ W6 입력 칸 ② 경로 문법 → 길·인자·종류·권한·본문 종류 (404·405) — README「동작 순서」
    def 입력(나, 요청값):
        if isinstance(요청값, 날요청) or 요청값.길 is not None:
            return 요청값                                    # 어댑터가 아직 안 바꿨거나 이미 길이 정해졌으면 그대로
        방법 = "GET" if 요청값.방법 == "HEAD" else 요청값.방법
        경로만맞음 = False
        for 줄방법, 문법, 길, 종류, 권한, 본문 in 문법표:
            맞음 = re.fullmatch(_정규식(문법), 요청값.경로)
            if 맞음 is None:
                continue
            if 줄방법 != 방법:
                경로만맞음 = True
                continue
            return 요청값._replace(길=길, 인자=맞음.groups(), 종류=종류, 권한=권한, 본문종류=본문)
        if 경로만맞음:
            전역 = any(줄[3] == "전역" and re.fullmatch(_정규식(줄[1]), 요청값.경로) for 줄 in 문법표)
            raise 방법없음("방법", "읽기 전용 자료" if 전역 else "이 주소에서 쓸 수 없는 방법")
        raise 없음("경로", "없는 주소")

    def 명세_번호(나):
        """{번호} 는 숫자만, 인자로 꺼낸다"""
        r = 나.입력(요청("GET", "/api/arms/12"))
        try:
            나.입력(요청("GET", "/api/arms/abc"))
            return False
        except 없음:
            return r.길 == "팔읽기" and r.인자 == ("12",) and r.권한 == "누구나"

    def 명세_방법(나):
        """경로는 맞는데 방법이 다르면 405"""
        try:
            나.입력(요청("POST", "/api/verification"))
        except 방법없음:
            return 나.입력(요청("HEAD", "/api/meta")).종류 == "전역"
        return False

    def 명세_길은_모두다름(나):
        """같은 길 이름이 두 번 나오지 않고, 기능 표(커맨드)와 차분 표(팩토리)가 모든 처리 길을 안다"""
        길들 = [줄[2] for 줄 in 문법표]
        처리 = {줄[2] for 줄 in 문법표 if 줄[3] == "처리"}
        return len(길들) == len(set(길들)) and 처리 <= 기능들 and 처리 <= set(차분표)
