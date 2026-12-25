# [초보 안내] 디자인 패턴 27 개 파일의 시연() 함수를 각각 두 번(서로 다른 프로세스에서) 돌려, 모두 통과하고 결과가 같게 재현되는지 시험한다.
"""디자인 패턴 27개 — 파일마다 시연()을 두 번 (서로 다른 프로세스에서) 돌린다

  1 시연()의 자체 assert 통과 (각 패턴이 약속한 일 + 틀이 막는 조합)
  2 판정 밖으로 나온 예외 0 (시연이 끝까지 돎)
  3 재현: 두 번 돌린 결과가 같다
  4 패턴 클래스 31개 모두 정의 문제 없음, 표준 칸 표와 파일 머리 주석이 맞음
결과: 판정.db 패턴검증 (key = 파일 이름)
"""
# importlib: 이름으로 모듈 불러오기
import importlib
# json: 결과를 JSON 으로
import json
# os: 경로
import os
# sys: 모듈 경로
import sys
# time: 시간 재기
import time
# ProcessPoolExecutor: 여러 프로세스로 나눠 실행
from concurrent.futures import ProcessPoolExecutor

# 이 파일의 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 검색 경로에 넣기
sys.path.insert(0, 여기)

# 패턴들 패키지
import 패턴들  # noqa: E402
# DB 저장
from 보안 import 저장소  # noqa: E402


# 하나(이름): 패턴 파일 하나의 시연()을 실행하고 결과를 돌려준다
def 하나(이름):
    # 자식 프로세스에서도 경로가 잡히게
    sys.path.insert(0, 여기)
    # 패턴 모듈 불러오기
    모듈 = importlib.import_module("패턴들." + 이름)
    # 시작 시각
    t = time.perf_counter()
    try:
        # 시연 실행
        값 = 모듈.시연()
        # 통과: 걸린 시간과 값 (JSON 으로 바꿀 수 없는 값은 repr 글자로)
        return 이름, {"상태": "통과", "ms": round((time.perf_counter() - t) * 1e3, 2),
                    "값": json.loads(json.dumps(값, ensure_ascii=False, default=repr))}
    # 실패하면 예외 이름과 메시지
    except Exception as e:                                   # noqa: BLE001 — 시험 결과로 기록
        return 이름, {"상태": "실패", "오류": f"{type(e).__name__}: {e}"[:200]}


# main: 전체 시험
def main():
    # 프로세스 2 개로 모든 파일 첫 번째 실행
    with ProcessPoolExecutor(2) as 풀:
        첫째 = dict(풀.map(하나, 패턴들.파일들))
    # 두 번째 실행
    with ProcessPoolExecutor(2) as 풀:
        둘째 = dict(풀.map(하나, 패턴들.파일들))
    # 결과 모으기
    결과 = {}
    # 파일마다
    for 이름 in 패턴들.파일들:
        # 두 번의 결과
        a, b = 첫째[이름], 둘째[이름]
        # 값이 같으면 재현
        재현 = a.get("값") == b.get("값")
        # 둘 다 통과하고 재현되면 통과
        결과[이름] = dict(a, 재현=재현, 상태="통과" if a["상태"] == b["상태"] == "통과" and 재현 else "실패")
        # 실패면 출력
        if 결과[이름]["상태"] != "통과":
            print("  실패:", 이름, a.get("오류") or b.get("오류") or "재현 안 됨")
    # 표준 패턴 클래스마다 정의 문제
    정의 = {P.이름: list(P.정의문제) for P in 패턴들.표준}
    # 정의 문제 요약
    결과["패턴클래스.정의"] = {"개수": len(정의), "문제": {k: v for k, v in 정의.items() if v}}
    # 통과한 파일 수
    통과 = sum(v["상태"] == "통과" for k, v in 결과.items() if k in 패턴들.파일들)
    # DB 에 기록
    거부 = 저장소.기록("패턴검증", list(결과.items()))
    # 27 개 모두 통과, 정의 문제 없음, 저장 거부 없음이면 성공
    ok = 통과 == 27 and not 결과["패턴클래스.정의"]["문제"] and not 거부
    # 요약 출력
    print(f"{통과}/27 통과, 패턴 클래스 {len(정의)}개 정의 문제 {len(결과['패턴클래스.정의']['문제'])}개")
    return ok


# 직접 실행했을 때: 성공이면 종료 코드 0, 실패면 1
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
