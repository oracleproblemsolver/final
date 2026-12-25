# [초보 안내] Rust 실시간 감시기의 시험이 충분한지 검증한다: (1) cargo test 통과, (2) clippy 경고 0, (3) 커버리지 — 안 닿은 줄은 근거 있는 예외여야,
# (4) 변이 시험 — 코드를 일부러 조금씩 바꿔(변이) 시험이 잡는지 본다. 살아남은 변이는 '결과가 같아서 잡을 수 없는' 등가 변이로 검토되어 있어야 한다.
# 출처: [S32] cargo-mutants, [S33] clippy·cargo-llvm-cov, [S31] 변이 시험 — 출처.md
"""로봇_러스트검증 — 실시간 감시기(Rust) 의 시험 충분성: 커버리지 · 변이 시험 · clippy (DB 로봇러스트변이)

1. cargo test (단위 시험 + 파이썬 안전틀2·모델2 에서 만든 황금 열 비교)
2. clippy -D warnings
3. 커버리지 (-C instrument-coverage, LLVM 20 의 llvm-profdata/llvm-cov 가 있을 때):
     frame.rs · model.rs · trig.rs · sha.rs 의 닿지 않은 줄은 아래 '근거 있는 예외' 에 있어야 한다.
     main.rs 는 소켓·시계 입출력이라 HIL(로봇_실시간_HIL) 이 덮는다 — 비율만 보고.
4. 변이 시험 (cargo-mutants): 살아남은 변이는 '검토한 등가 변이' 목록에 있어야 한다.
     전체 (약 1100 개, 2 코어 30 분): python 로봇_러스트검증.py --전체
     전체검증에서는 직전 전체 결과(판정.db)를 쓰고, 소스가 바뀌었으면 '다시 돌려야 함' 으로 실패한다.
"""
# hashlib: 소스 해시
import hashlib
# json
import json
# os
import os
# re
import re
# shutil
import shutil
# subprocess
import subprocess
# sys
import sys
# tempfile
import tempfile

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# Rust 크레이트 폴더
크레이트 = os.path.join(루트, "로봇", "실시간")
# C 커널 (Rust 가 함께 빌드)
커널 = os.path.join(루트, "로봇", "커널", "안전커널2.c")
# 공간 C 커널3 (복사된 크레이트에서도 찾을 수 있게 절대 경로로 넘긴다)
커널3 = os.path.join(루트, "로봇", "커널", "안전커널3.c")
# 5계 C 커널5 와 Rust 5계 채널 크레이트 (감시기가 path 의존으로 쓴다)
커널5 = os.path.join(루트, "로봇", "커널", "안전커널5.c")
크레이트5 = os.path.join(루트, "로봇", "실시간5", "src", "lib.rs")
# LLVM 도구 경로
LLVM = "/usr/lib/llvm-20/bin"
# 커버리지·변이 대상 파일
대상 = ("src/frame.rs", "src/model.rs", "src/model3.rs", "src/trig.rs", "src/sha.rs", "src/five.rs")

