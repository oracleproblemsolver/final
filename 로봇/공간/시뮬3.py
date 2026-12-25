# [초보 안내] 공간 팔의 닫힌 고리 시뮬레이터 (파이썬 플랜트). 평면 시뮬2 와 같은 규칙으로 장치·센서·고장을 흉내 내고,
# 매 주기 '참 상태' 가 안전 조건(관절 한계·작업 공간·힘·금지구·속도·가속도)을 지키는지 센다.
"""시뮬3 — 2계 공간 n 관절 닫힌 고리. 규칙은 시뮬2 와 같다 (기준 궤적 · 추종 오차 · 두 채널 엔코더 · 타코 · 힘 · 고장)."""
# math
import math
# random
import random

# 틀 (사건)
import 틀
# 결과 타입
from 로봇.결과 import 안전명령
# 공간 모델
from 로봇.공간 import 모델3 as M
# 고장·측정 패킷·장치 규칙은 평면과 같다
from 로봇.고차.시뮬2 import 고장, _양자
from 로봇.고차.안전틀2 import 측정2, 장치적용


# 위반들: 참 상태가 어긴 제약 이름들 (한 주기를 8 등분해 본다)
def 위반들(env, q참, v, v앞, 구들, 표면):
    나온 = []
    # 유한
    if not all(math.isfinite(x) for x in tuple(q참) + tuple(v)):
        return ["유한"]
    # 관절 속도
    if M.최대절대(v) > env.최대관절속도 + 1e-9:
        나온.append("관절속도")
    # 끝 속도 (상한식으로)
    if M.끝속도상한(env, v) > env.최대끝속도 + 1e-9:
        나온.append("끝속도")
    # 가속도
    if any(abs(a - b) > env.최대가속 * env.주기 + 1e-12 for a, b in zip(v, v앞)):
        나온.append("가속도")
    # 주기 안의 9 점
    for k in range(0, 9):
        qq = tuple(a + k / 8 * env.주기 * b for a, b in zip(q참, v))
        p = M.끝위치(env, qq)
        # 힘
        if M.참힘(env, qq, 표면) > env.최대힘 + 1e-9:
            나온.append("힘")
        # 작업 공간 (3 좌표)
        if not all(env.작업하한[i] - 1e-12 <= p[i] <= env.작업상한[i] + 1e-12 for i in range(3)):
            나온.append("작업공간")
        # 관절 한계
        if any(not (lo - 1e-12 <= a <= hi + 1e-12) for a, lo, hi in zip(qq, env.관절하한, env.관절상한)):
            나온.append("관절한계")
        # 금지구
        if any(math.dist(p, (c.x, c.y, c.z)) < c.반지름 - 1e-12 for c in 구들):
            나온.append("금지구")
    return sorted(set(나온))


