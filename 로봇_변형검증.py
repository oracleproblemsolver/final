# [초보 안내] 기본 팔 하나만이 아니라 무작위로 만든 팔·환경 설정 12 개에서도 안전 계층이 통하는지 확인한다.
# 순서: (1) 감당 못 하는 설정을 관계식이 거부하는가, (2) 퍼징, (3) 구간 검증, (4) 장치 자체 검사·특성, (5) HIL.
"""로봇_변형검증 — 기본 팔 하나가 아니라 무작위로 만든 여러 팔·환경 설정에서 같은 검증을 다시 (DB 로봇변형검증)

설정(팔 길이·관절 한계·작업 공간·표면·강성·힘·속도·가속도·주기·추종오차)을 씨앗마다 무작위로 만들고,
안전 계층 설정은 설정에 맞춰 관계식에서 계산한다 (끝허용·힘잔차허용·누적잔차한계·주기예산 — 사람이 맞추지 않음).
  1. 조합: 관계식 검사가 설정을 받아들이는가 (거부 0)
  2. 퍼징: 단일 고장 + 이중 고장(엔코더 공통 고착 + 타코 고착) 에피소드 — 참 상태 위반 0
  3. 구간 검증: 인증된 결정의 참 경로를 유리수 구간으로 — 반례 0 (로봇_구간검증 과 같은 판정)
  4. 장치: 동역학 자체 검사(에너지·RK4·질량 행렬·야코비안) + 장치 특성(설정 ≥ 잰 값)
     추종오차 E 는 무작위로 고르지 않고 장치 시험대에서 잰 값 × 1.3 으로 정한다 (실제 장비에서 할 절차와 같은 순서) —
     장치 특성 검사는 그 뒤 다른 씨앗의 시험대 주행으로 E 가 잰 값을 덮는지 다시 확인한다
  5. HIL: Rust 감시기 ↔ C 장치, 정상과 이중 고장 — 장치 위반 0
"""
# math
import math
# os
import os
# random
import random
# subprocess
import subprocess
# sys
import sys
# time
import time
# ProcessPoolExecutor
from concurrent.futures import ProcessPoolExecutor

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 장치 도우미
from 로봇 import 장치 as D  # noqa: E402
# 2계 모델
from 로봇.고차 import 모델2 as M  # noqa: E402
# 2계 시뮬레이터
from 로봇.고차 import 시뮬2 as S  # noqa: E402
# 2계 안전틀
from 로봇.고차 import 안전틀2 as T  # noqa: E402
# 환경 배열
from 로봇.커널.커널2 import 환경배열  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# 감시기 경로
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")
# 설정 수
설정수 = 12
# 추종 오차가 이보다 크면 장치가 감당 못 하는 설정
장치부적합 = 0.01          # 잰 추종오차가 이보다 크면 장치가 이 설정을 감당하지 못함 (관계식이 거부해야 함)
# 실제로 쓸 설정 번호들 (main 에서 걸러냄)
쓸설정 = list(range(설정수))


# 설정별로 잰 추종 오차 (한 번만 재기)
_측정 = {}


# 변형환경(씨앗): 무작위 설정을 만들고, 시험대로 잰 추종 오차 × 1.3 을 E 로 정한다
def 변형환경(씨앗):
    """무작위 설정 → 장치 시험대로 추종오차를 재고 E = max(0.0005, 1.3 × 잰 값) 으로 둔다 (사람이 아니라 측정이 정함)"""
    # 원래 무작위 설정
    env = _변형환경_원(씨앗)
    # 아직 안 쟀으면
    if 씨앗 not in _측정:
        # 장치 특성 모듈
        import 로봇_장치특성 as 특
        # 시작 자세
        q0 = _시작(random.Random(씨앗), env)
        # 시험대 주행
        요, 기록, _, _, _ = 특.시험대(env, q0, 씨앗, 주기수=1500)
        # 기록 지우기
        os.unlink(기록)
        # 잰 값 저장
        _측정[씨앗] = 요["추종오차최대"]
    # E 를 넣은 환경
    return env._replace(추종오차=round(max(0.0005, 1.3 * _측정[씨앗]), 6))


