# [초보 안내] 물리 장치 시뮬레이터(장치.c) 자체를 검증한다: (1) 자체 검사(에너지 보존·RK4 차수 등), (2) 정적 분석(gcc -fanalyzer, clang-tidy) 경고 0, (3) 코드 커버리지 보고.
"""로봇_장치검증 — 물리 장치 시뮬레이터(장치.c) 자체의 검증 (DB 장치검증)

1. 동역학 자체 검사 (--selftest, n = 2..7)
     에너지 보존 (토크·마찰·접촉 0, 2 초): 상대 변화 < 1e-9   → 질량 행렬·코리올리 항이 서로 맞음
     RK4 수렴 차수: 20 ms / 10 ms 오차 비 ≈ 16 (13 ~ 19)       → 4차 적분이 맞게 짜임
     질량 행렬 대칭 (0) · 양의 정부호 (촐레스키 대각 > 0)
     끝 y 야코비안 = 수치 미분 (차 < 1e-7)
     비례 제동 = 파이썬 모델2.제동속도 (비트 단위)
2. 정적 분석: gcc -fanalyzer · clang-tidy (bugprone·cert·clang-analyzer) 경고 0
3. 커버리지: --coverage 로 빌드한 장치로 HIL 11종 + 자체 검사를 돌려 줄·분기 비율을 보고한다
   (오류 처리 줄 — bind 실패·인자 오류 등 — 은 남는다; 목록을 적는다)
한계: 이 검사는 시뮬레이터가 '자기 식대로' 맞게 도는지를 본다. 실제 장비의 동역학과 같은지는 장비 측정이 있어야 한다.
"""
# json
import json
# os
import os
# re: 정규식
import re
# shutil: 파일 복사·지우기
import shutil
# subprocess
import subprocess
# sys
import sys
# tempfile: 임시 폴더
import tempfile

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 장치 빌드·실행 도우미
from 로봇 import 장치 as D  # noqa: E402
# 2계 모델 (제동 비교)
from 로봇.고차 import 모델2 as M  # noqa: E402
# 환경 배열
from 로봇.커널.커널2 import 환경배열  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 장치 소스 경로
소스 = os.path.join(여기, "로봇", "장치", "장치.c")


# 자체검사(): 관절 수 2~7 마다 장치의 --selftest 를 돌려 기준을 넘는지 본다
def 자체검사():
    # 장치 빌드
    exe = D.빌드()
    # 결과
    결과 = []
    # 관절 수마다
    for n in range(2, 8):
        # 환경
        env = M.기본환경2(n)
        # 자체 검사 실행
        r = subprocess.run([exe, "--env", ",".join(map(repr, 환경배열(env))), "--q0", ",".join(["0.1"] * n), "--selftest",
                            "--seed", str(n)], capture_output=True, text=True, timeout=120)
        # JSON 결과
        j = json.loads(r.stdout)
        # 장치의 제동 결과가 파이썬 모델2.제동속도 와 비트까지 같은가
        제동같음 = all(tuple(o) == M.제동속도(env, tuple(v)) for v, o in zip(j["제동"][0::2], j["제동"][1::2]))
        # 에너지 변화 < 1e−9, RK4 오차비 13~19(4 차면 16), 질량 대칭 0, 정부호, 야코비 차 < 1e−7, 제동 같음
        ok = (j["에너지상대변화"] < 1e-9 and 13 <= j["RK4오차비"] <= 19 and j["질량대칭"] == 0 and j["질량정부호최소"] > 0
              and j["야코비안차"] < 1e-7 and 제동같음)
        # 기록
        결과.append({"n": n, **{k: v for k, v in j.items() if k != "제동"}, "제동같음": 제동같음, "통과": ok})
    # 결과 목록
    return 결과


# 정적분석(): 컴파일러의 정적 분석기와 clang-tidy 로 위험한 코드 패턴을 찾는다
def 정적분석():
    # gcc -fanalyzer
    g = subprocess.run(["gcc", "-std=c11", "-O2", "-fanalyzer", "-Wall", "-Wextra", "-c", 소스, "-o", os.devnull],
                       capture_output=True, text=True, timeout=600)
    # 경고 수
    gcc경고 = len(re.findall(r"warning:", g.stderr))
    # clang-tidy (bugprone·cert·clang-analyzer 검사, 몇 가지는 이유를 적고 뺌)
    c = subprocess.run(["clang-tidy", 소스, "--quiet",
                        "--checks=-*,bugprone-*,cert-*,clang-analyzer-*,-bugprone-easily-swappable-parameters,"
                        "-cert-err33-c,-bugprone-narrowing-conversions,-cert-err34-c,-bugprone-implicit-widening-of-multiplication-result,"
                        "-clang-analyzer-security.insecureAPI.DeprecatedOrUnsafeBufferHandling,-bugprone-reserved-identifier,-cert-dcl37-c,-cert-dcl51-cpp",
                        "--", "-std=c11", "-D_POSIX_C_SOURCE=200809L"], capture_output=True, text=True, timeout=600)
    # 경고 목록
    tidy = re.findall(r"^(.*?):(\d+):\d+: warning: (.*)$", c.stdout, re.M)
    # 요약
    return {"gcc_fanalyzer경고": gcc경고, "gcc메시지": g.stderr[-600:] if gcc경고 else "",
            "clang_tidy경고": len(tidy), "clang_tidy": [f"{os.path.basename(a)}:{b} {m}" for a, b, m in tidy[:10]],
            "뺀_검사": "cert-err33-c(printf 반환값) · cert-err34-c(strtod/atoi — 인자 파싱) · 좁히기 변환(-Wconversion 이 따로 봄) · memcpy_s 권고(C11 부록 K, glibc 에 없음) · _POSIX_C_SOURCE 예약어(기능 매크로라 필요)"}


