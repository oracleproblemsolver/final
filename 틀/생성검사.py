# [초보 안내] 이 파일은 가속.py 가 만든 코드를 실행하기 전에 안전한지 검사한다.
# ast(추상 구문 트리)는 코드를 나무 모양 구조로 바꾼 것이다. 나무의 가지(노드)를 하나씩 보면서 금지된 것이 있는지 찾는다.
"""생성검사 — 조합 시점 코드 생성(가속)의 보안 조각

가속은 조합마다 일괄 판정 함수의 소스를 만들어 exec 한다. exec 은 위험한 호출이므로
생성된 소스가 정해진 모양에서 벗어나지 않았는지 AST로 검사하고, 통과한 경우에만 exec 한다.
검사에 걸리면 raise 하지 않고 가속을 포기한다 (순차 경로로 동작 — 결과는 같고 조금 느릴 뿐).

허용 목록
  · 최상위: 함수 정의 '_일괄핵심' 하나
  · 이름: 매개변수, 함수 안에서 대입한 지역 변수, 아래 전역 이름
  · 금지: import, global/nonlocal, lambda, 클래스 정의, with, del, await/yield, 이중 밑줄(__x__) 속성,
          eval/exec/compile/open/getattr/setattr/__import__ 등 호출, 문자열 상수(텍스트 주입 차단), 중첩 함수
"""
# ast: 파이썬 코드를 구문 트리로 바꾸는 표준 라이브러리
import ast

# 허용_전역: 만든 코드가 쓸 수 있는 바깥 이름들
허용_전역 = frozenset({"_np", "_서로소", "_구간", "_집계", "_해", "_읽기전용", "float", "len", "zip", "range", "None", "True",
                   "False"})
# 금지_호출: 이런 함수 호출은 금지 (코드 실행·파일 열기·속성 우회 등)
금지_호출 = frozenset({"eval", "exec", "compile", "open", "getattr", "setattr", "delattr", "__import__", "globals",
                     "locals", "vars", "breakpoint", "input", "type", "object"})
# 금지_노드: 이런 구문이 있으면 금지 (import, 람다, 클래스 정의, with, try 등)
금지_노드 = (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.Lambda, ast.ClassDef, ast.With, ast.AsyncFunctionDef,
           ast.Delete, ast.Await, ast.Yield, ast.YieldFrom, ast.Try)


# 검사(소스): 위반 목록을 돌려준다. 비어 있으면 통과.
def 검사(소스):
    """위반 목록 (빈 목록이면 통과). 예외를 던지지 않는다."""
    # 소스를 구문 트리로 바꿔 본다
    try:
        트리 = ast.parse(소스)
    # 문법 오류면 그것이 위반
    except SyntaxError as e:
        return [f"구문 오류: {e.msg}"]
    # 맨 위에 '_일괄핵심' 함수 정의 하나만 있어야 한다
    if len(트리.body) != 1 or not isinstance(트리.body[0], ast.FunctionDef) or 트리.body[0].name != "_일괄핵심":
        return ["최상위는 함수 '_일괄핵심' 하나여야 함"]
    # 그 함수
    함수 = 트리.body[0]
    # 지역 이름 = 함수의 매개변수들
    지역 = {a.arg for a in 함수.args.args}
    # 트리 전체를 돌며
    for n in ast.walk(함수):
        # 값을 대입하는 이름(지역 변수)도 지역 이름에 넣는다
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            지역.add(n.id)
    # 위반 목록
    위반 = []
    # 트리의 모든 노드를 하나씩 검사
    for n in ast.walk(함수):
        # 금지 구문
        if isinstance(n, 금지_노드):
            위반.append(f"금지 구문 {type(n).__name__} (줄 {n.lineno})")
        # 함수 안의 또 다른 함수
        elif isinstance(n, ast.FunctionDef) and n is not 함수:
            위반.append(f"중첩 함수 (줄 {n.lineno})")
        # 지역 이름도 허용 전역도 아닌 이름을 읽음
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in 지역 and n.id not in 허용_전역:
            위반.append(f"허용되지 않은 이름 {n.id} (줄 {n.lineno})")
        # __로 시작하는 속성 (파이썬 내부로 들어가는 통로)
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            위반.append(f"이중 밑줄 속성 {n.attr} (줄 {n.lineno})")
        # 금지된 함수 호출
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in 금지_호출:
            위반.append(f"금지 호출 {n.func.id} (줄 {n.lineno})")
        # 문자열 상수 (글자로 된 코드를 몰래 넣는 것을 막음)
        elif isinstance(n, ast.Constant) and isinstance(n.value, (str, bytes)):
            위반.append(f"문자열 상수 (줄 {n.lineno})")
    # 위반 목록을 돌려준다
    return 위반
