# [초보 안내] 여러 파이썬·NumPy 버전(가상 환경 6 개)에서 같은 시험을 돌려 결과가 똑같은지 확인한다. 없는 환경은 '없음' 으로 기록한다.
"""호환 — Python 3.10~3.14 (3.14t: GIL 없는 빌드 포함) · NumPy 1.26~2.5, 여섯 환경에서 같은 결과가 나오는가

환경마다 별도 프로세스로 아래를 돌리고 JSON으로 받아 비교한다.
    판정값 12개 (패턴 조합 6개 × 입력 2개), 일괄 = 순차, 패턴 27개 시연, 인증구간 증명, 나쁜 입력 10개의 거부 타입,
    로봇안전틀 닫힌 고리 에피소드 3개 (편향 잡음·고장 포함 — 끝 위치·결과가 비트 단위로 같고 위반 0)
환경 경로는 `환경들`에서 고친다 (없는 환경은 건너뛰고 '없음'으로 기록).
결과: 판정.db 호환검증
"""
# json
import json
# os
import os
# subprocess: 다른 파이썬 실행
import subprocess
# sys
import sys
# ThreadPoolExecutor: 병렬 실행
from concurrent.futures import ThreadPoolExecutor

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)

# 환경 이름 → 그 파이썬 실행 파일 경로
환경들 = {
    "py3.10·np1.26": "/home/claude/envs/v3.10/bin/python",
    "py3.11·np1.26": "/home/claude/envs/v3.11/bin/python",
    "py3.12·np2.0": "/home/claude/envs/v3.12/bin/python",
    "py3.13·np2.3": "/home/claude/envs/v3.13/bin/python",
    "py3.14·np2.3": "/home/claude/envs/v3.14/bin/python",
    "py3.14t(GIL 없음)·np2.5": "/home/claude/envs/v3.14t/bin/python",
}

# 각 환경에서 실행할 검사 스크립트 (글자로 넘긴다)
검사스크립트 = r'''
import importlib, json, sys
sys.path.insert(0, sys.argv[1])
import numpy, 틀, 인증구간, 패턴들
from 패턴들 import 등록부 as T
조합들 = [(), ("최빈", "홀수"), ("켤레평균", "주파수이동", "완화"), ("정밀군",), ("홀수이상2", "중앙값"), ("푸리에분포",)]
입력들 = [(2j, 2000, 0.3, 7), (1 + 3j, 400, tuple(i / 401 for i in range(1, 401)), 6)]
값 = {"+".join(c) or "기본": [repr(틀.조합(*(T[x] for x in c))().판정(*일)) for 일 in 입력들] for c in 조합들}
항목들 = [(2j, 300, p / 10, k) for p in range(1, 10) for k in (6, 7)]
일괄 = all(틀.조합(*(T[x] for x in c))().일괄판정(항목들) == [틀.조합(*(T[x] for x in c))().판정(*x) for x in 항목들] for c in 조합들)
시연 = 0
for f in 패턴들.파일들:
    try:
        importlib.import_module("패턴들." + f).시연(); 시연 += 1
    except Exception:
        pass
d = 틀.판정틀(); v = d.판정(-1.0, 20, 1.0, 1)
나쁜 = [(float("nan"), 10, .5, 7), ("x", 10, .5, 7), (2j, 0, .5, 7), (2j, 10.0, .5, 7), (2j, 10, 1.5, 7), (2j, 10, 1j, 7),
       (2j, 10, .5, 0), (2j, 10, .5, 2 ** 63), (1000.0, 1000, .5, 7), ([], 10, .5, 7)]
from 로봇 import 시뮬 as RS, 패턴들 as RP, 안전틀 as RT
로봇 = []
for 패, 고 in [((RP.비례제어,), ()), ((RP.비례제어, RP.금지구역, RP.표면근접감속), (RS.고장("고착", 50, 300),)),
              ((RP.임피던스제어, RP.접촉조심, RP.감속처리, RP.후퇴처리), (RS.고장("재생", 40, 120),))]:
    단 = RS.틀단계(RT.조합(*패)())
    r = RS.에피소드(단, 주기수=250, 고장들=고, 편향=True, 구역원들=RP.원들(RP.금지구역.구역) if RP.금지구역 in 패 else ())
    로봇.append([r["끝"], r["위반"], [repr(x) for x in 단.결과들[::25]]])
print(json.dumps({"환경": f"{sys.version.split()[0]} / numpy {numpy.__version__}", "값": 값, "일괄=순차": 일괄, "시연": 시연,
                  "로봇": 로봇,
                  "인증": type(인증구간.인증(d, (-1.0, 20, 1.0, 1), (v - 1e-9, v + 1e-9), ("식",))).__name__,
                  "거부": [type(d.판정(*x)).__name__ for x in 나쁜]}, ensure_ascii=False))
'''


