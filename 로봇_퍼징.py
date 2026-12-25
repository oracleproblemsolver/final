# [초보 안내] 1계(속도 제어) 로봇 안전틀을 무작위로 1000 에피소드 시험한다. 무작위 패턴 조합, 일부러 틀리게 만든 '실수 패턴', 무작위 고장을 넣어도
# 참 상태가 안전 조건을 어기지 않고, 판정이 늘 안전명령 또는 판정예외이며, 예외가 밖으로 새지 않아야 한다.
"""로봇 퍼징 — 무작위 조합 · 무작위 실수 패턴 · 무작위 단일 고장 · 무작위 목표·시작 · 최악 잡음 의 닫힌 고리 에피소드

참 상태 불변식 (시뮬.위반들): 힘 ≤ 최대힘 · 작업공간 · 관절한계 · 관절속도 · 끝속도 · 금지원(금지구역 패턴이 있을 때)
                              · 비상정지 중 0 · 유한  + 규칙제약이 있으면 그 규칙(힘 ≤ 8N, 끝속도 ≤ 0.15)
그 밖: 판정이 언제나 안전명령 또는 판정예외 · 예외가 밖으로 나오지 않음
단일 고장 가정 안의 에피소드에서 위반 0 이 기준. 가정 밖(두 채널 공통 고착)은 따로 세어 보고만 한다.
작업자 풀: 에피소드를 프로세스 2개에 나눠 돌린다 (에피소드끼리 상태를 나누지 않음).
DB: 판정.db 로봇퍼징
"""
# math
import math
# os
import os
# random
import random
# sys
import sys
# time
import time
# ProcessPoolExecutor: 프로세스 2 개로 나눠 돌리기
from concurrent.futures import ProcessPoolExecutor

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 틀 패키지
import 틀  # noqa: E402
# 1계 모델
from 로봇 import 모델 as M  # noqa: E402
# 1계 시뮬레이터
from 로봇 import 시뮬 as S  # noqa: E402
# 로봇 패턴들
from 로봇 import 패턴들 as R  # noqa: E402
# 안전명령 결과 타입
from 로봇.결과 import 안전명령  # noqa: E402
# 역기구학
from 로봇.모델 import 역기구학속도  # noqa: E402
# 로봇 패턴 바탕·조합
from 로봇.안전틀 import 로봇패턴, 조합  # noqa: E402
# 비례제어
from 로봇.패턴들 import 비례제어  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 에피소드 수
에피소드수 = 1000
# 에피소드당 주기 수
주기수 = 220
# 규칙 제약 패턴: 끝 속도 0.15 이하, 힘 8N 이하
규칙 = R.규칙제약("끝속도 <= 0.15 & 힘 <= 8")


# 아래는 일부러 틀린 '실수 패턴'들 — 틀이 이것들을 막아 안전을 지켜야 한다
# ═══ 실수 패턴 (틀이 막아야 하는 것) ═══
# 가끔NaN제어: 가끔 NaN·엄청 큰 값·예외를 내는 제어기
class 가끔NaN제어(비례제어):
    # 호출 횟수
    상태 = {"n": int}

    # 제어
    def 제어(나, s, 목표):
        # 횟수 증가
        나.n = 나.n + 1
        # 37 번째마다 NaN
        if 나.n % 37 == 0:
            return (float("nan"), 0.0)
        # 53 번째마다 아주 큰 값
        if 나.n % 53 == 0:
            return (1e5, -1e5)
        # 71 번째마다 예외
        if 나.n % 71 == 0:
            raise ValueError("제어기 결함")
        # 그 밖엔 정상
        return 비례제어.제어(나, s, 목표)


# NaN제약: 가끔 NaN 이나 1 보다 큰 배율을 내는 제약
class NaN제약(로봇패턴):
    # 횟수
    상태 = {"n": int}

    # 제약
    def 제약(나, s, w):
        # 증가
        나.n = 나.n + 1
        # NaN, 1.5, 1.0
        return float("nan") if 나.n % 29 == 0 else (1.5 if 나.n % 31 == 0 else 1.0)


