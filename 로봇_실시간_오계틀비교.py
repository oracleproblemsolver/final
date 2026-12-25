# [초보 안내] Rust 감시기의 5계 판정이 파이썬 오계안전틀(안전틀5)과 주기마다 같은지 본다.
# 파이썬 닫힌 고리(시뮬5: 이동평균 구동기)를 돌리며 틀에 들어간 것(사건·패킷·목표)과 나온 것(유형·항목·속도)을 줄로 적고,
# 같은 줄을 `rt_monitor frame` 에 넣어(머리 글자 E5) 결과를 한 줄씩 맞대 본다.
# 두 구현은 지난이동을 다른 방법(파이썬: 조각 다항식 표 · Rust: 닫힌 식)으로 구해 끝자리 반올림이 다를 수 있으므로,
# 유형·항목은 글자 그대로, 숫자(속도·육하 값)는 1e−9 상대 오차 안에서 같아야 한다.
# `--황금` 으로 부르면 cargo test 가 쓰는 황금 열(로봇/실시간/tests/황금_오계틀_*.txt)을 만든다.
"""로봇_실시간_오계틀비교 — Rust frame(5계) ≡ 파이썬 오계안전틀 (DB 로봇오계틀비교)"""
import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 로봇_실시간_틀비교 import r, 기록틀  # noqa: E402
from 로봇.공간 import 모델3 as M3  # noqa: E402
from 로봇.공간 import 안전틀3 as T3  # noqa: E402
from 로봇.고차 import 시뮬2 as S  # noqa: E402
from 로봇.오계 import 모델5 as M5  # noqa: E402
from 로봇.오계 import 시뮬5 as S5  # noqa: E402
from 로봇.오계 import 안전틀5 as F5  # noqa: E402
from 로봇.커널.커널5 import 환경배열  # noqa: E402
from 보안 import 저장소  # noqa: E402

루트 = os.path.dirname(os.path.abspath(__file__))
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")
고장종류 = ("공통고착", "고착", "타코고착", "타코편향", "nan", "끊김", "시각역행", "중복", "비상정지", "미끄러짐", "끝고착")
시작 = {6: (0.0, -0.4, 0.9, 0.3, 0.2, 0.1), 7: (0.0, 1.7, 0.0, -1.0, 0.0, 1.3, 0.0), "직동": (0.3, 0.05, 0.3, 0.4, 0.3, 0.2)}


def 팔(이름):
    return M5.환경만들기5(M3.직동팔()) if 이름 == "직동" else M5.기본환경5(이름)


def 에피소드(씨앗, 변조확률=0.02, 주기수=160, 접촉목표=False):
    """5계 에피소드 하나: (입력 줄들, 파이썬 결과들)"""
    rng = random.Random(씨앗)
    이름 = rng.choice((6, 7, "직동"))
    env = 팔(이름)
    q = 시작[이름]
    p = M3.끝위치(env, q)
    목표 = None if rng.random() < 0.1 else (p[0] + rng.uniform(-0.1, 0.1), p[1] + rng.uniform(-0.12, 0.12), p[2] + rng.uniform(-0.06, 0.06))
    if 접촉목표:
        목표 = (p[0], p[1], env.표면높이 - 0.05)
    구들 = ()
    if 목표 is not None and not 접촉목표 and rng.random() < 0.5:
        구들 = (M3.구((p[0] + 목표[0]) / 2, (p[1] + 목표[1]) / 2, (p[2] + 목표[2]) / 2 + 0.05, 0.02),)
    접촉 = 접촉목표 or rng.random() < 0.4
    끝허용 = T3.끝허용_기본(env)
    c = F5.오계안전틀
    힘잔차 = max(c.힘잔차허용, env.강성 * M3.립(env) * c.측정여유 + c.힘잡음한계 + 0.5)
    패턴 = (T3.끝비례제어3,) + ((T3.접촉감속3,) if 접촉 else ())
    # 주기예산은 허용 최대(= 제어 주기). 그래도 시간초과가 난 에피소드는 벽시계 탓이라 비교에서 뺀다
    D = F5.조합5(*패턴, 환경=env, 금지원=구들, 끝허용=끝허용, 힘잔차허용=힘잔차, 주기예산=env.주기)
    assert not D.조합문제, D.조합문제
    추적기 = rng.random() < 0.4
    고장들 = []
    for _ in range(rng.randrange(0, 3)):
        a = rng.randrange(5, 120)
        고장들.append(S.고장(rng.choice(고장종류 if 추적기 else 고장종류[:-1]), a, a + rng.randrange(1, 50)))
    if 접촉목표:
        고장들 = []
    ev = 환경배열(env)
    줄 = [" ".join(["E5", str(len(ev)), *map(r, ev), "2.0", "1" if 접촉 else "0", r(끝허용), r(힘잔차),
                    str(len(구들)), *(r(v) for c in 구들 for v in (c.x, c.y, c.z, c.반지름))])]
    틀기 = 기록틀(D(), 줄, random.Random(씨앗 + 7), 변조확률)
    S5.에피소드(틀기, q, 목표, 주기수=주기수, 고장들=tuple(고장들), 씨앗=씨앗, 편향=rng.random() < 0.5, 추적기=추적기, 구들=구들)
    return 줄, 틀기.결과


