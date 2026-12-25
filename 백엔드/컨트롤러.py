# [초보 안내] MVC 의 '컨트롤러' — 들어온 요청을 미들웨어(검사 단계)들에 차례로 통과시키고, 알맞은 모델 함수를 불러 뷰로 응답을 만든다.
# 미들웨어 순서: 경로 검사 → 크기 검사 → JSON 해석 → 스키마(모양) 검사. 어느 단계든 실패하면 '거부 값' 을 내고 바로 응답한다.
"""컨트롤러 — 4단 형식

    function 처리(요청):
        for 미들웨어:        # 점화식을 넣는다    — 경로 → 크기 → JSON → 스키마. 다듬은 요청 또는 '거부 값'
        if 일괄요청:         # 매개변수를 낳는다  — 단건 / 일괄 / 인증
        return 뷰(모델(…))  # 종속변수          — 값·기각·거부 → (상태, 본문)
        (except)            # 판정예외는 모델(판정틀)이 값으로 돌려준다. 그 밖의 오류는 서버의 경계 하나가 받는다.
"""
# json: 본문 해석
import json

# 틀 패키지
import 틀
# 뷰 모듈 (요청거부 종류들)
from 백엔드 import 뷰 as 뷰모듈
# HTTP 로 쓸 수 있는 패턴 목록들
from 백엔드.모델 import 로봇허용패턴, 허용패턴

# 본문 최대 64KB
최대본문 = 64 * 1024
# 일괄 판정 최대 항목 수
최대일괄 = 1000
# 경로표: (메서드, 주소) → 동작 이름
경로표 = {("POST", "/판정"): "단건", ("POST", "/판정/일괄"): "일괄", ("POST", "/인증"): "인증",
         ("GET", "/패턴"): "패턴", ("GET", "/예외목록"): "예외목록", ("GET", "/건강"): "건강",
         ("POST", "/로봇/판정"): "로봇", ("GET", "/로봇/패턴"): "로봇패턴"}


# 경로검사: 아는 (메서드, 주소) 인지 본다
def 경로검사(요청):
    # (메서드, 주소)
    키 = (요청["메서드"], 요청["경로"])
    # 알면
    if 키 in 경로표:
        # 요청에 '동작' 을 붙여 다음 단계로
        return dict(요청, 동작=경로표[키])
    # 주소는 있는데 메서드가 틀리면 405
    if any(p == 요청["경로"] for _, p in 경로표):
        return 뷰모듈.메서드거부("메서드", "허용되지 않는 메서드")
    # 모르는 주소면 404
    return 뷰모듈.경로거부("경로", "없는 경로")


# 크기검사: 본문이 상한을 넘으면 413
def 크기검사(요청):
    return 뷰모듈.크기거부("본문", f"{최대본문} 바이트 초과") if 요청["본문길이"] > 최대본문 else 요청


# JSON해석: 본문을 JSON 으로 읽는다
def JSON해석(요청):
    # GET 은 본문이 없다
    if 요청["메서드"] == "GET":
        return dict(요청, 자료={})
    # NaN·Infinity 같은 상수는 따로 표시해 두었다가 나중에 거부한다
    try:                                                     # 형식 경계: 잘못된 JSON 은 형식거부 값으로
        자료 = json.loads(요청["본문"].decode("utf-8"), parse_constant=lambda c: {"__상수__": c})
    # JSON 이 아니면
    except (ValueError, UnicodeDecodeError, RecursionError):
        # 형식거부
        return 뷰모듈.형식거부("본문", "JSON 이 아님")
    # 최상위가 객체({})가 아니면
    if not isinstance(자료, dict):
        return 뷰모듈.형식거부("본문", "JSON 객체여야 함")
    # 해석한 자료를 붙여 다음 단계로
    return dict(요청, 자료=자료)