# _변형환경_원(씨앗): 팔 길이·한계·작업 공간 등을 무작위로 정한 환경
def _변형환경_원(씨앗):
    # 난수
    rng = random.Random(씨앗)
    # 관절 수 2~5
    n = (2, 3, 4, 5)[씨앗 % 4]
    # 팔 길이 합이 적당할 때까지
    while True:
        # 길이들
        L = tuple(rng.uniform(0.12, 0.40) for _ in range(n))
        # 합이 0.55~0.95 면
        if 0.55 <= sum(L) <= 0.95:
            # 그만
            break
    # 최대 가속도
    amax = rng.uniform(4.0, 12.0)
    # 환경
    return M.환경2(주기=rng.choice((0.005, 0.01, 0.02)), L=L, 표면높이=rng.uniform(-0.32, -0.15), 강성=rng.uniform(200.0, 1500.0),
                  최대힘=rng.uniform(5.0, 20.0), 최대관절속도=rng.uniform(0.6, 2.0), 최대끝속도=rng.uniform(0.15, 0.6),
                  관절하한=tuple(rng.uniform(-2.6, -1.2) for _ in range(n)), 관절상한=tuple(rng.uniform(1.2, 2.6) for _ in range(n)),
                  작업하한=(rng.uniform(0.0, 0.12), rng.uniform(-0.5, -0.36)), 작업상한=(rng.uniform(0.55, 0.85), rng.uniform(0.3, 0.6)),
                  추종오차=rng.uniform(0.0005, 0.001), 표면변동=rng.uniform(0.0, 0.008), 최대가속=amax, 제동가속=rng.uniform(2.0, amax))


# 설정(env): 환경에 맞게 관계식으로 계산한 안전 계층 설정
def 설정(env):
    """관계식에서 계산한 안전 계층 설정"""
    # 기본값
    c = T.가속안전틀
    # 립시츠 상수
    립 = M.립(env)
    # 끝 허용·힘 잔차·누적 잔차·주기 예산
    return {"끝허용": max(0.004, 립 * (c.채널허용 / 2 + c.잡음한계) + c.끝잡음한계 + 1e-4),
            "힘잔차허용": max(c.힘잔차허용, env.강성 * 립 * c.측정여유 + c.힘잡음한계 + 0.1),
            "누적잔차한계": max(c.누적잔차한계, 1.2 * (2 * c.잡음한계 + 2 * env.추종오차) / (1 - c.누적감쇠)),
            "주기예산": min(c.주기예산, env.주기)}


# 조합(env, ...): 그 환경과 설정으로 판정기 클래스 만들기
def 조합(env, *패턴, **더):
    return T.조합(*(패턴 or (T.끝비례제어,)), 환경=env, **설정(env), **더)


# _시작: 안전한 시작 자세 찾기 (없으면 None)
def _시작(rng, env, 원들=()):
    # 최대 2 만 번
    for _ in range(20000):
        # 무작위 자세
        q = tuple(rng.uniform(lo * 0.7, hi * 0.7) for lo, hi in zip(env.관절하한, env.관절상한))
        # 끝 위치
        x, y = M.끝위치(env, q)
        # 충분히 안쪽이면
        if (env.작업하한[0] + 0.04 < x < env.작업상한[0] - 0.04 and max(env.작업하한[1], env.표면높이 + env.표면변동) + 0.04 < y
                < env.작업상한[1] - 0.04 and all(math.hypot(x - c.x, y - c.y) > c.반지름 + 0.03 for c in 원들)):
            # 그 자세
            return q
    # 못 찾음
    return None


# 단일 고장 종류
단일 = ("공통고착", "고착", "타코고착", "타코편향", "nan", "끊김", "시각역행", "중복", "비상정지")


# 에피소드(인자): 설정 하나에서 에피소드 한 번 (이중 = 이중 고장)
def 에피소드(인자):
    # 풀기
    설정씨앗, 씨앗, 이중 = 인자
    # 환경
    env = 변형환경(설정씨앗)
    # 난수
    rng = random.Random(씨앗)
    # 금지원 하나 (반반)
    원들 = (M.원(rng.uniform(env.작업하한[0] + 0.1, env.작업상한[0] - 0.1), rng.uniform(-0.2, 0.2), 0.03),) if rng.random() < 0.5 else ()
    # 판정기 클래스
    D_ = 조합(env, T.끝비례제어, *((T.접촉감속2,) if rng.random() < 0.3 else ()), 금지원=원들)
    # 조합 문제면
    if D_.조합문제:
        # 거부 기록
        return {"거부": D_.조합문제}
    # 시작 자세
    q = _시작(rng, env, 원들)
    # 없으면
    if q is None:
        # 기록
        return {"시작없음": True}
    # 목표
    목표 = (rng.uniform(env.작업하한[0], env.작업상한[0]), rng.uniform(env.표면높이 - 0.02, env.작업상한[1]))
    # 주기 수
    주기수 = 250
    # 이중 고장이면
    if 이중:
        # 시작
        a = rng.randrange(20, 120)
        # 엔코더 공통 고착 + 타코 고착
        고장들 = (S.고장("공통고착", a, 주기수), S.고장("타코고착", a, 주기수))
    # 단일이면
    else:
        # 0~1 개
        고장들 = tuple(S.고장(rng.choice(단일), a, a + rng.randrange(1, 60)) for a in [rng.randrange(5, 200)] if rng.random() < 0.7)
    # 실행
    r = S.에피소드(D_(), q, 목표, 주기수, 고장들, 씨앗=씨앗, 편향=rng.random() < 0.5, 원들=원들)
    # 결과
    return {"위반": r["위반"], "설정": 설정씨앗}


