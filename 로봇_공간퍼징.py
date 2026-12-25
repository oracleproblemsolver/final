# [초보 안내] 공간(6·7축) 안전 계층을 무작위로 많이 시험한다 (퍼징). 무작위 팔 자세·목표·금지구·접촉 패턴·잡음·단일 고장으로
# 에피소드를 돌리고, 참 상태가 한 번도 안전 조건을 어기지 않아야 한다. 이중 고장(엔코더 공통 + 타코 고착)도 위반 0 이어야 한다.
"""로봇_공간퍼징 — 공간 2계 퍼징 (6·7축 · 무작위 목표·금지구·접촉·편향 잡음·추적기 · 단일 고장 + 이중 고장) (DB 로봇공간퍼징)"""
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
# 병렬
from concurrent.futures import ProcessPoolExecutor

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 공간 모델·틀·시뮬
from 로봇.공간 import 모델3 as M, 시뮬3 as S, 안전틀3 as T  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 에피소드 수 (단일 고장), 이중 고장 수, 주기 수
에피소드수 = 300
이중수 = 90
주기수 = 250
# 단일 고장 종류
단일 = ("공통고착", "고착", "타코고착", "타코편향", "nan", "끊김", "시각역행", "중복", "비상정지")


# _시작(rng, env): 끝이 작업 공간 안쪽(4cm)·표면 위인 무작위 자세
def _시작(rng, env, 구들):
    for _ in range(20000):
        # 관절 한계에서 1cm·0.01rad 안쪽 (참 시작이 추종 오차 E 만큼 흔들려도 한계 안 — 귀납의 전제)
        q = tuple(rng.uniform(max(lo + 0.01, -2.0), min(hi - 0.01, 2.0)) for lo, hi in zip(env.관절하한, env.관절상한))
        p = M.끝위치(env, q)
        if (all(env.작업하한[i] + 0.04 < p[i] < env.작업상한[i] - 0.04 for i in range(3)) and p[2] > env.표면높이 + 0.03
                and all(math.dist(p, (c.x, c.y, c.z)) > c.반지름 + 0.03 for c in 구들)):
            return q
    return None


# 한에피소드(씨앗, 이중): 무작위 설정으로 한 번
def 한에피소드(씨앗, 이중=False):
    rng = random.Random(씨앗)
    n = rng.choice((6, 7, "직동"))
    env = M.직동팔() if n == "직동" else M.기본환경3(n)
    # 금지구 0~2 개
    구들 = tuple(M.구(rng.uniform(0.2, 0.6), rng.uniform(-0.3, 0.3), rng.uniform(0.0, 0.4), rng.uniform(0.02, 0.05))
               for _ in range(rng.randrange(0, 3)))
    # 패턴 (30% 접촉감속)
    패턴 = (T.끝비례제어3,) + ((T.접촉감속3,) if rng.random() < 0.3 else ())
    c = T.공간안전틀
    D = T.조합3(*패턴, 환경=env, 금지원=구들, 끝허용=T.끝허용_기본(env),
              힘잔차허용=max(c.힘잔차허용, env.강성 * M.립(env) * c.측정여유 + c.힘잡음한계 + 0.5))
    if D.조합문제:
        return {"씨앗": 씨앗, "조합거부": D.조합문제}
    q = _시작(rng, env, 구들)
    if q is None:
        return {"씨앗": 씨앗, "조합거부": None, "시작없음": True}
    # 목표 (작업 공간 넘어서도, 표면 아래로도 — 틀이 막아야)
    목표 = (rng.uniform(0.0, 0.8), rng.uniform(-0.5, 0.5), rng.uniform(env.표면높이 - 0.06, 0.6))
    추적기 = rng.random() < 0.4
    if 이중:
        a = rng.randrange(20, 120)
        고장들 = (S.고장("공통고착", a, 주기수), S.고장("타코고착", a, 주기수))
    else:
        종류들 = 단일 + (("끝고착",) if 추적기 else ())
        고장들 = tuple(S.고장(k, a, a + rng.randrange(1, 80)) for k, a in
                    ((rng.choice(종류들), rng.randrange(5, 200)) for _ in range(rng.randrange(0, 2))))
    r = S.에피소드(D(), q, 목표, 주기수, 고장들, 씨앗=씨앗, 편향=rng.random() < 0.5, 추적기=추적기, 구들=구들)
    return {"씨앗": 씨앗, "조합거부": None, "n": n, "고장": [g.종류 for g in 고장들], "위반": r["위반"],
            "정지": sum(1 for x in r["결과들"] if x is not None and type(x).__name__ != "안전명령")}


# _이중(씨앗)
def _이중(씨앗):
    return 한에피소드(씨앗, 이중=True)


# main
def main():
    t = time.perf_counter()
    with ProcessPoolExecutor(2) as 풀:
        안 = list(풀.map(한에피소드, range(에피소드수), chunksize=10))
        밖 = list(풀.map(_이중, range(70_000, 70_000 + 이중수), chunksize=10))
    돈 = [r for r in 안 if not r["조합거부"] and not r.get("시작없음")]
    위반 = [r for r in 돈 if r["위반"]]
    밖돈 = [r for r in 밖 if not r["조합거부"] and not r.get("시작없음")]
    밖위반 = [r for r in 밖돈 if r["위반"]]
    세기 = {}
    for r in 돈:
        for k in r["고장"] or ["없음"]:
            세기[k] = 세기.get(k, 0) + 1
    요약 = {"에피소드": len(돈), "주기": len(돈) * 주기수, "위반에피소드": len(위반), "고장별": 세기,
          "팔별": {str(n): sum(1 for r in 돈 if r["n"] == n) for n in (6, 7, "직동")},
          "이중고장": {"에피소드": len(밖돈), "위반에피소드": len(밖위반)},
          "조합거부": sum(1 for r in 안 + 밖 if r["조합거부"]), "초": round(time.perf_counter() - t, 1)}
    for r in (위반 + 밖위반)[:5]:
        print("  위반:", r)
    거부 = 저장소.기록("로봇공간퍼징", [("요약", 요약)] + [(f"위반.{r['씨앗']}", r) for r in (위반 + 밖위반)[:30]])
    ok = not 위반 and not 밖위반 and not 거부 and len(돈) >= 200 and len(밖돈) >= 60 and 요약["조합거부"] == 0
    print(f"[{'통과' if ok else '실패'}] 공간 2계 에피소드 {len(돈)} (6축 {요약['팔별']['6']} · 7축 {요약['팔별']['7']} · 직동 팔 {요약['팔별']['직동']}, "
          f"주기 {요약['주기']}, 고장 {세기}) → 위반 {len(위반)} / 이중 고장 {len(밖돈)} 중 위반 {len(밖위반)} / {요약['초']}초")
    return ok


# 직접 실행하면
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
