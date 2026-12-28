"""test_통합 — 합친 계산 서비스(연구 · 오라클 · Lean)와 가둠의 단위 시험. DB 도 웹 서버도 쓰지 않는다."""
import base64
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 웹 import 가둠, 린검사, 연구실, 오라클, 이중인증  # noqa: E402
from 웹.검사 import 검사오류  # noqa: E402

결과 = []


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'통과' if 조건 else '실패'}] {이름}" + (f"  {설명}" if 설명 else ""))


def 거부하나(f):
    try:
        f()
    except 검사오류:
        return True
    return False


def 파이썬(코드, 초=10, **kw):
    return 가둠.가둠().실행([sys.executable, "-I", "-c", 코드], 초=초, 읽기=가둠.가둠.파이썬경로(), **kw)


def 가둠시험():
    os.environ["판정틀_시험비밀"] = "새면안됨"
    검사("가둠: 보통 계산은 된다", 파이썬("print(6*7)").출력.strip() == "42")
    r = 파이썬("open('/etc/passwd').read(); print('읽음')")
    검사("가둠: 서버 파일 읽기 거부", "읽음" not in r.출력 and "PermissionError" in r.오류)
    표적 = os.path.join(tempfile.gettempdir(), "가둠_밖.txt")
    파이썬(f"open({표적!r},'w').write('x')")
    검사("가둠: 작업 폴더 밖 쓰기 거부", not os.path.exists(표적))
    검사("가둠: 작업 폴더 안 쓰기는 된다", 파이썬("open('a','w').write('x'); print('씀')").출력.strip() == "씀")
    r = 파이썬("import socket; socket.create_connection(('127.0.0.1',80)); print('연결')")
    검사("가둠: 네트워크 거부", "연결" not in r.출력 and "PermissionError" in r.오류)
    r = 파이썬("import os; os.fork(); print('갈라짐')")
    검사("가둠: 새 프로세스 거부", "갈라짐" not in r.출력)
    검사("가둠: 환경 변수의 비밀이 넘어가지 않음", "새면안됨" not in 파이썬("import os; print(dict(os.environ))").출력)
    r = 파이썬(f"print(open('/proc/{os.getpid()}/environ').read()); print('훔침')")
    검사("가둠: 서버 프로세스의 환경을 /proc 로도 못 읽음", "훔침" not in r.출력)
    r = 파이썬("while True: pass", 초=1)
    검사("가둠: 무한 루프는 시간 상한에서 끝", r.초과 and r.걸린초 < 4)
    r = 파이썬("while True: print('x'*1000)", 초=5)
    검사("가둠: 출력 폭탄은 크기 상한에서 끝", len(r.출력) <= 가둠.가둠.출력한도)


def 연구시험():
    목 = 연구실.연구실().목록()
    검사("연구: 주제 여덟 개 (P≠NP · 텐서 포함), 모두 문서가 있음", len(목) == 8 and all(len(연구실.연구실().문서(x["번호"])["문서"]) > 1000 for x in 목),
        str([x["이름"] for x in 목]))
    검사("연구: 없는 주제·실행은 거부", 거부하나(lambda: 연구실.연구실().준비(99, "빠른")) and 거부하나(lambda: 연구실.연구실().준비(1, "; rm -rf /")))
    for x in 목:
        for 이름 in x["실행"]:
            r = 연구실.연구실().계산(연구실.연구실().준비(x["번호"], 이름))
            검사(f"연구: {x['이름']} · {이름} 이 가둠 안에서 끝까지 돈다", r["성공"] and len(r["출력"]) > 100, f"{r['초']}초")