# 커버리지(): 커버리지 계측을 켠 장치로 자체 검사와 HIL 시험을 돌려 실행된 줄·분기 비율을 잰다
def 커버리지():
    # 임시 폴더
    tmp = tempfile.mkdtemp()
    # 계측용 실행 파일
    exe = os.path.join(tmp, "장치_cov")
    # 소스 복사
    shutil.copy(소스, tmp)
    shutil.copy(os.path.join(여기, "로봇", "장치", "sha256.h"), tmp)
    # 복사한 소스
    src = os.path.join(tmp, "장치.c")
    # --coverage 로 빌드
    subprocess.run(["gcc", *D.플래그, "-O0", "--coverage", "-o", exe, src, "-lm"], check=True, cwd=tmp)
    # HIL 시험이 이 실행 파일을 쓰게
    D.실행파일 = exe
    try:
        # 관절 수 2~5 자체 검사
        for n in range(2, 6):
            env = M.기본환경2(n)
            subprocess.run([exe, "--env", ",".join(map(repr, 환경배열(env))), "--q0", ",".join(["0.1"] * n), "--selftest"],
                           capture_output=True, timeout=300, cwd=tmp)
        # HIL 시험 모듈
        import 로봇_실시간_HIL as H
        # HIL 시험 실행
        H.main()
    finally:
        # 원래대로
        D.실행파일 = None
    # gcov 로 커버리지 읽기
    r = subprocess.run(["gcov", "-b", "장치_cov-장치.gcda"], capture_output=True, text=True, cwd=tmp)
    # 줄 비율
    줄 = re.search(r"Lines executed:([\d.]+)% of (\d+)", r.stdout)
    # 분기 비율
    분기 = re.search(r"Taken at least once:([\d.]+)% of (\d+)", r.stdout)
    # 실행 안 된 줄 목록
    안됨 = []
    gcov파일 = os.path.join(tmp, "장치.c.gcov")
    # gcov 결과 파일이 있으면
    if os.path.exists(gcov파일):
        # 줄마다
        for l in open(gcov파일, encoding="utf-8", errors="replace"):
            # '#####' 는 실행 안 된 줄
            m = re.match(r"\s*#####:\s*(\d+):(.*)", l)
            if m:
                안됨.append(f"{m.group(1)}: {m.group(2).strip()[:70]}")
    # 임시 폴더 지우기
    shutil.rmtree(tmp, ignore_errors=True)
    # 결과
    return {"줄%": float(줄.group(1)) if 줄 else 0.0, "줄수": int(줄.group(2)) if 줄 else 0,
            "분기%": float(분기.group(1)) if 분기 else 0.0, "안된줄수": len(안됨), "안된줄": 안됨}


# main
def main():
    # 자체 검사
    자 = 자체검사()
    # 결과 출력
    for r in 자:
        print(f"[{'통과' if r['통과'] else '실패'}] n={r['n']}: 에너지 변화 {r['에너지상대변화']:.1e} · RK4 오차비 {r['RK4오차비']:.2f} · "
              f"질량 대칭 {r['질량대칭']:.0e} 정부호 {r['질량정부호최소']:.3g} · 야코비안 차 {r['야코비안차']:.1e} · 제동=파이썬 {r['제동같음']}")
    # 정적 분석
    정 = 정적분석()
    # 경고 0 이면 통과
    정ok = 정["gcc_fanalyzer경고"] == 0 and 정["clang_tidy경고"] == 0
    # 출력
    print(f"[{'통과' if 정ok else '실패'}] 정적 분석: gcc -fanalyzer 경고 {정['gcc_fanalyzer경고']} · clang-tidy 경고 {정['clang_tidy경고']}"
          + (f" {정['clang_tidy']}" if 정["clang_tidy"] else "") + (f" {정['gcc메시지']}" if 정["gcc메시지"] else ""))
    # 커버리지 (보고용)
    덮 = 커버리지()
    # 출력
    print(f"[보고] 장치 커버리지 (HIL 11종 + 자체 검사): 줄 {덮['줄%']}% / {덮['줄수']} · 분기 {덮['분기%']}% · 안 된 줄 {덮['안된줄수']}")
    for l in 덮["안된줄"][:60]:
        print("     ", l)
    # 자체 검사와 정적 분석이 통과면 성공
    ok = all(r["통과"] for r in 자) and 정ok
    # DB 저장
    저장소.기록("장치검증", [(f"자체.n{r['n']}", r) for r in 자] + [("정적분석", 정), ("커버리지", 덮),
                                                              ("요약", {"통과": ok, "줄%": 덮["줄%"]})])
    # 출력
    print(f"장치 검증: {'통과' if ok else '실패'}")
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
