# [초보 안내] 사용자가 쓴 Lean 코드를 검사하는 곳. LeanJ 엔진(진짜 Lean 4.15 를 Java 위에서 돌림)을 요청마다 새로 띄운다.
#   Lean 의 #eval 은 파일도 지울 수 있는 '프로그램 실행' 이다. 그래서 두 겹으로 막는다:
#     ① 엔진 안: -Dleanj.web=1 이면 라이브러리 밖의 파일·환경 변수를 거부 (IOPrims.java)   ② 엔진 밖: 가둠 (커널이 거부)
"""린검사 — 린검사().준비(본문) → 자료 · 계산(자료) → {성공, 통과, 초, 결과: {검사, 목표}, 오류}"""
# json: 엔진의 출력 / os·re: 경로와 import 줄 읽기
import json
import os
import re

# 가둠: 바깥 프로그램을 가둬서 돌리는 문 / 검사오류: 입력 거부 (422)
from 웹.가둠 import 가둠
from 웹.검사 import 검사오류


class 린검사:
    # ── 전역상수 (default · 미분연산자) ──
    뿌리 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    엔진 = os.environ.get("판정틀_린") or os.path.join(뿌리, "린", "준비됨")
    최대글자 = 40_000
    최대줄 = 100_000
    한도초 = 30
    자바 = ("java", "-Dleanj.web=1", "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-Xmx1g", "-XX:+UseSerialGC",
          "-XX:TieredStopAtLevel=1", "-XX:-UsePerfData")

    # 준비(본문): 코드(글자, 길이) → 커서 자리(정수) 순서로 확인
    def 준비(나, 본문):
        코드 = 본문.get("코드")
        if not isinstance(코드, str) or not 0 < len(코드) <= 나.최대글자 or "\0" in 코드:
            raise 검사오류(f"코드: 1 ~ {나.최대글자} 글자")
        자료 = {"코드": 코드}
        for k in ("줄", "칸"):
            v = 본문.get(k)
            if v is not None:
                if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 나.최대줄:
                    raise 검사오류(f"{k}: 0 이상의 정수")
                자료[k] = v
        return 자료

    def 있음(나):
        return os.path.isfile(os.path.join(나.엔진, "데이터", "lean-ir.bin"))

    # 없는꾸러미(코드): 맨 앞 import 들 중 엔진에 없는 것
    #   엔진은 이 오류를 삼킨다 — 그대로 두면 틀린 증명이 '문제 없음' 으로 보인다
    def 없는꾸러미(나, 코드):
        글 = re.sub(r"/-.*?-/|--[^\n]*", " ", 코드, flags=re.S)
        for 이름 in re.findall(r"\bimport\s+(?:runtime\s+)?([\w.«»]+)", 글.split("\n\n\n")[0]):
            if not re.fullmatch(r"\w+(\.\w+)*", 이름) or not os.path.isfile(
                    os.path.join(나.엔진, "데이터", "lib", "lean", *이름.split(".")) + ".olean"):
                return 이름
        return None

    def 계산(나, 자료):
        if not 나.있음():
            return {"성공": False, "초": 0, "결과": None, "오류": "Lean 엔진이 준비되지 않았습니다 — python 준비.py"}
        없음 = 나.없는꾸러미(자료["코드"])
        if 없음:
            return {"성공": False, "초": 0, "결과": None, "오류": f"import {없음} 은(는) 이 엔진에 없습니다 (Init 라이브러리만 있음)"}
        자리 = [str(자료["줄"]), str(자료["칸"])] if "줄" in 자료 and "칸" in 자료 else []
        r = 가둠().실행([*나.자바, "-cp", os.path.join(나.엔진, "클래스"), "leanvm.WebCheck", os.path.join(나.엔진, "데이터"), *자리],
                     자료["코드"].encode("utf-8", "replace"), 초=나.한도초, 읽기=(나.엔진, "/etc/java-21-openjdk"), 메모리=None)
        try:
            값 = json.loads(r.출력)
        except ValueError:
            return {"성공": False, "초": r.걸린초, "결과": None,
                    "오류": f"시간 상한({나.한도초}초)을 넘겼습니다" if r.초과 else "Lean 엔진이 오류로 끝났습니다"}
        말들 = 값["검사"].get("diagnostics") or []
        통과 = "error" not in 값["검사"] and not any(d["severity"] == 1 or "declaration uses 'sorry'" in d["message"] for d in 말들)
        return {"성공": "error" not in 값["검사"], "통과": 통과, "초": r.걸린초, "결과": 값, "오류": 값["검사"].get("error")}