def 오라클시험():
    for 층 in 오라클.오라클.층들:
        r = 오라클.오라클().계산(오라클.오라클().준비({"층": 층}))
        검사(f"오라클: {층} 층 판정", r["성공"] and r["결과"], f"{r['초']}초")
    r = 오라클.오라클().계산(오라클.오라클().준비({"층": "지도"}))
    검사("오라클: 관문 통과 (원본이 모두 증명)", r["결과"]["gate"]["passed"])
    검사("오라클: 모르는 층·범위 밖·문자 매개변수 거부",
        거부하나(lambda: 오라클.오라클().준비({"층": "../x"})) and 거부하나(lambda: 오라클.오라클().준비({"층": "계산", "scale": 999}))
        and 거부하나(lambda: 오라클.오라클().준비({"층": "계산", "tol": "1;ls"})) and 거부하나(lambda: 오라클.오라클().준비({"층": "계산", "모름": 1})))
    검사("오라클: 시세 글은 크기 상한", 거부하나(lambda: 오라클.오라클().준비({"층": "시세", "글": "x" * 200000})))


def 린시험():
    r = 린검사.린검사().계산(린검사.린검사().준비({"코드": "theorem t (a b : Nat) : a + b = b + a := Nat.add_comm a b\n#eval 1+1"}))
    말 = str(r["결과"])
    검사("Lean: 맞는 증명 통과 · #eval 2", r["성공"] and "'message': '2'" in 말 and "'severity': 1" not in 말, f"{r['초']}초")
    r = 린검사.린검사().계산(린검사.린검사().준비({"코드": "example : 1 = 2 := rfl"}))
    검사("Lean: 틀린 증명은 오류", "'severity': 1" in str(r["결과"]))
    표적 = os.path.join(tempfile.gettempdir(), "린_밖.txt")
    r = 린검사.린검사().계산(린검사.린검사().준비({"코드": f'#eval IO.FS.writeFile "{표적}" "x"\n#eval IO.FS.readFile "/etc/passwd"\n#eval IO.getEnv "PATH"'}))
    검사("Lean: #eval 로 서버 파일을 쓰거나 읽지 못함", not os.path.exists(표적) and "root:" not in str(r), str(r["결과"])[:120])
    r = 린검사.린검사().계산(린검사.린검사().준비({"코드": "theorem a : 1 = 1 := by\n  rfl", "줄": 1, "칸": 2}))
    검사("Lean: 커서 자리의 증명 목표", "1 = 1" in str(r["결과"].get("목표")))
    r = 린검사.린검사().계산(린검사.린검사().준비({"코드": "import Mathlib\nexample : 1 = 1 := rfl"}))
    검사("Lean: 없는 꾸러미 import 는 분명히 거부 (조용히 통과시키지 않음)", not r["성공"] and "Mathlib" in r["오류"])
    검사("Lean: 너무 긴 코드·글자가 아닌 코드 거부",
        거부하나(lambda: 린검사.린검사().준비({"코드": "a" * 100000})) and 거부하나(lambda: 린검사.린검사().준비({"코드": 3})))


