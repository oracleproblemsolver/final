# [초보 안내] Rust 감시기의 공간(6·7축·직동) 판정이 파이썬 공간안전틀과 주기마다 비트 단위로 같은지 본다.
# 파이썬 닫힌 고리(시뮬3) 를 돌리며 틀에 들어간 것(사건·패킷·목표)과 나온 것(유형·항목·속도)을 줄로 적고,
# 같은 줄을 `rt_monitor frame` 에 넣어(머리 글자 E3) 결과를 한 줄씩 맞대 본다.
# `--황금` 으로 부르면 cargo test 가 쓰는 황금 열(tests/황금_공간틀_*.txt)을 만든다.
"""로봇_실시간_공간틀비교 — Rust frame(공간) ≡ 파이썬 공간안전틀 (DB 로봇공간틀비교)"""
# 파일 경로
import os
# 무작위
import random
# 외부 프로그램 실행
import subprocess
# 경로 추가용
import sys

# 이 폴더를 모듈 검색 경로에
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 평면판 비교의 기록틀 (들어간 것·나온 것을 줄로 적는 껍질) 과 숫자 표기 r
from 로봇_실시간_틀비교 import r, 기록틀  # noqa: E402
# 공간 모델
from 로봇.공간 import 모델3 as M  # noqa: E402
# 공간 닫힌 고리
from 로봇.공간 import 시뮬3 as S3  # noqa: E402
# 공간 안전틀
from 로봇.공간 import 안전틀3 as T  # noqa: E402
# 고장 정의 (평면 시뮬과 같음)
from 로봇.고차 import 시뮬2 as S  # noqa: E402
# 환경 → 배열 (C 커널3 와 같은 순서)
from 로봇.커널.커널3 import 환경배열  # noqa: E402
# 결과 기록 DB
from 보안 import 저장소  # noqa: E402

# 이 파일의 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# Rust 실행 파일
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")
# 무작위로 넣을 고장 종류
고장종류 = ("공통고착", "고착", "타코고착", "타코편향", "nan", "끊김", "시각역행", "중복", "비상정지", "끝고착")
# 팔 세 가지의 시작 자세 (test_로봇_공간 과 같음)
시작 = {6: (0.0, -0.4, 0.9, 0.3, 0.2, 0.1), 7: (0.2, 1.5, 0.3, -1.3, -0.2, 1.1, 0.0), "직동": (0.3, 0.05, 0.3, 0.4, 0.3, 0.2)}


# 팔(이름): 6 · 7 · "직동" → 환경
def 팔(이름):
    return M.직동팔() if 이름 == "직동" else M.기본환경3(이름)


# 에피소드(씨앗, …): 공간 에피소드 하나를 돌려 (입력 줄들, 파이썬 결과들, 고장 종류들)
def 에피소드(씨앗, 변조확률=0.02, 주기수=200, 접촉목표=False):
    # 씨앗 고정 무작위
    rng = random.Random(씨앗)
    # 팔 고르기
    이름 = rng.choice((6, 7, "직동"))
    env = 팔(이름)
    q = 시작[이름]
    # 지금 끝
    p = M.끝위치(env, q)
    # 목표: 끝 근처 (없을 때도 가끔)
    목표 = None if rng.random() < 0.1 else (p[0] + rng.uniform(-0.1, 0.1), p[1] + rng.uniform(-0.12, 0.12), p[2] + rng.uniform(-0.06, 0.06))
    # 접촉목표: 표면 아래 5cm 를 노려 실제로 누르게 한다 (힘 모델·접촉감속 갈래)
    if 접촉목표:
        목표 = (p[0], p[1], env.표면높이 - 0.05)
    # 금지구: 절반은 끝과 목표 사이에 하나
    구들 = ()
    if 목표 is not None and rng.random() < 0.5:
        if not 접촉목표:
            구들 = (M.구((p[0] + 목표[0]) / 2, (p[1] + 목표[1]) / 2, (p[2] + 목표[2]) / 2 + 0.05, 0.02),)
    # 접촉감속 패턴
    접촉 = 접촉목표 or rng.random() < 0.4
    끝허용 = T.끝허용_기본(env)
    # 힘잔차허용: 공간 팔은 립이 커서 관계식(강성·립·측정여유 + 힘잡음한계) 에 맞춰 키운다 (test_로봇_공간 과 같은 값)
    c = T.공간안전틀
    힘잔차 = max(c.힘잔차허용, env.강성 * M.립(env) * c.측정여유 + c.힘잡음한계 + 0.5)
    패턴 = (T.끝비례제어3,) + ((T.접촉감속3,) if 접촉 else ())
    D = T.조합3(*패턴, 환경=env, 금지원=구들, 끝허용=끝허용, 힘잔차허용=힘잔차)
    assert not D.조합문제, D.조합문제
    # 추적기·고장
    추적기 = rng.random() < 0.4
    고장들 = []
    for _ in range(rng.randrange(0, 3)):
        a = rng.randrange(5, 160)
        고장들.append(S.고장(rng.choice(고장종류 if 추적기 else 고장종류[:-1]), a, a + rng.randrange(1, 60)))
    # 접촉 에피소드는 고장 없이 (표면까지 내려가 누르는 갈래를 보려고)
    if 접촉목표:
        고장들 = []
    # E3 줄: 환경 길이, 환경, 이득, 접촉, 끝허용, 힘잔차허용, 구 수, 구들
    ev = 환경배열(env)
    줄 = [" ".join(["E3", str(len(ev)), *map(r, ev), "2.0", "1" if 접촉 else "0", r(끝허용), r(힘잔차),
                    str(len(구들)), *(r(v) for c in 구들 for v in (c.x, c.y, c.z, c.반지름))])]
    # 기록틀로 감싸 돌리기
    틀기 = 기록틀(D(), 줄, random.Random(씨앗 + 7), 변조확률)
    S3.에피소드(틀기, q, 목표, 주기수=주기수, 고장들=tuple(고장들), 씨앗=씨앗, 편향=rng.random() < 0.5, 추적기=추적기, 구들=구들)
    return 줄, 틀기.결과, [g.종류 for g in 고장들]