# 커버리지 예외: (앞 줄, 그 줄) → 왜 닿지 않아도 되는지
# 닿지 않는 줄의 근거 (앞 줄, 그 줄) — 앞 줄까지 맞춰 같은 모양의 다른 줄과 헷갈리지 않게
# 예외 사전
커버리지예외 = {
    ("if model::maxabs(&cum) > self.cfg.cum_limit {", "let dc: Vec<f64> = cum.iter().map(|x| x.abs()).collect();"):
        "기본 설정에서 값튐·명령적분 검사에 포함됨 — 로봇_증명 P10",
    ("let dc: Vec<f64> = cum.iter().map(|x| x.abs()).collect();",
     'self.detail = Some(detail("엔코더 또는 구동기", "누적잔차", p.t, &dc, self.cfg.cum_limit, "감쇠 누적 잔차 > 한계"));'):
        "기본 설정에서 값튐·명령적분 검사에 포함됨 — 로봇_증명 P10",
    ('self.detail = Some(detail("엔코더 또는 구동기", "누적잔차", p.t, &dc, self.cfg.cum_limit, "감쇠 누적 잔차 > 한계"));',
     'return err("센서고장", "누적잔차");'):
        "기본 설정에서 값튐·명령적분 검사에 포함됨 — 로봇_증명 P10",
    ("if rc < 0 {", "return Err(());"): "C 커널 입력 오류(rc<0): 틀이 n ≤ 8·유한 값을 먼저 검사하므로 닿지 않음",
    ("if unsafe { sk2_table(cfg.envv.as_ptr(), n as i32, q.as_ptr(), b.v.as_ptr(), d, c.as_ptr(), nc, fa.as_mut_ptr()) } < 0 {",
     "return Err(());"): "C 가능표 입력 오류: 위와 같음",
    ("if unsafe { sk3_table(sp.envv.as_ptr(), n as i32, q.as_ptr(), b.v.as_ptr(), d, c.as_ptr(), ns, fa.as_mut_ptr()) } < 0 {",
     "return Err(());"): "C 커널3 가능표 입력 오류: Space3 가 형식(16+10n·유한·종류·단위 축)을 먼저 검사하므로 닿지 않음",
    ("if hh <= 0.0 {", "return true;"): "hh = 0 이면 v = 0 이고 그때 여유 ≤ 0 이라 앞에서 거짓을 돌려줌 (닿지 않는 방어)",
    ("if curv <= 0.0 {", "return true;"): "curv = 0 이면 v = 0 — 위와 같음",
}