def 이중인증시험():
    # RFC 6238 부록 B 의 시험 벡터 (SHA-1, 8자리의 뒤 6자리)
    비밀 = base64.b32encode(b"12345678901234567890").decode()
    검사("이중 인증: RFC 6238 시험 벡터", [이중인증.시간코드.코드(비밀, t // 30) for t in (59, 1111111109, 1234567890, 20000000000)]
        == ["287082", "081804", "005924", "353130"])
    검사("이중 인증: 쓴 코드는 다시 못 씀", 이중인증.시간코드.맞나(비밀, "287082", 0, 59) == 1 and 이중인증.시간코드.맞나(비밀, "287082", 1, 59) is None)


def 명제표시험():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "연구"))
    from 연구 import 명제표 as 표
    뿌리 = os.path.dirname(os.path.abspath(__file__))
    난제들 = 표.명제표.난제들()
    검사("명제표: 일곱 문제가 모두 있음 (풀린 푸앵카레 포함)", sorted(x.이름 for x in 난제들) == sorted(
        ["리만 가설", "나비에–스톡스", "양–밀스 질량 간극", "BSD 추측", "호지 추측", "P vs NP", "푸앵카레 추측"]))
    for x in 난제들:
        if x.상태 == "해결됨":
            continue
        검사(f"명제표: {x.이름} — 명제·해석법·적용법·응용법·보안 적용·부족한 점이 모두 있음",
            all([x.명제, x.해석법, x.적용법, x.응용법, x.보안적용, x.부족한점]))
        검사(f"명제표: {x.이름} — 명제마다 지위가 정해진 말", all(지 in 표.명제표.지위들 for _, 지 in x.명제))
        검사(f"명제표: {x.이름} — 원문 문서가 실제로 있음", os.path.isfile(os.path.join(뿌리, x.문서)))
        검사(f"명제표: {x.이름} — 같이 쓰는 뜻(선형대수 × 산술 텐서 기하: 매핑 · 계산 · 남는 것) 칸이 있음",
            set(x.함께) == {"산술 텐서 기하", "선형대수", "남는 것"} and all(len(v) > 20 for v in x.함께.values()))
        검사(f"명제표: {x.이름} — 코드 선택(유리한 계산법)과 최근(2026-12 검토) 칸이 있음", x.코드선택 and x.최근
            and all({"방향", "까닭", "이 저장소"} <= set(c) for c in x.코드선택))
    없는개념 = [(x.이름, c) for x in 난제들 for c in x.개념 if c not in 표.개념.정의]
    검사("개념: 난제가 쓰는 개념은 모두 한 곳(개념.정의)에 정의됨", not 없는개념, str(없는개념))
    안쓰는 = [c for c in 표.개념.정의 if not 표.개념.쓰는곳(c)]
    검사("개념: 정의만 있고 아무도 안 쓰는 개념 없음", not 안쓰는, str(안쓰는))
    없는곳 = [(c, f) for c, fs in 표.개념.코드곳.items() for f in fs if c not in 표.개념.정의 or not os.path.isfile(os.path.join(뿌리, f))]
    검사("개념: 통신·게임 코드곳이 정의된 개념과 실제 파일을 가리킴", not 없는곳, str(없는곳))
    검사("개념: 산술 텐서 기하 = 비선형 매핑을 위한 서술 (게임 스케일링) 이 정의·README 에 있음",
        "비선형 매핑" in 표.개념.정의["산술 텐서 기하"] and "비선형 매핑을 위한 서술" in open(os.path.join(뿌리, "README.md"), encoding="utf-8").read())
    겹침 = [c for c in 표.개념.정의 if len(표.개념.쓰는곳(c)) >= 2]
    검사("개념: 둘 이상의 문서에 겹치는 개념이 배치됨", len(겹침) >= 6, ", ".join(겹침))
    틀린곳 = []
    for x in 난제들:
        for 적용 in x.보안적용:
            경로 = os.path.join(뿌리, 적용["파일"])
            if not os.path.isfile(경로) or 적용["기호"] not in open(경로, encoding="utf-8").read():
                틀린곳.append((x.이름, 적용["파일"], 적용["기호"]))
    검사("보안 적용: 가리키는 파일과 기호가 모두 코드에 실제로 있음", not 틀린곳, str(틀린곳))
    검사("보안 적용: 종류는 '실제 코드' 또는 '구조 대응' 뿐", all(a["종류"] in ("실제 코드", "구조 대응") for x in 난제들 for a in x.보안적용))
    세관점 = ["수치해석", "선형대수", "산술 텐서 기하", "대수기하"]
    검사("해석법: 미해결 문제는 모두 네 갈래(수치해석·선형대수·산술 텐서 기하·대수기하) 그대로, 나머지는 덧붙임으로",
        all(list(x.해석법) == 세관점 for x in 난제들 if x.상태 != "해결됨"))
    다섯층 = ["전역상수 (미분연산자)", "매개변수 (초기조건)", "비교 (비교자료형)", "종속변수 (상속함수)", "예외"]
    검사("변수: 미분연산자는 전역상수, 초기조건은 매개변수, 비교자료형, 상속함수는 종속변수 — 다섯 층",
        all(list(x.변수) == 다섯층 for x in 난제들 if x.상태 != "해결됨"))
    from 틀.포인터 import 포인터추상화
    검사("포인터 추상화: 점화식표의 파일·기호가 모두 실제 코드에 있음", not 포인터추상화.확인(뿌리), str(포인터추상화.확인(뿌리)))
    언어들 = {r[3] for r in 포인터추상화.점화식표}
    검사("포인터 추상화: C 원형과 다른 언어(Python·Java·Rust·JavaScript)의 점화식이 모두 있음",
        {"C", "Python", "Java", "Rust", "JavaScript"} <= 언어들, str(언어들))
    검사("포인터 추상화: 언어마다 C 포인터 연산 다섯 가지가 모두 대응됨",
        all(all(연 in v for 연 in 포인터추상화.연산들) for v in 포인터추상화.언어표.values()))
    if_칸 = [x.이름 for x in 난제들 if any(k in str(x.해석법) for k in ("바이어슈트라스", "가우스", "가우시안"))]
    검사("바이어슈트라스·가우스 프로세스는 if(분기) 칸에만 — 세 관점 해석에는 섞지 않음", not if_칸, str(if_칸))
    양 = [x for x in 난제들 if x.이름 == "양–밀스 질량 간극"][0]
    검사("양–밀스: 분기 칸에 조건 · 정상 구간(가우스 프로세스) · 특이 구간(바이어슈트라스)",
        "가우스" in 양.분기.get("정상 구간", "") and "바이어슈트라스" in 양.분기.get("특이 구간", "") and "if" in 양.분기.get("조건", ""))
    검사("바이어슈트라스: 칼럼 2장(전역상수의 예외)과 5장(린데만–바이어슈트라스 → 구간)이 모두 이어짐",
        "바이어슈트라스" in 표.개념.정의["구간 인증"] and any("바이어슈트라스" in x.변수.get("예외", "") for x in 난제들))
    검사("개념: 점화식의 뜻이 포인터로 정의됨", "포인터" in 표.개념.정의["점화식"] and "미분연산자" in 표.개념.정의["전역상수"])
    남음 = [(x.이름, b["부족"]) for x in 난제들 for b in x.부족한점 if b["상태"] == "남음" and not b.get("사유")]
    검사("부족한 점: '남음' 에는 사유가 붙어 있음", not 남음, str(남음))


