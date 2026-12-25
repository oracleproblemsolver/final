# [초보 안내] 가속(조합 시점 코드 생성 + 묶음 계산)을 시험한다: 만든 코드가 모두 안전 검사를 통과하는지, 결과가 하나씩 판정한 것과 똑같은지, 얼마나 빠른지, 위험한 코드는 거부하는지.
"""가속 — 조합 시점 코드 생성과 일괄 판정

  1 패턴 31개의 하나·둘 조합 496개: 가속 가능한 비율, 생성한 소스가 모두 생성검사를 통과
  2 가속한 일괄판정 = 순차 판정 (마지막 자리까지) — 사건·거부·기각이 섞인 입력 포함
  3 속도: 입력 200개 (같은 연산자·기준, 확률 200가지) — 순차 대비 몇 배
  4 생성검사가 주입 공격 소스 8종을 거부
결과: 판정.db 가속
"""
# itertools: 조합 만들기
import itertools
# os
import os
# statistics: 중앙값
import statistics
# sys
import sys
# time
import time

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)

# 틀 패키지
import 틀  # noqa: E402
# 가속·생성검사 모듈
from 틀 import 가속, 생성검사  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402
# 표준 패턴 목록
from 패턴들 import 표준  # noqa: E402
# 중재자 (주입용)
from 패턴들.행동17_중재자 import 중재자  # noqa: E402

# 공격: 생성검사가 거부해야 하는 위험한 코드 8 개 (import, eval, __class__, open, global, lambda, 중첩 함수, 다른 함수 이름)
공격 = ["def _일괄핵심(self, a, b, n, k):\n    import os\n    return []",
      "def _일괄핵심(self, a, b, n, k):\n    return eval(\"1\")",
      "def _일괄핵심(self, a, b, n, k):\n    return self.__class__.__bases__",
      "def _일괄핵심(self, a, b, n, k):\n    return open",
      "def _일괄핵심(self, a, b, n, k):\n    global x\n    return []",
      "def _일괄핵심(self, a, b, n, k):\n    f = lambda: 1\n    return []",
      "def _일괄핵심(self, a, b, n, k):\n    def g():\n        return 1\n    return []",
      "def 다른이름(self, a, b, n, k):\n    return []"]


# 주입(묶음): 패턴들이 필요로 하는 주입값 만들기
def 주입(묶음):
    d = {}
    for P in 묶음:
        # DB 경로가 필요하면 메모리 DB
        if "db경로" in P.필요:
            d["db경로"] = ":memory:"
        # 중재자가 필요하면 새 중재자
        if "중재자" in P.필요:
            d["중재자"], d["이름표"] = 중재자(), "가"
    return d


# main
def main():
    # 패턴 하나짜리와 둘짜리 조합 전부
    묶음들 = [(P,) for P in 표준] + list(itertools.combinations(표준, 2))
    # 여러 종류의 입력 (정상·기각·잘못된 값·큰 연산자·사건·시행별 확률)
    항목들 = ([(2j, 300, p / 20, k) for p in range(1, 20) for k in (6, 7)] + [(2j, 10, 1.0, 10), ("x", 1, 1, 1),
             (1000.0, 1000, 0.5, 7), 틀.사건("기준변경", 3), ([1j, -2.0], 120, tuple((i % 7 + 1) / 8 for i in range(120)), 5)])
    # 세기
    가능 = 통과 = 같음 = 0
    # 조합마다
    for 묶음 in 묶음들:
        # 판정기 클래스
        D = 틀.조합(*묶음)
        # 조합 문제가 있거나 가속 불가면 건너뛰기
        if D.조합문제 or not D.가속가능:
            continue
        # 가속 가능 수
        가능 += 1
        # 만든 코드가 검사를 통과했는가
        통과 += 가속.특수화(D)[2] == []
        # 비교용 판정기
        순 = D(**주입(묶음))
        # 가속 일괄 판정 = 하나씩 판정 인가
        같음 += D(**주입(묶음)).일괄판정(항목들) == [순._한항목(x) for x in 항목들]
    # 유효한 조합 수
    유효 = sum(not 틀.조합(*b).조합문제 for b in 묶음들)
    # 패턴 등록부
    from 패턴들 import 등록부 as T
    # 속도 측정
    속도 = {}
    # 몇 가지 조합으로
    for 이름들 in [(), ("홀수",), ("최빈",), ("켤레평균", "완화"), ("정밀군",)]:
        # 판정기 클래스
        D = 틀.조합(*(T[x] for x in 이름들))
        # 입력 200 개 (확률만 다름)
        일들 = [(2j, 2000, (i + 1) / 201, 7) for i in range(200)]
        # 시간 목록
        순차, 일괄 = [], []
        # 3 번 재서
        for _ in range(3):
            t = time.perf_counter()
            # 하나씩 판정
            d = D()
            [d.판정(*x) for x in 일들]
            순차.append(time.perf_counter() - t)
            # 일괄 판정
            t = time.perf_counter()
            D().일괄판정(일들)
            일괄.append(time.perf_counter() - t)
        # 중앙값끼리 나눈 배수
        속도["+".join(이름들) or "기본"] = round(statistics.median(순차) / statistics.median(일괄), 2)
    # 공격 코드 중 거부된 수
    공격거부 = sum(bool(생성검사.검사(x)) for x in 공격)
    # 요약
    요약 = {"유효 조합": 유효, "가속 가능": 가능, "생성검사 통과": 통과, "일괄=순차": 같음, "속도(배)": 속도,
          "주입 공격 거부": f"{공격거부}/{len(공격)}"}
    # 출력
    print(요약)
    # DB 저장
    거부 = 저장소.기록("가속", [("요약", 요약)])
    # 모두 통과·같음, 공격 모두 거부면 성공
    return 통과 == 가능 == 같음 and 공격거부 == len(공격) and not 거부


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