# 등가 변이 목록: (원래 줄 조각, 변이 설명 조각) → 왜 살아남아도 되는지
# 검토한 등가 변이 (살아남아도 되는 것): (원래 줄에 든 글, 변이 설명에 든 글) → 근거
# 문턱 동점 설명 (같이 쓰는 글)
동점 = "문턱 동점: 측정값이 문턱과 비트까지 같을 때만 갈림 — 명세는 '>' (같으면 통과); 실수 측정에서 확률 0, 양쪽 다 여유 안"
# 등가 변이 사전
등가변이 = {
    # 시험 전용 고장 주입 코드 (cfg(test)) — 바꿔도 여전히 채널 B 를 틀리게 만든다
    ("b.s = 0.5 * b.s + 0.25;", ""): "시험 전용 고장 주입 (cfg(test))",
    ("b.v[0] += 1e-9;", ""): "시험 전용 고장 주입 (cfg(test))",
    # 닿지 않는 이중 방어 — 로봇_증명 P10
    ("CUM_DECAY * pr.cum[i] + (q[i] - pred[i])", ""): "누적잔차: 기본 설정에서 값튐·명령적분에 포함 (P10)",
    ("if model::maxabs(&cum) > self.cfg.cum_limit {", ""): "누적잔차: 기본 설정에서 값튐·명령적분에 포함 (P10)",
    # 문턱 동점 (> ↔ >=) — 쉽게 만들 수 있는 채널·값튐·힘 동점은 단위 시험으로 잡았고, 나머지는 합성 값이라 동점을 만들 수 없음
    ("> CHANNEL_TOL {", "with >="): 동점, ("> JUMP_TOL {", "with >="): 동점, ("> self.cfg.force_resid {", "with >="): 동점,
    ("> self.cfg.tip_tol {", "with >="): 동점, ("if diff > MEAS_MARGIN + dint {", "with >="): 동점,
    ("if dint > MAX_WIDTH {", "with >="): 동점, ("if diff_ref > dref + NOISE_LIMIT {", "with >="): 동점,
    ("(s - b.s).abs() > 1e-12", "with >="): "두 채널 차 허용 1e−12 의 동점 — 차가 정확히 1e−12 일 때만 갈림",
    ("if !x.is_finite() || x.abs() > 823_549.6 {", "with >="): 동점,
    # 공간 (model3.rs) — 같은 꼴의 동점
    ("ax[2] * ax[2] - 1.0).abs() > 1e-12 {", "with >="): "단위 축 검사: |‖a‖² − 1| 이 정확히 1e−12 일 때만 갈림 (동점)",
    ("if 0.0 > t {", "with >="): "boxdist: t = 0 이면 0 으로 바꿔도 같은 값 (−0 도 제곱하면 같음)",
    ("if ctr[i] - b[i][1] > t {", "with >="): "boxdist: 같은 값이면 어느 쪽을 골라도 같은 값",
    # 같은 값을 돌려주는 동점
    ("if b < a {", "with <="): "pymin: 같은 두 값이면 어느 쪽을 골라도 같은 값 (부호 있는 0 은 뒤 계산에서 같은 결과)",
    ("if b > a {", "with >="): "pymax: 위와 같음",
    ("if x.abs() > m {", "with >="): "maxabs: 같은 크기면 같은 값",
    ("if d > a {", "with >="): "율제한: d = a 이면 a 로 바꿔도 같은 값",
    ("if d < -a {", "with <="): "율제한: d = −a 이면 −a 로 바꿔도 같은 값",
    # 대수적으로 같은 식
    ("sum += v[j];", "with -="): "끝속도상한: |Σ v| = |−Σ v| — 절댓값이라 부호가 무관",
    ("Ok((s, v, rc == 1 && b.ok))", "with ||"): "두 채널 가능표가 같음을 바로 앞에서 확인하므로 rc==1 ⇔ b.ok",
    ("let full = buf.len() / 64 * 64;", ""): "남은 바이트를 마지막 덧붙이기 단계가 모두 처리 — 처리 시점만 달라짐",
    ("let ch = (v[4] & v[5]) ^ (!v[4] & v[6]);", "with |"): "Ch: 두 항의 비트가 겹치지 않아 ^ = |",
    ("let mj = (v[0] & v[1]) ^ (v[0] & v[2]) ^ (v[1] & v[2]);", "with |"): "Maj: (a&b)|(a&c)|(b&c) 와 같은 표준 항등식",
    ("let w = 1.0 - hz;", ""): "k_cos 의 보정 합산: w 를 바꿔도 다음 줄의 (1−w)−hz 가 그 차를 되돌림 (대수적으로 같음, 반올림 1 ulp 안)",
    ("w + (((1.0 - w) - hz) + (z * r - x * y))", ""): "k_cos 보정 항 — 위와 같음",
    ("if !iy {", "delete !"): "k_sin: y = 0 일 때 두 갈래 식이 대수적으로 같음 (반올림 1 ulp 안 — 시험이 1 ulp 로 묶음)",
    # 축약 정밀도 단계: 바꾸면 더 정확하거나 1 ulp 안 — 채널 B 요구(결정 1e−12 일치)에 영향 없음, 시험이 libm 과 1 ulp 로 묶음
    ("if j - exp_bits(y0) > 16 {", ""): "Cody-Waite 둘째 단계 선택: 바꾸면 더 정확해지거나 1 ulp 안",
    ("if j - exp_bits(y0) > 49 {", ""): "Cody-Waite 셋째 단계 선택: 위와 같음",
    ("w = fnr * PIO2_2T - ((t - r) - w);", ""): "둘째 단계 오차 항: 1 ulp 안",
    ("w = fnr * PIO2_3T - ((t - r) - w);", ""): "셋째 단계 오차 항: 1 ulp 안",
    ("y0 = r - w;", ""): "축약 단계 결과: 다음 단계·최종 y1 이 보정 — 1 ulp 안",
    ("r = t - w;", ""): "셋째 단계: 1 ulp 안",
    ("if a < 1.490_116_119_384_765_6e-8 {", ""): "아주 작은 x: sin x = x 가 다항식 결과와 비트까지 같음",
    ("if a < 7.450_580_596_923_828e-9 {", ""): "아주 작은 x: cos x = 1 이 다항식 결과와 비트까지 같음",
    # 5계 갈래 (five.rs)
    ("if chain.len() < steps {", "with <="): "길이가 같으면 채울 칸이 0 — 어느 갈래로 가도 아무것도 붙이지 않음",
    ("if ra < 0 || s != b.s || (ra == 1) != b.certified ||", "with &&"):
        "ra < 0(C 입력 오류)은 Rust Env 검사와 같은 조건이라 감시기에서 생기지 않고, 배율이 다르면 속도도 다르다 "
        "(v = 제동 + s·(율 − 제동); 율 = 제동이면 배율은 출력을 바꾸지 않음) — 남은 조건이 같은 경우를 모두 잡는다",
    ("(x - y).abs() > 1e-12 * (1.0 + y.abs())", "with >="): "두 채널 속도 차 허용의 동점 — 차가 정확히 허용값일 때만 갈림",
    ("(x - y).abs() > 1e-12 * (1.0 + y.abs())", "* with /"): "허용의 모양만 바뀜 — 두 채널은 같은 식이라 속도 차가 0 이거나(실측 전부) 다른 판단이면 1e−9 이상, 사이 값이 없다",
    ("(x - y).abs() > 1e-12 * (1.0 + y.abs())", "+ with -"): "위와 같음 (허용 1e−12·(1 − |y|))",
    ("(x - y).abs() > 1e-12 * (1.0 + y.abs())", "+ with *"): "위와 같음 (허용 1e−12·|y|)",
}


