# [초보 안내] 로봇 안전 핵심 파이썬 모듈의 코드 커버리지(시험이 코드의 몇 % 를 실제로 실행했는지)를 줄·분기 단위로 잰다. 목표는 100%.
"""로봇 커버리지 — 안전 핵심 Python 모듈의 줄·분기 커버리지 (coverage.py, 분기 포함)

대상: 로봇/안전틀.py · 로봇/모델.py · 로봇/결과.py · 로봇/커널/__init__.py · 로봇/블랙박스.py
돌리는 것: test_로봇 · test_로봇_경계 · test_로봇_성질 · 로봇_위험 · 로봇_비교실험
기준: 줄 100% · 분기 100% (도달 불가 방어 코드는 '# pragma: no cover' 와 근거 주석으로만 뺀다 — 그 목록도 남긴다)
C 커널의 커버리지는 로봇_커널검증 (gcov) 이 잰다. coverage.py 가 없으면 '없음' 으로 기록하고 실패로 본다.
DB: 판정.db 로봇커버리지
"""
# json
import json
# os
import os
# re: 정규식
import re
# subprocess
import subprocess
# sys
import sys
# tempfile: 임시 폴더
import tempfile

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)
# 잴 대상 파일들
대상 = ["로봇/안전틀.py", "로봇/모델.py", "로봇/결과.py", "로봇/커널/__init__.py", "로봇/블랙박스.py"]
# 실행할 시험 스크립트들
스크립트 = ["test_로봇.py", "test_로봇_경계.py", "test_로봇_성질.py", "로봇_위험.py", "로봇_비교실험.py"]


# main
def main():
    # DB 저장
    from 보안 import 저장소
    # coverage 도구가 있는지
    try:
        import coverage  # noqa: F401
    # 없으면
    except ImportError:
        # 기록하고
        저장소.기록("로봇커버리지", [("요약", {"상태": "coverage.py 없음"})])
        print("coverage.py 없음 — pip install coverage")
        # 실패
        return False
    # 임시 폴더에서
    with tempfile.TemporaryDirectory() as d:
        # 커버리지 데이터 파일
        데이터 = os.path.join(d, ".coverage")
        # 환경변수로 위치 지정
        환경 = dict(os.environ, COVERAGE_FILE=데이터)
        # 실패한 스크립트
        실패 = []
        # 스크립트마다
        for f in 스크립트:
            # coverage run 으로 실행 (분기 포함)
            r = subprocess.run([sys.executable, "-m", "coverage", "run", "-p", "--branch", "--source=로봇", f], cwd=여기,
                               capture_output=True, text=True, env=환경)
            # 실패면 기록
            if r.returncode != 0:
                실패.append(f)
        # 여러 실행 결과 합치기
        subprocess.run([sys.executable, "-m", "coverage", "combine", "-q"], cwd=여기, env=환경, capture_output=True)
        # JSON 보고서 경로
        js = os.path.join(d, "c.json")
        # 대상 파일만 JSON 보고서로
        subprocess.run([sys.executable, "-m", "coverage", "json", "-q", "-o", js, "--include=" + ",".join(대상)], cwd=여기,
                       env=환경, capture_output=True)
        # 읽기
        with open(js, encoding="utf-8") as fh:
            자료 = json.load(fh)
    # 파일별 요약
    파일별 = {}
    # 파일마다
    for 이름, v in 자료["files"].items():
        # 요약
        s = v["summary"]
        # 문장 수, 안 쓴 줄, 분기 수, 안 쓴 분기, 빠진 줄 번호
        파일별[이름] = {"줄": s["num_statements"], "안쓴줄": s["missing_lines"], "분기": s.get("num_branches", 0),
                     "안쓴분기": s.get("missing_branches", 0), "빠진줄번호": v.get("missing_lines", [])[:20]}
    # 일부러 뺀 방어 코드 위치 ('# pragma: no cover' 표시)
    뺀곳 = []
    # 대상 파일마다
    for f in 대상:
        with open(os.path.join(여기, f), encoding="utf-8") as fh:
            # 줄마다
            for i, 줄 in enumerate(fh, 1):
                # 표시가 있으면
                if re.search(r"#\s*pragma: no cover", 줄):
                    # 위치 기록
                    뺀곳.append(f"{f}:{i}")
    # 전체 합계
    전체 = 자료["totals"]
    # 요약 (줄%, 분기%, ...)
    요약 = {"파일": 파일별, "줄%": round(100 * (1 - 전체["missing_lines"] / max(1, 전체["num_statements"])), 2),
          "분기%": round(100 * (1 - 전체.get("missing_branches", 0) / max(1, 전체.get("num_branches", 1))), 2),
          "줄수": 전체["num_statements"], "분기수": 전체.get("num_branches", 0), "뺀방어코드": 뺀곳, "실패한스크립트": 실패}
    # DB 저장
    거부 = 저장소.기록("로봇커버리지", [("요약", 요약)])
    # 줄·분기 모두 100% 이고 실패 없으면 성공
    ok = 요약["줄%"] == 100.0 and 요약["분기%"] == 100.0 and not 실패 and not 거부
    # 출력
    print(f"안전 핵심 모듈 {len(대상)}개: 줄 {요약['줄%']}% ({요약['줄수']}) · 분기 {요약['분기%']}% ({요약['분기수']}) · "
          f"뺀 방어 코드 {뺀곳} · 실패 스크립트 {실패} → {'통과' if ok else '실패'}")
    return ok


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
