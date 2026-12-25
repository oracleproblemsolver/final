# [초보 안내] 변이 시험: 안전 핵심 코드(로봇/모델.py, 로봇/안전틀.py)를 기계적으로 한 군데씩 틀리게 바꾼 뒤(예: < 를 <= 로), 시험들이 그 틀림을 잡는지 센다.
# 많이 잡을수록 시험이 튼튼하다는 뜻. 살아남은 변이는 '결과가 똑같아서 잡을 수 없는' 등가 변이로 검토된 것이어야 한다.
# 출처: [S31] 변이 시험 (DeMillo·Lipton·Sayward 1978) — 출처.md
"""로봇 변이 시험 — 안전 핵심 코드(로봇/모델.py · 로봇/안전틀.py)에 결함을 기계적으로 심고, 시험이 잡는지 잰다

변이 연산: 비교(< ↔ <=, > ↔ >=, == ↔ !=) · 산술(+ ↔ −, × ↔ ÷) · 수 상수(정수 +1, 실수 ×1.5, 0 → 0.001) ·
          min ↔ max · 단항 − 제거 · and ↔ or · raise → pass · if 조건 부정
두 단계로 잰다:
    1 시험만    C 채널을 끄고(PANJEONG_DUAL_CHANNEL=off) test_로봇_성질 · test_로봇 · test_로봇_경계 가 실패하면 '잡힘'
    2 이중채널  1에서 살아남은 변이를 C 채널을 켜고 다시 — 두 계산이 달라 계산불일치로 잡히는가
시간 상한(90초)을 넘긴 변이(무한 루프 등)도 잡힌 것으로 센다. 살아남은 변이는 목록으로 남겨 사람이 '등가 변이'인지 본다.
실행: python 로봇_변이.py [--표본 N]   (전체검증은 --표본 48)
DB: 판정.db 로봇변이
"""
# ast: 파이썬 코드를 나무 구조로 다루기
import ast
# copy: 깊은 복사
import copy
# os
import os
# random
import random
# shutil
import shutil
# subprocess
import subprocess
# sys
import sys
# tempfile
import tempfile
# time
import time
# ThreadPoolExecutor: 병렬
from concurrent.futures import ThreadPoolExecutor

# 이 폴더
뿌리 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 뿌리)
# 변이할 파일들
대상들 = ("로봇/모델.py", "로봇/안전틀.py")
# 변이에서 뺄 함수
제외함수 = {"로봇/모델.py": {"역기구학속도", "구동"}}      # 안전 판정에 쓰지 않는 보조 함수 (제어기·시뮬레이터용)
# 돌릴 시험들
시험들 = ("test_로봇_성질.py", "test_로봇.py", "test_로봇_경계.py")
# 검토한 등가 변이 목록: (파일, 종류, 원래 조각, 바뀐 조각, 근거)
# 검토한 등가 변이 (검토: Claude — 사람이 확인해 서명해야 함). (파일, 종류, 원래 조각, 바뀐 조각, 근거)
# 목록
검토된등가 = [
    ("로봇/모델.py", "비교", "b[2 * i] >= 한계", "b[2 * i] > 한계",
     "상자 경계 = 한계(비트 단위)일 때만 다르고, 바뀐 쪽이 더 엄격(안전 쪽). 이분법 결과 차는 한 단계(2⁻³²) 이내"),
    ("로봇/모델.py", "비교", "b[2 * i + 1] <= 한계", "b[2 * i + 1] < 한계", "위와 같음 (위쪽 면)"),
    ("로봇/모델.py", "비교", "상자원거리(박스(s), c) >= c.반지름", "상자원거리(박스(s), c) > c.반지름", "위와 같음 (금지 원)"),
    ("로봇/모델.py", "비교", "값s <= max(한계, 값0) + 1e-12", "값s < max(한계, 값0) + 1e-12", "비트 단위로 같을 때만 다르고 더 엄격"),
    ("로봇/모델.py", "비교", "m <= env.최대관절속도", "m < env.최대관절속도", "같을 때 두 갈래 모두 1.0 (최대/m = 1) — 완전 등가"),
    ("로봇/모델.py", "비교", "v <= env.최대끝속도", "v < env.최대끝속도", "같을 때 두 갈래 모두 1.0 — 완전 등가"),
    ("로봇/안전틀.py", "산술", "self._이전.누적[i] + 잔차[i]", "self._이전.누적[i] - 잔차[i]",
     "누적이 0 에서 시작하므로 모든 주기에서 정확히 부호만 반대 → 절댓값 비교가 같음 — 완전 등가"),
    ("로봇/안전틀.py", "비교", "> self.힘잔차허용", ">= self.힘잔차허용", "비트 단위로 같을 때만 다르고 더 엄격"),
    ("로봇/안전틀.py", "비교", "시작 > self.주기예산", "시작 >= self.주기예산", "측정 시간이 예산과 정확히 같을 때만 다르고 더 엄격"),
]