# 모으기(씨앗들, …): 여러 에피소드의 줄과 기대를 모은다 (시간초과 에피소드는 뺀다 — 벽시계라 재현 안 됨)
def 모으기(씨앗들, **설정):
    줄들, 기대, 뺌 = [], [], 0
    for 씨앗 in 씨앗들:
        줄, 결과, _ = 에피소드(씨앗, **설정)
        if any(x.startswith("시간초과") for x in 결과):
            뺌 += 1
            continue
        줄들 += 줄
        기대 += 결과
    return 줄들, 기대, 뺌


# 결정입력들(개수, 씨앗): 공간 결정 하나하나의 입력 — 면·금지구가 끝 바로 곁에 있게 만들어 경계 갈래를 모두 지나게 한다
def 결정입력들(개수, 씨앗=91):
    rng = random.Random(씨앗)
    # 시험 파일의 무작위 팔 (축·종류·링크 무작위)
    from test_로봇_공간 import 무작위팔
    for k in range(개수):
        # 팔: 기본 6 · 7 · 직동 · 무작위
        종 = k % 4
        env = 팔((6, 7, "직동")[종]) if 종 < 3 else 무작위팔(rng, rng.randrange(3, 8))
        n = len(env.L)
        q = tuple(rng.uniform(lo * 0.8, hi * 0.8) for lo, hi in zip(env.관절하한, env.관절상한))
        p = M.끝위치(env, q)
        # 작업 공간 면을 끝에서 0 ~ 4cm 떨어지게 (좌표마다)
        아래 = tuple(p[i] - rng.uniform(0.0, 0.04) for i in range(3))
        위 = tuple(p[i] + rng.uniform(0.0, 0.04) for i in range(3))
        # 표면은 끝 아래 0 ~ 3cm
        env = env._replace(작업하한=아래, 작업상한=위, 표면높이=p[2] - rng.uniform(0.0, 0.03))
        # 속도: 크기 여러 단계
        크기 = rng.choice((0.02, 0.2, 0.8, 1.2))
        v앞 = tuple(rng.uniform(-크기, 크기) for _ in range(n))
        명령 = tuple(rng.uniform(-크기, 크기) for _ in range(n))
        δ = rng.choice((0.0, 1e-4, 1e-3))
        # 다섯 번에 두 번: 관절 하나를 한계 바로 곁에 둔다 (관절 한계 칸의 갈래를 모두 지나게)
        #   k % 5 == 1 → 한계 안쪽 2cm 에서 한계 쪽으로 움직임,  k % 5 == 3 → 이미 한계 − dj 를 넘은 자리에서 그 관절 속도 0
        if k % 5 in (1, 3):
            j = rng.randrange(n)
            위쪽 = rng.random() < 0.5
            dj = δ + 2 * env.추종오차
            한 = env.관절상한[j] if 위쪽 else env.관절하한[j]
            쪽 = 1.0 if 위쪽 else -1.0
            if k % 5 == 1:
                q = q[:j] + (한 - 쪽 * 0.02,) + q[j + 1:]
                v앞 = v앞[:j] + (쪽 * abs(v앞[j]),) + v앞[j + 1:]
                명령 = 명령[:j] + (쪽 * abs(명령[j]),) + 명령[j + 1:]
            else:
                q = q[:j] + (한 - 쪽 * 0.5 * dj,) + q[j + 1:]
                v앞 = v앞[:j] + (0.0,) + v앞[j + 1:]
                명령 = 명령[:j] + (0.0,) + 명령[j + 1:]
            p = M.끝위치(env, q)
            env = env._replace(작업하한=tuple(p[i] - 0.3 for i in range(3)), 작업상한=tuple(p[i] + 0.3 for i in range(3)),
                               표면높이=p[2] - 0.3)
        # 금지구 0 ~ 2 개 (끝 곁, 반지름보다 조금 바깥)
        구들 = ()
        for _ in range(rng.randrange(0, 3)):
            r = rng.uniform(0.01, 0.04)
            d = [rng.gauss(0, 1) for _ in range(3)]
            m = sum(x * x for x in d) ** 0.5
            거리 = r * rng.uniform(1.02, 2.0)
            구들 += (M.구(*(p[i] + 거리 * d[i] / m for i in range(3)), r),)
        yield env, q, v앞, 명령, δ, 구들


