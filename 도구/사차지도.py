# [초보 안내] 사차(四次) 지도 — 코드의 for · if · 람다 · map · filter · reduce 를 판정틀 4단(for · if · try · except)으로 나누고,
#   '판정틀이 성립하는 곳' 과 '파편' 을 기계적으로 가른다. 결과는 사차지도.md (README 「판정틀이 성립하는 곳」 에서 잇는다).
#
#   4단 칸 (람다 · 고차함수):
#     for    변환 · 순회      map · 조건 없는 컴프리헨션 · forEach · .map(
#     if     골라내기 · 판정  filter · 조건 붙은 컴프리헨션 · any · all · sorted/min/max 의 key · .filter( · .some( · .every( · .find(
#     try    누적 · 반환      reduce · sum · join · .reduce( · .fold( · .sum(
#     except 오류 처리        .catch( · .map_err( · .unwrap_or_else( · 거부를 시험하는 람다
#     칸 밖  콜백             스레드 · 기본값 · 정렬 밖의 람다 — 4단 어디에도 억지로 넣지 않는다
#
#   판정틀이 성립하는 곳: 틀/판정뼈대.py 의 판정뼈대 를 상속하고 칸을 람다 파편으로 채운 클래스 (C 구조체 모방 — 구조체와 함수 분리).
#   후보: 판정뼈대를 쓰지 않았지만 판정틀 조건(미분연산자 · 점화식 · 독립시행 · 매개변수 · 대칭 구간)을 다 갖춘 for.
#     — 재구성 범위(이번에 새로 쓴 코드)에서는 후보가 0 이어야 한다. 원본 코드는 '동작하는 코드는 건드리지 않음' 으로 목록만 둔다.
#   나머지 for · if 는 파편 — 개념(연구/명제표.py 의 개념 전부)을 붙여 모은다.
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""사차지도 — 사차지도(뿌리).만들기() → 자료 / 글() → 사차지도.md 본문 / python 도구/사차지도.py [--검사]"""
# ast: 파이썬 구문 나무 / re: 다른 언어는 무늬로 / os·sys: 파일
import ast
import os
import re
import sys

뿌리기본 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, 뿌리기본)


class 사차지도:
    # ── 전역상수 (default) ──
    칸이름 = ("for", "if", "try", "except", "칸 밖")
    빼는길 = ("보관", "다른틀", "__pycache__", "target", "준비됨", "node_modules", ".git", "인증자료", "실패기록", "py")   # py: 빌드할 때 만드는 프론트/public/py
    재구성범위 = ("게임/", "통신/", "웹/털이.py", "웹/이메일함.py", "웹/경향감시.py", "웹/원격금고.py", "틀/판정뼈대.py", "도구/사차지도.py", "배포/", "생성/")
    _if함수 = {"filter", "any", "all", "sorted", "min", "max"}
    _try함수 = {"sum", "reduce"}
    _except무늬 = re.compile(r"거부|raises|막힘|_실패|assertRaises")
    # 다른 언어: (칸, 무늬)
    다른말 = {
        "JavaScript": ("웹/정적", (".js",), [("for", r"\.forEach\(|\.map\("), ("if", r"\.filter\(|\.some\(|\.every\(|\.find\("),
                                             ("try", r"\.reduce\("), ("except", r"\.catch\("), ("람다", r"=>")]),
        "Rust": ("", (".rs",), [("for", r"\.map\(|\.for_each\(|\.flat_map\("), ("if", r"\.filter\(|\.any\(|\.all\(|\.find\(|\.position\("),
                               ("try", r"\.fold\(|\.sum(?:::<[^>]+>)?\(|\.product\("), ("except", r"\.map_err\(|\.unwrap_or_else\(|\.or_else\("),
                               ("람다", r"\|[A-Za-z_&][A-Za-z0-9_&:, ]*\|")]),
        "Java": ("린", (".java",), [("for", r"\.forEach\(|\.map\("), ("if", r"\.filter\(|\.anyMatch\(|\.allMatch\("),
                                    ("try", r"\.reduce\(|\.collect\("), ("except", r"\.exceptionally\("), ("람다", r"->")]),
    }
    # 개념 → 코드 단서 (개념.정의 의 이름과 같아야 함 — 시험이 확인)
    단서 = {
        "전역상수": r"\b[A-Z_]{3,}\b|나\.[가-힣]+한도|나\.[가-힣]+초|g\.[가-힣]+",
        "매개변수": r"초기조건|매개변수|\bparams?\b|설정|인자",
        "비교자료형": r"<=|>=|==|!=| in |비교",
        "종속변수": r"\breturn\b|결과|답|종속",
        "교집합 없음": r"isdisjoint|& set|서로소|교집합|겹침",
        "독립시행": r"독립|\bany\(|\ball\(",
        "일방향 벡터": r"일방향|단방향|순방향|한 방향",
        "확인과 찾기": r"bisect|탐색|찾기|찾|\.get\(|확인",
        "오일러 항등식 분해": r"cmath|\bexp\(|\bcos\(|\bsin\(|1j|회전|오일러",
        "산술 텐서 기하": r"산술|텐서|ATG|log\(|mod\b|% p\b|높이",
        "두 자리 분해": r"자리|올림|frexp|ldexp|//|carry",
        "높이": r"높이|bit_length|log2|log10",
        "구간 인증": r"구간|하한|상한|Fraction|interval",
        "점화식": r"점화|다음 항|직전|\+=|\*=",
        "포인터 추상화": r"포인터|마지막|가리키|next|prev",
        "이지선다": r"경계|문턱|임계|threshold",
        "예외 목록": r"except|raise|거부|오류",
        "통계적 경향성": r"통계|평균|분산|회귀|median|중앙|로버스트|경향",
        "수렴차수": r"수렴|차수|오차|order",
        "변수분리": r"변수분리|분리|fft|푸리에",
        "값 쪼개기": r"조각|나누기|합치기|shamir|Shamir",
        "육하원칙": r"사유|요청자|누가|언제|어디|기록",
        "곡률": r"곡률|교환|commut|순서",
        "바이어슈트라스": r"바이어|[Ww]eierstrass|특이",
        "가우스 프로세스": r"가우스|[Gg]auss|공분산|kernel|커널",
        "TCP · UDP 통신": r"socket|소켓|sendto|recv|봉투|tcp|udp|TCP|UDP",
        "선형·비선형 스케일링": r"성장|지수율|스케일|비선형",
        "털어도 가져갈 게 없음": r"hmac|scrypt|sha256|encrypt|decrypt|잠그|AESGCM|토큰해시|지문",
    }

    # ── 매개변수 (초기조건) ──
    def __init__(나, 뿌리=뿌리기본):
        나.뿌리 = 뿌리

    def _파일들(나, 끝, 아래=""):
        for 길, 폴더들, 이름들 in os.walk(os.path.join(나.뿌리, 아래)):
            폴더들[:] = sorted(d for d in 폴더들 if d not in 나.빼는길 and not d.startswith("."))
            for 이름 in sorted(이름들):
                if 이름.endswith(끝):
                    yield os.path.relpath(os.path.join(길, 이름), 나.뿌리).replace(os.sep, "/")

    # ── 파이썬: 구문 나무 ──
    @staticmethod
    def _이름들(마디):
        return {n.id for n in ast.walk(마디) if isinstance(n, ast.Name)} | \
               {f"{n.value.id}.{n.attr}" for n in ast.walk(마디) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)}

    @staticmethod
    def _대상(t):
        if isinstance(t, ast.Name):
            return t.id
        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name):
            return f"{t.value.id}.{t.attr}"
        return None

    def _나르는것(나, 반복):
        """for 안에서 직전 값으로 다음 값을 만드는 이름 (점화식) — 개수 세기(+= 상수)와 목록 모으기(append)는 뺀다"""
        답 = set()
        for n in ast.walk(반복):
            if isinstance(n, (ast.FunctionDef, ast.Lambda)) and n is not 반복:
                continue
            if isinstance(n, ast.AugAssign):
                t = 나._대상(n.target)
                if t and not (isinstance(n.value, ast.Constant) and isinstance(n.value.value, (int, float))):
                    답.add(t)
            elif isinstance(n, ast.Assign):
                오른 = 나._이름들(n.value)
                for 표적 in n.targets:
                    for t in (표적.elts if isinstance(표적, ast.Tuple) else [표적]):
                        이름 = 나._대상(t)
                        if 이름 and 이름 in 오른:
                            답.add(이름)
        반복변수 = 나._이름들(반복.target)
        return 답 - 반복변수

    def _판정틀조건(나, 반복, 함수, 모듈상수):
        """for 하나가 판정틀 조건을 다 갖췄는가 → (조건별 참/거짓)"""
        나름 = 나._나르는것(반복)
        조건 = {"점화식": bool(나름)}
        갱신우변 = [n.value for n in ast.walk(반복) if isinstance(n, (ast.AugAssign, ast.Assign)) and
                  any(나._대상(t) in 나름 for t in (n.targets if isinstance(n, ast.Assign) else [n.target]))]
        조건["미분연산자"] = any(isinstance(c, ast.Call) and (나._대상(c.func) or "").split(".")[0] in 모듈상수
                             for r in 갱신우변 for c in ast.walk(r))
        ifs = [n for n in ast.walk(반복) if isinstance(n, (ast.If, ast.IfExp))]
        조건["독립시행"] = any(not (나._이름들(n.test) & 나름) for n in ifs)
        앞 = {나._대상(t) for n in ast.walk(함수) if isinstance(n, ast.Assign) and n.lineno < 반복.lineno for t in n.targets}
        인자 = {a.arg for a in 함수.args.args} if isinstance(함수, ast.FunctionDef) else set()
        조건["매개변수"] = bool(나름) and all(x.split(".")[0] in 앞 | 인자 for x in 나름)
        대칭 = False
        for n in ast.walk(함수):
            if isinstance(n, ast.Compare) and len(n.ops) == 2 and 나._이름들(n) & 나름:
                대칭 = True
            if isinstance(n, ast.Call) and re.search(r"부등식|구간|판정", 나._대상(n.func) or "") and any(나._이름들(a) & 나름 for a in n.args):
                대칭 = True
        조건["대칭 구간"] = 대칭
        return 조건

    def _람다칸(나, 마디, 부모):
        p = 부모.get(id(마디))
        if isinstance(p, ast.keyword) and p.arg == "key":
            return "if"
        if isinstance(p, ast.Call):
            f = (나._대상(p.func) or "").split(".")[-1]
            if f == "map":
                return "for"
            if f in 나._if함수:
                return "if"
            if f in 나._try함수:
                return "try"
            if 나._except무늬.search(f):
                return "except"
        return "칸 밖"

    def _컴프칸(나, 마디, 부모):
        p = 부모.get(id(마디))
        f = (나._대상(p.func) or "").split(".")[-1] if isinstance(p, ast.Call) else ""
        if f in ("sum", "join", "max", "min", "reduce"):
            return "try"
        if f in ("any", "all"):
            return "if"
        if any(g.ifs for g in 마디.generators):
            return "if"
        return "for"

    def _개념(나, 글, 파일):
        붙음 = [c for c, 무늬 in 나.단서.items() if re.search(무늬, 글)]
        return 붙음

    def 파이썬(나):
        칸수 = dict.fromkeys(나.칸이름, 0)
        종류수 = {"lambda": 0, "map": 0, "filter": 0, "reduce": 0, "컴프리헨션": 0, "sum·join": 0, "any·all": 0, "for 문": 0, "if 문": 0}
        성립, 후보, 파편, 넷 = [], [], [], []
        분포 = dict.fromkeys(range(6), 0)
        for 파일 in 나._파일들(".py"):
            if os.path.basename(파일).startswith("test_"):
                continue
            try:
                원문 = open(os.path.join(나.뿌리, 파일), encoding="utf-8").read()
                나무 = ast.parse(원문)
            except (SyntaxError, UnicodeDecodeError):
                continue
            줄들 = 원문.splitlines()
            부모 = {}
            for n in ast.walk(나무):
                for c in ast.iter_child_nodes(n):
                    부모[id(c)] = n
            모듈상수 = {n.name for n in 나무.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | \
                      {t.id for n in 나무.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
            # 판정틀 성립: 판정뼈대를 상속하고 칸을 람다로 채운 클래스
            for n in 나무.body:
                if isinstance(n, ast.ClassDef) and any(나._대상(b) == "판정뼈대" for b in n.bases):
                    칸 = {t.id: v for v in n.body if isinstance(v, ast.Assign) for t in v.targets if isinstance(t, ast.Name)}
                    성립.append({"곳": f"{파일}:{n.lineno} class {n.name}", "칸": sorted(칸),
                               "람다칸": sorted(k for k, v in 칸.items() if isinstance(v.value, ast.Lambda) or
                                              (isinstance(v.value, ast.Name) and v.value.id in 모듈상수))})
            함수들 = [n for n in ast.walk(나무) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            for n in ast.walk(나무):
                if isinstance(n, ast.Lambda):
                    종류수["lambda"] += 1
                    칸수[나._람다칸(n, 부모)] += 1
                elif isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                    종류수["컴프리헨션"] += 1
                    칸수[나._컴프칸(n, 부모)] += 1
                elif isinstance(n, ast.Call):
                    f = (나._대상(n.func) or "").split(".")[-1]
                    if f in ("map", "filter", "reduce"):
                        종류수[f] += 1
                    elif f in ("sum", "join"):
                        종류수["sum·join"] += 1
                    elif f in ("any", "all"):
                        종류수["any·all"] += 1
                elif isinstance(n, (ast.For, ast.If)):
                    종류수["for 문" if isinstance(n, ast.For) else "if 문"] += 1
                    글 = "\n".join(줄들[n.lineno - 1:getattr(n, "end_lineno", n.lineno)])[:4000]
                    곳 = f"{파일}:{n.lineno} {'for' if isinstance(n, ast.For) else 'if'}"
                    if isinstance(n, ast.For):
                        함수 = next((h for h in 함수들 if h.lineno <= n.lineno <= h.end_lineno), 나무)
                        조건 = 나._판정틀조건(n, 함수, 모듈상수)
                        분포[sum(조건.values())] += 1
                        if sum(조건.values()) == 4:
                            넷.append({"곳": 곳, "빠진것": [k for k, v in 조건.items() if not v][0]})
                        if all(조건.values()):
                            후보.append({"곳": 곳, "재구성범위": 파일.startswith(나.재구성범위), "조건": 조건})
                            continue
                    파편.append({"곳": 곳, "개념": 나._개념(글, 파일)})
        return {"칸": 칸수, "종류": 종류수, "성립": 성립, "후보": 후보, "파편": 파편, "분포": 분포, "넷": 넷}

    def 다른언어(나):
        답 = {}
        for 말, (아래, 끝들, 무늬들) in 나.다른말.items():
            수 = {k: 0 for k, _ in 무늬들}
            파일수 = 0
            for 끝 in 끝들:
                for 파일 in 나._파일들(끝, 아래):
                    파일수 += 1
                    글 = open(os.path.join(나.뿌리, 파일), encoding="utf-8", errors="replace").read()
                    for k, 무늬 in 무늬들:
                        수[k] += len(re.findall(무늬, 글))
            답[말] = {"파일": 파일수, **수}
        return 답

    # ── 종속변수 → return ──
    def 만들기(나):
        from 연구.명제표 import 개념
        py = 나.파이썬()
        개념별 = {c: [] for c in 개념.정의}
        for f in py["파편"]:
            for c in f["개념"]:
                if c in 개념별:
                    개념별[c].append(f["곳"])
        return {"파이썬": py, "다른언어": 나.다른언어(), "개념별": 개념별, "모르는단서": sorted(set(나.단서) - set(개념.정의)),
                "단서없는개념": sorted(set(개념.정의) - set(나.단서))}

    def 글(나, 자료=None):
        d = 자료 or 나.만들기()
        py = d["파이썬"]
        줄 = ["# 사차지도 — 판정틀 4단으로 본 for · if · 람다 · map · filter · reduce", "",
              "`python 도구/사차지도.py` 가 만듭니다 (손으로 고치지 말 것). 판정틀이 성립하는 조건은 README 「판정틀이 성립하는 곳」.", "",
              "## 파이썬 — 4단 칸별 (람다 · 컴프리헨션)", "", "| 칸 | 개수 |", "|---|---|"]
        줄 += [f"| {k} | {v} |" for k, v in py["칸"].items()]
        줄 += ["", "| 종류 | 개수 |", "|---|---|"] + [f"| {k} | {v} |" for k, v in py["종류"].items()]
        줄 += ["", "## 다른 언어 — 4단 칸별", "", "| 언어 | 파일 | for | if | try | except | 람다 |", "|---|---|---|---|---|---|---|"]
        줄 += [f"| {말} | {v['파일']} | {v['for']} | {v['if']} | {v['try']} | {v['except']} | {v['람다']} |" for 말, v in d["다른언어"].items()]
        줄 += ["", "## 판정틀이 성립하는 곳 (판정뼈대 상속 · 칸 = 람다 파편 · 구조체와 함수 분리)", ""]
        줄 += [f"- `{s['곳']}` — 칸 {', '.join(s['칸'])} (람다 파편 {len(s['람다칸'])}개)" for s in py["성립"]] or ["- 없음"]
        재 = [h for h in py["후보"] if h["재구성범위"]]
        원 = [h for h in py["후보"] if not h["재구성범위"]]
        줄 += ["", f"## 판정틀 후보 — 조건은 다 갖췄지만 판정뼈대를 쓰지 않은 for", "",
               f"재구성 범위(새로 쓴 코드): **{len(재)}곳** — 0 이어야 함 (시험이 확인).", ""]
        줄 += [f"- `{h['곳']}`" for h in 재]
        줄 += [f"원본 코드: {len(원)}곳 — 동작하는 코드라 건드리지 않고 목록만 둠.", ""] + [f"- `{h['곳']}`" for h in 원]
        줄 += ["", "### 조건 분포 — for 문마다 판정틀 조건(점화식 · 미분연산자 · 독립시행 · 매개변수 · 대칭 구간)을 몇 개 갖췄나", "",
               "| 갖춘 조건 수 | for 문 |", "|---|---|"] + [f"| {k} | {v} |" for k, v in py["분포"].items()]
        줄 += ["", "넷만 갖춘 곳 — 하나가 빠져 판정틀이 아니라 파편으로 둠:", ""]
        줄 += [f"- `{x['곳']}` — 빠진 것: {x['빠진것']}" for x in py["넷"]] or ["- 없음"]
        줄 += ["", f"## 파편 — 개념별 (for · if 문 {len(py['파편'])}개에 개념을 모두 붙임)", "",
               "| 개념 | 파편 수 | 보기 (앞 5곳) |", "|---|---|---|"]
        for c, 곳들 in d["개념별"].items():
            줄.append(f"| {c} | {len(곳들)} | {' · '.join(f'`{x}`' for x in 곳들[:5])} |")
        return "\n".join(줄) + "\n"


if __name__ == "__main__":
    지도 = 사차지도()
    본문 = 지도.글()
    길 = os.path.join(지도.뿌리, "사차지도.md")
    if "--검사" in sys.argv:
        같음 = os.path.exists(길) and open(길, encoding="utf-8").read() == 본문
        print("[통과] 사차지도.md 가 코드와 같음" if 같음 else "[실패] 사차지도.md 가 낡음 — python 도구/사차지도.py 로 다시 만들 것")
        raise SystemExit(0 if 같음 else 1)
    with open(길, "w", encoding="utf-8") as f:
        f.write(본문)
    print(길)