# 등가근거(변이): 살아남은 변이가 검토 목록에 있으면 그 근거를 돌려준다
def 등가근거(변이):
    # 풀기
    파일, 번호, 종류, 줄 = 변이
    # 바뀐 줄 (원래 ⇒ 바뀐 것)
    d = 차이(파일, 번호)
    # 목록마다
    for f, k, a, b, 근거 in 검토된등가:
        # 같은 파일·종류면
        if f == 파일 and k == 종류 and " ⇒ " in d:
            # 앞·뒤
            앞, 뒤 = d.split(" ⇒ ", 1)
            # 원래 조각을 바꾼 조각으로 바꾸면 똑같아야
            if a in 앞 and b in 뒤 and 앞.replace(a, b, 1) == 뒤:
                # 근거
                return 근거
    # 없음
    return None


# 비교 연산자 바꾸기 표
_비교 = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
# 산술 연산자 바꾸기 표
_산술 = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}


# _표시: 코드 나무를 돌며 변이할 수 있는 자리를 모두 적는다
class _표시(ast.NodeVisitor):
    """변이할 자리 목록 (노드 번호, 종류, 줄)"""

    # 만들기
    def __init__(self):
        # 자리 목록, 노드 번호, 문서 문자열 표시
        self.자리, self.번호, self.문서 = [], 0, set()

    # 노드 하나를 방문
    def generic_visit(self, node):
        # 함수·클래스의 설명 글(문서 문자열)은 변이하지 않도록 표시
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)) and node.body and isinstance(node.body[0], ast.Expr) \
                and isinstance(getattr(node.body[0], "value", None), ast.Constant):
            # 표시
            self.문서.add(id(node.body[0].value))
        # f-문자열이면
        if isinstance(node, ast.JoinedStr):
            # 안으로 들어가지 않음
            return                                            # f-문자열 안은 메시지 — 변이하지 않음
        # 번호 증가
        self.번호 += 1
        # 줄 번호
        줄 = getattr(node, "lineno", 0)
        # 비교
        if isinstance(node, ast.Compare) and type(node.ops[0]) in _비교:
            # 기록
            self.자리.append((self.번호, "비교", 줄))
        # 산술
        elif isinstance(node, ast.BinOp) and type(node.op) in _산술:
            # 기록
            self.자리.append((self.번호, "산술", 줄))
        # 숫자 상수 (bool 과 문서 문자열 제외)
        elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool) \
                and id(node) not in self.문서:
            # 기록
            self.자리.append((self.번호, "상수", 줄))
        # min/max 호출
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("min", "max"):
            # 기록
            self.자리.append((self.번호, "minmax", 줄))
        # 단항 마이너스
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            # 기록
            self.자리.append((self.번호, "부호", 줄))
        # and/or
        elif isinstance(node, ast.BoolOp):
            # 기록
            self.자리.append((self.번호, "논리", 줄))
        # raise
        elif isinstance(node, ast.Raise):
            # 기록
            self.자리.append((self.번호, "raise제거", 줄))
        # if
        elif isinstance(node, ast.If):
            # 기록
            self.자리.append((self.번호, "조건부정", 줄))
        # 자식 노드들도 방문
        super().generic_visit(node)