# 결정황금(): tests/황금_공간결정_*.txt — Rust model3 (Libm 은 비트 같음, Own 은 1e−12 안) 이 파이썬 모델3.결정 과 같은가
def 결정황금(개수=800):
    입, 기 = [], []
    for env, q, v앞, 명령, δ, 구들 in 결정입력들(개수):
        s, v, 표, _ = M.결정(env, q, v앞, 명령, δ, 구들)
        ev = 환경배열(env)
        입.append(" ".join([str(len(ev)), *map(r, ev), *map(r, q), *map(r, v앞), *map(r, 명령), r(δ), str(len(구들)),
                           *(r(x) for c in 구들 for x in (c.x, c.y, c.z, c.반지름))]))
        기.append(" ".join([r(s), *map(r, v), "".join("1" if x else "0" for x in 표)]))
    폴더 = os.path.join(루트, "로봇", "실시간", "tests")
    with open(os.path.join(폴더, "황금_공간결정_입력.txt"), "w") as f:
        f.write("\n".join(입) + "\n")
    with open(os.path.join(폴더, "황금_공간결정_기대.txt"), "w") as f:
        f.write("\n".join(기) + "\n")
    # 갈래가 고루 나왔는지 (가능표 칸마다 거짓이 나온 수)
    거짓 = [sum(1 for x in 기 if x.split()[-1][k] == "0") for k in range(6)]
    return len(입), 거짓


# 술어황금(): 면·구 '멀어짐' 술어의 문턱 바로 위·아래 (tests/황금_공간술어.txt)
# 경로 길이 σ 를 이분해 '참인 가장 큰 σ' 와 그 바로 다음 부동소수 σ 를 찾아 둘 다 적는다.
# 문턱 식의 안전 여유 (1 − 1e−9) 같은 아주 작은 상수까지 Rust 가 파이썬과 같은지 본다.
def 술어황금():
    import math
    줄들 = []
    for k, (env, q, v, _, δ, 구들) in enumerate(결정입력들(300, 씨앗=93)):
        # 시험할 술어들: (종류, 매개변수, 파이썬 함수)
        후보 = [(1, (c.x, c.y, c.z, c.반지름), (lambda σ, c=c: M.구가능(env, q, v, δ, σ, c))) for c in 구들]
        for 좌표 in range(3):
            for 아래 in (True, False):
                한 = env.작업하한[좌표] if 아래 else env.작업상한[좌표]
                후보.append((0, (좌표, 1 if 아래 else 0, 한, 0.0),
                           (lambda σ, a=좌표, b=아래, h=한: M.면가능(env, q, v, δ, σ, a, b, h))))
        for 종류, 매, f in 후보:
            lo, hi = 1.0, 50.0
            if not f(lo) or f(hi):
                continue
            # 부동소수 이분: hi 가 lo 바로 다음 수가 될 때까지
            while math.nextafter(lo, math.inf) < hi:
                mid = lo + (hi - lo) / 2
                if mid <= lo or mid >= hi:
                    break
                if f(mid):
                    lo = mid
                else:
                    hi = mid
            ev = 환경배열(env)
            머리 = [str(len(ev)), *map(r, ev), *map(r, q), *map(r, v), r(δ)]
            for σ in (lo, hi):
                줄들.append(" ".join(머리 + [r(σ), str(종류), *map(r, 매), "1" if f(σ) else "0"]))
    with open(os.path.join(루트, "로봇", "실시간", "tests", "황금_공간술어.txt"), "w") as f:
        f.write("\n".join(줄들) + "\n")
    return len(줄들)


