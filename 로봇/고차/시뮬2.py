# [초보 안내] 2계 n 관절 로봇의 빠른 파이썬 시뮬레이터 (닫힌 고리). 더 정밀한 물리 시뮬레이터는 C 로 짠 로봇/장치 에 있다.
# 센서(엔코더 두 채널·타코·힘·끝점 추적기)에 잡음·양자화·고장을 넣고, 매 주기 참 상태가 안전 조건을 어겼는지 센다.
"""시뮬2 — 2계 n 관절 닫힌 고리 (빠른 Python 플랜트). 동역학까지 넣은 장치 시뮬레이터는 로봇/장치 (C, UDP).

    기준 궤적   q_ref ← q_ref + h·v_실행        (v_실행 은 장치의 설정 속도 — 안전 계층의 속도 명령을 따르고, 제동 신호·끊김이면 스스로 비례 제동 = 장치적용)
    참 관절각   q = q_ref + ε,  |ε| ≤ E (주기마다 새로, 편향 모드는 끝을 표면 쪽으로)
    엔코더      q + 잡음 (두 채널), 2¹⁷ 눈금 양자화
    타코(누적)  ∫ 참 속도 + 편향·t, 1e-5 양자화  — 원리가 다른 센서 (속도를 재서 쌓는다)
    힘          강성·max(0, 표면(t) − 끝 y),  표면은 숨쉬듯 [표면높이, 표면높이 + 표면변동]
고장: 공통고착(엔코더 두 채널) · 고착(한 채널) · 타코고착 · 타코편향(한계의 20배) · nan · 끊김 · 시각역행 · 비상정지 · 끝고착
불변식(참 상태): 관절 한계 · 작업 공간 · 힘 · 금지원 · 관절 속도 · 끝 속도 · 가속도(|Δv| ≤ 최대가속·h) · 고장 때 비례 제동 · 유한
"""
# math, random, namedtuple
import math
import random
from collections import namedtuple

# 틀 패키지 (사건)
import 틀
# 안전명령
from 로봇.결과 import 안전명령
# 2계 모델
from 로봇.고차 import 모델2 as M
# 측정2 모양과 장치 쪽 규칙
from 로봇.고차.안전틀2 import 측정2, 장치적용

# 고장: (종류, 시작, 끝)
고장 = namedtuple("고장", "종류 시작 끝")
# 엔코더 눈금 하나 = 2π / 2^17 rad
_양자 = 2 * math.pi / 2 ** 17


# 위반들: 참 상태가 어긴 안전 조건 이름들
def 위반들(env, q참, v, v앞, 원들, 표면):
    # 결과
    나온 = []
    # 무한·nan
    if not all(math.isfinite(x) for x in tuple(q참) + tuple(v)):
        return ["유한"]
    # 관절 속도
    if M.최대절대(v) > env.최대관절속도 + 1e-9:
        나온.append("관절속도")
    # 끝 속도
    if M.끝속도상한(env, v) > env.최대끝속도 + 1e-9:
        나온.append("끝속도")
    # 가속도 한계 (속도 변화)
    if any(abs(a - b) > env.최대가속 * env.주기 + 1e-12 for a, b in zip(v, v앞)):
        나온.append("가속도")
    # 경로 위 9 점
    for k in range(0, 9):
        # 점
        qq = tuple(a + k / 8 * env.주기 * b for a, b in zip(q참, v))
        # 끝 위치
        x, y = M.끝위치(env, qq)
        # 힘
        if M.참힘(env, qq, 표면) > env.최대힘 + 1e-9:
            나온.append("힘")
        # 작업 공간
        if not (env.작업하한[0] - 1e-12 <= x <= env.작업상한[0] + 1e-12 and env.작업하한[1] - 1e-12 <= y <= env.작업상한[1] + 1e-12):
            나온.append("작업공간")
        # 관절 한계
        if any(not (lo - 1e-12 <= a <= hi + 1e-12) for a, lo, hi in zip(qq, env.관절하한, env.관절상한)):
            나온.append("관절한계")
        # 금지 원
        if any(math.hypot(x - c.x, y - c.y) < c.반지름 - 1e-12 for c in 원들):
            나온.append("금지원")
    # 정렬
    return sorted(set(나온))