# 에피소드: 판정기와 공간 플랜트를 주기수만큼 돌린다
# _기록줄(…): 한 주기를 화면(웹 시각화)용 사전 하나로 — 숫자는 소수 다섯째 자리까지
#   가능표는 '참 자세와 실제로 낸 속도' 로 다시 계산한 값이다 (판정기가 쓴 것은 측정값 기준이라 조금 다를 수 있다)
def _기록줄(env, k, t, q참, v새, 표면, r, 출력, 활성, 이름들, 구들, 패킷=None, 목표=None):
    def 반(x):
        return round(x, 5)
    끝 = M.끝위치(env, q참)
    if r is None:
        종류, 배율, 사유 = "끊김", None, ""
    elif isinstance(r, 안전명령):
        종류, 배율, 사유 = "안전명령", 반(r.배율), ",".join(r.사유)
    else:
        종류, 배율, 사유 = type(r).__name__, None, f"{getattr(r, '항목', '')}: {getattr(r, '사유', '')}"
    try:
        표 = [bool(x) for x in M.가능표(env, q참, v새, 0.0, 구들)]
    except (ValueError, OverflowError, ZeroDivisionError):
        표 = None
    return {"k": k, "t": 반(t), "q": [반(x) for x in q참], "끝": [반(x) for x in 끝], "v": [반(x) for x in v새],
            "힘": 반(M.참힘(env, q참, 표면)), "표면": 반(표면), "결과": 종류, "배율": 배율, "사유": 사유[:160],
            "출력": 출력[0] if 출력 else None, "표": 표, "고장": sorted(활성), "위반": list(이름들),
            # 막힘: 제약정지일 때 판정기가 '명령으로는 지킬 수 없다' 고 본 제약들 (그래서 제동으로 바꿈)
            "막힘": list(getattr(r, "자료", {}).get("제약들", ())) if r is not None and not isinstance(r, 안전명령) else [],
            # 입력: 판정기가 이 주기에 실제로 받은 것 (끊김이면 None). 감사·재현용 — 측정값은 소수 여섯째 자리까지
            "입력": None if 패킷 is None else {
                "시각": round(패킷.시각, 6), "qa": [_반6(x) for x in 패킷.qa], "qb": [_반6(x) for x in 패킷.qb],
                "타코": [_반6(x) for x in 패킷.타코], "힘": _반6(패킷.힘), "끝": None if 패킷.끝 is None else [_반6(x) for x in 패킷.끝],
                "적용": 패킷.적용, "목표": None if 목표 is None else [round(x, 6) for x in 목표]}}


# _반6(x): 소수 여섯째 자리 (NaN·무한은 글자로 — JSON 에 넣을 수 있게)
def _반6(x):
    return round(x, 6) if math.isfinite(x) else str(x)