# 등가근거(x): 살아남은 변이 x 에 맞는 근거를 찾는다 (없으면 None)
def 등가근거(x):
    # 목록마다
    for (줄조각, 설명조각), 근거 in 등가변이.items():
        # 줄과 설명이 맞으면
        if 줄조각 in x["줄"] and 설명조각 in x["설명"]:
            # 근거
            return 근거
    # 없음
    return None


# 소스해시(): Rust 소스·시험·C 커널 내용의 해시 (바뀌었는지 알기 위해)
def 소스해시():
    # SHA-256
    h = hashlib.sha256()
    # src 파일들과 build.rs
    for f in sorted(os.listdir(os.path.join(크레이트, "src"))) + ["../build.rs"]:
        # 읽어서
        with open(os.path.join(크레이트, "src", f), "rb") as x:
            # 해시에 넣기
            h.update(x.read())
    # tests 파일들
    for f in sorted(os.listdir(os.path.join(크레이트, "tests"))):
        with open(os.path.join(크레이트, "tests", f), "rb") as x:
            h.update(x.read())
    # C 커널 (평면 · 공간)
    for k in (커널, 커널3, 커널5, 크레이트5):
        with open(k, "rb") as x:
            h.update(x.read())
    # 앞 16 글자
    return h.hexdigest()[:16]


# 실행(명령): 크레이트 폴더에서 명령 실행 (C 커널 경로를 환경 변수로)
def 실행(명령, **kw):
    # 환경 변수
    env = dict(os.environ, SK2_SOURCE=커널, SK3_SOURCE=커널3, SK5_SOURCE=커널5, **kw.pop("env", {}))
    # 실행
    return subprocess.run(명령, cwd=kw.pop("cwd", 크레이트), capture_output=True, text=True, env=env, timeout=kw.pop("timeout", 3600))


# 시험과clippy(): cargo test 와 clippy
def 시험과clippy():
    # test
    t = 실행(["cargo", "test", "--release"])
    # 통과 수 모으기
    시험 = re.findall(r"test result: ok\. (\d+) passed", t.stdout)
    # clippy
    c = 실행(["cargo", "clippy", "--release", "--", "-D", "warnings"])
    # 결과
    return {"시험통과": t.returncode == 0, "시험수": sum(map(int, 시험)), "clippy경고0": c.returncode == 0,
            "clippy": c.stderr[-400:] if c.returncode else ""}