def 파편시험():
    import ast
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "연구"))
    from 연구.파편 import 파편들
    from 연구.명제표 import 명제표
    결과들 = 파편들.모두()
    뿌리 = os.path.dirname(os.path.abspath(__file__))
    리만 = next(x for x in 명제표.난제들() if x.이름 == "리만 가설")
    검사("명제표: 리만 가설은 2026-11 이후 '외부 형식 증명' 으로 (미해결이라 적지 않음, 클레이 판정 전)",
        리만.상태.startswith("검토 중") and any(지 == "외부 형식 증명" and "리만 가설" in m for m, 지 in 리만.명제)
        and not any(m == "리만 가설" and 지 == "미해결" for m, 지 in 리만.명제))
    검사("명제표 · README: 리만 8장 '부동소수점 산술평균' 이 명제와 루트 README 에 있음",
        sum("부동소수점 산술평균" in m for m, _ in 리만.명제) == 2 and "부동소수점 산술평균" in open(os.path.join(뿌리, "README.md"), encoding="utf-8").read())
    from 웹.연구실 import 연구실
    검사("연구 화면: 여섯 난제 주제에 '유리한 코드 생성' 실행이 있음",
        sum("유리한 코드 생성" in t().모든실행() for t in 연구실.주제들) == 6)
    미해결 = [x.이름 for x in 명제표.난제들() if x.상태 != "해결됨"]
    검사("파편: 풀리지 않은 여섯 문제 × 세 관점 = 18개", sorted((r["문제"], r["관점"]) for r in 결과들)
        == sorted((n, v) for n in 미해결 for v in ("수치해석", "선형대수", "산술 텐서 기하")))
    검사("파편: 어긋난 파편 없음", all(r["판정"] in ("경향 일치", "아직 모름") for r in 결과들),
        str([(r["문제"], r["관점"], r["설명"][:50]) for r in 결과들 if r["판정"] == "어긋남"]))
    나무 = ast.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "연구", "파편.py"), encoding="utf-8").read())
    빠짐 = []
    for c in [n for n in 나무.body if isinstance(n, ast.ClassDef) and n.name in {k.__name__ for k in 파편들.목록}]:
        f = [n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == "실행"][0]
        종류 = {type(n).__name__ for n in ast.walk(f)}
        if not ({"For", "If", "Try"} <= 종류 or {"While", "If", "Try"} <= 종류):
            빠짐.append(c.name)
    검사("파편: 실행() 마다 for · if · try · except 가 글자 그대로 있음", not 빠짐, str(빠짐))
    칸들 = [r["칸"]["for"] for r in 결과들]
    검사("파편: for 칸의 뜻이 파편마다 다름 (미분연산자 하나로 고정하지 않음)", len(set(칸들)) == len(칸들))
    import 도구.보완문서 as 보
    글 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md"), encoding="utf-8").read()
    검사("README: 「세 방향의 해석」 절이 명제표·파편에서 만든 글과 같음 (python 도구/보완문서.py)",
        보.리드미서술().만들기() in 글)


