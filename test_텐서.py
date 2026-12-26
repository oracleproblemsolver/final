"""test_텐서 — 시그마 · 헤시안 텐서 · 불확정 시험 (DB 없음). 먼저 쓰고, 연구/텐서/시그마텐서.py 를 여기에 맞춘다.
  스칼라 · 벡터 · 행렬은 수열의 합 Σ 로 쓴다. 행렬(2차 텐서)의 자리는 헤시안이고, 3차 · 4차 미분은 n×n×n · n⁴ 텐서다.
  선형대수(1차 · 2차 Σ) 가 남기는 것 — 테일러 나머지와 교환자 — 이 불확정의 자리다. 해석이지 증명이 아니다."""
import os
import subprocess
import sys
from fractions import Fraction

import numpy as np

뿌리 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 뿌리)
from 연구.텐서 import 시그마텐서 as 텐  # noqa: E402

결과 = []


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'통과' if 조건 else '실패'}] {이름}" + (f"  ({설명})" if 설명 else ""), flush=True)


def 시그마시험():
    R = np.random.default_rng(1)
    A = [[Fraction(int(x), 7) for x in 행] for 행 in R.integers(-9, 10, (4, 5))]
    B = [[Fraction(int(x), 3) for x in 행] for 행 in R.integers(-9, 10, (5, 4))]
    x = [Fraction(int(v), 5) for v in R.integers(-9, 10, 4)]
    Q = [[Fraction(int(v)) for v in 행] for 행 in R.integers(-5, 6, (4, 4))]
    시 = 텐.시그마()
    곱 = 시.곱(A, B)
    검사("시그마: 행렬곱 (AB)ᵢⱼ = Σₖ AᵢₖBₖⱼ 가 정확한 유리수로 numpy 와 같음",
        np.allclose(np.array(곱, dtype=float), np.array(A, dtype=float) @ np.array(B, dtype=float), atol=1e-12))
    검사("시그마: 이차형식 xᵀQx = Σᵢⱼ Qᵢⱼxᵢxⱼ 가 정확", 시.이차형식(Q, x) == sum(Q[i][j] * x[i] * x[j] for i in range(4) for j in range(4)))
    검사("시그마: 대각합 tr(AB) = tr(BA) (A 4×5, B 5×4) — 첨자 순서를 바꿔도 Σ 는 같다 (스칼라는 교환)",
        시.대각합(시.곱(A, B)) == 시.대각합(시.곱(B, A)))
    S = [[Q[i][j] + Q[j][i] for j in range(4)] for i in range(4)]
    검사("시그마: 대칭행렬은 고유분해 H = Σₖ λₖuₖuₖᵀ 로 되돌아옴 (행렬 = 계수 1 행렬의 Σ)", 시.스펙트럼복원(S) < 1e-12)


def 헤시안시험():
    헤 = 텐.헤시안텐서()
    for n in (4, 6):
        x = np.linspace(-0.7, 0.9, n)
        검사(f"헤시안: n = {n} 차원 log-sum-exp 의 차분 헤시안이 diag(p) − ppᵀ 와 맞음", np.abs(헤.헤시안(x) - 헤.참헤시안(x)).max() < 1e-6)
        검사(f"헤시안: n = {n} 의 3차 미분 텐서 (n×n×n) 가 해석식과 맞고 첨자 대칭", 헤.삼차오차(x) < 1e-5 and 헤.삼차대칭(x) < 1e-12)
    차수 = 헤.나머지차수(6)
    검사("헤시안: 테일러를 k 차 텐서에서 자르면 나머지 ~ |h|^(k+1) — 1차(선형) 2, 헤시안 3, 3차 텐서 4",
        all(abs(차수[k] - (k + 1)) < 0.15 for k in (1, 2, 3)), str({k: round(v, 3) for k, v in 차수.items()}))
    검사("헤시안: 4차원 이상에서도 고윳값(Σ 의 계수)으로 곡률 방향을 읽음 — log-sum-exp 는 영고윳값 하나(1 방향 평탄)",
        헤.평탄방향수(np.linspace(-1, 1, 5)) == 1)


