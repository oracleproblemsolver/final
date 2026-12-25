# [초보 안내] 생성형 라이브러리의 입구. 경향을 파악한 뒤 유리한 코드를 만든다:
#   ① 경향읽기 — 전략의 근거 검사를 돌린다 (연구/경향.py)
#   ② 전략표   — 판정을 보고 전략을 고른다 (판정틀 성립 여부 포함)
#   ③ 백엔드   — 규칙(코드틀) 또는 언어 모델이 코드와 시험을 쓴다
#   ④ 코드판정 — 스타일 · 안전 판정 → 자기 시험. 통과한 것만 내놓고, 언어 모델 코드가 떨어지면 규칙 코드로 물러난다
#   웹에서는 가둠 안에서 돈다 (연구 화면 → 주제 → '유리한 코드 생성'). 명령줄:  python 생성/생성기.py 주제 [--백엔드 언어모델] [--json] [--저장 폴더]
#   가둠안=False(명령줄 기본)이면 만든 코드의 시험을 웹/가둠.py 의 가둠에서 돌린다 — 언어 모델이 쓴 코드를 이 프로세스에서 돌리지 않는다.
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""생성기 — 생성기(주제, 백엔드, 가둠안, 언어모델).돌리기() → {주제, 경향, 전략, 백엔드, 기록, 코드, 시험코드, 스타일, 시험}"""
import json
import os
import sys

뿌리 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, 뿌리)
from 생성.경향읽기 import 경향읽기  # noqa: E402
from 생성.백엔드 import 규칙백엔드, 백엔드없음, 언어모델백엔드  # noqa: E402
from 생성.전략 import 전략표  # noqa: E402
from 생성.판정 import 코드판정  # noqa: E402


class 생성기:
    # ── 전역상수 (default) ──
    주제들 = ("리만", "BSD", "PNP", "나비에스톡스", "양밀스", "호지")

    # ── 매개변수 (초기조건) ──
    def __init__(나, 주제, 백엔드="규칙", 가둠안=False, 언어모델=None):
        if 주제 not in 나.주제들:
            raise ValueError(f"주제: {', '.join(나.주제들)}")
        나.주제, 나.백엔드, 나.가둠안 = 주제, 백엔드, 가둠안
        나.언어모델 = 언어모델 or 언어모델백엔드()
        나.판정 = 코드판정()

    # ── 비교 (비교자료형): 스타일 → 시험 ──
    def 따지기(나, 코드, 시험코드):
        스 = 나.판정.스타일(코드)
        if not 스["통과"]:
            return 스, {"통과": False, "맞음": 0, "전체": 0, "오류": "스타일 판정에서 멈춤"}
        return 스, (나.판정.시험(코드, 시험코드) if 나.가둠안 else 나._가둠시험(코드, 시험코드))

    def _가둠시험(나, 코드, 시험코드):
        sys.path.insert(0, 뿌리)
        from 웹.가둠 import 가둠
        돌림 = ("import json, sys; sys.path.insert(0, '.'); from 생성.판정 import 코드판정; "
              "print(json.dumps(코드판정().시험(open('생성물.py').read(), open('생성시험.py').read()), ensure_ascii=False))")
        import tempfile
        폴더 = tempfile.mkdtemp()
        for 이름, 글 in (("생성물.py", 코드), ("생성시험.py", 시험코드)):
            with open(os.path.join(폴더, 이름), "w", encoding="utf-8") as f:
                f.write(글)
        파일들 = {"생성물.py": os.path.join(폴더, "생성물.py"), "생성시험.py": os.path.join(폴더, "생성시험.py"),
                "생성/판정.py": os.path.join(뿌리, "생성", "판정.py"), "생성/__init__.py": os.path.join(뿌리, "생성", "__init__.py"),
                "틀/판정뼈대.py": os.path.join(뿌리, "틀", "판정뼈대.py")}
        r = 가둠().실행([sys.executable, "-B", "-c", 돌림], 초=60, 읽기=가둠.파이썬경로(), 파일들=파일들, 메모리=2 << 30)
        try:
            return json.loads(r.출력.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"통과": False, "맞음": 0, "전체": 0, "오류": f"가둠 실행 실패: {r.출력[-200:]}"}

    # ── 종속변수 → return ──
    def 돌리기(나):
        근거 = 전략표.근거(나.주제)
        경향 = 경향읽기().읽기(근거)
        s = 전략표.고르기(나.주제, 경향)
        전 = {**s.사전(), "매개변수": s.매개변수(경향)}
        규칙코드, 규칙시험 = 규칙백엔드().만들기(전, 경향)
        기록, 쓴, 코드, 시험코드 = [], "규칙", 규칙코드, 규칙시험
        if 나.백엔드 == "언어모델":
            try:
                후보 = 나.언어모델.만들기(전, 경향, 규칙코드)
                스, 시 = 나.따지기(*후보)
                if 스["통과"] and 시["통과"]:
                    쓴, (코드, 시험코드) = "언어모델", 후보
                    기록.append("언어 모델 코드가 스타일 · 시험을 통과해 받아들임")
                else:
                    기록.append(f"언어 모델 코드 거부 ({'; '.join(스['문제']) or 시['오류']}) — 규칙 코드로 물러남")
            except 백엔드없음 as e:
                기록.append(f"언어 모델 꺼짐 ({e}) — 규칙 코드로 물러남")
            except ValueError as e:
                기록.append(f"언어 모델 대답 거부 ({e}) — 규칙 코드로 물러남")
        스, 시 = 나.따지기(코드, 시험코드)
        return {"주제": 나.주제, "경향": [{k: x[k] for k in ("검사", "명제", "판정", "추정")} for x in 경향], "전략": 전,
                "백엔드": 쓴, "기록": " · ".join(기록) or "규칙 백엔드", "코드": 코드, "시험코드": 시험코드, "스타일": 스, "시험": 시}


class 생성기실행:
    def main(나, 인자):
        주제 = next((a for a in 인자 if not a.startswith("--") and a in 생성기.주제들), None)
        if not 주제:
            raise SystemExit(f"쓰는 법: python 생성/생성기.py 주제({' · '.join(생성기.주제들)}) [--백엔드 언어모델] [--json] [--저장 폴더]")
        백엔드 = 인자[인자.index("--백엔드") + 1] if "--백엔드" in 인자 else "규칙"
        r = 생성기(주제, 백엔드, 가둠안="--가둠안" in 인자).돌리기()
        if "--저장" in 인자:
            폴더 = 인자[인자.index("--저장") + 1]
            os.makedirs(폴더, exist_ok=True)
            for 이름, 글 in ((f"{r['전략']['이름']}.py", r["코드"]), (f"test_{r['전략']['이름']}.py", r["시험코드"])):
                with open(os.path.join(폴더, 이름), "w", encoding="utf-8") as f:
                    f.write(글)
        if "--json" in 인자:
            print(json.dumps(r, ensure_ascii=False, default=float))
            return r
        print(f"[{주제}] 유리한 코드 생성 — 백엔드 {r['백엔드']} ({r['기록']})\n\n경향 (근거):")
        for x in r["경향"]:
            print(f"  {x['판정']:5}  {x['명제']}")
        e = r["전략"]
        print(f"\n전략: {e['이름']}  (판정틀 {'성립 — 판정뼈대 · 구조체 · 람다 파편' if e['판정틀'] else '아님 — 클래스 파편'})\n  {e['까닭']}")
        print(f"\n판정: 스타일 {'통과' if r['스타일']['통과'] else '거부 ' + '; '.join(r['스타일']['문제'])} · "
              f"자기 시험 {r['시험']['맞음']}/{r['시험']['전체']} {'통과' if r['시험']['통과'] else '실패 ' + r['시험']['오류']}")
        print("\n── 만든 코드 ──\n" + r["코드"] + "\n── 시험 ──\n" + r["시험코드"])
        return r


if __name__ == "__main__":
    생성기실행().main(sys.argv[1:])