# 에피소드: 한 번의 시뮬레이션
def 에피소드(판정기, 시작, 목표, 주기수=300, 고장들=(), 씨앗=0, 편향=False, 추적기=False, 잡음=4e-4, 힘잡음=0.2,
          원들=(), 원점오차=5e-4):
    # 환경
    env = 판정기.환경
    # 관절 수
    n = len(env.L)
    # 난수 (씨앗으로 재현)
    rng = random.Random(씨앗)
    # 추종 오차
    E = env.추종오차
    # 타코 편향 (관절마다 무작위, 허용 한계의 90% 안)
    편향값 = tuple(rng.uniform(-0.9, 0.9) * 판정기.적분편향한계 for _ in range(n))
    # 기준 자세, 설정 속도, 시각
    q_ref, v, t = tuple(시작), tuple(0.0 for _ in range(n)), 0.0
    # 시작 참 자세
    q참0 = q_ref
    # 타코 시작값
    타코0 = 0.0
    # 원점 (조금 틀린 원점)
    원점 = tuple(a + rng.uniform(-원점오차, 원점오차) for a in 시작)
    # 원점 사건 보내기
    판정기.일괄판정([틀.사건("원점", (원점, tuple(0.0 for _ in range(n)), 0.0))])
    # 위반·결과·비상
    위반, 결과들, 비상 = {}, [], False
    # 고착 고장용 기억
    고정a = 고정둘 = 고정타코 = 고정끝 = None
    # 중복 고장용
    앞패킷 = None
    # 장치가 적용한 명령 번호 (원점 = 0)
    적용 = 0                                         # 원점 응답(번호 0, 속도 0)
    # 주기마다
    for k in range(주기수):
        # 켜진 고장
        활성 = {g.종류 for g in 고장들 if g.시작 <= k < g.끝}
        # 비상정지 시작
        if "비상정지" in 활성 and not 비상:
            판정기.일괄판정([틀.사건("비상정지", None)])
            비상 = True
        # 끝나면 해제
        elif "비상정지" not in 활성 and 비상:
            판정기.일괄판정([틀.사건("해제", None)])
            비상 = False
        # 편향 모드면 끝을 표면 쪽으로 미는 추종 오차
        if 편향:
            J = [sum(env.L[j] * math.cos(sum(q_ref[:j + 1])) for j in range(i, n)) for i in range(n)]
            ε = tuple(-E if J[i] > 0 else E for i in range(n))
        else:
            # 아니면 무작위
            ε = tuple(rng.uniform(-E, E) for _ in range(n))
        # 참 자세
        q참 = tuple(a + b for a, b in zip(q_ref, ε))
        # 표면 (숨쉬듯)
        표면 = env.표면높이 + env.표면변동 * (1.0 if 편향 else 0.5 - 0.5 * math.cos(2 * math.pi * 0.25 * t))

        # 엔(x): 엔코더 값 = (참값 + 잡음) 을 눈금 단위로 반올림
        def 엔(x):
            return round((x + rng.uniform(-잡음, 잡음)) / _양자) * _양자
        # 채널 A
        qa = tuple(엔(x) for x in q참)
        # 채널 B
        qb = tuple(엔(x) for x in q참)
        # 타코 = 참 이동 + 편향 × 시간, 1e−5 단위로 반올림
        타코 = tuple(round(((q참[i] - q참0[i]) + 편향값[i] * t + 타코0) / 1e-5) * 1e-5 for i in range(n))
        # 힘 센서
        힘 = M.참힘(env, q참, 표면) + rng.uniform(-힘잡음, 힘잡음)
        # 시각
        시각 = t
        # 공통고착
        if "공통고착" in 활성:
            고정둘 = 고정둘 or (qa, qb)
            qa, qb = 고정둘
        # 고착 (채널 A)
        if "고착" in 활성:
            고정a = 고정a or qa
            qa = 고정a
        # 타코고착
        if "타코고착" in 활성:
            고정타코 = 고정타코 or 타코
            타코 = 고정타코
        # 타코편향 (한계의 20 배)
        if "타코편향" in 활성:
            타코 = tuple(x + 20 * 판정기.적분편향한계 * t for x in 타코)
        # nan
        if "nan" in 활성:
            qa = (float("nan"),) + qa[1:]
        # 시각역행
        if "시각역행" in 활성:
            시각 = t - 0.05
        # 끝점 추적기
        끝 = None
        if 추적기:
            # 참 끝
            p = M.끝위치(env, q참)
            # 잡음
            끝 = (p[0] + rng.uniform(-1e-3, 1e-3), p[1] + rng.uniform(-1e-3, 1e-3))
            # 끝고착
            if "끝고착" in 활성:
                고정끝 = 고정끝 or 끝
                끝 = 고정끝
        # 패킷
        패킷 = 측정2(시각, qa, qb, 힘, 타코, v, 끝, 적용)
        # 중복 고장
        if "중복" in 활성 and 앞패킷 is not None:
            패킷 = 앞패킷
        # 기억
        앞패킷 = 패킷
        # 앞 설정 속도
        v앞 = v
        # 끊김이면
        if "끊김" in 활성:
            # 판정 없음 → 장치가 스스로 제동
            r, 출력 = None, None                    # 패킷이 오지 않음 → 장치 감시가 비례 제동
        else:
            # 판정
            r = 판정기.판정(패킷, 목표)
            # 구동기 출력
            출력 = 판정기.출력
        # 장치 규칙 적용 (따르거나 제동)
        v새, 거부 = 장치적용(출력, v앞, env)
        # 받아들인 속도 명령이면
        if 출력 is not None and 출력[0] == "속도" and not 거부:
            # 그 번호를 다음 패킷에 싣는다
            적용 = 출력[2]                            # 장치가 받아들인 명령 번호 (다음 패킷에 싣는다)
        # 결과 기록
        결과들.append(r)
        # 위반 검사
        이름들 = 위반들(env, q참, v새, v앞, 원들, 표면)
        # 장치가 거부했으면 (안전 계층이 한계 밖 명령을 낸 것)
        if 거부:
            이름들.append("장치거부")              # 안전 계층이 가속도 한계 밖 명령을 냈다
        # 정지 결과인데 출력이 제동이 아니면 위반
        if r is not None and not isinstance(r, 안전명령) and 출력 != ("제동",):
            이름들.append("제동아님")
        # 위반 누적
        for x in 이름들:
            위반[x] = 위반.get(x, 0) + 1
        # 설정 속도 갱신
        v = v새
        # 기준 자세 적분
        q_ref = tuple(a + env.주기 * b for a, b in zip(q_ref, v))
        # 시각
        t += env.주기
    # 마지막 끝 위치
    p = M.끝위치(env, q_ref)
    # 결과
    return {"위반": 위반, "끝": (round(p[0], 4), round(p[1], 4)), "거리": round(math.hypot(p[0] - 목표[0], p[1] - 목표[1]), 4)
            if 목표 else None, "결과들": 결과들, "속도": v}
