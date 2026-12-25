# [초보 안내] 공간 모델(로봇/공간/모델3.py)의 변이 시험: 코드를 기계적으로 한 군데씩 틀리게 바꾼 뒤(예: + 를 - 로),
# 공간 시험(test_로봇_공간.py --빠른 — C 커널3 비트 동일·점화식 상한·평면 환원·제동 귀납·관계식)이 그 틀림을 잡는지 센다.
# 변이 장치(자리 찾기·바꾸기·돌리기)는 평면판 로봇_변이.py 의 것을 그대로 쓰고, 대상·시험·검토 목록만 공간용으로 바꾼다.
# 출처: [S31] 변이 시험 (DeMillo·Lipton·Sayward 1978) — 출처.md
"""로봇 공간 변이 시험 — 모델3 에 결함을 심고 공간 시험이 잡는지 잰다 (DB 로봇공간변이)

    python3 로봇_공간변이.py            전체 (변이 자리 모두, 일꾼 2)
    python3 로봇_공간변이.py --표본 40   표본
"""
# 경로
import os
# 임시 폴더 복사·지우기
import shutil
# 실행 시간
import time
# 임시 폴더
import tempfile
# 경로 추가
import sys
# 일꾼 2 개
from concurrent.futures import ThreadPoolExecutor

# 이 폴더를 모듈 검색 경로에
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 평면판 변이 장치
import 로봇_변이 as V  # noqa: E402

# 변이할 파일
V.대상들 = ("로봇/공간/모델3.py",)
# 변이에서 뺄 함수 — 안전 결정에 들어가지 않는 것:
#   역기구학속도·야코비: 제어기(목표 → 명령)용. 명령이 틀려도 결정이 걸러 낸다 (명령은 입력일 뿐)
#   기본환경3·직동팔·환경만들기: 팔 자료를 만드는 함수. 바꾸면 '다른 팔'이 될 뿐 판정 논리의 결함이 아니다
V.제외함수 = {"로봇/공간/모델3.py": {"역기구학속도", "야코비", "기본환경3", "직동팔", "환경만들기"}}
# 모듈 수준의 팔 자료 (_팔6 · _팔7 튜플) 도 같은 까닭으로 뺀다 — 줄 범위를 ast 로 찾는다
def _자료줄():
    import ast
    with open(os.path.join(V.뿌리, "로봇/공간/모델3.py"), encoding="utf-8") as f:
        나무 = ast.parse(f.read())
    return [(x.lineno, x.end_lineno) for x in 나무.body if isinstance(x, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id in ("_팔6", "_팔7") for t in x.targets)]
# 돌릴 시험 (첫 실패에서 끝나는 빠른 모드)
V.시험들 = ("test_로봇_공간.py",)
# 검토한 등가 변이 (검토: Claude — 사람이 확인해 서명해야 함). 돌린 뒤 살아남은 것만 근거와 함께 여기에 적는다
동점 = "비트 단위로 같을 때만 다르고, 바뀐 쪽이 더 엄격(안전 쪽) — 평면 모델의 같은 줄과 같은 근거"
F = "로봇/공간/모델3.py"
V.검토된등가 = [
    (F, "비교", "b[2 * 좌표] >= 한계", "b[2 * 좌표] > 한계", 동점 + " (상자 아래 끝 = 면)"),
    (F, "비교", "b[2 * 좌표 + 1] <= 한계", "b[2 * 좌표 + 1] < 한계", 동점 + " (상자 위 끝 = 면)"),
    (F, "비교", "σ끝 <= 2.0 * 여분 / H * (1.0 - 1e-09)", "σ끝 < 2.0 * 여분 / H * (1.0 - 1e-09)", 동점 + " (σ = 문턱)"),
    (F, "비교", "σ끝 <= 2.0 * 여분 / 곡 * (1.0 - 1e-09)", "σ끝 < 2.0 * 여분 / 곡 * (1.0 - 1e-09)", 동점 + " (σ = 문턱)"),
    (F, "비교", "c) >= c.반지름", "c) > c.반지름", 동점 + " (상자 거리 = 반지름)"),
    (F, "비교", "if not 아래 <= max(0.0, 아래0) + 1e-12", "if not 아래 < max(0.0, 아래0) + 1e-12", 동점 + " (관절 한계 허용 1e−12 경계)"),
    (F, "비교", "if not 위 <= max(0.0, 위0) + 1e-12", "if not 위 < max(0.0, 위0) + 1e-12", 동점 + " (관절 한계 허용 1e−12 경계)"),
    (F, "비교", "최대절대(v) <= env.최대관절속도", "최대절대(v) < env.최대관절속도", 동점 + " (|v| = 최대관절속도 정확히)"),
    (F, "비교", "a[2] * a[2] - 1.0) <= 1e-12", "a[2] * a[2] - 1.0) < 1e-12", 동점 + " (|‖a‖² − 1| = 1e−12 정확히)"),
    (F, "비교", "끝속도상한(env, v) <= env.최대끝속도", "끝속도상한(env, v) < env.최대끝속도", 동점 + " (끝 속도 상한 = 최대끝속도 정확히)"),
]


