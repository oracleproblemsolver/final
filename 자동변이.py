# [초보 안내] 일반 믹스인 구현과 판정틀 구현의 같은 패턴 11 개에 똑같은 규칙으로 기계적 변이를 넣고, 각 변이가 어떻게 되는지 분류해 비교한다:
# '드러남'(틀이 신호를 냄), '예외로 중단', '조용히 틀림'(가장 나쁨), '같음'. 판정틀이 조용한 틀림을 얼마나 줄이는지 보는 실험.
"""자동 변이 비교 — 사람이 고른 실수(비교실험) 대신, 두 구현의 같은 패턴 11개에 기계적으로 오류를 심는다

    for 구현 in (일반 믹스인, 판정틀):
        for 패턴 11개, 변이 연산자 × 적용 위치:            # 한 변이 = 한 곳만 바꾼 소스
            변이 모듈을 파일로 써서 가져온다
            그 패턴 단독 + 다른 패턴과의 짝(같은 조합 목록)으로 같은 작업을 돌린다
            원래 구현의 결과·관찰 상태와 비교해 나눈다
                드러남        조합거부·칸오류 값, 정의 문제, 관찰실패 기록 — 결과가 '문제 있음'을 스스로 말함
                예외로 중단   예외가 판정 밖으로 나옴
                조용히 틀림   결과나 관찰 상태가 원래와 다른데 아무 신호가 없음
                같음          이 작업으로는 차이가 없음 (동치 변이이거나 작업이 건드리지 않음)
        판정틀은 추가로: 조용히 틀린 변이를 그 패턴의 명세_ 가 잡는가

변이 연산자 (두 구현에 같은 규칙으로)
    상수변경 · 비교뒤집기 · 산술바꾸기 · 반환지움(return x → return None) · 문장지움(대입·호출문 하나)
    이름오타(메서드 이름 끝에 _) · 예외삽입(메서드 첫 줄에 raise) · 클래스로올림(인스턴스 상태를 클래스 몸체로)
결과: 자동변이_결과.json, 판정.db 비교실험 테이블 (key 자동변이.*)
"""
# ast
import ast
# copy
import copy
# importlib.util: 파일에서 모듈 가져오기
import importlib.util
# json
import json
# os
import os
# sys
import sys
# tempfile
import tempfile
# warnings
import warnings

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)

# 틀 패키지
import 틀  # noqa: E402
# 일반 믹스인 구현
from 비교 import 일반믹스인 as G  # noqa: E402
# 판정틀 패턴 등록부
from 패턴들 import 등록부 as T  # noqa: E402

# 비교할 패턴 이름 11 개
이름들 = ["켤레평균", "주파수이동", "홀수", "소수", "최빈", "중앙값", "균등분포", "적응차수", "완화", "관찰", "기록"]
# 판정틀 패턴이 있는 파일
틀파일 = {"켤레평균": "구조08_컴포지트", "주파수이동": "구조09_데코레이터", "홀수": "구조11_플라이웨이트",
       "소수": "행동22_템플릿메서드", "최빈": "행동21_전략", "중앙값": "행동21_전략", "균등분포": "행동21_전략",
       "적응차수": "행동20_상태", "완화": "행동13_책임연쇄", "관찰": "행동19_옵저버", "기록": "행동18_메멘토"}
# 시험 작업
작업 = [(2j, 300, p, k) for p in (0.1, 0.5, 0.9) for k in (6, 7)] + [(2j, 10, 1.0, 10), (1 + 2j, 200, 0.3, 5)]
# 비교 뒤집기 표
_반대비교 = {ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
# 산술 바꾸기 표
_반대산술 = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Mod,
          ast.Mod: ast.FloorDiv}