# _연산자(v): JSON 에서 받은 연산자 표현을 틀의 연산자 모양으로 바꾼다 (모양이 틀리면 None)
def _연산자(v):
    """수 · [실수부, 허수부] · {"가중": w, "극점": 수 또는 [실, 허]} · 그 목록 → 틀의 연산자 (모양이 틀리면 None)"""
    # 수(x): 숫자 또는 [실수부, 허수부] → 복소수
    def 수(x):
        # 정수·실수 (bool 제외)
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            return complex(x)
        # [실, 허] 두 숫자
        if isinstance(x, list) and len(x) == 2 and all(isinstance(y, (int, float)) and not isinstance(y, bool) for y in x):
            return complex(x[0], x[1])
        # 그 밖은 None
        return None

    # 하나(x): {"가중": w, "극점": 수} 또는 수 하나
    def 하나(x):
        # 가중·극점 사전이면
        if isinstance(x, dict) and set(x) == {"가중", "극점"} and isinstance(x["가중"], (int, float)) \
                and not isinstance(x["가중"], bool) and 수(x["극점"]) is not None:
            # (가중, 복소수)
            return (float(x["가중"]), 수(x["극점"]))
        # 아니면 수 하나로
        return 수(x)
    # 목록이고 각 원소가 목록·사전이며, [실, 허] 하나짜리가 아니면 연산자 여러 개
    if isinstance(v, list) and v and all(isinstance(x, (list, dict)) for x in v) and not (len(v) == 2 and 수(v) is not None):
        # 하나씩 바꾸고
        나온 = [하나(x) for x in v]
        # 하나라도 틀리면 None
        return None if None in 나온 else 나온
    # 하나짜리
    return 하나(v)


# _일(항목): JSON 항목 하나 → 판정 입력 (연산자, 횟수, 확률, 기준) 또는 사건. 틀리면 오류 설명 글자
def _일(항목):
    # {"사건": 종류, "값": 값} 이면 사건
    if isinstance(항목, dict) and set(항목) == {"사건", "값"} and isinstance(항목["사건"], str):
        return 틀.사건(항목["사건"][:50], 항목["값"])
    # [a, b, c, d] 네 칸이 아니면
    if not (isinstance(항목, list) and len(항목) == 4):
        return "판정 항목은 [연산자, 횟수, 확률, 기준] 또는 {\"사건\": 종류, \"값\": 값}"
    # NaN·Infinity 가 있으면
    if any(isinstance(x, dict) and "__상수__" in x for x in 항목):
        return "NaN·Infinity 는 허용되지 않음"
    # 연산자 변환
    z = _연산자(항목[0])
    # 확률이 목록이면 튜플로 (시행별 확률)
    확률 = tuple(항목[2]) if isinstance(항목[2], list) else 항목[2]
    # 값의 범위·타입 검사는 틀의 검문이 하므로 여기서는 모양만
    return (z if z is not None else "잘못된 연산자", 항목[1], 확률, 항목[3])   # 범위·타입 검사는 틀의 검문이 한다


# _쌍(x): 숫자 두 개짜리 목록인가
def _쌍(x):
    return isinstance(x, list) and len(x) == 2 and all(isinstance(y, (int, float)) and not isinstance(y, bool) for y in x)


# _로봇주기(항목): JSON 항목 하나 → 로봇 판정 주기
def _로봇주기(항목):
    """[시각, [qa1, qa2], [qb1, qb2], 힘, 목표 또는 null] · {"사건": 종류, "값": 값} → 틀의 주기 (값 검사는 틀의 검문이)"""
    # 사건
    if isinstance(항목, dict) and set(항목) == {"사건", "값"} and isinstance(항목["사건"], str):
        return 틀.사건(항목["사건"][:50], 항목["값"])
    # 다섯 칸이 아니면
    if not (isinstance(항목, list) and len(항목) == 5):
        return "주기는 [시각, [qa1, qa2], [qb1, qb2], 힘, 목표|null] 또는 {\"사건\": 종류, \"값\": 값}"
    # NaN·Infinity
    if any(isinstance(x, dict) and "__상수__" in x for x in 항목):
        return "NaN·Infinity 는 허용되지 않음"
    # 시각, 채널 A 관절각, 채널 B 관절각, 힘, 목표
    t, qa, qb, f, 목표 = 항목
    # 관절각·목표 모양 검사
    if not (_쌍(qa) and _쌍(qb) and (목표 is None or _쌍(목표))):
        return "관절각·목표는 수 두 개"
    # ((시각, qa, qb, 힘), 목표)
    return ((t, tuple(qa), tuple(qb), f), tuple(목표) if 목표 is not None else None)