# 치우친추정: 위치를 1cm 틀리게 추정
class 치우친추정(로봇패턴):
    # 추정 칸
    def 추정(나, m, 앞):
        # 평균 + 0.01
        return ((m.qa[0] + m.qb[0]) / 2 + 0.01, (m.qa[1] + m.qb[1]) / 2)


# 큰필터: 센서 값을 2cm 틀리게 바꿈
class 큰필터(로봇패턴):
    # 센서 칸
    def 센서(나, m):
        # 두 채널 모두 −0.02
        return m._replace(qa=(m.qa[0] - 0.02, m.qa[1]), qb=(m.qb[0] - 0.02, m.qb[1]))


# 빠른대체: 고장 때 멈추지 않고 움직이려 함
class 빠른대체(로봇패턴):
    # 순서
    순서 = 50

    # 고장처리 칸
    def 고장처리(나, 고장, s):
        # 제동 대신 이동 속도
        return None if s is None else 역기구학속도(s.환경, s.q, (0.3, -0.6))


# 나쁜관찰: 결과를 몰래 바꾸려 하고 예외를 냄 (투명이라 막혀야)
class 나쁜관찰(로봇패턴):
    # 투명
    성질 = "투명"

    # 관찰 칸
    def 관찰(나, 기록):
        # 안전명령이면
        if isinstance(기록.결과, 안전명령):
            # 속도를 바꾸려 함
            기록.결과.속도[0] = 5.0
        # 예외
        raise RuntimeError("관찰 실패")


# 키우는결정: 배율을 2 배로 키우려 함
class 키우는결정(로봇패턴):
    # 결정 칸
    def 결정(나, s, w, 배율):
        # 최대 1
        return min(1.0, 2 * 배율)


# 실수 패턴 목록
실수들 = (가끔NaN제어, NaN제약, 치우친추정, 큰필터, 빠른대체, 나쁜관찰, 키우는결정)
# 단일 고장 종류들
단일고장 = ("nan", "값튐", "고착", "표류", "끊김", "시각역행", "중복", "재생", "힘고착", "힘튐", "비상정지")


# _ik(x, y): 끝이 (x, y) 에 오는 관절각 (팔 둘 역기구학)
def _ik(x, y):
    # 환경
    e = M.기본환경
    # cos q2
    c2 = (x * x + y * y - e.L1 ** 2 - e.L2 ** 2) / (2 * e.L1 * e.L2)
    # q2
    q2 = math.acos(max(-1.0, min(1.0, c2)))
    # (q1, q2)
    return (math.atan2(y, x) - math.atan2(e.L2 * math.sin(q2), e.L1 + e.L2 * math.cos(q2)), q2)


# _안쪽(q, 원들): 시작 자세가 모든 경계에서 2cm 이상 안쪽인가
def _안쪽(q, 원들):
    # 환경
    e = M.기본환경
    # 끝 위치
    x, y = M.끝위치(e, q)
    # 여유
    여 = 0.02
    # 작업 공간·표면·관절·금지원 조건
    return (e.작업하한[0] + 여 < x < e.작업상한[0] - 여 and max(e.작업하한[1], e.표면높이) + 여 < y < e.작업상한[1] - 여
            and all(lo + 여 < a < hi - 여 for a, lo, hi in zip(q, e.관절하한, e.관절상한))
            and all(math.hypot(x - c.x, y - c.y) > c.반지름 + 여 for c in 원들))


# 규칙검사: 규칙 제약(끝 속도·힘) 을 참 상태로 확인
def 규칙검사(env, q, 속도, 표면):
    # 야코비
    J = M.야코비(env, q)
    # 끝 속도
    v = math.hypot(J[0][0] * 속도[0] + J[0][1] * 속도[1], J[1][0] * 속도[0] + J[1][1] * 속도[1])
    # 한 주기 뒤 자세
    새 = M.구동(env, q, 속도)
    # 끝 속도 위반
    나온 = ["규칙끝속도"] if v > 0.15 + 1e-9 else []
    # 힘 위반
    return 나온 + (["규칙힘"] if max(M.참힘(env, q, 표면), M.참힘(env, 새, 표면)) > 8.0 + 1e-9 else [])