# _바꾸기: 정한 번호의 노드 하나만 변이시킨다
class _바꾸기(ast.NodeTransformer):
    # 만들기
    def __init__(self, 목표):
        # 목표 번호
        self.목표, self.번호, self.문서 = 목표, 0, set()

    # 방문 (번호 세는 방식은 _표시 와 같아야 함)
    def generic_visit(self, node):
        # 문서 문자열 표시
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)) and node.body and isinstance(node.body[0], ast.Expr) \
                and isinstance(getattr(node.body[0], "value", None), ast.Constant):
            # 표시
            self.문서.add(id(node.body[0].value))
        # f-문자열이면
        if isinstance(node, ast.JoinedStr):
            # 그대로
            return node
        # 번호
        self.번호 += 1
        # 목표면
        if self.번호 == self.목표:
            # 변이
            return self._변이(node)
        # 아니면 계속
        return super().generic_visit(node)

    # _변이(n): 노드 종류에 맞게 바꾼다
    def _변이(self, n):
        # 비교면
        if isinstance(n, ast.Compare):
            # 연산자 바꾸기
            n.ops = [_비교[type(n.ops[0])]()] + n.ops[1:]
        # 산술이면
        elif isinstance(n, ast.BinOp):
            # 연산자 바꾸기
            n.op = _산술[type(n.op)]()
        # 상수면
        elif isinstance(n, ast.Constant):
            # 값
            v = n.value
            # 정수 +1, 실수 ×1.5 (0 이면 0.001)
            n.value = v + 1 if isinstance(v, int) else (v * 1.5 if v != 0 else 0.001)
        # min/max 면
        elif isinstance(n, ast.Call):
            # 서로 바꾸기
            n.func.id = "max" if n.func.id == "min" else "min"
        # 단항 마이너스면
        elif isinstance(n, ast.UnaryOp):
            # 마이너스 빼기
            return n.operand
        # and/or 면
        elif isinstance(n, ast.BoolOp):
            # 서로 바꾸기
            n.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
        # raise 면
        elif isinstance(n, ast.Raise):
            # pass 로
            return ast.Pass()
        # if 면
        elif isinstance(n, ast.If):
            # 조건 부정
            n.test = ast.UnaryOp(op=ast.Not(), operand=n.test)
        # 바뀐 노드
        return n


# 변이들(표본): 모든 변이 자리 목록 (표본 수가 있으면 그만큼만 무작위로)
def 변이들(표본=None, 씨앗=5):
    # 목록
    나온 = []
    # 파일마다
    for 파일 in 대상들:
        # 읽기
        with open(os.path.join(뿌리, 파일), encoding="utf-8") as f:
            # 원문
            원 = f.read()
        # 나무로
        나무 = ast.parse(원)
        # 표시기
        표 = _표시()
        # 방문
        표.visit(나무)
        # 뺄 함수의 줄 범위
        빼기 = [(f.lineno, f.end_lineno) for f in ast.walk(나무) if isinstance(f, ast.FunctionDef)
              and f.name in 제외함수.get(파일, ())]
        # 자리마다
        for 번호, 종류, 줄 in 표.자리:
            # 뺄 범위가 아니면
            if not any(a <= 줄 <= b for a, b in 빼기):
                # 추가
                나온.append((파일, 번호, 종류, 줄))
    # 전체 수
    전체 = len(나온)
    # 표본이면
    if 표본:
        # 무작위로 고르기
        나온 = random.Random(씨앗).sample(나온, min(표본, 전체))
    # 결과
    return 나온, 전체


# 소스(파일, 번호): 그 변이를 적용한 소스 글자
def 소스(파일, 번호):
    # 읽기
    with open(os.path.join(뿌리, 파일), encoding="utf-8") as f:
        # 나무
        나무 = ast.parse(f.read())
    # 복사본에 변이
    새 = _바꾸기(번호).visit(copy.deepcopy(나무))
    # 위치 정보 채우기
    ast.fix_missing_locations(새)
    # 다시 코드 글자로
    return ast.unparse(새)


