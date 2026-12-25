# [초보 안내] Rust 감시기의 판정 틀(frame.rs)이 파이썬 안전틀2 와 주기마다 똑같은 결과를 내는지 비교한다.
# 파이썬으로 에피소드 300 개를 돌리며 틀에 들어간 입력을 줄로 적고 결과를 기록한 다음, 같은 줄들을 Rust 에 넣어 결과를 맞춰 본다. --황금 이면 cargo test 용 황금 파일을 만든다.
"""로봇_실시간_틀비교 — Rust 감시기의 판정 틀(frame.rs) 이 파이썬 안전틀2 와 주기마다 같은지 (비트 단위)

파이썬 닫힌 고리(시뮬2) 에피소드를 돌리며 틀에 들어간 모든 것(원점·비상정지·해제 사건, 패킷, 목표)과
파이썬 틀의 결과(유형·항목·속도)를 기록한 뒤, 같은 열을 `rt_monitor frame` 에 넣어 결과를 줄마다 비교한다.
에피소드: n = 2..5, 끝비례제어 (+ 접촉감속2 · 금지원 · 끝 추적기 무작위), 고장 무작위 (단일·이중·비상정지 포함).
파이썬 쪽이 시간초과(주기예산 10ms, 벽시계) 를 낸 에피소드는 비교에서 빼고 수를 보고한다.
"""
# os
import os
# random
import random
# subprocess
import subprocess
# sys
import sys

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 틀 패키지
import 틀  # noqa: E402
# 안전명령 결과 타입
from 로봇.결과 import 안전명령  # noqa: E402
# 2계 모델
from 로봇.고차 import 모델2 as M  # noqa: E402
# 2계 시뮬레이터
from 로봇.고차 import 시뮬2 as S  # noqa: E402
# 2계 안전틀
from 로봇.고차 import 안전틀2 as T  # noqa: E402
# 환경 배열
from 로봇.커널.커널2 import 환경배열  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# 감시기 경로
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")
# 무작위로 고를 고장 종류
고장종류 = ("공통고착", "고착", "타코고착", "타코편향", "nan", "끊김", "시각역행", "중복", "비상정지", "끝고착")


# r(x): 실수를 정확한 글자로
def r(x):
    return repr(float(x))