def 경향시험():
    from 틀.통계 import 통계
    r = 통계.회귀([1, 2, 3, 4, 5], [2.1, 3.9, 6.2, 7.8, 10.1])
    검사("통계: 회귀 기울기 2 근처, 구간이 2 를 품음", 통계.판정(r, 2.0) == "경향 일치" and 1.8 < r["기울기"] < 2.2)
    검사("통계: 넓은 구간은 '아직 모름'", 통계.판정({"하한": 0, "상한": 5}, 1, 너비한도=1) == "아직 모름")
    검사("통계: 호에프딩 99% n=100 → ±0.1628 (칼럼 12장 값)", round(통계.호에프딩(100), 4) == 0.1628)
    검사("통계: 로버스트z 는 공격 몇 번에 기준이 안 끌려감", 통계.로버스트z(50, [3, 4, 5, 4, 3, 200, 4]) > 10)
    r = 가둠.가둠().실행([sys.executable, "-I", "연구/경향.py", "all", "--json"], 초=150, 읽기=가둠.가둠.파이썬경로(),
                     파일들={"연구/경향.py": os.path.join(os.path.dirname(os.path.abspath(__file__)), "연구", "경향.py"),
                          "틀/통계.py": os.path.join(os.path.dirname(os.path.abspath(__file__)), "틀", "통계.py"),
                          "연구/텐서/시그마텐서.py": os.path.join(os.path.dirname(os.path.abspath(__file__)), "연구", "텐서", "시그마텐서.py"),
                          "연구/텐서/오일러교대.py": os.path.join(os.path.dirname(os.path.abspath(__file__)), "연구", "텐서", "오일러교대.py"),
                          "틀/판정뼈대.py": os.path.join(os.path.dirname(os.path.abspath(__file__)), "틀", "판정뼈대.py"),
                          "연구/텐서/무한행렬식.py": os.path.join(os.path.dirname(os.path.abspath(__file__)), "연구", "텐서", "무한행렬식.py")}, 메모리=3 << 30)
    import json
    모두 = json.loads(r.출력.strip().splitlines()[-1]) if r.코드 == 0 else {}
    검사("경향: 여덟 주제 모두 가둠 안에서 돎 (텐서 포함)", sorted(모두) == sorted(["리만", "BSD", "호지", "양밀스", "나비에스톡스", "PNP", "칼럼", "텐서"]),
        f"{r.걸린초}초 {r.오류[-200:]}")
    어긋 = [(k, x["명제"][:30]) for k, v in 모두.items() for x in v if x["판정"] in ("어긋남",)]
    검사("경향: 어긋난 명제 없음 (있으면 문서나 검사를 고칠 것)", 모두 and not 어긋, str(어긋))


