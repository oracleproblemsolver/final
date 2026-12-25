# [초보 안내] 만든 코드를 받아들이기 전의 두 관문 — 스타일 판정과 자기 시험. 사람이 쓴 틀이든 언어 모델이 쓴 코드든 같은 문을 지난다.
#   스타일 (사용자가 받은 개발 조언): 함수는 클래스로 묶은 독립 객체 · 클래스 안은 전역상수 → 매개변수(__init__) → 메서드 순서 ·
#     메인은 비워 둠 · 판정틀 파편(모듈 수준 람다)과 구조체(dataclass)는 허용 · 바깥 함수(def)는 금지
#   안전: 허용 목록 밖의 import · eval/exec/open 같은 이름 · 던더(__x__) 접근을 거부한다 (가둠 안에서 돌더라도 한 겹 더)
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""판정 — 코드판정().스타일(코드) → {통과, 문제} · 시험(코드, 시험코드) → {통과, 맞음, 전체, 오류}"""
import ast


class 코드판정:
    # ── 전역상수 (default) ──
    허용모듈 = frozenset({"math", "fractions", "numpy", "dataclasses", "itertools", "functools", "틀.판정뼈대"})
    금지이름 = frozenset({"eval", "exec", "open", "compile", "__import__", "globals", "locals", "getattr", "setattr", "delattr",
                       "vars", "input", "breakpoint", "exit", "quit", "memoryview", "help"})
    허용장식 = frozenset({"staticmethod", "classmethod", "property", "dataclass"})

    # ── 비교 (비교자료형): 문제 목록을 모은다 ──
    def _공통(나, 나무, 문제):
        for n in ast.walk(나무):
            if isinstance(n, ast.Import):
                문제 += [f"허용 안 된 import {a.name}" for a in n.names if a.name not in 나.허용모듈]
            elif isinstance(n, ast.ImportFrom):
                if (n.module or "") not in 나.허용모듈:
                    문제.append(f"허용 안 된 import {n.module}")
            elif isinstance(n, ast.Name) and (n.id in 나.금지이름 or n.id.startswith("__")):
                문제.append(f"금지 이름 {n.id}")
            elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
                문제.append(f"던더 접근 .{n.attr}")
            elif isinstance(n, (ast.Global, ast.Nonlocal)):
                문제.append("global · nonlocal")

    def _클래스(나, c, 문제):
        본 = False
        메서드 = [x for x in c.body if isinstance(x, ast.FunctionDef)]
        if any(m.name == "__init__" for m in 메서드) and 메서드[0].name != "__init__":
            문제.append(f"{c.name}: __init__(매개변수) 이 첫 메서드가 아님")
        for x in c.body:
            if isinstance(x, ast.FunctionDef):
                본 = True
                문제 += [f"{c.name}.{x.name}: 허용 안 된 장식" for d in x.decorator_list
                       if not (isinstance(d, ast.Name) and d.id in 나.허용장식)]
            elif isinstance(x, (ast.Assign, ast.AnnAssign)) and 본:
                문제.append(f"{c.name}: 전역상수가 메서드 뒤에 있음")
            elif not isinstance(x, (ast.Assign, ast.AnnAssign, ast.Expr, ast.Pass, ast.FunctionDef, ast.ClassDef)):
                문제.append(f"{c.name}: 클래스 몸에 허용 안 된 문장")

    # ── 종속변수 → return ──
    def 스타일(나, 코드):
        try:
            나무 = ast.parse(코드)
        except SyntaxError as e:
            return {"통과": False, "문제": [f"문법 오류: {e.msg} ({e.lineno}행)"]}
        문제 = []
        나._공통(나무, 문제)
        for x in 나무.body:
            if isinstance(x, (ast.Import, ast.ImportFrom)) or (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant)):
                continue
            if isinstance(x, ast.ClassDef):
                문제 += [f"{x.name}: 허용 안 된 클래스 장식" for d in x.decorator_list
                       if not (isinstance(d, ast.Name) and d.id in 나.허용장식) and not (isinstance(d, ast.Call) and getattr(d.func, "id", "") == "dataclass")]
                나._클래스(x, 문제)
            elif isinstance(x, ast.Assign):                               # 판정틀 파편(람다) · 구조체 값 · 상수
                continue
            elif isinstance(x, ast.FunctionDef):
                문제.append(f"바깥 함수 {x.name} — 함수는 클래스로 묶는다")
            elif isinstance(x, ast.If):
                문제.append("메인 블록 — 메인은 비워 둔다")
            else:
                문제.append(f"모듈 수준의 허용 안 된 문장 ({type(x).__name__})")
        return {"통과": not 문제, "문제": 문제}

    def 시험검사(나, 시험코드):
        """시험 코드: def 시험(): return [참거짓, …] 하나만, 같은 안전 규칙"""
        try:
            나무 = ast.parse(시험코드)
        except SyntaxError as e:
            return [f"시험 문법 오류: {e.msg}"]
        문제 = []
        나._공통(나무, 문제)
        if [type(x).__name__ for x in 나무.body if not isinstance(x, (ast.Import, ast.ImportFrom))] != ["FunctionDef"] or \
                [x.name for x in 나무.body if isinstance(x, ast.FunctionDef)] != ["시험"]:
            문제.append("시험 코드는 def 시험() 하나")
        return 문제

    def 시험(나, 코드, 시험코드):
        문제 = 나.시험검사(시험코드)
        if 문제:
            return {"통과": False, "맞음": 0, "전체": 0, "오류": "; ".join(문제)}
        칸 = {"__name__": "생성물"}
        try:
            exec(compile(코드, "<생성물>", "exec"), 칸)                    # noqa: S102 — 스타일 판정을 지난 코드만, 웹에서는 가둠 안
            exec(compile(시험코드, "<생성시험>", "exec"), 칸)              # noqa: S102
            답 = [bool(x) for x in 칸["시험"]()]
        except Exception as e:                                            # 만든 코드의 어떤 실패도 '통과 아님' 으로
            return {"통과": False, "맞음": 0, "전체": 0, "오류": f"{type(e).__name__}: {e}"[:300]}
        return {"통과": bool(답) and all(답), "맞음": sum(답), "전체": len(답), "오류": ""}
