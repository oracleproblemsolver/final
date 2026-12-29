# [초보 안내] 적분 ∫ₐᵇ f 를 여러 조각 ∫ₓᵢ^ₓᵢ₊₁ f 로 쪼개 따로(병렬로) 계산한 뒤 더한다.
# 적분은 구간에 대해 가법적이라(∫ₐᵇ = Σ∫) 쪼개도 결과가 정확히 같다 — 그래서 컨테이너로 나눠 병렬 판정할 수 있다.
"""분할적분 — 적분 부등식 구간을 조각내 병렬로 더하고, 그 값이 [L, U] 안인지 판정한다 (클라우드 컴퓨트 코어).

    전역상수(피적분함수·구간·분할수)
      → 매개변수: 구간분할이 낳는 서로소 조각 [xᵢ, xᵢ₊₁]           (독립시행에 대응)
      → 비교: 각 조각이 전체를 빈틈·겹침 없이 덮는가 (무결성)
      → 종속변수: 조각마다 독립으로 적분(병렬) → 합산                (종속변수/상속에 대응)
      → return: L ≤ Σ ≤ U 를 판정(참/거짓/미결)

    각 '적분조각' 은 다른 프로세스·다른 컨테이너에서 똑같이 돈다. 분할수를 늘리면 조각이 늘어
    (코어·노드가 있는 만큼) 병렬 성능이 올라가며, 가법성 덕분에 합산 결과는 순차와 동일하다.
    실제 Docker 분할은 배포/분할/, 프로세스 속도 측정은 측정_병렬.py 와 짝을 이룬다.
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import time


# ── 매개변수: 구간을 서로소 조각으로 낳고, 전체를 덮는지 스스로 검사한다 ──────────────
class 구간분할:
    """[a, b] 를 n 개의 서로소 조각으로 나눈다. 조각들이 [a, b] 를 빈틈·겹침 없이 덮어야 합산이 정당하다."""

    def __init__(self, a, b, n):
        # 전역상수
        self.a, self.b, self.n = float(a), float(b), int(n)
        # 매개변수(적분구간): 균등 분할
        h = (self.b - self.a) / self.n
        self.조각들 = [(self.a + i * h, self.a + (i + 1) * h) for i in range(self.n)]

    def 무결성(self):
        """조각들이 [a,b] 를 정확히 타일링하는가 — 시작 a, 끝 b, 이음새가 맞물리고 각 조각이 양의 길이."""
        조 = self.조각들
        시작맞음 = abs(조[0][0] - self.a) < 1e-12
        끝맞음 = abs(조[-1][1] - self.b) < 1e-12
        이음맞음 = all(abs(조[i][1] - 조[i + 1][0]) < 1e-12 for i in range(len(조) - 1))
        양길이 = all(hi - lo > 0 for lo, hi in 조)
        참 = 시작맞음 and 끝맞음 and 이음맞음 and 양길이
        return _무결성결과(참=참, 시작맞음=시작맞음, 끝맞음=끝맞음, 이음맞음=이음맞음, 양길이=양길이)


@dataclass
class _무결성결과:
    참: bool
    시작맞음: bool
    끝맞음: bool
    이음맞음: bool
    양길이: bool


# ── 종속변수: 한 조각의 적분. 다른 프로세스·컨테이너에서 똑같이 도는 독립 객체 ───────────
def _조각적분(일감):
    """프로세스 경계를 넘는 순수 함수: (피적분함수, lo, hi, 격자) → ∫_lo^hi f (중점합).
    모듈 최상위에 두어야 ProcessPoolExecutor(피클)로 넘길 수 있다."""
    f, lo, hi, 격자 = 일감
    h = (hi - lo) / 격자
    s = 0.0
    x = lo + h / 2.0
    for _ in range(격자):
        s += f(x)
        x += h
    return s * h


# ── return: 쪼갠 적분을 더해 [L, U] 안인지 판정한다 ─────────────────────────────
class 분할적분판정:
    """∫_a^b f 를 분할수 조각으로 쪼개 (순차 또는 병렬) 더하고, L ≤ Σ ≤ U 를 판정한다."""

    def __init__(self, 피적분함수, a, b, 하한=None, 상한=None, 분할수=4, 격자=20000):
        self.f = 피적분함수
        self.a, self.b = float(a), float(b)
        self.하한, self.상한 = 하한, 상한
        self.분할수, self.격자 = int(분할수), int(격자)
        self.분할 = 구간분할(self.a, self.b, self.분할수)

    def _일감들(self):
        격자i = max(1, self.격자 // self.분할수)
        return [(self.f, lo, hi, 격자i) for lo, hi in self.분할.조각들]

    def _판정(self, 적분):
        # 구간이 전체를 덮지 못하면(무결성 실패) 합산 자체가 부당 → 미결
        if not self.분할.무결성().참:
            판정 = "미결"
        elif self.하한 is None and self.상한 is None:
            판정 = "미결"      # 비교 기준이 없음 → 값만 보고 보류
        else:
            L = -float("inf") if self.하한 is None else self.하한
            U = float("inf") if self.상한 is None else self.상한
            판정 = "참" if L <= 적분 <= U else "거짓"
        return 판정

    def 순차(self):
        적분 = sum(_조각적분(x) for x in self._일감들())
        return _판정결과(적분=적분, 판정=self._판정(적분), 분할수=self.분할수, 병렬=False)

    def 병렬(self):
        일감 = self._일감들()
        if self.분할수 <= 1:
            적분 = sum(_조각적분(x) for x in 일감)
        else:
            with ProcessPoolExecutor(max_workers=self.분할수) as 풀:
                적분 = sum(풀.map(_조각적분, 일감))
        return _판정결과(적분=적분, 판정=self._판정(적분), 분할수=self.분할수, 병렬=True)

    def 측정(self):
        """순차·병렬을 한 번씩 돌려 값이 같은지와 몇 배 빠른지 잰다 (배수는 환경·코어수 의존)."""
        t0 = time.perf_counter(); 순 = self.순차(); t순 = time.perf_counter() - t0
        t0 = time.perf_counter(); 병 = self.병렬(); t병 = time.perf_counter() - t0
        배수 = round(t순 / t병, 2) if t병 > 0 else float("inf")
        return _측정결과(순차적분=순.적분, 병렬적분=병.적분, 순차초=round(t순, 4), 병렬초=round(t병, 4),
                       배수=배수, 분할수=self.분할수)


@dataclass
class _판정결과:
    적분: float
    판정: str
    분할수: int
    병렬: bool


@dataclass
class _측정결과:
    순차적분: float
    병렬적분: float
    순차초: float
    병렬초: float
    배수: float
    분할수: int


# 메인 클래스는 비워 둔다 (동작은 테스트/호출 쪽에서).
if __name__ == "__main__":
    pass
