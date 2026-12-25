# [초보 안내] 이 파일은 '비교용' — 판정틀 없이, 흔히 쓰는 방식(다중 상속 믹스인 + super())으로 같은 계산을 짠 것.
# 판정틀과 나란히 놓고 같은 실수를 넣어 보면(비교실험.py), 어느 쪽이 실수를 조용히 넘기는지 비교할 수 있다.
# 믹스인 = 기능 한 조각만 가진 작은 클래스. 여러 개를 다중 상속으로 섞어 쓴다. 섞는 순서는 파이썬의 MRO 규칙이 정한다.
"""일반 믹스인 — 비교용. 같은 계산·같은 패턴을 흔한 방식(템플릿 메서드 + super() 협력 믹스인)으로 짠 것

판정틀과 다른 점: 패턴이 기반 클래스의 훅을 직접 재정의하고, 조합은 다중 상속, 합치는 순서는 MRO가 정한다.
아래의 패턴들은 모두 '올바르게' 짠 버전이다 (실수를 넣은 버전은 비교실험.py 에 있다).
입구 검사는 판정틀과 같은 수준으로 하지 않는다 — 비교는 조합의 실수만 본다.
"""
# deque: 최대 길이 목록
from collections import deque

# numpy
import numpy as np

# 계산.py
import 계산
# 서로소아님 결과 (판정틀과 같은 클래스를 빌려 씀)
from 틀 import 서로소아님


# 기본판정: 모든 믹스인의 부모. 판정 절차와 기본 '훅'(덮어쓸 수 있는 함수)들을 갖는다.
class 기본판정:
    # 기본 차수
    차수 = 2

    # 만들 때 구독자 목록을 비운다
    def __init__(self):
        self.구독자들 = []

    # 판정 절차 (믹스인이 이 함수를 고칠 수도 있다 — 판정틀과의 차이)
    def 판정(self, z, n, p, k):
        # 연산자열 훅으로 (가중, z) 목록을 만든다
        쌍들 = self.연산자열([(1.0, complex(z))])
        # 각 z 에 대해 파데 R(z/n)
        점화 = [(w, 계산.파데(zz / n, self.차수)[0]) for w, zz in 쌍들]
        # 확률이 0~1 사이면 분포 훅, 아니면 한 점
        분포 = self.분포(n, p) if 0 < p < 1 else 계산.한점(n, round(p * n))
        # 종속변수 계산
        결과 = self.종속변수(점화, 분포, n, k)
        # 구독자들에게 알림
        self.통지(결과)
        return 결과

    # 종속변수: 해와 허용·분포로 값을 낸다
    def 종속변수(self, 점화, 분포, n, k):
        # N = 0..n
        N = np.arange(n + 1)
        # 해 = Σ 가중 × R^N 의 실수부
        해 = sum(w * np.power(r, N).real for w, r in 점화)
        # 분포 × 허용
        가중 = 분포 * self.허용(N, k)
        # 남은 것이 없으면 기각처리 훅에게 (다시 함수와 함께)
        if 가중.sum() <= 0:
            return self.기각처리(서로소아님("기준", "서로소인 길이 없음", 기준=k),
                             lambda 새기준: self.종속변수(점화, 분포, n, 새기준))
        # 집계 훅
        return self.집계(가중 / 가중.sum(), 해)

    # 아래부터 기본 훅들 (믹스인이 super() 로 이어서 덮어쓴다)
    # 연산자열 훅: 기본은 그대로
    def 연산자열(self, 쌍들):
        return 쌍들

    # 분포 훅: 이항분포
    def 분포(self, n, p):
        return 계산.이항(n, p)

    # 허용 훅: 서로소
    def 허용(self, N, k):
        return 계산.서로소(N, k)

    # 집계 훅: 가중 평균
    def 집계(self, 가중, 해):
        return float(가중 @ 해)

    # 기각처리 훅: 그대로 기각
    def 기각처리(self, 기각, 다시):
        return 기각

    # 통지: 구독자 함수들을 차례로 부른다
    def 통지(self, 값):
        for f in self.구독자들:
            f(값)


# 켤레평균M: 연산자열 훅을 덮어써 z 와 z̄ 를 반씩
class 켤레평균M(기본판정):
    def 연산자열(self, 쌍들):
        # super() 로 다른 믹스인의 연산자열을 먼저 거친 뒤
        쌍들 = super().연산자열(쌍들)
        return [(w / 2, z) for w, z in 쌍들] + [(w / 2, z.conjugate()) for w, z in 쌍들]