# 기록틀: 파이썬 판정기를 감싸서 들어간 것(입력)과 나온 것(결과)을 줄로 적는다
class 기록틀:
    """파이썬 틀을 감싸 들어간 것과 나온 것을 줄로 적는다"""

    # 만들기
    def __init__(self, 안, 줄, rng=None, 변조확률=0.0):
        # 진짜 판정기, 줄 목록, 결과 목록
        self._안, self.줄, self.결과 = 안, 줄, []
        # 변조용 난수와 확률
        self._rng, self._변조확률 = rng, 변조확률

    # __getattr__: 없는 속성은 진짜 판정기에서 찾는다
    def __getattr__(self, k):
        return getattr(self._안, k)

    # 일괄판정: 사건(원점·해제·비상정지)을 줄로 적고 진짜에 넘긴다
    def 일괄판정(self, 주기들):
        # 사건마다
        for x in 주기들:
            # 원점
            if x.종류 == "원점":
                # 값
                q, 타코, t = x.값
                # O 줄
                self.줄.append(" ".join(["O", r(t), *map(r, q), *map(r, 타코)]))
            # 해제
            elif x.종류 == "해제":
                # R 줄
                self.줄.append("R")
            # 비상정지
            elif x.종류 == "비상정지":
                # S 줄
                self.줄.append("S")
        # 진짜 판정
        return self._안.일괄판정(주기들)

    # _변조: 일부러 패킷·목표를 망가뜨려 모든 검사 갈래를 지나게 한다
    def _변조(self, m, 목표):
        """검문·상태 검사의 모든 갈래를 지나도록 패킷·목표를 일부러 망가뜨린다 (두 틀에 똑같이 들어간다)"""
        # NaN, 관절 수
        nan, n = float("nan"), len(m.qa)
        # 망가뜨릴 종류
        종류 = self._rng.choice(("시각nan", "각도", "qa_nan", "타코", "실행", "힘범위", "끝범위", "끝어긋남", "적용뒤로",
                               "목표", "값튐", "힘잔차", "먼미래", "채널", "적용모름", "실행어긋남"))
        # 시각 NaN
        if 종류 == "시각nan":
            m = m._replace(시각=nan)
        # 각도 크게
        elif 종류 == "각도":
            m = m._replace(qa=(m.qa[0] + 7.0,) + m.qa[1:])
        # 두 번째 채널 NaN
        elif 종류 == "qa_nan":
            m = m._replace(qb=m.qb[:-1] + (nan,))
        # 타코 무한대
        elif 종류 == "타코":
            m = m._replace(타코=(float("inf"),) + m.타코[1:])
        # 설정 속도 아주 큼
        elif 종류 == "실행":
            m = m._replace(실행=(50.0,) + m.실행[1:])
        # 힘 범위 밖
        elif 종류 == "힘범위":
            m = m._replace(힘=1e6)
        # 끝 범위 밖
        elif 종류 == "끝범위":
            m = m._replace(끝=(5.0,) + (0.0,) * (self._안.모델.차원 - 1))   # 좌표 수는 틀의 모델(평면 2 · 공간 3)이 정한다
        # 끝 위치 어긋남
        elif 종류 == "끝어긋남":
            p = self._안.모델.끝위치(self._안.환경, m.qa)
            m = m._replace(끝=(p[0] + 0.05,) + tuple(p[1:]))   # x 만 5cm 어긋난 추적기 값
        # 적용 번호 뒤로
        elif 종류 == "적용뒤로" and m.적용 and m.적용 >= 3:
            m = m._replace(적용=m.적용 - 3)
        # 목표 이상
        elif 종류 == "목표":
            목표 = ((nan,) if self._rng.random() < 0.5 else (20.0,)) + (0.0,) * (self._안.모델.차원 - 1)
        # 값 튐
        elif 종류 == "값튐":
            m = m._replace(qa=tuple(x + 0.05 for x in m.qa), qb=tuple(x + 0.05 for x in m.qb))
        # 힘 잔차
        elif 종류 == "힘잔차":
            m = m._replace(힘=m.힘 + 9.0)
        # 먼 미래 시각
        elif 종류 == "먼미래":
            m = m._replace(시각=m.시각 + 300.0)
        # 구동 어긋남
        elif 종류 == "실행어긋남":
            m = m._replace(실행=(m.실행[0] + 0.001,) + m.실행[1:])
        # 모르는 적용 번호
        elif 종류 == "적용모름":
            m = m._replace(적용=(m.적용 or 0) + 1000)
        # 채널 차
        elif 종류 == "채널":
            m = m._replace(qa=(m.qa[0] + 0.01,) + m.qa[1:])
        # 결과
        return m, 목표

    # 판정: 패킷을 P 줄로 적고 진짜 판정기로 판정한 뒤 결과를 글자로 적는다
    def 판정(self, 패킷, 목표=None):
        # 측정 구조로
        m = T.측정2(*패킷) if not isinstance(패킷, T.측정2) else 패킷
        # 확률에 따라 변조
        if self._rng is not None and self._rng.random() < self._변조확률:
            # 변조
            m, 목표 = self._변조(m, 목표)
            # 그 패킷으로
            패킷 = m
        # P 줄 칸들
        부분 = ["P", r(m.시각), *map(r, m.qa), *map(r, m.qb), r(m.힘), *map(r, m.타코), *map(r, m.실행)]
        # 끝 추적기
        부분 += ["1", *map(r, m.끝)] if m.끝 is not None else ["0"]
        # 숫자가 아니면
        if not all(isinstance(x, (int, float)) for x in (m.시각, m.힘, *m.qa, *m.qb, *m.타코, *m.실행)):
            # 기록 불가
            raise TypeError("숫자만 기록할 수 있음")
        # 적용 번호
        부분 += [str(-1 if m.적용 is None else m.적용)]
        # 목표
        부분 += ["1", *map(r, 목표)] if 목표 is not None else ["0"]
        # 줄 추가
        self.줄.append(" ".join(부분))
        # 진짜 판정
        x = self._안.판정(패킷, 목표)
        # 안전명령이면
        if isinstance(x, 안전명령):
            # 속도 기록
            self.결과.append("안전명령 - " + " ".join(repr(v) for v in x.속도))
        # 판정예외면
        else:
            # 육하원칙 정보
            육 = x.자료.get("육하") if isinstance(x, 틀.판정예외) else None
            # 위치 정보가 있으면
            if 육 and 육.get("어디서"):
                # 자세히
                self.결과.append(f"{type(x).__name__} {x.항목} @ {육['어디서'].split()[-1]} {육['얼마나']['값']!r} {육['얼마나']['한계']!r}")
            # 아니면
            else:
                # 종류와 항목
                self.결과.append(f"{type(x).__name__} {getattr(x, '항목', '')}")
        # 결과
        return x