# 등가근거(변이): 검토 목록과 맞추기 — 긴 줄도 줄 전체(ast.unparse)로 비교한다
#   (평면판은 바뀐 곳 둘레 120 글자만 보는데, 바꾼 조각의 길이가 다르면 창 끝이 어긋나 긴 줄에서 못 맞춘다)
def 등가근거(변이):
    import ast
    import difflib
    파일, 번호, 종류, _ = 변이
    with open(os.path.join(V.뿌리, 파일), encoding="utf-8") as f:
        원 = ast.unparse(ast.parse(f.read())).splitlines()
    새 = V.소스(파일, 번호).splitlines()
    d = [x for x in difflib.unified_diff(원, 새, lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("---", "+++")]
    if len(d) != 2:
        return None
    앞, 뒤 = d[0][1:], d[1][1:]
    for f, k, a, b, 근거 in V.검토된등가:
        if f == 파일 and k == 종류 and a in 앞 and 앞.replace(a, b, 1) == 뒤:
            return 근거
    return None


V.등가근거 = 등가근거


# _돌리기: 평면판과 같되 시험에 --빠른 을 붙인다
def _돌리기(작업, 변이):
    파일, 번호, 종류, 줄 = 변이
    경로 = os.path.join(작업, 파일)
    with open(경로, encoding="utf-8") as f:
        원 = f.read()
    try:
        with open(경로, "w", encoding="utf-8") as f:
            f.write(V.소스(파일, 번호))
        환경 = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        import subprocess
        try:
            r = subprocess.run([sys.executable, "test_로봇_공간.py", "--빠른"], cwd=작업, capture_output=True, text=True,
                               timeout=300, env=환경)
        except subprocess.TimeoutExpired:
            return "잡힘(시간)"
        # 어느 검사가 잡았나 (첫 [실패] 줄)
        잡은 = next((x for x in r.stdout.splitlines() if x.startswith("[실패]")), "")
        return f"잡힘({잡은[5:40]})" if r.returncode != 0 else "살아남음"
    finally:
        with open(경로, "w", encoding="utf-8") as f:
            f.write(원)


def main():
    표본 = int(sys.argv[sys.argv.index("--표본") + 1]) if "--표본" in sys.argv else None
    t = time.perf_counter()
    # 모든 자리에서 팔 자료 줄을 빼고, 표본이면 그 다음에 뽑는다
    import random
    목록, _ = V.변이들(None)
    빼기 = _자료줄()
    목록 = [v for v in 목록 if not any(a <= v[3] <= b for a, b in 빼기)]
    전체 = len(목록)
    if 표본:
        목록 = random.Random(5).sample(목록, min(표본, 전체))
    # --살아남은것만: 지난 전체 실행에서 살아남은 변이만 다시 돌린다 (시험을 더 세게 만든 뒤 — 시험은 더하기만 했으므로
    #   지난번에 잡힌 변이는 여전히 잡힌다). 요약은 지난 전체 결과에 이번 결과를 합쳐 다시 쓴다.
    앞요약 = None
    if "--살아남은것만" in sys.argv:
        import sqlite3
        from 보안 import 저장소
        db = sqlite3.connect(os.path.join(V.뿌리, "판정.db"))
        앞요약 = 저장소.읽기(db, "로봇공간변이", "요약")
        db.close()
        번호들 = {x["번호"] for x in 앞요약["살아남은변이"]}
        목록 = [v for v in 목록 if v[1] in 번호들]
    # 일꾼마다 폴더 복사 (C 커널3 은 복사본 안에서 한 번 빌드된다)
    작업들 = []
    for i in range(2):
        d = tempfile.mkdtemp(prefix=f"공간변이{i}_")
        shutil.copytree(V.뿌리, os.path.join(d, "p"),
                        ignore=shutil.ignore_patterns("__pycache__", "*.db", ".coverage*", "target", "_빌드"))
        작업들.append(os.path.join(d, "p"))

    # 기준선: 변이 없는 원본이 통과해야 한다
    def 기준선(i):
        import subprocess
        return subprocess.run([sys.executable, "test_로봇_공간.py", "--빠른"], cwd=작업들[i], capture_output=True,
                              timeout=600).returncode == 0
    with ThreadPoolExecutor(2) as 풀:
        if not all(풀.map(기준선, range(2))):
            print("기준선 실패: 변이 없는 원본이 시험을 통과하지 못함")
            return False

    def 일꾼(i):
        return [(v, _돌리기(작업들[i], v)) for v in 목록[i::2]]
    with ThreadPoolExecutor(2) as 풀:
        결과 = [x for 묶음 in 풀.map(일꾼, range(2)) for x in 묶음]
    for d in 작업들:
        shutil.rmtree(os.path.dirname(d), ignore_errors=True)
    산 = [v for v, r in 결과 if r == "살아남음"]
    등가 = [(v, V.등가근거(v)) for v in 산]
    검토필요 = [v for v, 근거 in 등가 if 근거 is None]
    # 종류별·잡은 검사별 세기
    종류별, 잡은검사 = {}, {}
    for v, r in 결과:
        종류별.setdefault(v[2], {"전체": 0, "시험이잡음": 0})
        종류별[v[2]]["전체"] += 1
        종류별[v[2]]["시험이잡음"] += r != "살아남음"
        if r != "살아남음":
            잡은검사[r] = 잡은검사.get(r, 0) + 1
    # 살아남은 것만 다시 돌렸으면, 전체 수는 지난 실행의 것을 쓴다
    돌린 = len(결과) if 앞요약 is None else 앞요약["돌린변이"]
    잡음수 = 돌린 - len(산)
    요약 = {"변이자리": 전체, "돌린변이": 돌린, "시험이잡음": 잡음수, "살아남음": len(산),
          "다시돌림": None if 앞요약 is None else len(결과),
          "검토된등가": len(산) - len(검토필요), "검토필요": len(검토필요), "종류별": 종류별, "잡은검사": 잡은검사,
          "점수": round(잡음수 / max(1, 돌린), 4),
          "등가제외점수": round(잡음수 / max(1, 돌린 - (len(산) - len(검토필요))), 4),
          "살아남은변이": [{"자리": f"{v[0]}:{v[3]}", "종류": v[2], "번호": v[1], "차이": V.차이(v[0], v[1]), "등가근거": 근거}
                       for v, 근거 in 등가],
          "초": round(time.perf_counter() - t, 1), "표본": 표본}
    from 보안 import 저장소
    저장소.기록("로봇공간변이", [("표본요약" if 표본 else "요약", 요약)], 비우기=False)
    for x in 요약["살아남은변이"]:
        print(f"  살아남음 {x['자리']} {x['종류']} [{'등가: ' + x['등가근거'][:40] if x['등가근거'] else '검토 필요'}]: {x['차이']}")
    print(f"잡은 검사 {dict(sorted(잡은검사.items(), key=lambda x: -x[1])[:6])}")
    ok = not 검토필요
    print(f"[{'통과' if ok else '실패'}] 공간 변이 {돌린}/{전체}{'' if 앞요약 is None else f' (살아남았던 {len(결과)} 개 다시 돌림)'}: 시험이 잡음 {잡음수} · 살아남음 {len(산)} "
          f"(검토된 등가 {len(산) - len(검토필요)}, 검토 필요 {len(검토필요)}) · 점수 {요약['점수']} · 등가 제외 {요약['등가제외점수']} · "
          f"{요약['초']}초")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