def 불확정시험():
    불 = 텐.불확정()
    r = 불.로버트슨(차원=6, 시행=400)
    검사("불확정: 무작위 에르미트 행렬 쌍 · 상태 400개 모두 σ_Aσ_B ≥ ½|⟨[A,B]⟩| (로버트슨, 정리 확인)", r["어김"] == 0, f"최소 비 {r['최소비']:.3f}")
    검사("불확정: 대각(교환) 행렬 쌍은 교환자 0 — 하한이 0 (스칼라의 Σ 는 불확정을 남기지 않음)", 불.교환자크기(교환=True) < 1e-12)
    g = 불.가우스()
    검사("불확정: 2차원 가우스 파속, 헤시안 A 를 바꿔도 Σₓ·Σₚ = I/4 (ħ = 1, 격자 FFT)", g["오차"] < 1e-3, f"오차 {g['오차']:.2e}")
    검사("불확정: 곡률 A 가 크면 위치 퍼짐은 줄고 운동량 퍼짐은 커짐 — 헤시안이 불확정을 나눠 채움", g["뾰족"] < g["완만"])
    c = 불.크라메르라오(차원=4)
    검사("불확정: 4차원 평균 추정의 공분산 × 피셔(= −헤시안 기댓값) ≈ I — 크라메르–라오 하한에 붙음", abs(c["비"] - 1) < 0.1, f"비 {c['비']:.3f}")


def 함께쓰기시험():
    함 = 텐.함께쓰기()
    r = 함.높이매핑(개수=300)
    검사("함께: 높이(로그) 매핑이 곱 Π 를 합 Σ 로 — 정확한 유리수 300쌍에서 h(xy) ≤ h(x) + h(y)", r["어김"] == 0 and r["같음"] > 0)
    s = 함.지수직선()
    검사("함께: 지수로 자라는 곡선을 로그로 매핑하면 선형 회귀가 기울기를 되찾음 (비선형 → 선형대수)", abs(s["기울기"] - s["참"]) < 1e-9)
    검사("함께: 매핑 없이 직선으로 맞추면 잔차가 크게 남음 (선형대수만으로는 비선형이 남는다)", s["매핑없는잔차"] > 1e3 * max(s["매핑잔차"], 1e-15))


def 실행시험():
    r = subprocess.run([sys.executable, "-B", os.path.join(뿌리, "연구", "텐서", "시그마텐서.py")], capture_output=True, text=True, timeout=300)
    검사("실행: 명령줄 시그마텐서.py 가 끝까지 돌고 다섯 절을 모두 찍음", r.returncode == 0 and all(f"[{i}]" in r.stdout for i in range(1, 6)), r.stderr[-300:])
    from 연구.경향 import 경향실행
    줄들 = 경향실행().돌리기("텐서")
    검사("경향: 텐서 주제의 검사가 모두 경향 일치", 줄들 and all(x["판정"] == "경향 일치" for x in 줄들), str([x["판정"] for x in 줄들]))
    from 웹.연구실 import 연구실
    목 = 연구실().목록()
    검사("연구 화면: '텐서 — 시그마 · 헤시안 · 불확정' 주제가 있음", any(x["이름"].startswith("텐서") for x in 목))
    글 = open(os.path.join(뿌리, "README.md"), encoding="utf-8").read()
    검사("README: 시그마 · 헤시안 · 불확정 절과 '선형대수와 산술 텐서 기하를 같이 쓰는 뜻' 이 있음",
        "## 시그마 · 헤시안 텐서 · 불확정" in 글 and "같이 쓰는 뜻" in 글)


if __name__ == "__main__":
    시그마시험(); 헤시안시험(); 불확정시험(); 함께쓰기시험(); 실행시험()  # noqa: E702
    print(f"\n{sum(결과)}/{len(결과)} 통과")
    sys.exit(0 if all(결과) else 1)
