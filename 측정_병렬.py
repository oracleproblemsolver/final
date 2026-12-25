# [초보 안내] 같은 일괄 판정을 순차·스레드풀·프로세스로 돌려 결과가 같은지와 얼마나 빨라지는지 잰다. GIL 없는 파이썬(3.14t)이 있으면 그것으로도.
"""측정_병렬 — 같은 일괄판정을 순차 · 스레드풀(GIL 있음) · 스레드풀(free-threaded 3.14t, GIL 없음) · 프로세스로

입력 48개 (서로 다른 횟수 ~6만이라 가속의 묶음 효과는 없음). 결과가 순차와 같은지(스레드는 20번 반복, 관찰 순서까지)와 몇 배 빠른지.
빨라지는 정도의 상한은 코어 수다 (이 측정 환경은 os.cpu_count() 를 함께 기록).
결과: 판정.db 가속 테이블 key 병렬측정
"""
# json
import json
# os
import os
# subprocess: 다른 파이썬으로 실행
import subprocess
# sys
import sys

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)
# 잴 파이썬 두 가지 (보통, GIL 없는 것)
환경 = {"GIL 있음 (3.13)": sys.executable, "GIL 없음 (3.14t)": "/home/claude/envs/v3.14t/bin/python"}

# 각 파이썬에서 실행할 측정 스크립트 (글자로 넘긴다)
스크립트 = r'''
import json, sys, time
sys.path.insert(0, sys.argv[1])
import 틀
from 패턴들 import 스레드풀
항목들 = [(2j, 60000 + 7 * i, (i % 9 + 1) / 10, 7) for i in range(48)]
def 잼(f):
    f()
    t = time.perf_counter(); r = f(); return r, time.perf_counter() - t
순, t순 = 잼(lambda: [틀.판정틀().판정(*x) for x in 항목들])
스, t스 = 잼(lambda: 틀.조합(스레드풀)().일괄판정(항목들))
from 패턴들 import 관찰
반복 = all(틀.조합(스레드풀)().일괄판정(항목들[:24]) == 순[:24] for _ in range(20))
d = 틀.조합(스레드풀, 관찰)(); d.일괄판정(항목들[:24])
나온 = {"GIL": getattr(sys, "_is_gil_enabled", lambda: True)(), "스레드풀_같음": 스 == 순 and 반복,
        "관찰순서_같음": d.패턴(관찰).값들 == 순[:24], "스레드풀_배": round(t순 / t스, 2)}
if sys.argv[2] == "1":
    프, t프 = 잼(lambda: 틀.판정틀().일괄판정(항목들, 프로세스=4))
    나온.update({"프로세스4_같음": 프 == 순, "프로세스4_배": round(t순 / t프, 2)})
print(json.dumps(나온))
'''


# main
def main():
    # 결과
    결과 = {}
    # 파이썬마다
    for 이름, 파이썬 in 환경.items():
        # 그 파이썬이 없으면
        if not os.path.exists(파이썬):
            # '없음'
            결과[이름] = "없음"
            continue
        # 측정 스크립트 실행 (보통 파이썬에서는 프로세스 측정도)
        r = subprocess.run([파이썬, "-c", 스크립트, 여기, "1" if 파이썬 == sys.executable else "0"], capture_output=True,
                           text=True, timeout=900)
        # 출력 JSON 읽기
        결과[이름] = json.loads(r.stdout) if r.returncode == 0 else {"오류": r.stderr[-300:]}
        # 출력
        print(f"{이름:16} {결과[이름]}")
    # DB 저장
    from 보안 import 저장소
    # 코어 수와 결과 기록
    저장소.기록("가속", [("병렬측정", {"코어": os.cpu_count(), **결과})], 비우기=False)
    # 모든 비교가 '같음' 이면 성공
    return all(isinstance(v, dict) and all(v.get(k, True) for k in ("스레드풀_같음", "프로세스4_같음", "관찰순서_같음"))
               for v in 결과.values()
               if v != "없음")


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