# _로봇스키마: 로봇 요청의 모양 검사
def _로봇스키마(요청, 자료):
    # 패턴 이름 목록
    이름들 = 자료.get("패턴", [])
    # 글자 목록이 아니면
    if not (isinstance(이름들, list) and all(isinstance(x, str) for x in 이름들)):
        return 뷰모듈.스키마거부("패턴", "문자열 목록이어야 함")
    # 중복이거나 모르는 패턴이면
    if len(set(이름들)) != len(이름들) or not set(이름들) <= set(로봇허용패턴):
        return 뷰모듈.기능거부("패턴", "없는 패턴이거나 중복 (GET /로봇/패턴)")
    # 주기 목록
    항목들 = 자료.get("주기들")
    # 비었으면
    if not (isinstance(항목들, list) and 항목들):
        return 뷰모듈.스키마거부("주기들", "비어 있지 않은 목록이어야 함")
    # 너무 많으면
    if len(항목들) > 최대일괄:
        return 뷰모듈.크기거부("주기들", f"{최대일괄}개 초과")
    # 하나씩 변환
    주기들 = [_로봇주기(x) for x in 항목들]
    # 처음으로 틀린 위치
    틀림 = next((i for i, x in enumerate(주기들) if isinstance(x, str)), None)
    # 있으면 그 위치와 이유로 거부
    if 틀림 is not None:
        return 뷰모듈.스키마거부(f"주기들[{틀림}]", 주기들[틀림])
    # 다듬은 요청
    return dict(요청, 이름들=이름들, 주기들=주기들)


# 스키마검사: 동작별로 필요한 칸이 있고 모양이 맞는지 본다
def 스키마검사(요청):
    # GET 은 검사할 본문이 없다
    if 요청["메서드"] == "GET":
        return 요청
    # JSON 자료
    자료 = 요청["자료"]
    # 로봇 요청이면 로봇용 검사
    if 요청["동작"] == "로봇":
        return _로봇스키마(요청, 자료)
    # 패턴 이름 목록
    이름들 = 자료.get("패턴", [])
    # 글자 목록인지
    if not (isinstance(이름들, list) and all(isinstance(x, str) for x in 이름들)):
        return 뷰모듈.스키마거부("패턴", "문자열 목록이어야 함")
    # 중복·모르는 패턴
    if len(set(이름들)) != len(이름들) or not set(이름들) <= set(허용패턴):
        return 뷰모듈.기능거부("패턴", "없는 패턴이거나 중복 (GET /패턴)")
    # 일괄이면
    if 요청["동작"] == "일괄":
        # 항목 목록
        항목들 = 자료.get("일들")
        # 비었으면
        if not (isinstance(항목들, list) and 항목들):
            return 뷰모듈.스키마거부("일들", "비어 있지 않은 목록이어야 함")
        # 너무 많으면
        if len(항목들) > 최대일괄:
            return 뷰모듈.크기거부("일들", f"{최대일괄}개 초과")
        # 하나씩 변환
        일들 = [_일(x) for x in 항목들]
        # 처음 틀린 위치
        틀림 = next((i for i, x in enumerate(일들) if isinstance(x, str)), None)
        if 틀림 is not None:
            return 뷰모듈.스키마거부(f"일들[{틀림}]", 일들[틀림])
        # 다듬은 요청
        return dict(요청, 이름들=이름들, 일들=일들)
    # 단건·인증은 '입력' 하나
    일 = _일(자료.get("입력"))
    # 틀렸거나 사건이면 거부 (사건은 일괄에서만)
    if isinstance(일, str) or isinstance(일, 틀.사건):
        return 뷰모듈.스키마거부("입력", 일 if isinstance(일, str) else "사건은 일괄 판정에서만")
    # 인증이면 허용범위·층 도 검사
    if 요청["동작"] == "인증":
        # 허용범위 [아래, 위], 층 목록 (기본 식·해 둘 다)
        범위, 층들 = 자료.get("허용범위"), 자료.get("층", ["식", "해"])
        # 범위가 실수 두 개이고 아래 ≤ 위 인지
        if not (isinstance(범위, list) and len(범위) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                                              for x in 범위) and 범위[0] <= 범위[1]):
            return 뷰모듈.스키마거부("허용범위", "[아래, 위] 실수 두 개")
        # 층이 '식', '해' 의 부분집합인지
        if not (isinstance(층들, list) and 층들 and set(층들) <= {"식", "해"} and len(set(층들)) == len(층들)):
            return 뷰모듈.스키마거부("층", "['식', '해'] 의 부분")
        # 다듬은 요청
        return dict(요청, 이름들=이름들, 일=일, 범위=tuple(범위), 층들=tuple(층들))
    # 단건
    return dict(요청, 이름들=이름들, 일=일)