def 에피소드(판정기, 시작, 목표, 주기수=300, 고장들=(), 씨앗=0, 편향=False, 추적기=False, 잡음=4e-4, 힘잡음=0.2,
          구들=(), 원점오차=5e-4, 기록=None):
    # [초보 안내] 기록: 리스트를 넘기면 주기마다 화면용 한 줄(참 자세·끝·속도·힘·결과·가능표·고장)을 덧붙인다.
    #   판정·장치·위반 계산에는 전혀 끼어들지 않는다 (None 이면 아무것도 안 함 — 시험 결과는 그대로).
    # 환경·관절 수·난수
    env = 판정기.환경
    n = len(env.L)
    rng = random.Random(씨앗)
    E = env.추종오차
    # 타코 편향 (한계 안)
    편향값 = tuple(rng.uniform(-0.9, 0.9) * 판정기.적분편향한계 for _ in range(n))
    # 기준 궤적·속도·시각
    q_ref, v, t = tuple(시작), tuple(0.0 for _ in range(n)), 0.0
    q참0 = q_ref
    # 원점 (오차 포함) 알리기
    원점 = tuple(a + rng.uniform(-원점오차, 원점오차) for a in 시작)
    판정기.일괄판정([틀.사건("원점", (원점, tuple(0.0 for _ in range(n)), 0.0))])
    위반, 결과들, 비상 = {}, [], False
    고정a = 고정둘 = 고정타코 = 고정끝 = None
    앞패킷 = None
    적용 = 0
    for k in range(주기수):
        # 지금 걸린 고장
        활성 = {g.종류 for g in 고장들 if g.시작 <= k < g.끝}
        # 비상정지 사건
        if "비상정지" in 활성 and not 비상:
            판정기.일괄판정([틀.사건("비상정지", None)])
            비상 = True
        elif "비상정지" not in 활성 and 비상:
            판정기.일괄판정([틀.사건("해제", None)])
            비상 = False
        # 추종 오차: 편향 모드는 끝을 표면 쪽(아래)으로 밀도록
        if 편향:
            J = M.야코비(env, q_ref)
            ε = tuple(-E if J[i][2] > 0 else E for i in range(n))
        else:
            ε = tuple(rng.uniform(-E, E) for _ in range(n))
        # 참 관절각
        q참 = tuple(a + b for a, b in zip(q_ref, ε))
        # 숨쉬는 표면
        표면 = env.표면높이 + env.표면변동 * (1.0 if 편향 else 0.5 - 0.5 * math.cos(2 * math.pi * 0.25 * t))

        # 엔코더: 잡음 + 양자화
        def 엔(x):
            return round((x + rng.uniform(-잡음, 잡음)) / _양자) * _양자
        qa = tuple(엔(x) for x in q참)
        qb = tuple(엔(x) for x in q참)
        # 타코 (누적)
        타코 = tuple(round(((q참[i] - q참0[i]) + 편향값[i] * t) / 1e-5) * 1e-5 for i in range(n))
        # 힘 센서
        힘 = M.참힘(env, q참, 표면) + rng.uniform(-힘잡음, 힘잡음)
        시각 = t
        # 고장 주입
        if "공통고착" in 활성:
            고정둘 = 고정둘 or (qa, qb)
            qa, qb = 고정둘
        if "고착" in 활성:
            고정a = 고정a or qa
            qa = 고정a
        if "타코고착" in 활성:
            고정타코 = 고정타코 or 타코
            타코 = 고정타코
        if "타코편향" in 활성:
            타코 = tuple(x + 20 * 판정기.적분편향한계 * t for x in 타코)
        if "nan" in 활성:
            qa = (float("nan"),) + qa[1:]
        if "시각역행" in 활성:
            시각 = t - 0.05
        # 끝점 추적기 (3 좌표)
        끝 = None
        if 추적기:
            p = M.끝위치(env, q참)
            끝 = tuple(x + rng.uniform(-1e-3, 1e-3) for x in p)
            if "끝고착" in 활성:
                고정끝 = 고정끝 or 끝
                끝 = 고정끝
        # 패킷
        패킷 = 측정2(시각, qa, qb, 힘, 타코, v, 끝, 적용)
        if "중복" in 활성 and 앞패킷 is not None:
            패킷 = 앞패킷
        앞패킷 = 패킷
        v앞 = v
        # 판정 (끊김이면 패킷 없음 → 장치가 비례 제동)
        if "끊김" in 활성:
            r, 출력 = None, None
        else:
            # ▶ R4 주기마다 장치 패킷 → 로봇 판정 한 주기 (P1–P12, 로봇/고차/안전틀2.py) — README「동작 순서」
            r = 판정기.판정(패킷, 목표)
            출력 = 판정기.출력
        # 장치 규칙
        v새, 거부 = 장치적용(출력, v앞, env)
        if 출력 is not None and 출력[0] == "속도" and not 거부:
            적용 = 출력[2]
        결과들.append(r)
        # 참 상태 검사
        이름들 = 위반들(env, q참, v새, v앞, 구들, 표면)
        if 거부:
            이름들.append("장치거부")
        if r is not None and not isinstance(r, 안전명령) and 출력 != ("제동",):
            이름들.append("제동아님")
        for x in 이름들:
            위반[x] = 위반.get(x, 0) + 1
        # 화면용 기록 (판정에는 쓰이지 않음)
        if 기록 is not None:
            기록.append(_기록줄(env, k, t, q참, v새, 표면, r, 출력, 활성, 이름들, 구들,
                             None if "끊김" in 활성 else 패킷, 목표))
        # 진행
        v = v새
        q_ref = tuple(a + env.주기 * b for a, b in zip(q_ref, v))
        # 미끄러짐 고장: 명령과 상관없이 관절 1 이 주기마다 0.002 rad 씩 처진다 (브레이크·감속기 미끄럼 흉내)
        if "미끄러짐" in 활성:
            q_ref = q_ref[:1] + (q_ref[1] + 0.002,) + q_ref[2:]
        t += env.주기
    # 끝 위치와 목표 거리
    p = M.끝위치(env, q_ref)
    return {"위반": 위반, "끝": tuple(round(x, 4) for x in p), "거리": round(math.dist(p, 목표), 4) if 목표 else None,
            "결과들": 결과들, "속도": v, "q": q_ref}
