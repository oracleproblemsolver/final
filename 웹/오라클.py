# [초보 안내] Rust 로 짠 블록체인 오라클 검증기를 부르는 곳. 매개변수는 이름·범위를 확인한 정수만 넘긴다.
#   검증기는 표준 입력으로 JSON 요청 하나를 받고 표준 출력에 JSON 하나를 낸다 (네트워크를 쓰지 않아 가둘 수 있다).
"""오라클 — 오라클().준비(본문) → 자료 · 계산(자료) → {성공, 초, 결과, 오류}"""
# json: 검증기와 주고받는 글
import json
# os: 실행 파일 경로
import os

# 가둠: 바깥 프로그램을 가둬서 돌리는 문 / 검사오류: 입력 거부 (422)
from 웹.가둠 import 가둠
from 웹.검사 import 검사오류


class 오라클:
    # ── 전역상수 (default · 미분연산자) ──
    폴더 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "오라클검증기", "oracle-verifier")
    실행파일 = os.environ.get("판정틀_오라클") or os.path.join(폴더, "target", "release", "oracle-verifier")
    # 층 → (검증기의 이름, {매개변수: (기본, 최소, 최대)})
    층들 = {
        "지도": ("overview", {}),
        "계산": ("exp", {"scale": (18, 2, 18), "tol": (32, 0, 1_000_000)}),
        "정렬": ("sort", {"max_n": (5, 2, 6)}),
        "중앙값": ("median", {"max_n": (5, 2, 6)}),
        "머클": ("merkle", {"max": (40, 1, 256), "spec_len": (6, 2, 7)}),
        "곡선": ("curve", {}),
        "시세": ("feeds", {"tol": (10, 0, 10_000)}),
    }
    예시글 = "ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 20"
    글최대, 줄최대 = 4000, 60
    한도초 = 20

    # 준비(본문): 층 이름 → 매개변수(정수, 범위) → 시세 글(크기) 순서로 확인
    def 준비(나, 본문):
        층 = 본문.get("층")
        if not isinstance(층, str) or 층 not in 나.층들:
            raise 검사오류(f"층: {', '.join(나.층들)} 중 하나")
        이름, 칸들 = 나.층들[층]
        if set(본문) - {"층", "글"} - set(칸들):
            raise 검사오류(f"{층} 층이 받는 칸: {', '.join(칸들) or '없음'}")
        자료 = {"layer": 이름}
        for k, (기본, lo, hi) in 칸들.items():
            v = 본문.get(k, 기본)
            if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
                raise 검사오류(f"{k}: {lo} ~ {hi} 의 정수")
            자료[k] = v
        if 이름 == "feeds":
            글 = 본문.get("글", 나.예시글)
            if not isinstance(글, str) or len(글) > 나.글최대 or len(글.splitlines()) > 나.줄최대:
                raise 검사오류(f"시세 글: {나.글최대}자, {나.줄최대}줄까지")
            자료["text"] = 글
        return 자료

    def 있음(나):
        return os.path.isfile(나.실행파일)

    def 계산(나, 자료):
        if not 나.있음():
            return {"성공": False, "초": 0, "결과": None, "오류": "검증기가 빌드되지 않았습니다 — python 준비.py"}
        r = 가둠().실행([나.실행파일, "json"], json.dumps(자료, ensure_ascii=False).encode(), 초=나.한도초)
        try:
            값 = json.loads(r.출력)
        except ValueError:
            return {"성공": False, "초": r.걸린초, "결과": None, "오류": "시간 상한을 넘겼습니다" if r.초과 else "검증기가 오류로 끝났습니다"}
        return {"성공": "error" not in 값, "초": r.걸린초, "결과": 값, "오류": 값.get("error")}