def 경향감시시험():
    from 웹.경향감시 import 로그인경향
    감 = 로그인경향()
    평소 = [3, 5, 4, 2, 6, 4, 3, 5] * 5
    검사("경향감시: 기록이 모자라면 '아직 모름' (이상으로 보지 않음)", 감.판정(80, 평소[:5]) == "아직 모름")
    검사("경향감시: 평소 범위는 정상", 감.판정(6, 평소) == "정상")
    검사("경향감시: 분당 실패가 평소보다 크게 튀면 이상", 감.판정(90, 평소) == "이상")
    검사("경향감시: 작은 수는 튀어도 정상 (최소 건수)", 감.판정(15, [0] * 40) == "정상")
    # 측정: 공격이 달력 분 경계를 넘어도 놓치지 않는다 (지금 = 어떤 분의 10초 — 40건 중 절반이 앞 분에 떨어짐)
    import sqlite3
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE 로그인시도 (아이디 TEXT, 주소 TEXT, 시각 REAL, 성공 INTEGER)")
    지금 = 1_800_000_000 // 60 * 60 + 10.0
    db.executemany("INSERT INTO 로그인시도 VALUES ('x', 'a', ?, 0)", [(지금 - 60 * m - k,) for m in range(1, 41) for k in range(3)])
    db.executemany("INSERT INTO 로그인시도 VALUES ('d', 'b', ?, 0)", [(지금 - 30 + i * 0.6,) for i in range(40)])
    값, 기록 = 감.측정(db, 지금)
    검사("경향감시: 분 경계를 넘는 공격도 지난 60초로 셈 (예전 달력 분이면 절반만 셌음)", 값 == 40 and len(기록) == 40 and max(기록) == 3, f"{값}건 · 기록 {len(기록)}분")
    검사("경향감시: 분 경계를 넘는 공격도 '이상'", 감.판정(값, 기록) == "이상")


def 열쇠나누기시험():
    from 웹 import 관리
    폴더 = tempfile.mkdtemp()
    열쇠 = os.path.join(폴더, "이중인증.열쇠")
    with open(열쇠, "wb") as f:
        f.write(os.urandom(32))
    원본 = open(열쇠, "rb").read()
    조각들 = 관리.열쇠조각.나누기(열쇠, 3, 5)
    검사("열쇠 나누기: 5조각 중 아무 3조각으로 되살림", 관리.열쇠조각.합치기([조각들[0], 조각들[2], 조각들[4]]) == 원본
        and 관리.열쇠조각.합치기(조각들[1:4]) == 원본)
    try:
        관리.열쇠조각.합치기(조각들[:2])
        모자람 = False
    except ValueError:
        모자람 = True
    검사("열쇠 나누기: 2조각으로는 되살아나지 않고 거부", 모자람)
    가짜 = 조각들[1][:-6] + ("0" if 조각들[1][-6] != "0" else "1") + 조각들[1][-5:]
    try:
        관리.열쇠조각.합치기([조각들[0], 가짜, 조각들[2]])
        위조 = False
    except ValueError:
        위조 = True
    검사("열쇠 나누기: 한 조각이라도 바뀌면 거부 (지문 확인)", 위조)


if __name__ == "__main__":
    if "린" in sys.argv:
        연구시험 = 오라클시험 = 명제표시험 = 파편시험 = 경향시험 = 경향감시시험 = 열쇠나누기시험 = lambda: None
    가둠시험(); 연구시험(); 오라클시험(); 린시험(); 이중인증시험()  # noqa: E702
    명제표시험(); 파편시험(); 경향시험(); 경향감시시험(); 열쇠나누기시험()  # noqa: E702
    print(f"{sum(결과)}/{len(결과)} 통과")
    raise SystemExit(0 if all(결과) else 1)