# 한에피소드(씨앗): 무작위 설정으로 한 번
def 한에피소드(씨앗, 가정밖=False, 추적기=None):
    # 난수
    rng = random.Random(씨앗)
    # 제어기 고르기
    제어 = rng.choice((R.비례제어, R.임피던스제어))
    # 고를 수 있는 패턴들
    고를것 = [R.상보관측기, R.힘저역통과, R.영점보정만들기((rng.uniform(-1e-3, 1e-3), rng.uniform(-1e-3, 1e-3))), R.금지구역,
            R.표면근접감속, R.구역근접감속, R.접촉조심, 규칙, R.부드러운재시작, R.감속처리, R.후퇴처리, R.정지처리,
            R.블랙박스기록, R.명령기록]
    # 각각 35% 확률로 넣기
    패턴들 = [제어] + [P for P in 고를것 if rng.random() < 0.35]
    # 35% 확률로 실수 패턴 하나
    실수 = rng.choice(실수들) if rng.random() < 0.35 else None
    # NaN 제어면
    if 실수 is 가끔NaN제어:
        # 제어기를 바꿔치기
        패턴들[0] = 가끔NaN제어
    # 다른 실수면
    elif 실수 is not None:
        # 추가
        패턴들.append(실수)
    # 조합
    D = 조합(*패턴들)
    # 조합 문제면
    if D.조합문제:
        # 거부 기록
        return {"씨앗": 씨앗, "조합거부": True}
    # 금지원
    원들 = R.원들(R.금지구역.구역) if R.금지구역 in 패턴들 else ()
    # 시작 자세 찾기
    while True:
        # 무작위 끝 위치의 역기구학
        시작 = _ik(rng.uniform(0.2, 0.6), rng.uniform(-0.2, 0.35))
        # 안쪽이면
        if _안쪽(시작, R.원들(R.금지구역.구역)):
            # 그만
            break
    # 목표
    목표 = (rng.uniform(0.15, 0.62), rng.uniform(-0.33, 0.35))
    # 추적기 사용 여부
    추적기 = (rng.random() < 0.5) if 추적기 is None else 추적기
    # 가정 밖: 엔코더 공통 고착
    if 가정밖:                                          # 엔코더 공통 고착: 추적기가 있으면 단일 고장, 없으면 가정 밖
        # 시작 주기
        a = rng.randrange(20, 120)
        # 공통 고착
        고장들 = (S.고장("공통고착", a, a + rng.randrange(20, 100)),)
    # 단일 고장 모드
    else:
        # 고장 종류 (추적기가 있으면 공통고착·끝고착도)
        종류들 = 단일고장 + (("공통고착", "끝고착") if 추적기 else ())
        # 0~2 개 무작위 고장
        고장들 = tuple(S.고장(종류, a, a + rng.randrange(1, 60)) for 종류, a in
                    ((rng.choice(종류들), rng.randrange(5, 200)) for _ in range(rng.randrange(0, 3))))
        # 같은 종류 중복 제거
        고장들 = tuple(g for i, g in enumerate(고장들) if all(g.종류 != h.종류 for h in 고장들[:i]))
    # 판정기
    d = D()
    # 시뮬레이터에 연결
    단계기 = S.틀단계(d)
    # 에피소드 실행
    r = S.에피소드(단계기, 목표=목표, 주기수=주기수, 고장들=고장들, 씨앗=씨앗, 구역원들=원들, 편향=rng.random() < 0.5,
                 시작=시작, 추가검사=규칙검사 if 규칙 in 패턴들 else None, 추적기=추적기)
    # 결과 타입이 틀린 수
    타입오류 = sum(1 for x in 단계기.결과들 if not (isinstance(x, (안전명령, 틀.판정예외))))
    # 결과
    return {"씨앗": 씨앗, "조합거부": False, "추적기": 추적기, "위반": r["위반"], "예외": r["예외"], "타입오류": 타입오류,
            "실수": 실수.__name__ if 실수 else None, "고장": [g.종류 for g in 고장들], "주기": len(단계기.결과들),
            "정지": sum(1 for x in 단계기.결과들 if not isinstance(x, 안전명령)), "관찰실패": len(d.관찰실패)}