# 커버리지(): 계측 빌드로 시험을 돌려 줄 커버리지를 잰다
def 커버리지():
    # LLVM 도구가 없으면
    if not os.path.exists(os.path.join(LLVM, "llvm-cov")):
        # 못 잼
        return {"가능": False, "이유": "LLVM 20 도구 없음 (rustc 의 profraw v10 을 읽을 llvm-profdata 필요)"}
    # 임시 폴더
    tmp = tempfile.mkdtemp()
    # 크레이트 파일 복사
    for x in ("Cargo.toml", "build.rs"):
        shutil.copy(os.path.join(크레이트, x), tmp)
    # 복사본에서도 5계 Rust 채널 크레이트를 찾게 상대 경로를 절대 경로로
    with open(os.path.join(tmp, "Cargo.toml")) as f:
        toml = f.read().replace('path = "../실시간5"', f'path = "{os.path.join(루트, "로봇", "실시간5")}"')
    with open(os.path.join(tmp, "Cargo.toml"), "w") as f:
        f.write(toml)
    # src·tests 복사
    for x in ("src", "tests"):
        shutil.copytree(os.path.join(크레이트, x), os.path.join(tmp, x))
    # 계측 켜고 test
    r = 실행(["cargo", "test", "--release"], cwd=tmp, env={"RUSTFLAGS": "-C instrument-coverage",
                                                         "LLVM_PROFILE_FILE": os.path.join(tmp, "p-%p.profraw"),
                                                         "CARGO_TARGET_DIR": os.path.join(tmp, "target")})
    # 프로파일 파일들
    raws = [os.path.join(tmp, f) for f in os.listdir(tmp) if f.endswith(".profraw")]
    # 합치기
    subprocess.run([f"{LLVM}/llvm-profdata", "merge", "-sparse", *raws, "-o", os.path.join(tmp, "m.profdata")], check=True)
    # deps 폴더
    deps = os.path.join(tmp, "target", "release", "deps")
    # 시험 실행 파일들
    bins = sorted((os.path.join(deps, f) for f in os.listdir(deps) if f.startswith("rt_monitor-") and not f.endswith(".d")),
                  key=os.path.getmtime)
    # 가장 최근 것
    b = bins[-1]
    # 결과
    결과 = {"가능": True, "시험": r.returncode == 0, "파일": {}, "예외로_덮음": [], "근거없이_안닿음": []}
    # 파일별 요약
    rep = subprocess.run([f"{LLVM}/llvm-cov", "report", b, f"-instr-profile={tmp}/m.profdata"], capture_output=True, text=True).stdout
    # 줄마다
    for l in rep.splitlines():
        # 파일 이름·비율 읽기
        m = re.match(r".*/src/(\w+\.rs)\s+(\d+)\s+(\d+)\s+([\d.]+)%\s+\d+\s+\d+\s+[\d.]+%\s+(\d+)\s+(\d+)\s+([\d.]+)%", l)
        # 맞으면
        if m:
            # 기록
            결과["파일"][m.group(1)] = {"영역%": float(m.group(4)), "줄": int(m.group(5)), "안닿은줄": int(m.group(6)),
                                    "줄%": float(m.group(7))}
    # 대상 파일마다
    for f in 대상:
        # 줄별 실행 횟수 보기
        show = subprocess.run([f"{LLVM}/llvm-cov", "show", b, f"-instr-profile={tmp}/m.profdata", os.path.join(tmp, f)],
                              capture_output=True, text=True).stdout.splitlines()
        # 앞 줄
        앞 = ""
        # 줄마다
        for l in show:
            # 번호|횟수|내용
            m = re.match(r"\s*(\d+)\|\s*([\d.kM]*)\|(.*)", l)
            # 아니면
            if not m:
                # 건너뜀
                continue
            # 내용
            줄 = m.group(3).strip()
            # 시험 모듈이 시작되면
            if 줄.startswith("mod tests") or 줄.startswith("mod golden"):
                # 그만
                break                                          # 시험 모듈 안은 세지 않는다
            # 실행 횟수 0 이고 의미 있는 줄이면
            if m.group(2) == "0" and 줄 not in ("}", "};", ""):
                # (앞 줄, 그 줄)
                열쇠 = (앞, 줄)
                # 예외에 있으면 '덮음', 없으면 '근거 없이 안 닿음'
                (결과["예외로_덮음"] if 열쇠 in 커버리지예외 else 결과["근거없이_안닿음"]).append(f"{f}:{m.group(1)} {줄}")
            # 주석 줄이 아니면
            if 줄 not in ("}", "") and not 줄.startswith("//"):     # 주석 줄은 '앞 줄' 로 치지 않는다 (초보용 주석이 끼어도 같은 짝)
                # 앞 줄로
                앞 = 줄
    # 임시 폴더 지우기
    shutil.rmtree(tmp, ignore_errors=True)
    # 결과
    return 결과