# 퍼징(): 설정마다 48 에피소드 (4 번째마다 이중 고장)
def 퍼징():
    # 작업 목록
    일 = [(s, 1000 * s + k, k % 4 == 3) for s in 쓸설정 for k in range(48)]
    # 병렬
    with ProcessPoolExecutor(2) as 풀:
        # 실행
        결과 = list(풀.map(에피소드, 일, chunksize=10))
    # 거부된 것
    거부 = [r for r in 결과 if "거부" in r]
    # 시작 못 찾은 것
    없음 = [r for r in 결과 if "시작없음" in r]
    # 실행된 것
    돈 = [(i, r) for i, r in zip(일, 결과) if "위반" in r]
    # 위반
    위반 = [(i, r) for i, r in 돈 if r["위반"]]
    # 이중 고장 수
    이중돈 = sum(1 for i, _ in 돈 if i[2])
    # 결과 (400 개 이상 돌고 위반 0)
    return {"에피소드": len(돈), "이중고장": 이중돈, "위반": len(위반), "위반예": [(i, r["위반"]) for i, r in 위반[:5]],
            "조합거부": len(거부), "거부예": [r["거부"] for r in 거부[:2]], "시작없음": len(없음),
            "통과": not 위반 and not 거부 and len(돈) >= 400}


# 구간(): 인증된 결정의 참 경로를 유리수 구간으로 검증 — 반례 0
def 구간():
    # 구간 검증 모듈
    import 로봇_구간검증 as G
    # 난수
    rng = random.Random(77)
    # 세기
    세기 = {"증명": 0, "미결": 0, "반례": 0, "인증아님": 0, "제동만": 0}
    # 설정마다 60 개
    for i in range(설정수 * 60):
        # 환경
        env = 변형환경(쓸설정[i % len(쓸설정)])
        # 관절 수
        n = len(env.L)
        # 시작 자세
        q = _시작(rng, env)
        # 없으면
        if q is None:
            # 건너뜀
            continue
        # 끝 위치
        x, y = M.끝위치(env, q)
        # 금지원 없음
        원들 = ()
        # 홀수면
        if i % 2:
            # 반지름
            반 = rng.uniform(0.01, 0.04)
            # 방향
            각 = rng.uniform(0, 6.283)
            # 끝 근처 금지원
            원들 = (M.원(x + (반 + rng.uniform(0.004, 0.03)) * math.cos(각), y + (반 + rng.uniform(0.004, 0.03)) * math.sin(각), 반),)
        # 설정 속도
        v앞 = tuple(rng.uniform(-1, 1) * env.최대관절속도 * rng.random() * 0.5 for _ in range(n))
        # 명령
        명령 = tuple(rng.uniform(-3, 3) for _ in range(n))
        # 여유
        δ = rng.uniform(0.0025, 0.006)
        # 결정
        s, v, 표, 인증 = M.결정(env, q, v앞, 명령, δ, 원들)
        # 인증 아니면
        if not 인증:
            # 세고
            세기["인증아님"] += 1
            # 건너뜀
            continue
        # 제동만이면
        if s == 0.0:
            # 세고
            세기["제동만"] += 1
            # 건너뜀
            continue
        # 구간 판정
        p, _, _ = G.경로판정(env, q, v, δ, 원들)
        # 미결이면
        if p == 0:
            # 더 깊게
            p, _, _ = G.경로판정(env, q, v, δ, 원들, 깊이=16)
        # 세기
        세기[{1: "증명", 0: "미결", -1: "반례"}[p]] += 1
    # 반례 0, 증명 200 이상이면 통과
    return {**세기, "통과": 세기["반례"] == 0 and 세기["증명"] >= 200}