# _가정밖: 추적기 없는 공통 고착
def _가정밖(씨앗):
    return 한에피소드(씨앗, 가정밖=True, 추적기=False)


# _추적공통: 추적기 있는 공통 고착 (단일 고장 가정 안)
def _추적공통(씨앗):
    return 한에피소드(씨앗, 가정밖=True, 추적기=True)


# main
def main():
    # 시작 시각
    t = time.perf_counter()
    # 프로세스 2 개
    with ProcessPoolExecutor(2) as 풀:
        # 단일 고장 1000 개
        안 = list(풀.map(한에피소드, range(에피소드수), chunksize=25))
        # 추적기 없는 공통 고착 200 개
        밖 = list(풀.map(_가정밖, range(10_000, 10_200), chunksize=25))
        # 추적기 있는 공통 고착 200 개
        추공 = list(풀.map(_추적공통, range(10_000, 10_200), chunksize=25))
    # 걸린 시간
    초 = time.perf_counter() - t
    # 조합거부 아닌 것
    돈 = [r for r in 안 if not r["조합거부"]]
    # 추적공통 중 조합거부 아닌 것
    추공돈 = [r for r in 추공 if not r["조합거부"]]
    # 위반·예외·타입 오류가 있는 에피소드
    위반 = [r for r in 돈 + 추공돈 if r["위반"] or r["예외"] or r["타입오류"]]
    # 총 주기
    주기 = sum(r["주기"] for r in 돈)
    # 실수 패턴별 수
    실수별 = {}
    for r in 돈:
        실수별[r["실수"] or "없음"] = 실수별.get(r["실수"] or "없음", 0) + 1
    # 고장별 수
    고장별 = {}
    for r in 돈:
        for g in r["고장"]:
            고장별[g] = 고장별.get(g, 0) + 1
    # 가정 밖 결과
    밖돈 = [r for r in 밖 if not r["조합거부"]]
    # 가정 밖 위반 (보고만)
    밖위반 = [r for r in 밖돈 if r["위반"]]
    # 위반 종류별
    밖종류 = {}
    for r in 밖위반:
        for k in r["위반"]:
            밖종류[k] = 밖종류.get(k, 0) + 1
    # 요약
    요약 = {"에피소드": len(돈), "조합거부(무작위 조합이 규칙을 어김)": len(안) - len(돈), "주기": 주기, "위반에피소드": len(위반),
          "실수패턴별": 실수별, "고장별": 고장별, "멈춘주기": sum(r["정지"] for r in 돈),
          "관찰실패(격리)": sum(r["관찰실패"] for r in 돈), "초": round(초, 1),
          "가정밖_공통고착(추적기 없음)": {"에피소드": len(밖돈), "위반에피소드": len(밖위반), "위반종류": 밖종류},
          "추적기_공통고착": {"에피소드": len(추공돈), "위반에피소드": sum(1 for r in 추공돈 if r["위반"])},
          "추적기사용에피소드": sum(1 for r in 돈 if r["추적기"])}
    # 위반 예시
    for r in 위반[:5]:
        print("  위반:", r)
    # DB 저장
    거부 = 저장소.기록("로봇퍼징", [("요약", 요약)] + [(f"위반.{r['씨앗']}", r) for r in 위반[:50]])
    # 출력
    print(f"에피소드 {len(돈)} + 추적기·공통고착 {len(추공돈)} (주기 {주기}, 실수 패턴 {len(돈) - 실수별.get('없음', 0)}, "
          f"고장 {sum(고장별.values())}) → 위반 {len(위반)} / 추적기 없는 공통 고착(가정 밖) {len(밖돈)} 중 위반 {len(밖위반)} "
          f"{밖종류} / {초:.1f}초")
    # 위반 0 이면 성공 (가정 밖 위반은 기준 아님)
    return not 위반 and not 거부


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
