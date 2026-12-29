# [초보 안내] 모든 시험·검증 스크립트를 돌리고 결과를 판정.db 에 기록한다. 'python 전체검증.py' 하나로 프로젝트 전체를 확인한다.
# 서버 코어를 살려 병렬로 돌린다:
#   · 결과(값)만 보는 시험(정확성·퍼징·변이·증명 …)은 코어 수만큼 동시에 — 서로 결과에 영향이 없다.
#   · 시간을 '재는' 시험(가속·실시간 비교·HIL·웹 벽시계 …)은 부하를 받으면 흔들리므로 하나씩, 병렬 묶음이 끝난 뒤에.
#   · 마지막 인증자료_생성(추적표 검사)은 위 기록을 모두 읽으므로 맨 끝에 하나.
# 일꾼 수는 코어 수를 따른다 (환경변수 전체검증_일꾼 또는 --일꾼 로 바꿀 수 있다). 2 코어면 2, 여러 코어면 그만큼.
"""전체검증 — 테스트·근거·확인을 모두 돌리고 판정.db 전체검증 테이블에 남긴다 (코어 수만큼 병렬)

    병렬(값만 보는 것):  test_틀·test_패턴·test_예외목록·위험·확인·test_로봇(_경계·_성질)·로봇_위험·로봇_비교실험 ·
                         퍼징·로봇_퍼징·로봇_커널검증·로봇_변이(48)·test_호환·test_로봇_고차·로봇_고차_퍼징·로봇_증명·
                         로봇_구간검증·로봇_변형검증·로봇_패턴검증·로봇_세션검증·격리검증·로봇_장치특성·로봇_장치검증·
                         test_로봇_공간·로봇_공간증명·로봇_공간구간검증·로봇_공간퍼징·로봇_펌웨어검증·로봇_공간장치검증·
                         로봇_공간변이(40)·test_백엔드·test_웹틀·test_금고·로봇_오계_러스트검증
    직렬(시간 재는 것·내부 병렬):  test_가속·비교실험·자동변이·측정_병렬·로봇_커버리지·로봇_러스트검증·test_웹·test_통합·test_공격·test_통신·test_게임·test_털이·test_사차·test_분할·test_생성·test_텐서·test_과부하·test_나비에차수·test_고차원·test_스핀편향·
                         test_로봇_오계·로봇_실시간_궤적비교·_틀비교·_HIL·_공간틀비교·_공간HIL·_오계틀비교
    마지막:              인증자료_생성 (추적표 검사 — 위 기록을 모두 읽는다)

    Rust 변이 전체(약 1900 개): python 로봇_러스트검증.py --전체   ·   공간 변이 전체: python 로봇_공간변이.py
    로봇_변이 전체(664 자리, 약 17분): python 로봇_변이.py
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

여기 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 여기)

# 값만 보는 시험 — 코어 수만큼 동시에 (서로 결과에 영향 없음). 오래 걸리는 퍼징·변이·증명을 여기 둬야 병렬 이득이 크다.
병렬목록 = ["test_틀.py", "test_패턴.py", "test_예외목록.py", "위험.py", "확인.py", "test_로봇.py", "test_로봇_경계.py",
          "test_로봇_성질.py", "로봇_위험.py", "로봇_비교실험.py",
          "퍼징.py", "로봇_퍼징.py", "로봇_커널검증.py", ("로봇_변이.py", "--표본", "48"), "test_호환.py",
          "test_로봇_고차.py", "로봇_고차_퍼징.py", "로봇_증명.py", "로봇_구간검증.py", "로봇_변형검증.py",
          "로봇_패턴검증.py", "로봇_세션검증.py", "격리검증.py", "로봇_장치특성.py", "로봇_장치검증.py",
          "test_로봇_공간.py", "로봇_공간증명.py", "로봇_공간구간검증.py", "로봇_공간퍼징.py", "로봇_펌웨어검증.py",
          "로봇_공간장치검증.py", ("로봇_공간변이.py", "--표본", "40"),
          "test_백엔드.py", "test_웹틀.py", "test_금고.py", "로봇_오계_러스트검증.py", "소켓배치검증.py"]

# 시간을 재는(부하 받으면 흔들리는) 시험·내부에서 이미 병렬인 시험 — 병렬 묶음이 끝난 뒤 하나씩, 깨끗한 부하에서.
직렬목록 = ["test_가속.py", "비교실험.py", "자동변이.py", "측정_병렬.py", "로봇_커버리지.py", "로봇_러스트검증.py",
          "test_웹.py", "test_통합.py", "test_공격.py", "test_통신.py", "test_게임.py", "test_게임판정.py", "test_이야기.py", "test_털이.py", "test_사차.py", "test_분할.py", "test_생성.py", "test_텐서.py", "test_과부하.py", "test_나비에차수.py", "test_고차원.py", "test_스핀편향.py", "test_로봇_오계.py",
          "로봇_실시간_궤적비교.py", "로봇_실시간_틀비교.py", "로봇_실시간_HIL.py",
          "로봇_실시간_공간틀비교.py", "로봇_실시간_공간HIL.py", "로봇_실시간_오계틀비교.py"]

마지막목록 = ["인증자료_생성.py"]                               # 위의 기록을 모두 읽어 추적표를 검사한다 (맨 끝 하나)


def 일꾼수(기본=None):
    """코어 수를 따른다. 환경변수 전체검증_일꾼 > 인자 > os.cpu_count()."""
    v = os.environ.get("전체검증_일꾼") or 기본
    if v:
        return max(1, int(v))
    return max(1, os.cpu_count() or 2)


# 하나(f): 스크립트 하나를 실행하고 (이름, 통과 여부, 걸린 초, 마지막 출력 줄) 을 돌려준다
def 하나(f):
    f, *인자 = (f,) if isinstance(f, str) else f
    t = time.perf_counter()
    r = subprocess.run([sys.executable, os.path.join(여기, f), *인자], capture_output=True, text=True, cwd=여기)
    줄 = (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1]
    if r.returncode != 0:                                  # 실패는 전체 출력을 남긴다 (흔들리는 실패의 원인을 나중에 볼 수 있게)
        os.makedirs(os.path.join(여기, "실패기록"), exist_ok=True)
        with open(os.path.join(여기, "실패기록", f"{time.strftime('%Y%m%d-%H%M%S')}_{f.replace('.py', '')}.txt"), "w") as 기록:
            기록.write(f"$ {f} {' '.join(인자)}\n반환 {r.returncode}\n--- stdout ---\n{r.stdout}\n--- stderr ---\n{r.stderr}")
    return f, r.returncode == 0, round(time.perf_counter() - t, 1), 줄


def main(인자=None):
    import argparse
    p = argparse.ArgumentParser(description="전체검증 (코어 수만큼 병렬)")
    p.add_argument("--일꾼", type=int, default=None, help="병렬 일꾼 수 (기본: 코어 수)")
    a = p.parse_args(인자)
    n = 일꾼수(a.일꾼)
    결과, 시작 = [], time.perf_counter()
    print(f"코어 {os.cpu_count()} · 병렬 일꾼 {n} 로 돈다 (값만 보는 {len(병렬목록)} 개 병렬, 시간 재는 {len(직렬목록)} 개 직렬)")

    # ① 값만 보는 시험을 코어 수만큼 동시에 — 끝나는 대로 한 줄씩 찍는다
    with ThreadPoolExecutor(n) as 풀:
        미래 = {풀.submit(하나, f): f for f in 병렬목록}
        for fu in as_completed(미래):
            r = fu.result()
            결과.append(r)
            print(f"  [{'통과' if r[1] else '실패'}] {r[0] if isinstance(r[0], str) else r[0]:18} {r[2]:6.1f}s")

    # ② 시간을 재는 시험은 하나씩 (깨끗한 부하)
    for f in 직렬목록:
        r = 하나(f)
        결과.append(r)
        print(f"  [{'통과' if r[1] else '실패'}] {r[0]:18} {r[2]:6.1f}s (직렬)")

    # ③ 마지막: 추적표 검사
    for f in 마지막목록:
        결과.append(하나(f))

    print("\n--- 전체 ---")
    for f, ok, s, 줄 in 결과:
        print(f"[{'통과' if ok else '실패'}] {f:16} {s:6.1f}s  {줄[:160]}")
    통과 = sum(ok for _, ok, _, _ in 결과)
    from 보안 import 저장소
    저장소.기록("전체검증", [(f.replace(".py", ""), {"통과": ok, "초": s, "요약": 줄[:300]}) for f, ok, s, 줄 in 결과])
    print(f"\n{통과}/{len(결과)} 통과 · 벽시계 {time.perf_counter() - 시작:.0f}s")
    return 통과 == len(결과)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