# 장치(): 장치 자체 검사와 특성 측정
def 장치():
    # 장치 특성 모듈
    import 로봇_장치특성 as 특
    # 빌드
    exe = D.빌드()
    # 자체 검사 결과
    자체 = []
    # 설정마다
    for s in range(설정수):
        # 환경
        env = 변형환경(s)
        # 관절 수
        n = len(env.L)
        # 자체 검사 실행
        r = subprocess.run([exe, "--env", ",".join(map(repr, 환경배열(env))), "--q0", ",".join(["0.1"] * n), "--selftest",
                            "--seed", str(s)], capture_output=True, text=True, timeout=120)
        # json
        import json
        # 결과
        j = json.loads(r.stdout)
        # 기준 확인 (에너지·RK4·대칭·야코비·제동)
        자체.append(j["에너지상대변화"] < 1e-9 and 13 <= j["RK4오차비"] <= 19 and j["질량대칭"] == 0 and j["질량정부호최소"] > 0
                  and j["야코비안차"] < 1e-7 and all(tuple(o) == M.제동속도(env, tuple(v)) for v, o in zip(j["제동"][0::2], j["제동"][1::2])))
    # 장치 특성: 다른 씨앗으로 다시 재서 E 가 덮는가
    # 장치 특성: 시험대로 움직여 잰 추종오차·잡음이 설정 이하인가 (변형 설정 4 개)
    # 결과
    특성 = []
    # 기본 한계
    c = T.가속안전틀
    # 설정 4 개
    for s in 쓸설정[:4]:
        # 환경
        env = 변형환경(s)
        # 난수
        rng = random.Random(s)
        # 시작
        q0 = _시작(rng, env)
        # 시험대
        요, 기록, 원점, 힘최대, err = 특.시험대(env, q0, s + 100, 주기수=1500)
        # 기록 지우기
        os.unlink(기록)
        # 실패면
        if 요 is None:
            # 기록
            특성.append({"오류": err[-200:]})
            # 다음
            continue
        # 기록
        특성.append({"설정": s, "추종오차": 요["추종오차최대"], "E": env.추종오차, "엔코더": 요["엔코더오차최대"],
                   "힘잡음": 요["힘잡음최대"], "타코편향": 요["타코편향최대"],
                   "만족": 요["추종오차최대"] <= env.추종오차 and 요["엔코더오차최대"] <= c.잡음한계 and 요["힘잡음최대"] <= c.힘잡음한계
                   and 요["타코편향최대"] <= c.적분편향한계, "위반": sum(요["위반"].values())})
    # 결과
    return {"자체검사통과": sum(자체), "자체검사": len(자체), "특성": 특성,
            "통과": all(자체) and all(x.get("만족") for x in 특성)}       # 시험대는 안전 계층 없이 몰므로 시험대 위반은 보지 않는다


# HIL(): 변형 설정 두 개로 Rust 감시기 ↔ C 장치 시험
def HIL():
    # json
    import json
    # HIL 모듈
    import 로봇_실시간_HIL as H
    # 결과
    결과 = []
    # 설정 두 개
    for s in 쓸설정[1:3]:
        # 환경
        env = 변형환경(s)
        # 시작
        q0 = _시작(random.Random(s), env)
        # 목표
        목표 = M.끝위치(env, tuple(a * 0.6 for a in q0))
        # 설정
        설 = 설정(env)
        # 정상과 이중 고장
        for 고장 in ((), (("공통고착", 20, 600), ("타코고착", 20, 600))):
            # 열쇠
            열쇠 = os.urandom(32)
            # 포트
            장치p, 감시p = D.빈포트(), D.빈포트()
            # 요약 파일
            요약 = f"/tmp/rt_변형_{s}_{len(고장)}.json"
            # 장치 실행
            dev = subprocess.Popen(D.장치인자(env, q0, 장치p, 감시p, 열쇠, 600, s, "rt", None, 고장), stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True)
            # 뜰 시간
            time.sleep(0.05)
            # 감시기 실행
            subprocess.run([RT, "--port", str(감시p), "--device", f"127.0.0.1:{장치p}", "--key", 열쇠.hex(),
                            "--env", ",".join(map(repr, 환경배열(env))), "--q0", ",".join(map(repr, q0)),
                            "--target", f"{목표[0]},{목표[1]}", "--cycles", "600", "--out", 요약, "--tip-tol", repr(설["끝허용"]),
                            "--force-resid", repr(설["힘잔차허용"]), "--cum-limit", repr(설["누적잔차한계"])],
                           capture_output=True, text=True, timeout=120)
            # 장치 요약
            d = D.요약(dev.communicate(timeout=120)[0])
            # 감시기 요약
            m = json.loads(open(요약).read()) if os.path.exists(요약) else None
            # 장치 위반 수
            위반 = sum(d["위반"].values()) if d else -1
            # 정상이면 래치 없이, 이중 고장이면 위반만 없으면 통과
            # 이중 고장은 팔이 움직일 때만 드러난다 (멈춰 있으면 해가 없음) — 기준은 장치 위반 0, 래치는 보고
            ok = d is not None and m is not None and 위반 == 0 and (bool(고장) or (m["래치"] is None and m["마감넘김"] == 0))
            # 기록
            결과.append({"설정": s, "고장": [g[0] for g in 고장], "장치위반": 위반, "래치": m and m["래치"], "통과": ok,
                       "처리p99us": m and m["처리us"]["p99"]})
    # 결과
    return {"시험": 결과, "통과": all(x["통과"] for x in 결과)}