# 기본미들웨어: 검사 단계 순서
기본미들웨어 = (경로검사, 크기검사, JSON해석, 스키마검사)


# HTTP상태목록: 결과 종류 경로 → 상태코드 (GET /예외목록 응답)
def HTTP상태목록():
    """판정예외 계층 전체 → 상태 코드"""
    return {t.경로(): t.상태코드 for t in 틀.모든타입()}


# 판정컨트롤러
class 판정컨트롤러:
    # 모델·뷰·미들웨어를 받는다
    def __init__(self, 모델, 뷰=None, 미들웨어들=기본미들웨어):
        self.모델, self.뷰, self.미들웨어들 = 모델, 뷰 or 뷰모듈.응답뷰(), 미들웨어들

    # 처리(요청): (상태코드, 본문) 을 돌려준다
    def 처리(self, 요청):
        # 미들웨어를 차례로
        for 미들웨어 in self.미들웨어들:                    # 점화식을 넣는다: 요청을 한 단계씩 다듬는다
            # 요청을 다듬고
            요청 = 미들웨어(요청)
            # 사전이 아니면(거부 값이면)
            if not isinstance(요청, dict):                 # 거부는 값 — 바로 뷰로
                # 바로 뷰로 그려서 응답
                return self.뷰.그리기(요청)
        # 동작 이름
        동작 = 요청["동작"]
        # 일괄
        if 동작 == "일괄":                                  # 매개변수(구간)를 낳는다
            return self.뷰.그리기_일괄(self.모델.일괄(요청["이름들"], 요청["일들"]))
        # 단건
        if 동작 == "단건":
            return self.뷰.그리기(self.모델.단건(요청["이름들"], 요청["일"]))
        # 인증
        if 동작 == "인증":
            return self.뷰.그리기(self.모델.인증(요청["이름들"], 요청["일"], 요청["범위"], 요청["층들"]))
        # 패턴 목록 보기
        if 동작 == "패턴":
            return 200, {P.이름: {"칸": [k for k in P.칸구현], "성질": P.성질} for P in 허용패턴.values()}
        # 로봇 판정
        if 동작 == "로봇":                                  # 요청 하나 = 안전 계층 하나 (주기 순서대로, 상태는 요청 안에서만)
            # 로봇 결과를 응답 본문으로 바꾸는 함수
            from 로봇.결과 import 응답본문
            # 모델로 판정
            결과들 = self.모델.로봇(요청["이름들"], 요청["주기들"])
            # 각 결과를 본문 + 상태코드로
            return 200, {"판정": "로봇", "개수": len(결과들),
                         "결과": [dict(응답본문(r), 상태=(r.상태코드 if isinstance(r, 틀.판정예외) else 200)) for r in 결과들]}
        # 로봇 패턴 목록
        if 동작 == "로봇패턴":
            return 200, {P.이름: {"칸": [k for k in P.칸구현], "성질": P.성질} for P in 로봇허용패턴.values()}
        # 예외(결과 종류) 목록
        if 동작 == "예외목록":
            return 200, {"HTTP상태": HTTP상태목록()}
        # 건강 확인 (서버가 살아 있음)
        return 200, {"상태": "정상"}