# 차이(파일, 번호): 변이가 바꾼 줄을 '원래 ⇒ 바뀐 것' 글자로
def 차이(파일, 번호):
    """변이가 바꾼 줄 (원래 → 바뀐 것, ast.unparse 기준)"""
    # difflib
    import difflib
    # 원문
    with open(os.path.join(뿌리, 파일), encoding="utf-8") as f:
        # ast 를 거친 원문 줄들
        원 = ast.unparse(ast.parse(f.read())).splitlines()
    # 변이 줄들
    새 = 소스(파일, 번호).splitlines()
    # 바뀐 줄만
    d = [x for x in difflib.unified_diff(원, 새, lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("---", "+++")]
    # 두 줄이면
    if len(d) == 2:                                        # 긴 줄은 바뀐 곳 둘레만
        # 원래, 바뀐 것
        a, b = d[0][1:].strip(), d[1][1:].strip()
        # 처음 다른 위치
        i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        # 그 둘레만
        a, b = a[max(0, i - 60):i + 60], b[max(0, i - 60):i + 60]
        # 결과
        return f"…{a}… ⇒ …{b}…"
    # 그 밖
    return " ⇒ ".join(x[1:].strip()[:160] for x in d)


# _돌리기(작업폴더, 변이, 이중): 작업 폴더의 파일을 변이로 바꾸고 시험을 돌린다
def _돌리기(작업, 변이, 이중):
    # 풀기
    파일, 번호, 종류, 줄 = 변이
    # 경로
    경로 = os.path.join(작업, 파일)
    # 원문 백업
    with open(경로, encoding="utf-8") as f:
        원 = f.read()
    # 시도
    try:
        # 변이 쓰기
        with open(경로, "w", encoding="utf-8") as f:
            f.write(소스(파일, 번호))
        # 이중채널 켜기/끄기
        환경 = dict(os.environ, PANJEONG_DUAL_CHANNEL="on" if 이중 else "off", PYTHONDONTWRITEBYTECODE="1")
        # 시험마다
        for 시험 in 시험들:
            # 시도
            try:
                # 실행
                r = subprocess.run([sys.executable, 시험], cwd=작업, capture_output=True, text=True, timeout=90, env=환경)
            # 시간 초과면
            except subprocess.TimeoutExpired:
                # 잡힌 것으로
                return "잡힘(시간)"
            # 실패하면
            if r.returncode != 0:
                # 잡힘
                return f"잡힘({시험})"
        # 모두 통과면 살아남음
        return "살아남음"
    # 끝나면
    finally:
        # 원문 되돌리기
        with open(경로, "w", encoding="utf-8") as f:
            f.write(원)


# main
def main():
    # 표본 수
    표본 = int(sys.argv[sys.argv.index("--표본") + 1]) if "--표본" in sys.argv else None
    # 시작
    t = time.perf_counter()
    # 변이 목록
    목록, 전체 = 변이들(표본)
    # 작업 폴더 2 개 (병렬용)
    작업들 = []
    # 두 개
    for i in range(2):
        # 임시 폴더
        d = tempfile.mkdtemp(prefix=f"변이{i}_")
        # 프로젝트 복사
        shutil.copytree(뿌리, os.path.join(d, "p"), ignore=shutil.ignore_patterns("__pycache__", "*.db", ".coverage*"))
        # 추가
        작업들.append(os.path.join(d, "p"))

    # 기준선: 변이 없는 원본이 시험을 통과하는가
    def 기준선(i):                                            # 변이 없는 원본이 같은 부하(일꾼 2개 동시)에서 통과해야 한다
        # 환경
        환경 = dict(os.environ, PANJEONG_DUAL_CHANNEL="off", PYTHONDONTWRITEBYTECODE="1")
        # 모든 시험 통과
        return all(subprocess.run([sys.executable, 시험], cwd=작업들[i], capture_output=True, timeout=300, env=환경).returncode == 0
                   for 시험 in 시험들)
    # 병렬로
    with ThreadPoolExecutor(2) as 풀:
        # 기준선이 실패면
        if not all(풀.map(기준선, range(2))):
            # 멈춤
            print("기준선 실패: 변이 없는 원본이 시험을 통과하지 못함 — 변이 시험을 멈춤")
            # 실패
            return False

    # 일꾼(i): 목록 절반씩 (C 채널 끔)
    def 일꾼(i):
        return [(v, _돌리기(작업들[i], v, False)) for v in 목록[i::2]]
    # 병렬
    with ThreadPoolExecutor(2) as 풀:
        # 결과
        결과 = [x for 묶음 in 풀.map(일꾼, range(2)) for x in 묶음]
    # 살아남은 것
    산 = [v for v, r in 결과 if r == "살아남음"]

    # 일꾼2(i): 살아남은 것을 C 채널 켜고 다시
    def 일꾼2(i):
        return [(v, _돌리기(작업들[i], v, True)) for v in 산[i::2]]
    # 병렬
    with ThreadPoolExecutor(2) as 풀:
        # 결과
        이중결과 = dict(x for 묶음 in 풀.map(일꾼2, range(2)) for x in 묶음)
    # 작업 폴더 지우기
    for d in 작업들:
        shutil.rmtree(os.path.dirname(d), ignore_errors=True)
    # 끝까지 살아남은 것
    남은 = [v for v in 산 if 이중결과.get(v) == "살아남음"]
    # 등가 근거
    등가 = [(v, 등가근거(v)) for v in 남은]
    # 근거 없는 것
    검토필요 = [v for v, 근거 in 등가 if 근거 is None]
    # 종류별 통계
    종류별 = {}
    # 결과마다
    for v, r in 결과:
        # 종류
        k = v[2]
        # 기본값
        종류별.setdefault(k, {"전체": 0, "시험이잡음": 0})
        # 전체
        종류별[k]["전체"] += 1
        # 잡음
        종류별[k]["시험이잡음"] += r != "살아남음"
    # 요약
    요약 = {"변이자리": 전체, "돌린변이": len(결과), "시험이잡음": len(결과) - len(산), "이중채널이더잡음": len(산) - len(남은),
          "살아남음": len(남은), "검토된등가": len(남은) - len(검토필요), "검토필요": len(검토필요), "종류별": 종류별,
          "등가제외점수": round((len(결과) - len(산)) / max(1, len(결과) - (len(남은) - len(검토필요))), 4),
          "살아남은변이": [{"자리": f"{v[0]}:{v[3]}", "종류": v[2], "번호": v[1], "차이": 차이(v[0], v[1]), "등가근거": 근거}
                       for v, 근거 in 등가],
          "초": round(time.perf_counter() - t, 1), "표본": 표본}
    # DB
    from 보안 import 저장소
    # 저장
    거부 = 저장소.기록("로봇변이", [("표본요약" if 표본 else "요약", 요약)], 비우기=False)   # 전체 실행 결과는 표본이 덮지 않는다
    # 살아남은 변이 출력
    for x in 요약["살아남은변이"]:
        print(f"  살아남음 {x['자리']} {x['종류']} [{'등가: ' + x['등가근거'][:40] if x['등가근거'] else '검토 필요'}]: {x['차이']}")
    # 점수
    점수 = (len(결과) - len(산)) / max(1, len(결과))
    # 출력
    print(f"변이 자리 {전체}, 돌림 {len(결과)}: 시험만으로 잡음 {len(결과) - len(산)} ({점수:.1%}, 등가 제외 {요약['등가제외점수']:.1%}), "
          f"이중채널이 더 잡음 {len(산) - len(남은)}, 살아남음 {len(남은)} (검토된 등가 {요약['검토된등가']}, 검토 필요 {len(검토필요)}) "
          f"/ {요약['초']}초")
    # 검토 필요 0 이면 성공
    return not 거부 and not 검토필요


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