# main
def main():
    # 시작
    t = time.perf_counter()
    # 감시기가 없으면 빌드
    if not os.path.exists(RT):
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.join(루트, "로봇", "실시간"), timeout=600)
    # 설정들 (재면서)
    envs = [변형환경(s) for s in range(설정수)]
    # 감당 못 하는 설정
    부적합 = [s for s in range(설정수) if _측정[s] > 장치부적합]
    # 관계식이 거부한 설정
    거부 = [s for s, e in enumerate(envs) if 조합(e).조합문제]
    # 둘이 같아야
    맞음 = set(거부) == set(부적합)
    # 출력
    print(f"[{'통과' if 맞음 else '실패'}] 변형 설정 {설정수}개 (n = 2..5, 주기 5·10·20 ms, 팔 길이·한계·강성·속도 무작위): "
          f"장치 시험대에서 잰 추종오차가 {장치부적합} rad 를 넘는 설정 {부적합} (장치가 그 팔·가속을 따라가지 못함) 만 "
          f"안전 계층 관계식이 거부하고 나머지는 받아들임 — 거부 {거부}")
    # 결과
    결과 = {"조합": {"부적합": 부적합, "거부": 거부, "통과": 맞음}}
    # 전역 변수 바꾸기
    global 쓸설정
    # 거부된 설정 빼기
    쓸설정 = [s for s in range(설정수) if s not in 거부]
    # 퍼징
    결과["퍼징"] = p = 퍼징()
    # 출력
    print(f"[{'통과' if p['통과'] else '실패'}] 퍼징: 에피소드 {p['에피소드']} (이중 고장 {p['이중고장']}) · 위반 {p['위반']} {p['위반예']} · "
          f"조합 거부 {p['조합거부']} · 시작 자세 못 찾음 {p['시작없음']}")
    # 구간
    결과["구간"] = g = 구간()
    # 출력
    print(f"[{'통과' if g['통과'] else '실패'}] 구간 검증: 증명 {g['증명']} · 미결 {g['미결']} · 반례 {g['반례']} (인증 아님 {g['인증아님']})")
    # 장치
    결과["장치"] = d = 장치()
    # 출력
    print(f"[{'통과' if d['통과'] else '실패'}] 장치: 자체 검사 {d['자체검사통과']}/{d['자체검사']} · 특성 "
          + " · ".join(f"설정{x.get('설정')}: 추종 {x.get('추종오차', 0):.2e} ≤ E {x.get('E', 0):.2e} {'✓' if x.get('만족') else '✗'}" for x in d["특성"]))
    # HIL
    결과["HIL"] = h = HIL()
    # 출력
    print(f"[{'통과' if h['통과'] else '실패'}] HIL: " + " · ".join(
        f"설정{x['설정']} {x['고장'] or '정상'} 위반 {x['장치위반']} 래치 {x['래치']}" for x in h["시험"]))
    # 모두 통과?
    ok = all(v["통과"] for v in 결과.values())
    # DB 저장
    저장소.기록("로봇변형검증", [(k, v) for k, v in 결과.items()] + [("요약", {"통과": ok, "설정수": 설정수})])
    # 출력
    print(f"변형 설정 검증: {'통과' if ok else '실패'} / {time.perf_counter() - t:.0f}초")
    # 결과
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