# 에피소드: 무작위 설정으로 파이썬 닫힌 고리 한 번을 돌리고 (줄들, 결과들, 고장들) 을 낸다
def 에피소드(씨앗, 변조확률=0.02, 강제고장=None, 목표없음=False):
    # 난수
    rng = random.Random(씨앗)
    # 관절 수
    n = rng.choice((2, 3, 3, 4, 5))
    # 환경
    env = M.기본환경2(n)
    # 금지원 (반반)
    원들 = (M.원(0.45, -0.20, 0.03), M.원(0.25, -0.22, 0.025)) if rng.random() < 0.5 else ()
    # 접촉 패턴 여부
    접촉 = rng.random() < 0.4
    # 끝 허용
    끝허용 = max(0.004, M.립(env) * (T.가속안전틀.채널허용 / 2 + T.가속안전틀.잡음한계) + T.가속안전틀.끝잡음한계 + 1e-4)
    # 패턴
    패턴 = (T.끝비례제어,) + ((T.접촉감속2,) if 접촉 else ())
    # 판정기 클래스
    D = T.조합(*패턴, 환경=env, 금지원=원들, 끝허용=끝허용)
    # 조합 문제가 없어야
    assert not D.조합문제, D.조합문제
    # 시작 자세 찾기
    while True:
        # 무작위 자세
        q = tuple(rng.uniform(lo * 0.5, hi * 0.5) for lo, hi in zip(env.관절하한, env.관절상한))
        # 끝 위치
        x, y = M.끝위치(env, q)
        # 안쪽이면
        if env.작업하한[0] + 0.05 < x < env.작업상한[0] - 0.05 and env.표면높이 + 0.03 < y < env.작업상한[1] - 0.05 \
                and all(((x - c.x) ** 2 + (y - c.y) ** 2) ** 0.5 > c.반지름 + 0.02 for c in 원들):
            # 그만
            break
    # 목표 (없음 시험 가능)
    목표 = None if 목표없음 else (rng.uniform(0.2, 0.65), rng.uniform(-0.3, 0.3))
    # 추적기
    추적기 = rng.random() < 0.4
    # 고장 목록
    고장들 = []
    # 0~2 개
    for _ in range(rng.randrange(0, 3)):
        # 시작
        a = rng.randrange(5, 220)
        # 고장 추가
        고장들.append(S.고장(rng.choice(고장종류 if 추적기 else 고장종류[:-1]), a, a + rng.randrange(1, 80)))
    # 강제 고장이면
    if 강제고장 is not None:
        # 그것으로
        고장들 = list(강제고장)
    # E 줄 (환경·설정)
    줄 = [" ".join(["E", str(len(환경배열(env))), *map(r, 환경배열(env)), "2.0", "1" if 접촉 else "0", r(끝허용),
                    str(len(원들)), *(r(v) for c in 원들 for v in (c.x, c.y, c.반지름))])]
    # 기록틀
    틀기 = 기록틀(D(), 줄, random.Random(씨앗 + 7), 변조확률)
    # 시뮬레이션
    S.에피소드(틀기, q, 목표, 주기수=250, 고장들=tuple(고장들), 씨앗=씨앗, 편향=rng.random() < 0.5, 추적기=추적기, 원들=원들)
    # 결과
    return 줄, 틀기.결과, [g.종류 for g in 고장들]