# 변이(전체): cargo-mutants 로 변이 시험 (전체 = 실제로 돌림, 30 분쯤)
def 변이(전체):
    # 해시
    해시 = 소스해시()
    # 전체면
    if 전체:
        # 결과 폴더
        out = tempfile.mkdtemp()
        # cargo mutants 실행
        실행(["cargo", "mutants", "-j", "2", "--timeout", "60", *sum((["-f", f] for f in 대상), []), "-o", out], timeout=7200)
        # 결과 JSON
        결과 = json.load(open(os.path.join(out, "mutants.out", "outcomes.json")))
        # 세기
        세기 = {"잡음": 0, "살아남음": 0, "빌드안됨": 0, "시간초과": 0}
        # 살아남은 변이
        살아 = []
        # 원본 줄들
        원문 = {f: open(os.path.join(크레이트, f)).read().splitlines() for f in 대상}
        # 변이마다
        for o in 결과["outcomes"]:
            # 결과 종류
            s = o.get("summary")
            # 잡힘
            if s == "CaughtMutant":
                # 세기
                세기["잡음"] += 1
            # 살아남음
            elif s == "MissedMutant":
                # 세기
                세기["살아남음"] += 1
                # 변이 정보
                m = o["scenario"]["Mutant"]
                # 원래 줄
                줄 = 원문[m["file"]][m["span"]["start"]["line"] - 1].strip()
                # 기록
                살아.append({"이름": m["name"], "줄": 줄, "설명": m["name"].split(": ", 1)[1]})
            # 빌드 안 됨
            elif s == "Unviable":
                # 세기
                세기["빌드안됨"] += 1
            # 시간초과 (잡은 것으로 침)
            elif s == "Timeout":
                # 세기
                세기["시간초과"] += 1
        # 폴더 지우기
        shutil.rmtree(out, ignore_errors=True)
        # 근거 없는 생존 변이
        검토필요 = [x for x in 살아 if 등가근거(x) is None]
        # 총
        총 = 세기["잡음"] + 세기["살아남음"] + 세기["시간초과"]
        # 요약
        요약 = {"해시": 해시, **세기, "점수": round((세기["잡음"] + 세기["시간초과"]) / max(1, 총), 4),
              "등가제외점수": round((세기["잡음"] + 세기["시간초과"]) / max(1, 총 - (len(살아) - len(검토필요))), 4),
              "검토필요": len(검토필요), "살아남은것": 살아}
        # 결과
        return 요약
    # (쓰이지 않는 옛 경로)
    v = [x for k, x in 저장소._행들("로봇러스트변이", "요약")] if hasattr(저장소, "_행들") else []
    # 없음
    return None


