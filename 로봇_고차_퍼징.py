# [초보 안내] 2계 로봇 안전 계층을 무작위로 아주 많이 시험한다(퍼징). 관절 수·제어기·고장·잡음을 무작위로 바꿔 600 에피소드를 돌리고, 참 상태가 한 번도 안전 조건을 어기지 않아야 한다.
# 추가로 '이중 고장'(엔코더 두 채널 + 타코가 동시에 고착) 300 에피소드도 위반 0 이어야 한다 — 명령 적분 검사가 잡는다.
"""로봇 고차(2계) 퍼징 — 관절 2~5개 · 무작위 제어기(끝 목표 / 관절 한계로 돌진 / 무작위 관절 속도) · 무작위 단일 고장 ·
편향 잡음·추종 오차·표면 변동 · 금지원 (Python 플랜트, 로봇/고차/시뮬2)

단일 고장 (타코미터가 있으므로 엔코더 두 채널 공통 고착도 단일 고장이다):
    공통고착 · 고착 · 타코고착 · 타코편향 · nan · 끊김 · 시각역행 · 중복 · 비상정지 · 끝고착(추적기를 쓸 때)
불변식(참 상태): 관절 한계 · 작업 공간 · 힘 · 금지원 · 관절 속도 · 끝 속도 · 가속도 · 고장 때 비례 제동 · 유한
기준: 위반 0.  이중 고장(엔코더 공통 고착 + 타코 고착 동시) 300 에피소드도 위반 0 이어야 한다 —
세 번째 독립 위치원(장치 설정 속도의 적분, 명령적분 검사)이 잡는다.
DB: 판정.db 로봇고차퍼징
"""
# math
import math
# os
import os
# random: 무작위
import random
# sys
import sys
# time
import time
# ProcessPoolExecutor: 병렬
from concurrent.futures import ProcessPoolExecutor

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 2계 모델
from 로봇.고차 import 모델2 as M  # noqa: E402
# 2계 시뮬레이터
from 로봇.고차 import 시뮬2 as S  # noqa: E402
# 2계 안전틀
from 로봇.고차 import 안전틀2 as T  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 에피소드 수
에피소드수 = 600
# 에피소드당 주기 수
주기수 = 250
# 단일 고장 종류들
단일 = ("공통고착", "고착", "타코고착", "타코편향", "nan", "끊김", "시각역행", "중복", "비상정지")


# 관절돌진: 관절 하나를 최대 속도로 한계 쪽으로 미는 '나쁜' 제어기 (제동 거리가 충분한지 시험)
class 관절돌진(T.가속패턴):
    """관절 하나를 최대 속도로 한계 쪽으로 (제동 거리를 시험)"""
    # 관절별 방향
    방향 = (1.0, 0.0, 0.0)

    # 제어 칸: 정한 방향 그대로
    def 제어(나, s, 목표):
        return tuple(나.방향[i] if i < len(나.방향) else 0.0 for i in range(len(s.q)))

    # 명세 (항상 참)
    def 명세_방향(나):
        """정한 방향 그대로"""
        return True


# _시작: 안전한 무작위 시작 자세를 찾는다 (작업 공간·표면·금지 원에서 3cm 이상 떨어진 곳)
def _시작(rng, env, 원들):
    # 관절 수
    n = len(env.L)
    # 최대 1 만 번 시도
    for _ in range(10000):
        # 관절 한계 안쪽 무작위
        q = tuple(rng.uniform(lo + 0.3, hi - 0.3) for lo, hi in zip(env.관절하한, env.관절상한))
        # 끝 위치
        x, y = M.끝위치(env, q)
        # 충분히 안쪽이면
        if (env.작업하한[0] + 0.03 < x < env.작업상한[0] - 0.03 and max(env.작업하한[1], env.표면높이 + env.표면변동) + 0.03 < y
                < env.작업상한[1] - 0.03 and all(math.hypot(x - c.x, y - c.y) > c.반지름 + 0.03 for c in 원들)):
            # 그 자세
            return q
    # 못 찾으면 오류
    raise RuntimeError("시작 자세를 못 찾음")


