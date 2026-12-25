# [초보 안내] 웹 서버 부분. WSGI(파이썬 웹 서버 표준 규격) 앱 함수를 만들어, 요청이 오면 컨트롤러에 넘기고 응답을 돌려준다.
# 예상 못 한 오류는 여기 한 곳에서 잡아 500 으로 바꾸고, 내부 정보(스택)는 응답에 넣지 않는다.
"""서버 — WSGI 앱 (표준 라이브러리만)

  · 본문은 Content-Length 만큼만, 최대본문+1 까지만 읽는다 (크기 공격 방지)
  · 예상 못 한 오류는 여기 경계 하나에서 500 으로 바꾸고, 스택 정보는 응답에 넣지 않는다 (기록에는 타입 이름만)
  · 요청 기록은 모델의 저장소로 (판정.db 백엔드기록, key → value)
실행: python -m 백엔드.서버 [포트]
"""
# os: 경로
import os
# sys: 모듈 검색 경로
import sys
# time: 걸린 시간 재기
import time
# HTTPStatus: 상태코드 번호 → 이름 (200 → OK)
from http import HTTPStatus

# 프로젝트 폴더
여기 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 모듈 검색 경로에 없으면
if 여기 not in sys.path:
    # 맨 앞에 넣는다 (그래야 '틀', '백엔드' 같은 프로젝트 모듈을 찾는다)
    sys.path.insert(0, 여기)

# 뷰 모듈
from 백엔드 import 뷰 as 뷰모듈  # noqa: E402
# 모델 클래스
from 백엔드.모델 import 판정모델  # noqa: E402
# 컨트롤러 클래스와 본문 크기 상한
from 백엔드.컨트롤러 import 최대본문, 판정컨트롤러  # noqa: E402


# 앱만들기: WSGI 앱 함수를 만들어 돌려준다
def 앱만들기(db경로=None, 격리초=None, 금고=None):
    """격리초를 주면 판정을 별도 프로세스에서 시간·메모리 상한을 걸고 돌린다 (POSIX). 금고: 예외 금고 (보안/금고.py)"""
    # 모델
    모델 = 판정모델(db경로, 격리초, 금고)
    # 컨트롤러 (모델을 넘김)
    컨트롤러 = 판정컨트롤러(모델)
    # 경계에서 잡은 예상 못 한 오류 이름들
    경계기록 = []

    # 앱(environ, start_response): 요청마다 웹 서버가 부르는 함수. environ = 요청 정보 사전
    def 앱(environ, start_response):
        # 시작 시각
        t = time.perf_counter()
        # 본문 길이 (Content-Length 헤더)
        길이문자 = environ.get("CONTENT_LENGTH") or "0"
        # 숫자가 아니면 상한을 넘는 값으로 (크기거부가 되게)
        길이 = int(길이문자) if 길이문자.isdigit() else 최대본문 + 1
        # 요청 주소
        원경로 = environ.get("PATH_INFO", "/")
        # 한글 주소를 바르게 되살린다 (WSGI 는 주소를 latin-1 로 넘겨준다)
        원경로 = (원경로.encode("latin-1").decode("utf-8", "replace") if all(ord(c) < 256 for c in 원경로)
               else 원경로.encode("utf-8", "replace").decode("utf-8"))
        # 오류 사유
        사유 = None
        # try: 예상 못 한 오류만 여기서 잡는다
        try:                                                 # 경계: 예상 못 한 오류만
            # 본문을 상한 + 1 바이트까지만 읽는다 (아주 큰 본문으로 메모리를 채우는 공격 방지)
            본문 = environ["wsgi.input"].read(min(길이, 최대본문 + 1)) if 길이 else b""
            # 컨트롤러에 넘길 요청 사전
            요청 = {"메서드": environ.get("REQUEST_METHOD", "GET"), "경로": 원경로, "본문": 본문, "본문길이": 길이}
            # 컨트롤러가 처리
            상태, 응답 = 컨트롤러.처리(요청)
            # 응답을 JSON 바이트로
            바이트 = 뷰모듈.직렬화(응답)
        # 예상 못 한 오류면
        except Exception as e:                              # noqa: BLE001
            # 이름만 기록
            경계기록.append(type(e).__name__)
            사유 = type(e).__name__
            # 500 내부 오류 (자세한 내용은 숨김) — 금고가 있으면 원래 오류·요청 맥락은 금고에, 응답엔 참조 번호만
            본 = {"판정": "오류", "종류": "내부 오류"}
            if 금고 is not None:
                try:
                    from 틀 import 칸오류
                    key = 금고.넣기(칸오류("경계", 사유), {"경로": 원경로, "메서드": environ.get("REQUEST_METHOD")}, 원인=e)
                    본["참조"] = key.rsplit(":", 1)[1]
                except Exception:                           # noqa: BLE001 — 금고가 망가져도 응답은 나가야
                    pass
            상태, 바이트 = 500, 뷰모듈.직렬화(본)
        # 응답 상태줄과 헤더를 보낸다 (nosniff = 브라우저가 형식을 멋대로 추측하지 않게, no-store = 캐시 금지)
        start_response(f"{상태} {HTTPStatus(상태).phrase}",
                       [("Content-Type", "application/json; charset=utf-8"), ("Content-Length", str(len(바이트))),
                        ("X-Content-Type-Options", "nosniff"), ("Cache-Control", "no-store")])
        # 요청 기록
        모델.기록(원경로, 상태, (time.perf_counter() - t) * 1e3, 사유)
        # 본문 바이트 (목록에 담아 돌려주는 것이 WSGI 규칙)
        return [바이트]

    # 확인용으로 앱에 모델·컨트롤러·경계기록을 붙여 둔다
    앱.모델, 앱.컨트롤러, 앱.경계기록 = 모델, 컨트롤러, 경계기록
    return 앱


# main(): 명령줄에서 실행했을 때 서버를 띄운다
def main():
    # 표준 라이브러리의 간단한 WSGI 서버
    from wsgiref.simple_server import make_server
    # 포트 번호 (주지 않으면 8000)
    포트 = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8000
    # 127.0.0.1(이 컴퓨터에서만 접속 가능)에 서버를 연다. 격리 판정 5 초.
    # 예외 금고: key 는 판정.db 의 '예외금고' 표에, value 조각은 금고/조각1·2·3/조각.db 에, 열쇠는 금고/열쇠.json (0600) (지도: 보안/__init__.py)
    from 보안.금고 import 기본금고
    금 = 기본금고(os.path.join(여기, "금고"), 색인경로=os.path.join(여기, "판정.db"))
    with make_server("127.0.0.1", 포트, 앱만들기(os.path.join(여기, "판정.db"), 격리초=5.0, 금고=금)) as 서버:
        # 주소와 쓸 수 있는 경로 안내
        print(f"http://127.0.0.1:{포트}  (POST /판정, /판정/일괄, /인증, /로봇/판정 · GET /패턴, /로봇/패턴, /예외목록, /건강)")
        # 계속 요청을 받는다
        서버.serve_forever()


# 이 파일을 직접 실행했을 때만 main() 실행 (import 할 때는 실행 안 함)
if __name__ == "__main__":
    main()