# 황금: cargo test 용 황금 파일 만들기
def 황금(에피소드수=40):
    """cargo test 용 황금 열: 로봇/실시간/tests/황금_틀_*.txt"""
    # 줄, 기대
    줄들, 기대 = [], []
    # 특별 에피소드들 (이중 고장·목표 없음·변조 많음 등)
    특별 = [dict(강제고장=(S.고장("공통고착", 60, 250), S.고장("타코고착", 60, 250))),   # 명령적분
            dict(목표없음=True), dict(변조확률=0.15), dict(변조확률=0.15), dict(변조확률=0.3), dict(변조확률=0.3)]
    # 씨앗마다
    for 씨앗 in range(1000, 1000 + 에피소드수 + len(특별)):
        # 에피소드
        줄, 결과, _ = 에피소드(씨앗, **(특별[씨앗 - 1000 - 에피소드수] if 씨앗 >= 1000 + 에피소드수 else {}))
        # 시간초과가 없으면
        if not any(x.startswith("시간초과") for x in 결과):
            # 넣기
            줄들 += 줄
            기대 += 결과
    # 경계 탐침
    import 로봇_실시간_경계 as 경계
    # 만들기
    a, b = 경계.전부()
    # 추가
    줄들 += a
    기대 += b
    # 폴더
    폴더 = os.path.join(루트, "로봇", "실시간", "tests")
    # 만들기
    os.makedirs(폴더, exist_ok=True)
    # 입력 파일
    with open(os.path.join(폴더, "황금_틀_입력.txt"), "w") as f:
        f.write("\n".join(줄들) + "\n")
    # 기대 파일
    with open(os.path.join(폴더, "황금_틀_기대.txt"), "w") as f:
        f.write("\n".join(기대) + "\n")
    # 개수
    return len(기대)


# main
def main():
    # --황금 이면
    if "--황금" in sys.argv:
        # 황금 만들기
        print("틀 황금 주기", 황금())
        return True
    # 감시기가 없으면 빌드
    if not os.path.exists(RT):
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.join(루트, "로봇", "실시간"), timeout=600)
    # 줄, 기대, 뺀 수, 에피소드 수
    줄들, 기대, 뺌, 에피 = [], [], 0, 0
    # 결과 종류별 수
    세기 = {}
    # 300 에피소드
    for 씨앗 in range(300):
        # 실행
        줄, 결과, 고장 = 에피소드(씨앗)
        # 시간초과(벽시계)가 있으면
        if any(x.startswith("시간초과") for x in 결과):
            # 비교에서 빼기
            뺌 += 1
            continue
        # 센다
        에피 += 1
        # 줄 추가
        줄들 += 줄
        # 기대 추가
        기대 += 결과
        # 결과 종류 세기
        for x in 결과:
            k = x.split(" - ")[0] if x.startswith("안전명령") else " ".join(x.split()[:2])
            세기[k] = 세기.get(k, 0) + 1
    # 경계 탐침
    import 로봇_실시간_경계 as 경계
    # 추가
    a, b = 경계.전부()                                 # 문턱 바로 위·아래 탐침 (n = 2..5 × 기본·접촉·가장자리)
    줄들 += a
    기대 += b
    # Rust frame 모드로 한꺼번에
    p = subprocess.run([RT, "frame"], input="\n".join(줄들) + "\n", capture_output=True, text=True, timeout=600)
    # Rust 결과 줄들
    나온 = p.stdout.strip().split("\n") if p.stdout.strip() else []
    # 뜻(x): 결과 글자를 (종류, 숫자들) 로 — 숫자 표기 차이를 없애고 비교
    def 뜻(x):   # 유형·항목과 속도 또는 육하 (수는 float 로 — 지수 표기 차이 '1e-05' / '1e-5' 는 같은 값)
        a, 사이, v = x.partition(" - ")
        if not 사이:
            a, 사이, v = x.partition(" @ ")
        return (a, tuple(float(t) for t in v.split())) if v else (x, ())

    # 다른 줄 찾기
    다름 = [(i, a, b) for i, (a, b) in enumerate(zip(기대, 나온)) if 뜻(a) != 뜻(b)]
    # 모두 같으면 통과
    ok = p.returncode == 0 and len(나온) == len(기대) and not 다름
    # 다른 예 출력
    for i, a, b in 다름[:5]:
        print(f"  다름 #{i}: 파이썬 {a[:90]} / Rust {b[:90]}")
    # 출력
    print(f"[{'통과' if ok else '실패'}] Rust 틀 ≡ 파이썬 안전틀2: 에피소드 {에피} (시간초과로 뺌 {뺌}) · 주기 {len(기대)} · "
          f"다름 {len(다름)} · 결과 종류 {len(세기)} {dict(sorted(세기.items(), key=lambda x: -x[1])[:8])}")
    # DB 저장
    저장소.기록("로봇틀비교", [("요약", {"에피소드": 에피, "뺌": 뺌, "주기": len(기대), "다름": len(다름), "종류": 세기, "통과": ok})])
    # 결과
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