# 변이 후보 만들기
# ═══ 변이 ═══
# 후보(클래스): 클래스 안에서 변이할 수 있는 곳 목록
def 후보(클래스):
    # 목록
    나온 = []
    # 메서드마다
    for mi, m in enumerate(클래스.body):
        # 메서드가 아니거나 명세면
        if not isinstance(m, ast.FunctionDef) or m.name.startswith("명세_"):
            # 건너뜀
            continue
        # __init__ 이 아니면
        if m.name != "__init__":
            # 이름 오타 변이
            나온.append(("이름오타", f"{m.name}", ("이름", mi, None)))
            # 예외 삽입 변이
            나온.append(("예외삽입", f"{m.name}", ("예외", mi, None)))
        # 문장마다
        for si, st in enumerate(m.body):
            # 대입·식 문장이면 (문서 문자열 제외)
            if isinstance(st, (ast.Assign, ast.AugAssign, ast.Expr)) and not (isinstance(st, ast.Expr)
                                                                             and isinstance(st.value, ast.Constant)):
                # 문장 지움 변이
                나온.append(("문장지움", f"{m.name}: {ast.unparse(st)[:50]}", ("문지움", mi, si)))
        # 메서드 안 노드마다
        for k, n in enumerate(ast.walk(m)):
            # 값을 돌려주는 return
            if isinstance(n, ast.Return) and n.value is not None:
                # 반환 지움
                나온.append(("반환지움", f"{m.name}: {ast.unparse(n)[:50]}", ("노드", mi, k)))
            # 숫자 상수
            elif isinstance(n, ast.Constant) and type(n.value) in (int, float):
                # 상수 변경
                나온.append(("상수변경", f"{m.name}: {n.value!r}", ("노드", mi, k)))
            # 비교
            elif isinstance(n, ast.Compare) and type(n.ops[0]) in _반대비교:
                # 비교 뒤집기
                나온.append(("비교뒤집기", f"{m.name}: {ast.unparse(n)[:50]}", ("노드", mi, k)))
            # 산술
            elif isinstance(n, ast.BinOp) and type(n.op) in _반대산술:
                # 산술 바꾸기
                나온.append(("산술바꾸기", f"{m.name}: {ast.unparse(n)[:50]}", ("노드", mi, k)))
        # __init__ 의 self.x = 값 을 클래스 변수로 올리는 변이 (공유 상태 버그 흉내)
        if m.name == "__init__":                              # 일반 믹스인: self.x = 값 을 클래스 몸체로
            # 문장마다
            for si, st in enumerate(m.body):
                # self.x = 값 이면
                if (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Attribute)
                        and isinstance(st.targets[0].value, ast.Name) and st.targets[0].value.id == "self"):
                    # 추가
                    나온.append(("클래스로올림", f"__init__: {ast.unparse(st)[:50]}", ("올림", mi, si)))
    # 판정틀: 상태 = {...} 의 항목을 클래스 변수로 올리는 변이
    for bi, st in enumerate(클래스.body):                    # 판정틀: 상태 = {"x": 만들기} 를 클래스 몸체의 x = 만들기() 로
        if isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Name) and st.targets[0].id == "상태" \
                and isinstance(st.value, ast.Dict):
            # 항목마다
            for ki, k in enumerate(st.value.keys):
                # 추가
                나온.append(("클래스로올림", f"상태: {ast.unparse(k)}", ("상태올림", bi, ki)))
    # 후보 목록
    return 나온