# 실행((이름, 파이썬)): 한 환경에서 검사 스크립트를 돌려 JSON 결과를 받는다
def 실행(항목):
    # 풀기
    이름, 파이썬 = 항목
    # 파이썬이 없으면
    if not os.path.exists(파이썬):
        # None
        return 이름, None
    # 실행
    r = subprocess.run([파이썬, "-c", 검사스크립트, 여기], capture_output=True, text=True, timeout=600)
    # JSON 결과 (실패면 오류)
    return 이름, (json.loads(r.stdout) if r.returncode == 0 else {"오류": r.stderr[-300:]})


# main
def main():
    # 로봇 닫힌 고리는 주기예산(10ms)을 재므로, 코어 수보다 많이 겹쳐 돌리면 시간초과가 섞여 비트 비교가 흔들린다
    # 코어 수만큼만 동시에 (로봇 시험이 시간을 재므로 너무 겹치면 흔들린다)
    with ThreadPoolExecutor(min(len(환경들), os.cpu_count() or 1)) as 풀:
        # 환경마다 실행
        결과 = dict(풀.map(실행, 환경들.items()))
    # 정상 결과만
    있는 = {k: v for k, v in 결과.items() if v and "오류" not in v}
    # 환경별 출력
    for k, v in 결과.items():
        print(f"  {k:15} {'없음' if v is None else (v.get('환경') or v.get('오류'))}")
    # 첫 환경을 기준으로
    기준 = next(iter(있는.values()), None)
    # 숫자 결과의 최대 상대 차이
    최대차 = 0.0
    # 모두 같은가
    같음 = 기준 is not None
    # 환경마다
    for v in 있는.values():
        # 조합마다
        for 조합, 값들 in v["값"].items():
            # 값 쌍마다
            for a, b in zip(값들, 기준["값"][조합]):
                # 숫자면
                if a.replace(".", "").replace("-", "").replace("e", "").isdigit() or a[0] in "-0123456789":
                    # 상대 차이 최대 갱신
                    최대차 = max(최대차, abs(float(a) - float(b)) / max(1.0, abs(float(b))))
                # 숫자가 아니면 (실패 결과 등)
                else:
                    # 글자가 같아야
                    같음 &= a == b
        # 일괄=순차·시연 27 개·인증·거부 종류가 같은가
        같음 &= v["일괄=순차"] and v["시연"] == 27 and v["인증"] == "증명" and v["거부"] == 기준["거부"]
        # 로봇 닫힌 고리 결과가 비트까지 같고 위반이 없는가
        로봇같음 = v["로봇"] == 기준["로봇"] and not any(x[1] for x in v["로봇"])
        같음 &= 로봇같음
    # 출력
    print(f"환경 {len(있는)}/{len(환경들)} / 판정값 최대 상대 차이 {최대차:.1e} / 일괄=순차·시연 27·인증·거부 타입·"
          f"로봇 닫힌 고리 3개(비트 단위, 위반 0) 모두 같음: {같음}")
    # DB
    from 보안 import 저장소
    # 환경별 결과와 요약 저장
    거부 = 저장소.기록("호환검증", [(f"환경.{k.replace('·', '_').replace(' ', '')}", v if v is not None else "없음") for k, v in 결과.items()]
              + [("요약", {"환경수": len(있는), "최대상대차이": 최대차, "같음": 같음})])
    # 모든 환경이 있고 같으면 성공
    return 같음 and len(있는) == len(환경들) and 최대차 < 1e-13 and not 거부


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
