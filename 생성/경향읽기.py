# [초보 안내] 생성의 첫걸음 — 전략이 근거로 삼는 경향 검사만 골라 돌린다 (연구/경향.py 의 클래스를 그대로 씀).
#   웹의 45초 상한 안에 들도록 무거운 검사는 표본을 줄인 판으로 돌린다 (빠르게 칸 — 판정 방법은 같다).
"""경향읽기 — 경향읽기().읽기(이름들) → [{검사, 명제, 판정, 추정, 하한, 상한, 이론, 설명}]"""
import os
import sys

뿌리 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(뿌리, "연구"))
sys.path.insert(0, os.path.join(뿌리, "틀"))
import 경향  # noqa: E402


class 경향읽기:
    # ── 전역상수 (default) ──
    빠르게 = {"이차연립탐색": {"크기들": range(6, 15, 2), "반복": 6}}

    # 읽기(이름들): 검사 클래스를 (줄인 판으로) 만들어 돌리고 결과에 검사 이름을 붙여 return
    def 읽기(나, 이름들):
        답 = []
        for 이름 in 이름들:
            틀 = getattr(경향, 이름)
            검사 = type(이름, (틀,), dict(나.빠르게.get(이름, {})))
            r = 검사().실행()
            답.append({"검사": 이름, **{k: r[k] for k in ("명제", "판정", "추정", "하한", "상한", "이론", "설명")}})
        return 답