# 적용(클래스, 연산자, 위치): 클래스 복사본에 변이 하나 적용
def 적용(클래스, 연산자, 위치):
    # 복사
    c = copy.deepcopy(클래스)
    # 위치 풀기
    종류, i, x = 위치
    # 이름 오타
    if 종류 == "이름":
        # 끝에 _
        c.body[i].name += "_"
    # 예외 삽입
    elif 종류 == "예외":
        # 첫 줄에 raise
        c.body[i].body.insert(0, ast.parse("raise ValueError('변이')").body[0])
    # 문장 지움
    elif 종류 == "문지움":
        # pass 로
        c.body[i].body[x] = ast.Pass()
    # 클래스로 올림
    elif 종류 == "올림":
        # 그 문장
        st = c.body[i].body[x]
        # 지우고
        c.body[i].body[x] = ast.Pass()
        # 클래스 몸체 맨 앞에
        c.body.insert(0, ast.Assign(targets=[ast.Name(st.targets[0].attr, ast.Store())], value=st.value, lineno=0))
    # 상태 항목 올림
    elif 종류 == "상태올림":
        # 상태 사전
        st = c.body[i]
        # 항목 빼기
        k, f = st.value.keys.pop(x), st.value.values.pop(x)
        # 클래스 변수로
        c.body.insert(0, ast.Assign(targets=[ast.Name(k.value, ast.Store())], value=ast.Call(f, [], []), lineno=0))
    # 노드 변이
    else:
        # 그 노드
        n = list(ast.walk(c.body[i]))[x]
        # 반환 지움
        if 연산자 == "반환지움":
            # None 반환
            n.value = ast.Constant(None)
        # 상수 변경
        elif 연산자 == "상수변경":
            # +1 또는 ×1.5
            n.value = n.value + 1 if isinstance(n.value, int) else n.value * 1.5
        # 비교 뒤집기
        elif 연산자 == "비교뒤집기":
            # 바꾸기
            n.ops = [_반대비교[type(o)]() for o in n.ops]
        # 산술 바꾸기
        else:
            # 바꾸기
            n.op = _반대산술[type(n.op)]()
    # 결과
    return c


# 변이 모듈을 쓸 임시 폴더
_임시 = tempfile.mkdtemp(prefix="자동변이_")
# 번호
_번호 = [0]


# 가져오기(트리): 나무를 파일로 쓰고 모듈로 가져온다
def 가져오기(트리):
    # 번호 증가
    _번호[0] += 1
    # 모듈 이름
    이름 = f"변이_{_번호[0]}"
    # 파일 경로
    경로 = os.path.join(_임시, 이름 + ".py")
    # 쓰기
    with open(경로, "w", encoding="utf-8") as f:
        f.write(ast.unparse(ast.fix_missing_locations(트리)))
    # 모듈 명세
    spec = importlib.util.spec_from_file_location(이름, 경로)
    # 모듈 만들기
    모듈 = importlib.util.module_from_spec(spec)
    # 등록
    sys.modules[이름] = 모듈
    # 실행
    spec.loader.exec_module(모듈)
    # 모듈
    return 모듈


# 실행과 분류
# ═══ 실행과 분류 ═══
# 짝들(x): x 단독과, 함께 쓸 수 있는 짝들
def 짝들(x):
    """x 단독 + 판정틀에서 함께 쓸 수 있는 짝 (두 구현에 같은 조합 목록)"""
    return [(x,)] + [(x, y) for y in 이름들 if y != x and not 틀.조합(T[x], T[y]).조합문제]

# 상태(d, 구현, 클래스들): 관찰·기록 패턴이 모은 상태 (비교용)

# 일반이면
def 상태(d, 구현, 클래스들):
    # 속성에서 바로
    if 구현 == "일반":
        return (list(getattr(d, "값들", [])) if hasattr(d, "값들") else None,
                [repr(v) for v in getattr(d, "이력", [])] if hasattr(d, "이력") else None)
    # 값, 이력
    값 = 이력 = None
    # 패턴마다
    for P in 클래스들:
        # 그 패턴 인스턴스
        나 = d.패턴(P)
        # 관찰이면
        if 나 is not None and P.이름 == "관찰":
            # 값들
            값 = list(나.값들)
        # 기록이면
        if 나 is not None and P.이름 == "기록":
            # 이력
            이력 = [repr(v.결과) for v in 나.이력]
    # 결과
    return 값, 이력


