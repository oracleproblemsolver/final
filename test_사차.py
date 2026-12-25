"""test_사차 — 판정틀이 성립하는 곳과 파편을 가르는 규칙 시험 (DB 없음).
  판정틀 = C 구조체 모방: 구조체(칸만)와 함수(람다 파편)를 나누고, 파편은 판정뼈대 상속의 도구.
  성립 조건: 미분연산자 · 점화식 · 독립시행 · 매개변수가 정해져 있고, 통계 · 적분부등식 구간과 대칭을 이루는 곳만."""
import dataclasses
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 게임 import 누적틀 as 누  # noqa: E402
from 게임.규칙 import 성장  # noqa: E402
from 연구.명제표 import 개념  # noqa: E402
from 도구.사차지도 import 사차지도  # noqa: E402
from 틀.판정뼈대 import 판정뼈대  # noqa: E402

결과 = []
뿌리 = os.path.dirname(os.path.abspath(__file__))


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'통과' if 조건 else '실패'}] {이름}" + (f"  ({설명})" if 설명 else ""), flush=True)


def 구조체시험():
    구조체들 = (누.성장구조체, 누.누적상태, 누.누적결과)
    검사("C 구조체 모방: 구조체는 dataclass(slots) 이고 메서드가 하나도 없음",
        all(dataclasses.is_dataclass(c) and "__slots__" in c.__dict__ and
            not [k for k, v in c.__dict__.items() if callable(v) and not k.startswith("__")] for c in 구조체들))
    검사("C 구조체 모방: 상태 구조체는 값으로 주고받음 (frozen — 걸음이 새 구조체를 돌려줌)",
        all(c.__dataclass_params__.frozen for c in 구조체들))
    파편 = [누.곡선, 누.미분연산자, 누.독립시행, 누.적분, 누.적분부등식, 누.누적]
    검사("함수는 구조체 밖의 람다 파편", all(getattr(f, "__name__", "") == "<lambda>" for f in 파편))
    칸 = {k: 누.누적판정.__dict__[k] for k in 판정뼈대.칸들}
    검사("파편은 상속의 도구: 누적판정 이 판정뼈대 칸 9개를 모두 람다(또는 결과 구조체)로 채움",
        issubclass(누.누적판정, 판정뼈대) and all(isinstance(v, staticmethod) or v is 누.누적결과 for v in 칸.values()))
    try:
        type("빈판정", (판정뼈대,), {"미분연산자": lambda g, L: 1})()
        빈칸막힘 = False
    except TypeError:
        빈칸막힘 = True
    검사("판정뼈대: 칸을 다 채우지 않은 상속은 만들 때 거부", 빈칸막힘)


def 누적시험():
    g = 누.기본구조
    같음 = all(누.누적(g, L).합 == 성장.누적(L) for L in range(1, 251))
    검사("누적판정: 1–250 레벨 누적이 기존 성장.누적 과 정확히 같음", 같음)
    모두 = [누.누적(g, L) for L in range(1, g.최대 + 1)]
    검사("누적판정: 1–600 모두 적분부등식 대칭 구간 안 (∫₀ⁿ f − n/2 ≤ Σ ≤ ∫₁ⁿ⁺¹ f + n/2)", all(r.판정 == "구간 안" for r in 모두))
    r600 = 모두[-1]
    검사("누적판정: 600 레벨 부동소수 어긋남은 상대 1e-12 안", abs(r600.합 - 성장.누적(600)) / 성장.누적(600) < 1e-12,
        f"{abs(r600.합 - 성장.누적(600)) / 성장.누적(600):.1e}")
    검사("누적판정: 미분연산자를 틀리게 넣으면 '어긋남' (대칭 구간이 잡음)", 누.누적(g, 300, 연산자=lambda g, L: 1.0).판정 == "어긋남")
    검사("누적판정: 매개변수가 범위 밖이면 '범위밖'", 누.누적(g, 0).판정 == 누.누적(g, 601).판정 == "범위밖")
    검사("독립시행: if 는 L 과 상수만 봄 (누적값과 독립)", [누.독립시행(g, L) for L in (99, 100, 101)] == [False, True, True])


def 지도시험():
    d = 사차지도().만들기()
    py = d["파이썬"]
    검사("지도: 사차지도.md 가 코드와 같음 (낡지 않음)",
        subprocess.run([sys.executable, os.path.join(뿌리, "도구", "사차지도.py"), "--검사"], capture_output=True).returncode == 0)
    검사("지도: 판정틀 성립 = 누적판정 (판정뼈대 상속 · 칸 9개 모두 람다 파편)",
        any("class 누적판정" in s["곳"] and len(s["람다칸"]) >= 8 for s in py["성립"]), str([s["곳"] for s in py["성립"]]))
    재 = [h["곳"] for h in py["후보"] if h["재구성범위"]]
    검사("지도: 재구성 범위(새로 쓴 코드)에 판정뼈대를 안 쓴 판정틀 후보가 없음", not 재, str(재))
    검사("지도: 4단 칸 · 종류 표가 비지 않음 (파이썬 · JS · Rust · Java)",
        sum(py["칸"].values()) > 100 and all(v["파일"] > 0 and v["람다"] > 0 for v in d["다른언어"].values()))
    검사("지도: 단서 개념 이름이 명제표 개념.정의 와 정확히 같음", not d["모르는단서"] and not d["단서없는개념"],
        f"{d['모르는단서']} / {d['단서없는개념']}")
    빈 = [c for c, 곳 in d["개념별"].items() if not 곳]
    검사("지도: 개념 전부에 파편이 하나 이상 붙음 (파편화)", not 빈, str(빈))
    검사("지도: 넷만 갖춘 for 는 판정틀이 아니라 파편 (규칙이 실제로 거름)", all(x["빠진것"] for x in py["넷"]) and py["분포"][4] == len(py["넷"]))


def 검출기시험():
    """검출기가 공허하지 않은가: 다섯 조건을 다 갖춘 for 는 후보로, 대칭 구간이 없으면 파편으로"""
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "게임"))
    글 = '''
배율 = lambda L: 1.5
def 누적(n, 처음):
    합 = 처음
    항 = 1.0
    for L in range(1, n):
        if L >= 10:
            항 = 항 * 배율(L)
        합 += 항
    return 0 <= 합 <= 1e9
'''
    with open(os.path.join(d, "게임", "갖춤.py"), "w", encoding="utf-8") as f:
        f.write(글)
    with open(os.path.join(d, "게임", "모자람.py"), "w", encoding="utf-8") as f:
        f.write(글.replace("return 0 <= 합 <= 1e9", "return 합"))
    py = 사차지도(d).파이썬()
    후 = [h["곳"] for h in py["후보"]]
    검사("검출기: 다섯 조건을 다 갖춘 for 는 후보 (판정뼈대로 재구성하라는 뜻)", any("갖춤.py" in x for x in 후), str(후))
    검사("검출기: 대칭 구간이 없으면 후보가 아니라 파편", not any("모자람.py" in x for x in 후)
        and any("모자람.py" in x["곳"] for x in py["넷"]))


if __name__ == "__main__":
    구조체시험(); 누적시험(); 지도시험(); 검출기시험()  # noqa: E702
    print(f"{sum(결과)}/{len(결과)} 통과")
    raise SystemExit(0 if all(결과) else 1)