# 주파수이동M: 모든 z 에 iω 더하기
class 주파수이동M(기본판정):
    ω = 0.5

    def 연산자열(self, 쌍들):
        return [(w, z + 1j * self.ω) for w, z in super().연산자열(쌍들)]


# 홀수M: 허용 훅에 홀수 조건을 AND
class 홀수M(기본판정):
    def 허용(self, N, k):
        return super().허용(N, k) & (N % 2 == 1)


# 소수M: 허용 훅에 소수 조건을 AND
class 소수M(기본판정):
    def 허용(self, N, k):
        체 = np.ones(len(N), dtype=bool)
        체[:2] = False
        for q in range(2, int(len(N) ** 0.5) + 1):
            if 체[q]:
                체[q * q::q] = False
        return super().허용(N, k) & 체


# 최빈M: 집계 훅 — 가중 최대 위치의 해
class 최빈M(기본판정):
    def 집계(self, 가중, 해):
        return float(해[int(np.argmax(가중))])


# 중앙값M: 집계 훅 — 누적이 절반에 처음 닿는 위치의 해
class 중앙값M(기본판정):
    def 집계(self, 가중, 해):
        누적 = np.cumsum(가중)
        return float(해[int(np.argmax(누적 >= 누적[-1] / 2))])


# 균등분포M: 분포 훅 — 모두 같은 확률
class 균등분포M(기본판정):
    def 분포(self, n, p):
        return np.ones(n + 1) / (n + 1)


# 적응차수M: 상태 패턴의 믹스인 버전 — 모드에 따라 차수를 바꾼다
class 적응차수M(기본판정):
    def __init__(self):
        # 부모 초기화 (super() 를 빠뜨리면 구독자 목록이 안 생기는 실수가 생길 수 있다)
        super().__init__()
        # 모드와 직전 값
        self._모드, self._직전 = "탐색", None
        # 구독자로 자기 전이 함수를 등록
        self.구독자들.append(self._전이)

    # @property: 함수를 속성처럼 읽게 한다 (self.차수)
    @property
    def 차수(self):
        return 1 if self._모드 == "탐색" else 4

    # _전이: 결과 변화로 모드를 바꾼다 (판정틀 버전과 같은 규칙)
    def _전이(self, 값):
        if not isinstance(값, float):
            return
        변화 = 0.0 if self._직전 is None else abs(값 - self._직전)
        if self._모드 == "탐색" and 변화 > 0.05:
            self._모드 = "정밀"
        elif self._모드 == "정밀" and 변화 < 0.01:
            self._모드 = "탐색"
        self._직전 = 값


# 완화M: 기각되면 기준을 반으로 줄여 다시 (최대 3 번)
class 완화M(기본판정):
    # 판정할 때마다 횟수를 0 으로 (이 초기화를 빠뜨리는 실수가 흔하다)
    def 판정(self, *a):
        self.완화횟수 = 0
        return super().판정(*a)

    # 기각처리 훅
    def 기각처리(self, 기각, 다시):
        # 서로소아님이고 기준이 1 보다 크고 3 번 미만이면
        if isinstance(기각, 서로소아님) and 기각.자료["기준"] > 1 and self.완화횟수 < 3:
            # 횟수 +1
            self.완화횟수 += 1
            # 기준 반으로 다시
            return 다시(기각.자료["기준"] // 2)
        # 아니면 다음 믹스인에게
        return super().기각처리(기각, 다시)


# 관찰M: 결과를 모으는 구독자
class 관찰M(기본판정):
    def __init__(self):
        super().__init__()
        self.값들 = []
        self.구독자들.append(self.값들.append)


# 기록M: 최근 256 개 이력
class 기록M(기본판정):
    def __init__(self):
        super().__init__()
        self.이력 = deque(maxlen=256)
        self.구독자들.append(self.이력.append)


# 표준: 이름 → 믹스인 클래스
표준 = {"켤레평균": 켤레평균M, "주파수이동": 주파수이동M, "홀수": 홀수M, "소수": 소수M, "최빈": 최빈M, "중앙값": 중앙값M,
      "균등분포": 균등분포M, "적응차수": 적응차수M, "완화": 완화M, "관찰": 관찰M, "기록": 기록M}


# 조합(*이름들): 이름들의 믹스인을 다중 상속해 판정기 클래스를 만든다 (없으면 기본판정)
def 조합(*이름들):
    return type("일반_" + "_".join(이름들), tuple(표준[x] for x in 이름들) or (기본판정,), {})