# 돌림(구현, 클래스들): 작업을 돌려 (결과들, 상태, 신호) 를 낸다
def 돌림(구현, 클래스들):
    """(결과들, 관찰 상태, 신호) — 신호: 드러남 / 예외 / None"""
    # 경고 무시
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        # 시도
        try:
            # 일반이면
            if 구현 == "일반":
                # 클래스 합치기
                d = type("변이조합", tuple(클래스들), {})()
            # 판정틀이면
            else:
                # 조합
                d = 틀.조합(*클래스들)()
            # 작업 돌리기
            결과 = [d.판정(*일) for 일 in 작업]
        # 예외면
        except Exception as e:                              # noqa: BLE001 — 실험: 예외도 결과로
            # 예외 신호
            return None, None, f"예외 {type(e).__name__}"
    # 신호
    신호 = None
    # 틀이 조합거부·칸오류·관찰실패를 냈으면
    if 구현 == "틀" and (any(isinstance(r, (틀.조합거부, 틀.칸오류)) for r in 결과) or d.관찰실패):
        # 드러남
        신호 = "드러남"
    # 결과
    return [repr(r) for r in 결과], 상태(d, 구현, 클래스들), 신호


# 원래(구현, x, 묶음): 변이 없는 기준 결과
def 원래(구현, x, 묶음):
    # 일반
    if 구현 == "일반":
        # 일반 MRO 순서로
        return 돌림("일반", _일반차례(묶음, G.표준))
    # 판정틀
    return 돌림("틀", [T[y] for y in 묶음])


# _일반차례: 일반 믹스인 MRO 순서 (사슬 칸 순서를 맞춤)
def _일반차례(묶음, 표):
    # 정렬
    차례 = sorted(묶음, key=lambda y: -T[y].순서)             # 사슬 칸: MRO 앞쪽이 바깥 → 나중에 적용 (뜻 보존과 같은 규칙)
    # + 기본판정
    return [표[y] for y in 차례] + [G.기본판정]


# 분류(...): 변이 클래스로 돌린 결과를 기준과 비교해 분류
def 분류(구현, x, 변이클래스, 원래들, 모듈=None):
    # 목록
    나온 = []
    # 짝마다
    for 묶음, 기준 in 원래들:
        # 일반이면
        if 구현 == "일반":                                  # 변이 모듈의 패턴들끼리 (같은 기본판정을 상속하도록)
            # 변이 모듈의 표
            표 = dict(모듈.표준, **{x: 변이클래스})
            # 돌림
            r = 돌림("일반", _일반차례(묶음, 표)[:-1] + [모듈.기본판정])
        # 판정틀이면
        else:
            # 돌림
            r = 돌림("틀", [변이클래스 if y == x else T[y] for y in 묶음])
        # 기록
        나온.append((r, 기준))
    # 예외가 하나라도 있으면
    if any(r[2] and r[2].startswith("예외") for r, _ in 나온):
        # 예외로 중단
        return "예외로 중단"
    # 드러남이 있으면
    if any(r[2] == "드러남" for r, _ in 나온):
        # 드러남
        return "드러남"
    # 결과·상태가 다르면 (신호 없이)
    if any((r[0], r[1]) != (기준[0], 기준[1]) for r, 기준 in 나온):
        # 조용히 틀림
        return "조용히 틀림"
    # 그 밖엔 같음
    return "같음"