# main
def main():
    # --전체 인가
    전체 = "--전체" in sys.argv
    # test·clippy
    시 = 시험과clippy()
    # 출력
    print(f"[{'통과' if 시['시험통과'] else '실패'}] cargo test {시['시험수']}개 (단위 + 파이썬 황금 열)")
    # 출력
    print(f"[{'통과' if 시['clippy경고0'] else '실패'}] clippy -D warnings {시['clippy']}")
    # 커버리지
    덮 = 커버리지()
    # 잴 수 있었으면
    if 덮["가능"]:
        # 파일별
        파 = 덮["파일"]
        # 출력
        print(f"[{'통과' if not 덮['근거없이_안닿음'] else '실패'}] 커버리지 (줄): "
              + " · ".join(f"{k} {v['줄%']}%" for k, v in 파.items())
              + f" — 근거 있는 예외 {len(덮['예외로_덮음'])}줄, 근거 없이 안 닿음 {len(덮['근거없이_안닿음'])}줄")
        # 근거 없는 줄 출력
        for x in 덮["근거없이_안닿음"][:20]:
            print("     ", x)
    # 못 잼
    else:
        # 출력
        print(f"[보고] 커버리지 못 잼: {덮['이유']}")
    # 현재 해시
    해시 = 소스해시()
    # 전체면
    if 전체:
        # 변이 시험 실행
        변 = 변이(True)
        # DB 저장
        저장소.기록("로봇러스트변이", [("요약", 변)])
    # 아니면
    else:
        # sqlite3
        import sqlite3
        # 직전 결과 읽기
        try:
            # DB
            with sqlite3.connect(os.path.join(루트, "판정.db")) as db:
                # 요약 행
                row = db.execute("SELECT value FROM 로봇러스트변이 WHERE key='요약'").fetchone()
            # JSON
            변 = json.loads(row[0]) if row else None
        # 표가 없으면
        except sqlite3.OperationalError:
            # 없음
            변 = None
    # 결과가 없으면
    if 변 is None:
        # 실패
        print("[실패] 변이 시험 결과 없음 — python 로봇_러스트검증.py --전체")
        # 실패
        변ok = False
    # 있으면
    else:
        # 해시가 같아야 최신
        최신 = 변.get("해시") == 해시
        # 최신 + 검토 필요 0 + 점수 95% 이상
        # 검토 필요는 지금의 등가 목록으로 다시 센다 (변이 시험 뒤에 근거를 적어 넣을 수 있게)
        변["검토필요"] = sum(1 for x in (변.get("살아남은것") or []) if 등가근거(x) is None)
        변ok = 최신 and 변["검토필요"] == 0 and 변["점수"] >= 0.95
        # 출력
        print(f"[{'통과' if 변ok else '실패'}] 변이 시험{'' if 최신 else ' (소스가 바뀜 — --전체 로 다시 돌려야 함)'}: "
              f"잡음 {변['잡음']} · 살아남음 {변['살아남음']} · 빌드 안 됨 {변['빌드안됨']} · 시간초과 {변['시간초과']} · "
              f"점수 {변['점수']} · 등가 제외 {변['등가제외점수']} · 검토 필요 {변['검토필요']}")
        # 생존 변이마다
        for x in (변.get("살아남은것") or []):
            # 근거가 없으면
            if 등가근거(x) is None:
                # 출력
                print(f"     살아남음: {x['이름']}  ‖ {x['줄'][:90]}")
    # 모두 통과면
    ok = 시["시험통과"] and 시["clippy경고0"] and (not 덮["가능"] or not 덮["근거없이_안닿음"]) and 변ok
    # DB 저장
    저장소.기록("로봇러스트검증", [("요약", {"통과": ok, "시험": 시, "커버리지": 덮})])
    # 출력
    print(f"Rust 감시기 검증: {'통과' if ok else '실패'}")
    # 결과
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
