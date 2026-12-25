# [초보 안내] 결과 종류(판정예외 계층) 목록과 프로젝트의 모든 try 문 위치를 판정.db '예외목록' 표에 기록한다. 상태코드를 어디서 물려받았는지도 적는다.
"""예외목록 — 결과 타입(판정예외 계층)과 try 문을 DB key → value 로

    key = 상속 경로 (예: 판정예외.기각.입력거부.확률거부)
    value = 상태 코드와 그 출처(상속), 본문 방법의 출처, 응답뷰가 고르는 방문 처리기(상속)
    key = try.<파일>:<줄>   value = 잡는 예외, 역할
처리 방법은 상속으로만 재사용한다: 하위 타입은 상태 코드·본문·방문 처리기를 부모에서 물려받는다.
"""
# ast: 코드를 구문 트리로 (try 문 찾기)
import ast
# glob: 파일 찾기
import glob
# os
import os
# sys
import sys

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)

# 위험.py 의 위험 종류도 계층에 올리려고 불러온다
import 위험  # noqa: E402,F401 — 위험 타입도 계층에 올린다
# 틀 패키지
import 틀  # noqa: E402
# 웹 응답 뷰
from 백엔드 import 뷰  # noqa: E402
# DB 저장
from 보안 import 저장소  # noqa: E402

# 역할표: 파일별 try 문의 역할 설명
역할표 = {"틀/판정틀.py": "틀의 except 칸 — 패턴의 결함·판정예외를 값으로 (모든 판정기가 같은 틀)",
       "틀/가속.py": "가속 — 묶음에서 칸이 실패하면 그 묶음을 순차 경로로",
       "틀/생성검사.py": "보안 — 생성 소스의 구문 오류를 위반 사유로",
       "보안/저장소.py": "보안 — JSON으로 못 바꾸는 값을 저장 거부로 / 연결 닫기 보장",
       "백엔드/컨트롤러.py": "백엔드 형식 경계 — 잘못된 JSON 을 형식거부 값으로",
       "백엔드/서버.py": "백엔드 경계 — 예상 못 한 오류만 500, 스택 비노출",
       "인증구간.py": "인증구간 — 인증집계 칸의 실패를 '인증 불가'로",
       "패턴들/행동15_인터프리터.py": "인터프리터 — 해석 실패를 정의 문제로 (eval 없음)",
       "계산.py": "스케줄러 — 끝난 일꾼(제너레이터)을 차례에서 뺌"}
# 제외: 시험·비교용 파일들
제외 = ("test_", "비교", "위험.py", "확인.py", "퍼징.py", "전체검증.py", "예시.py", "envs")


# 출처(t, 이름): 속성 '이름' 이 어느 클래스에 정의돼 있는지 (상속 경로에서 처음 만나는 곳)
def 출처(t, 이름):
    for c in t.__mro__:
        if 이름 in vars(c):
            return c.__name__
    return None


# 방문처리기(t): 응답뷰가 이 종류에 쓰는 방문 함수 이름
def 방문처리기(t):
    for c in t.__mro__:
        if hasattr(뷰.응답뷰, "방문_" + c.__name__):
            return "방문_" + c.__name__
    return "방문_기타"


# try목록(): 프로젝트의 모든 try 문을 찾아 (키, 정보) 목록으로
def try목록():
    # 결과
    행들 = []
    # 모든 .py 파일
    for 파일 in sorted(glob.glob(os.path.join(여기, "**", "*.py"), recursive=True)):
        # 상대 경로
        상대 = os.path.relpath(파일, 여기)
        # 제외 대상이면 건너뛰기
        if 상대.startswith(제외) or "/test_" in 상대:
            continue
        # 구문 트리의 모든 노드 중
        for n in ast.walk(ast.parse(open(파일, encoding="utf-8").read())):
            # try 문이면
            if isinstance(n, ast.Try):
                # 잡는 예외 이름들
                잡음 = [ast.unparse(h.type) if h.type is not None else "모두" for h in n.handlers] or ["(finally)"]
                # 기록
                행들.append((f"try.{상대}:{n.lineno}", {"잡는예외": 잡음, "역할": 역할표.get(상대, "기타")}))
    # 목록
    return 행들


# main
def main():
    # 모든 결과 종류
    타입들 = 틀.모든타입()
    # 종류마다 (경로, 상태코드와 출처, 판정, 본문 출처, 방문 처리기, 상속 여부)
    행들 = [(t.경로(), {"상태코드": t.상태코드, "상태코드출처": 출처(t, "상태코드"), "판정": t.판정, "본문출처": 출처(t, "본문"),
                     "방문": 방문처리기(t), "상속받음": 출처(t, "상태코드") != t.__name__}) for t in 타입들]
    # 경로 목록
    경로들 = [k for k, _ in 행들]
    # try 목록
    trys = try목록()
    # DB 저장
    거부 = 저장소.기록("예외목록", 행들 + trys)
    # 상태코드를 물려받은 종류 수
    물려받음 = sum(v["상속받음"] for _, v in 행들)
    # 역할별 try 수
    try별 = {}
    for k, v in trys:
        try별[v["역할"]] = try별.get(v["역할"], 0) + 1
    # 출력
    print(f"결과 타입 {len(행들)}개 (상태 코드를 물려받은 타입 {물려받음}개), try 문 {len(trys)}곳: {try별}")
    # 중복 확인
    print(f"경로 중복: {len(경로들) - len(set(경로들))} / 저장 거부: {거부}")
    # 경로 중복이 없고 저장 거부가 없으면 성공
    return len(경로들) == len(set(경로들)) and not 거부


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