# 구현변이(구현): 한 구현의 모든 패턴·변이를 돌린다
def 구현변이(구현):
    # 결과 줄들
    줄들 = []
    # 일반이면
    if 구현 == "일반":
        # 파일 경로
        경로들 = {x: os.path.join(여기, "비교", "일반믹스인.py") for x in 이름들}
        # 클래스 이름
        클래스이름 = {x: G.표준[x].__name__ for x in 이름들}
    # 판정틀이면
    else:
        # 파일 경로
        경로들 = {x: os.path.join(여기, "패턴들", 틀파일[x] + ".py") for x in 이름들}
        # 클래스 이름
        클래스이름 = {x: x for x in 이름들}
    # 패턴마다
    for x in 이름들:
        # 기준 결과들
        원래들 = [(묶음, 원래(구현, x, 묶음)) for 묶음 in 짝들(x)]
        # 파일 파싱
        트리 = ast.parse(open(경로들[x], encoding="utf-8").read())
        # 클래스 위치
        ci = next(i for i, n in enumerate(트리.body) if isinstance(n, ast.ClassDef) and n.name == 클래스이름[x])
        # 후보마다
        for 연산자, 설명, 위치 in 후보(트리.body[ci]):
            # 나무 복사
            새트리 = copy.deepcopy(트리)
            # 변이 적용
            새트리.body[ci] = 적용(트리.body[ci], 연산자, 위치)
            # 시도
            try:
                # 가져오기
                모듈 = 가져오기(새트리)
                # 변이 클래스
                변이 = getattr(모듈, 클래스이름[x])
            # 정의하다 죽으면
            except Exception as e:                          # noqa: BLE001 — 정의하다 죽는 변이
                # 예외로 중단
                줄들.append({"패턴": x, "연산자": 연산자, "위치": 설명, "분류": f"예외로 중단", "명세": None,
                           "비고": f"정의 중 {type(e).__name__}"})
                # 다음
                continue
            # 분류
            결과 = 분류(구현, x, 변이, 원래들, 모듈)
            # 명세 결과
            명세 = None
            # 판정틀에서 조용히 틀림·같음이면
            if 구현 == "틀" and 결과 in ("조용히 틀림", "같음"):
                # 명세가 잡는가
                명세 = bool(틀.명세확인(변이)) if not 변이.정의문제 else True
            # 기록
            줄들.append({"패턴": x, "연산자": 연산자, "위치": 설명, "분류": 결과, "명세": 명세})
    # 결과
    return 줄들


# 세기(줄들, 열): 연산자별·전체 분류 수
def 세기(줄들, 열="분류"):
    # 연산자별
    나온 = {}
    # 줄마다
    for x in 줄들:
        # 연산자 칸
        o = 나온.setdefault(x["연산자"], {})
        # 세기
        o[x[열]] = o.get(x[열], 0) + 1
    # 전체
    전체 = {}
    # 줄마다
    for x in 줄들:
        # 세기
        전체[x[열]] = 전체.get(x[열], 0) + 1
    # 결과
    return 나온, 전체


# main
def main():
    # 두 구현 변이
    일반, 판정 = 구현변이("일반"), 구현변이("틀")
    # 명세까지 친 분류
    for 줄 in 판정:                                         # 명세까지 쳤을 때의 분류
        줄["명세포함"] = "드러남(명세)" if 줄["분류"] == "조용히 틀림" and 줄["명세"] else 줄["분류"]
    # 요약
    요약 = {"일반 믹스인": 세기(일반)[1], "판정틀": 세기(판정)[1], "판정틀+명세": 세기(판정, "명세포함")[1],
          "연산자별_일반": 세기(일반)[0], "연산자별_판정틀": 세기(판정)[0]}
    # 출력
    for k in ("일반 믹스인", "판정틀", "판정틀+명세"):
        print(f"{k:10} 변이 {sum(요약[k].values()):3}개  {요약[k]}")
    # 명세로도 못 잡은 것
    남은 = [x for x in 판정 if x["명세포함"] == "조용히 틀림"]
    # 출력
    for x in 남은[:12]:
        print(f"  판정틀에서 조용히 틀림: {x['패턴']} {x['연산자']} {x['위치']}")
    # 결과 파일
    with open(os.path.join(여기, "자동변이_결과.json"), "w", encoding="utf-8") as f:
        json.dump({"요약": 요약, "일반": 일반, "판정틀": 판정}, f, ensure_ascii=False, indent=1)
    # DB
    from 보안 import 저장소
    # 저장
    저장소.기록("비교실험", [("자동변이.요약", 요약), ("자동변이.판정틀_남은", 남은)], 비우기=False)
    # 판정틀에서 예외로 중단이 0 이면 성공
    return 요약["판정틀"].get("예외로 중단", 0) == 0


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