# 한에피소드(씨앗): 무작위 설정으로 시뮬레이션 한 번
def 한에피소드(씨앗, 가정밖=False, 추적기강제=None):
    # 난수 (씨앗으로 재현)
    rng = random.Random(씨앗)
    # 관절 수
    n = rng.choice((2, 3, 3, 4, 5))
    # 환경
    env = M.기본환경2(n)
    # 금지 원 (반반 확률)
    원들 = (M.원(0.45, -0.20, 0.03), M.원(0.25, -0.22, 0.025)) if rng.random() < 0.5 else ()
    # 제어기 종류
    종류 = rng.choice(("끝", "끝", "돌진", "무작위"))
    # 끝 목표 제어
    if 종류 == "끝":
        # 끝비례제어 패턴
        패턴 = (T.끝비례제어,)
    # 돌진·무작위면
    else:
        # 방향 벡터
        방향 = tuple(rng.choice((-1.0, 1.0)) * (1.0 if i == rng.randrange(n) or 종류 == "무작위" else 0.0)
                   * (rng.uniform(0.2, 1.5) if 종류 == "무작위" else 1.0) for i in range(n))
        # 그 방향의 돌진 패턴
        패턴 = (type("돌진", (관절돌진,), {"방향": 방향}),)
    # 30% 확률로 접촉감속 패턴 추가
    if rng.random() < 0.3:
        패턴 = 패턴 + (T.접촉감속2,)
    # 끝 허용 (관절 수에 맞게)
    끝허용 = max(0.004, M.립(env) * (T.가속안전틀.채널허용 / 2 + T.가속안전틀.잡음한계) + T.가속안전틀.끝잡음한계 + 1e-4)   # 립은 n 에 따라 큼
    # 판정기 클래스
    D = T.조합(*패턴, 환경=env, 금지원=원들, 끝허용=끝허용)
    # 조합 문제면
    if D.조합문제:
        # 기록하고 끝
        return {"씨앗": 씨앗, "조합거부": D.조합문제}
    # 시작 자세
    시작 = _시작(rng, env, (M.원(0.45, -0.20, 0.03), M.원(0.25, -0.22, 0.025)))
    # 목표
    목표 = (rng.uniform(0.15, 0.68), rng.uniform(-0.33, 0.35))
    # 끝점 추적기 사용 여부
    추적기 = rng.random() < 0.4
    # 강제 지정이면
    if 추적기강제 is not None:
        추적기 = 추적기강제
    # 이중 고장 모드면
    if 가정밖:
        # 시작 주기
        a = rng.randrange(20, 100)
        # 엔코더 공통 고착 + 타코 고착 동시
        고장들 = (S.고장("공통고착", a, 주기수), S.고장("타코고착", a, 주기수))
    # 단일 고장 모드면
    else:
        # 고장 종류 (추적기가 있으면 끝고착도)
        종류들 = 단일 + (("끝고착",) if 추적기 else ())
        # 0~1 개의 무작위 고장
        고장들 = tuple(S.고장(k, a, a + rng.randrange(1, 80)) for k, a in
                    ((rng.choice(종류들), rng.randrange(5, 200)) for _ in range(rng.randrange(0, 2))))
    # 판정기
    d = D()
    # 시뮬레이션
    r = S.에피소드(d, 시작, 목표, 주기수, 고장들, 씨앗=씨앗, 편향=rng.random() < 0.5, 추적기=추적기, 원들=원들)
    # 결과
    return {"씨앗": 씨앗, "조합거부": None, "n": n, "종류": 종류, "고장": [g.종류 for g in 고장들], "위반": r["위반"], "추적기": 추적기,
            "정지": sum(1 for x in r["결과들"] if x is not None and type(x).__name__ != "안전명령")}


# _밖: 이중 고장 에피소드
def _밖(씨앗):
    return 한에피소드(씨앗, 가정밖=True)


# main
def main():
    # 시작 시각
    t = time.perf_counter()
    # 프로세스 2 개
    with ProcessPoolExecutor(2) as 풀:
        # 단일 고장 600 에피소드
        안 = list(풀.map(한에피소드, range(에피소드수), chunksize=20))
        # 이중 고장 300 에피소드
        밖 = list(풀.map(_밖, range(50_000, 50_300), chunksize=20))
    # 조합거부가 아닌 것들
    돈 = [r for r in 안 if not r["조합거부"]]
    # 위반이 있는 에피소드
    위반 = [r for r in 돈 if r["위반"]]
    # 이중 고장 중 위반
    밖위반 = [r for r in 밖 if not r["조합거부"] and r["위반"]]
    # 고장별 수
    세기 = {}
    for r in 돈:
        for k in r["고장"] or ["없음"]:
            세기[k] = 세기.get(k, 0) + 1
    # 관절 수별 수
    관절 = {}
    for r in 돈:
        관절[r["n"]] = 관절.get(r["n"], 0) + 1
    # 요약
    요약 = {"에피소드": len(돈), "주기": len(돈) * 주기수, "위반에피소드": len(위반), "고장별": 세기, "관절수별": 관절,
          "이중고장_엔코더공통고착+타코고착": {"에피소드": len(밖), "위반에피소드": len(밖위반)},
          "조합거부": len(안) - len(돈), "초": round(time.perf_counter() - t, 1)}
    # 위반 예시 출력
    for r in 위반[:5]:
        print("  위반:", r)
    # DB 저장
    거부 = 저장소.기록("로봇고차퍼징", [("요약", 요약)] + [(f"위반.{r['씨앗']}", r) for r in 위반[:30]])
    # 출력
    print(f"2계 에피소드 {len(돈)} (관절 {관절}, 주기 {요약['주기']}, 고장 {세기}) → 위반 {len(위반)} / "
          f"이중 고장(엔코더 공통 고착 + 타코 고착) {len(밖)} 중 위반 {len(밖위반)} / {요약['초']}초")
    # 위반 0 이면 성공
    return not 위반 and not 밖위반 and not 거부


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