# 황금(): cargo test 용 황금 열 (짧게 — 단위 시험이 빨라야 하니까)
def 황금():
    print("공간 결정 황금 (개수, 가능표 칸별 거짓 수)", 결정황금())
    print("공간 술어 문턱 황금 줄", 술어황금())
    a, b, _ = 모으기(range(2000, 2012))
    c, d, _ = 모으기(range(2100, 2104), 변조확률=0.3)
    # 접촉 에피소드 셋 (팔마다) — 400 주기라 표면까지 내려가 누른다
    e, f, _ = 모으기(range(2200, 2203), 접촉목표=True, 주기수=400, 변조확률=0.0)
    a, b = a + e, b + f
    폴더 = os.path.join(루트, "로봇", "실시간", "tests")
    with open(os.path.join(폴더, "황금_공간틀_입력.txt"), "w") as f:
        f.write("\n".join(a + c) + "\n")
    with open(os.path.join(폴더, "황금_공간틀_기대.txt"), "w") as f:
        f.write("\n".join(b + d) + "\n")
    return len(b) + len(d)


# 뜻(x): 결과 줄을 (유형·항목, 수들) 로 — 지수 표기 차이('1e-05' / '1e-5')는 같은 값으로 본다
def 뜻(x):
    a, 사이, v = x.partition(" - ")
    if not 사이:
        a, 사이, v = x.partition(" @ ")
    return (a, tuple(float(t) for t in v.split())) if v else (x, ())


# main(): 60 에피소드 (변조 2%) + 20 에피소드 (변조 30%) 비교
def main():
    if "--황금" in sys.argv:
        print("공간 틀 황금 주기", 황금())
        return True
    # 실행 파일이 없으면 빌드
    if not os.path.exists(RT):
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.join(루트, "로봇", "실시간"), timeout=600)
    a, b, 뺌1 = 모으기(range(60))
    # 접촉 에피소드 6 개
    e, f, 뺌3 = 모으기(range(300, 306), 접촉목표=True, 주기수=400, 변조확률=0.0)
    a, b, 뺌1 = a + e, b + f, 뺌1 + 뺌3
    c, d, 뺌2 = 모으기(range(500, 520), 변조확률=0.3)
    줄들, 기대 = a + c, b + d
    # 결과 종류 세기
    세기 = {}
    for x in 기대:
        k = x.split(" - ")[0] if x.startswith("안전명령") else " ".join(x.split()[:2])
        세기[k] = 세기.get(k, 0) + 1
    # Rust 에 같은 줄 넣기
    p = subprocess.run([RT, "frame"], input="\n".join(줄들) + "\n", capture_output=True, text=True, timeout=600)
    나온 = p.stdout.strip().split("\n") if p.stdout.strip() else []
    다름 = [(i, x, y) for i, (x, y) in enumerate(zip(기대, 나온)) if 뜻(x) != 뜻(y)]
    ok = p.returncode == 0 and len(나온) == len(기대) and not 다름
    for i, x, y in 다름[:5]:
        print(f"  다름 #{i}: 파이썬 {x[:90]} / Rust {y[:90]}")
    if p.returncode:
        print(p.stderr[-600:])
    print(f"[{'통과' if ok else '실패'}] Rust 공간 틀 ≡ 파이썬 공간안전틀: 에피소드 {80 - 뺌1 - 뺌2} (시간초과로 뺌 {뺌1 + 뺌2}) · "
          f"주기 {len(기대)} · 다름 {len(다름)} · 결과 종류 {len(세기)} {dict(sorted(세기.items(), key=lambda x: -x[1])[:8])}")
    저장소.기록("로봇공간틀비교", [("요약", {"주기": len(기대), "다름": len(다름), "뺌": 뺌1 + 뺌2, "종류": 세기, "통과": ok})])
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