def 모으기(씨앗들, **설정):
    """여러 에피소드의 줄과 기대 (시간초과가 난 에피소드는 뺀다 — 벽시계라 재현이 안 됨)"""
    줄들, 기대 = [], []
    for 씨앗 in 씨앗들:
        줄, 결과 = 에피소드(씨앗, **설정)
        if any(x.startswith("시간초과") for x in 결과):
            모으기.뺌 += 1
            continue
        줄들 += 줄
        기대 += 결과
    return 줄들, 기대


모으기.뺌 = 0


def 뜻(x):
    """결과 줄 → (유형·항목, 수들)"""
    a, 사이, v = x.partition(" - ")
    if not 사이:
        a, 사이, v = x.partition(" @ ")
        if 사이:
            칸 = v.split()
            return (a + " @ " + 칸[0], tuple(float(t) for t in 칸[1:]))
    return (a, tuple(float(t) for t in v.split())) if v else (x, ())


def 같음(x, y):
    (a, u), (b, w) = 뜻(x), 뜻(y)
    return a == b and len(u) == len(w) and all(abs(p - q) <= 1e-9 * (1.0 + abs(p)) for p, q in zip(u, w))


def 황금():
    # cargo test·변이 시험이 주기마다 두 채널 결정을 돌리므로 짧게 (넓은 비교는 main 의 56 에피소드)
    a, b = 모으기((3000, 3001, 3002), 주기수=60)       # 직동 · 7축 · 6축
    c, d = 모으기((3100,), 변조확률=0.3, 주기수=60)
    e, f = 모으기((3200,), 접촉목표=True, 주기수=150, 변조확률=0.0)
    폴더 = os.path.join(루트, "로봇", "실시간", "tests")
    with open(os.path.join(폴더, "황금_오계틀_입력.txt"), "w") as fp:
        fp.write("\n".join(a + c + e) + "\n")
    with open(os.path.join(폴더, "황금_오계틀_기대.txt"), "w") as fp:
        fp.write("\n".join(b + d + f) + "\n")
    return len(b + d + f)


def main():
    if "--황금" in sys.argv:
        print("5계 틀 황금 주기", 황금())
        return True
    subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.join(루트, "로봇", "실시간"), timeout=900)
    a, b = 모으기(range(40))
    e, f = 모으기(range(300, 304), 접촉목표=True, 주기수=300, 변조확률=0.0)
    c, d = 모으기(range(500, 512), 변조확률=0.3)
    줄들, 기대 = a + e + c, b + f + d
    세기 = {}
    for x in 기대:
        k = x.split(" - ")[0] if x.startswith("안전명령") else " ".join(x.split()[:2])
        세기[k] = 세기.get(k, 0) + 1
    import time
    t0 = time.perf_counter()
    p = subprocess.run([RT, "frame"], input="\n".join(줄들) + "\n", capture_output=True, text=True, timeout=900)
    주기ms = (time.perf_counter() - t0) / max(1, len(기대)) * 1000      # Rust 감시기 한 주기 평균 (두 채널 결정 포함, 프로세스 시작 포함)
    나온 = p.stdout.strip().split("\n") if p.stdout.strip() else []
    다름 = [(i, x, y) for i, (x, y) in enumerate(zip(기대, 나온)) if not 같음(x, y)]
    ok = p.returncode == 0 and len(나온) == len(기대) and not 다름
    for i, x, y in 다름[:5]:
        print(f"  다름 #{i}: 파이썬 {x[:110]} / Rust {y[:110]}")
    if p.returncode:
        print(p.stderr[-600:])
    print(f"[{'통과' if ok else '실패'}] Rust 5계 틀 ≡ 파이썬 오계안전틀: 에피소드 {56 - 모으기.뺌} (시간초과로 뺌 {모으기.뺌}) · 주기 {len(기대)} · 다름 {len(다름)} · "
          f"Rust 한 주기 평균 {주기ms:.2f} ms · 결과 종류 {len(세기)} {dict(sorted(세기.items(), key=lambda x: -x[1])[:9])}")
    저장소.기록("로봇오계틀비교", [("요약", {"주기": len(기대), "다름": len(다름), "종류": 세기, "통과": ok, "Rust주기ms": round(주기ms, 3)})])
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
