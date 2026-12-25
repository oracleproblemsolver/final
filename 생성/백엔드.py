# [초보 안내] 코드를 '쓰는' 쪽. 두 가지가 같은 문(판정.py)을 지난다.
#   규칙백엔드      — 코드틀.py 의 틀에 경향 매개변수를 채운다. 바깥 망 없이, 늘 같은 결과 (웹 가둠 안에서 도는 기본).
#   언어모델백엔드  — 경향 요약 · 전략 · 코드 스타일 규칙 · 참고 코드(규칙 틀)를 프롬프트로 주고 Anthropic Messages API 에 코드를 부탁한다.
#                     ANTHROPIC_API_KEY 가 있을 때만 켜진다. 받은 코드는 스타일 · 안전 판정과 자기 시험을 통과해야만 쓴다.
#                     웹 가둠 안에서는 망이 막혀 있어 늘 꺼진다 (명령줄 전용). 부르기 를 넘기면 그 함수가 API 대신 대답한다 (시험용).
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""백엔드 — 규칙백엔드().만들기(전략, 경향, 참고) · 언어모델백엔드(부르기).만들기(…) → (코드, 시험코드)"""
import json
import os
import re
import urllib.request

from 생성.코드틀 import 코드틀


class 백엔드없음(Exception):
    """이 백엔드를 쓸 수 없음 (열쇠 없음 · 망 없음) — 생성기는 규칙으로 물러난다"""


class 규칙백엔드:
    이름 = "규칙"

    def 만들기(나, 전략, 경향, 참고=""):
        return 코드틀.만들기(전략["틀이름"], 전략.get("매개변수", {}))


class 언어모델백엔드:
    # ── 전역상수 (default) ──
    이름 = "언어모델"
    주소 = "https://api.anthropic.com/v1/messages"
    기본모델 = "claude-sonnet-5-6"
    스타일규칙 = (
        "코드 스타일 (이대로만 쓴다):\n"
        "- 함수는 클래스로 묶은 독립 객체로 쓴다. 모듈 수준 def 는 쓰지 않는다.\n"
        "- 클래스 안의 순서: 전역상수(default · 미분연산자) → 매개변수(초기조건, __init__) → 비교(비교자료형) → 종속변수(상속함수) → return.\n"
        "- 테스트 코드를 먼저 생각하고, DB 연결 없이 돈다. 테스트는 `def 시험():` 하나가 참거짓 목록을 돌려준다.\n"
        "- 메인 클래스는 비워 둔다: `if __name__ == \"__main__\"` 블록을 쓰지 않는다.\n"
        "- 판정틀(구조체 + 람다 파편 + 틀.판정뼈대 상속)은 미분연산자 · 점화식 · 독립시행 · 매개변수가 정해져 있고 통계 · 적분부등식 구간과 "
        "대칭을 이루는 곳에서만 쓴다. 그 밖에는 클래스 파편으로 쓴다.\n"
        "- import 는 math · fractions · numpy · dataclasses · itertools · functools · 틀.판정뼈대 만. 파일 · 망 · 프로세스 · eval/exec 금지.\n")

    # ── 매개변수 (초기조건) ──
    def __init__(나, 부르기=None, 모델=None):
        나.부르기 = 부르기
        나.모델 = 모델 or os.environ.get("판정틀_생성모델", 나.기본모델)

    # ── 종속변수 ──
    def 프롬프트(나, 전략, 경향, 참고):
        줄 = [f"- {x.get('명제', '')}: 판정 {x.get('판정')}, 추정 {x.get('추정')}" for x in 경향]
        return ("다음 통계적 경향을 읽고, 그 경향에 유리한 계산 코드를 파이썬으로 써 주세요.\n\n"
                "경향 (연구/경향.py 가 잰 것 — 증명이 아니라 근거):\n" + "\n".join(줄) + "\n\n"
                f"고른 전략: {전략.get('이름')} — {전략.get('까닭')}\n\n" + 나.스타일규칙 +
                "\n참고 코드 (같은 전략의 규칙 틀 — 더 낫게 고쳐도 된다):\n```python\n" + 참고 + "\n```\n\n"
                "대답은 코드 블록 두 개만: 첫째 ```python (모듈), 둘째 ```python (def 시험())." )

    def _부르기(나, 글):
        열쇠 = os.environ.get("ANTHROPIC_API_KEY")
        if not 열쇠:
            raise 백엔드없음("ANTHROPIC_API_KEY 없음")
        몸 = json.dumps({"model": 나.모델, "max_tokens": 8000, "messages": [{"role": "user", "content": 글}]}).encode()
        요청 = urllib.request.Request(나.주소, data=몸, method="POST", headers={
            "x-api-key": 열쇠, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        try:
            with urllib.request.urlopen(요청, timeout=120) as r:
                답 = json.loads(r.read())
        except OSError as e:
            raise 백엔드없음(f"API 에 닿지 않음: {type(e).__name__}") from None
        return "".join(c.get("text", "") for c in 답.get("content", []) if c.get("type") == "text")

    # 만들기 → return (코드, 시험코드)
    def 만들기(나, 전략, 경향, 참고=""):
        글 = (나.부르기 or 나._부르기)(나.프롬프트(전략, 경향, 참고))
        블록 = re.findall(r"```python\n(.*?)```", 글, re.S)
        if len(블록) < 2:
            raise ValueError("대답에 코드 블록 두 개가 없음")
        return 블록[0], 블록[1]
