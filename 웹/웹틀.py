# [초보 안내] 웹틀 — 이 프로젝트의 네 번째 틀. 판정틀·문서틀·로봇안전틀과 같은 엔진(틀.엔진) 위에 세운다.
# HTTP 요청 하나를 '판정' 하나로 본다: 요청이 들어오면 4단 구조(for 미분연산자 → if 독립시행 → try 종속변수 → except)를
# 차례로 지나 응답 하나가 나온다. 디자인 패턴 27개는 이 4단의 칸을 채우거나(22개), 틀의 기능으로 들어 있다(5개).
# 틀이 패턴에게 넘기지 않는 것(Host·토큰·본문 검사·세션·기본 보안 머리글·쿠키 속성·마지막 500)은 어떤 조합에서도 빠지지 않는다.
# 출처: [S55] RFC 9110·9111·6265·1952 (HTTP 의미·캐시·쿠키·gzip), 4단 구조·칸·계약은 이 프로젝트의 판정틀 — 출처.md
"""웹틀 — 같은 엔진 위의 네 번째 도메인: 웹 요청 하나 = 판정 하나

    층 (칼럼 2장의 세 층을 웹에 놓으면)
        전역 상수   코드·설정·요금제표·출처표 — 프로세스 동안 변하지 않음        ← 싱글턴(전역 칸)·플라이웨이트(정적 칸)
        매개변수    요청 (방법·경로·질의·본문·쿠키) — 그때그때 들어옴              ← 어댑터·인터프리터(입력 칸)
        종속변수    응답 — 위 둘에서 한 방향으로만 계산된다                          ← 커맨드(처리 칸)·브리지(응답 칸)

    function 판정(날요청):
        틀: Host 확인(421) · 바꾸는 요청의 토큰(403)
        입력 칸(사슬)                       날요청 → 요청 (어댑터), 경로 문법 → 길·권한·본문 종류 (인터프리터)
        틀: 세션 → 사람 · 본문 읽기(415·413·400)
        for 미분연산자:                     요청이 상태에 거는 차분 Δ 를 만든다 (팩토리 메서드 → 컴포지트, 사슬)
            틀: 차수 = 0 (읽기만) · 1 (상태를 한 번 바꿈) · 2 (계산이 새 상태를 낳음)
        if 독립시행:                        서로 독립인 허용 검사를 모두 하고 AND (템플릿 메서드·상태(점화식 버킷), 교집합)
        try 종속변수:
            차수 0 이고 GET 이면 캐시(프록시) — 열쇠는 틀이 만들고(사람·Δ 의 세대 포함) 값은 틀이 봉인한다
            일꾼 칸(작업자 풀)이 차수에 맞는 길을 고른다: 읽기풀 · 쓰기(액터) · 작업열(생산자-소비자)
            저장점 칸(메멘토)이 되돌림 범위를 정한다 → 처리 칸(커맨드)이 퍼사드를 부른다
            응답 칸(브리지) → 압축 칸(전략) → 머리글 칸(데코레이터, 사슬) → 틀이 기본 보안 머리글을 마지막에 강제
            관찰 칸(모두): 옵저버(지표)·중재자(메일 등 다른 부품에 알림)
        except 판정예외:                    기각처리 칸(책임 연쇄) — 처리하지 못한 것은 틀이 상태 번호로, 그 밖은 500
    바깥군 칸(추상 팩토리): 결제·메일 짝을 한 군으로 (개발군 = 모의+콘솔, 운영군 = 토스+SMTP)
    수신 칸(리액터) · 작업열 칸(생산자-소비자) · 쓰기 칸(액터): 서버의 사건·작업·쓰기 차례 정책

    틀 기능 (칸이 아닌 패턴): 빌더(웹빌더) · 프로토타입(복제) · 퍼사드(웹/서비스.py) · 이터레이터(차례로) · 비지터(방문)
"""
# hashlib, hmac: 캐시 봉투의 서명
import hashlib
import hmac
# json: 응답 본문
import json
# os: 프로세스 비밀(난수)
import os
# re: 쿠키 값 모양 검사
import re
# threading: 패턴마다 자물쇠 (상태가 있는 패턴을 여러 스레드가 동시에 부르지 못하게)
import threading
# time: 걸린 시간
import time
# zlib: gzip 압축 (압축 칸의 전략이 'gzip' 을 고르면 틀이 압축한다)
import zlib
from urllib.parse import urlsplit
# namedtuple: 이름 붙은 튜플
from collections import OrderedDict, namedtuple

# 틀 패키지
import 틀
# 엔진: 칸틀(모든 틀의 부모)·패턴기반(모든 패턴의 부모)
from 틀.엔진 import 칸틀, 패턴기반
# 웹 거부 종류
from 웹.웹결과 import (거부만들기, 권한없음, 너무큼, 방법없음, 요청거부, 웹거부, 없음, 주소거부, 형식거부)

# ═══ 자료 모양 (모두 이름 붙은 튜플 — 패턴이 몰래 고칠 수 없다) ═══
# 날요청: 서버가 받은 그대로 (본문은 아직 읽지 않음 — 길을 알아야 한도를 정할 수 있어서)
날요청 = namedtuple("날요청", "방법 경로 질의글 머리 주소 시각")
# 요청: 입력 칸을 지난 요청. 길 = 경로 문법이 고른 이름, 종류 = 처리·전역·정적, 권한 = 누구나·로그인·관리자, 본문종류 = 없음·json·파일
요청 = namedtuple("요청", "방법 경로 길 인자 질의 머리 쿠키 주소 시각 종류 권한 본문종류 본문",
                defaults=(None, (), {}, (), {}, "", 0.0, "없음", "누구나", "없음", None))
# 차분: 요청이 상태에 거는 변화 하나 (자원 이름, 변화 = 읽기·만들기·고치기·지우기·계산)
차분 = namedtuple("차분", "자원 변화")
변화들 = ("읽기", "만들기", "고치기", "지우기", "계산")
# 처리결과: 처리 칸이 내는 값 (상태 번호, 값, 쿠키 = None 또는 (토큰, 수명초))
처리결과 = namedtuple("처리결과", "상태 값 쿠키", defaults=(None,))
# 명령: 커맨드 패턴의 명령 객체 (기능 이름, 사람, 인자 사전) — 퍼사드가 실행한다
명령 = namedtuple("명령", "기능 나 인자")
# 일감: 처리 칸이 '오래 걸리는 계산' 을 맡길 때 값 자리에 넣는다 (작업열로 감)
일감 = namedtuple("일감", "기능 자료")
# 파일응답: 내려받기 (이름, 내용 바이트, SHA-256)
파일응답 = namedtuple("파일응답", "이름 내용 해시")
# 웹응답: 마지막 응답 (상태 번호, 머리 = ((이름, 값), …), 본문 바이트)
웹응답 = namedtuple("웹응답", "상태 머리 본문")
# 웹기록: 관찰 칸이 받는 읽기 전용 기록
웹기록 = namedtuple("웹기록", "방법 길 상태 사람 차수 차분 초 캐시 결과")
# 사람요약: 관찰자에게 넘기는 사람 정보 (비밀번호 해시 등은 넣지 않는다)
사람요약 = namedtuple("사람요약", "id 아이디 이메일 요금제 역할")


# 웹봉투: 캐시에 맡기는 응답. 서명은 틀만 만들 수 있다 (_봉인). 패턴이 지어낸 봉투는 서명이 맞지 않아 틀이 알아챈다.
class 웹봉투:
    __slots__ = ("지문", "상태", "종류", "본문", "서명")

    def __init__(self, 지문, 상태, 종류, 본문, 서명):
        for k, v in zip(웹봉투.__slots__, (지문, 상태, 종류, 본문, 서명)):
            object.__setattr__(self, k, v)

    def __setattr__(self, k, v):
        raise AttributeError("웹봉투는 바꿀 수 없음")


# _비밀: 이 프로세스의 봉인 열쇠 (디스크에 남지 않는다)
_비밀 = os.urandom(32)


def _열쇠지문(키):
    return hashlib.sha256(repr(키).encode()).hexdigest()


def _서명(지문, 상태, 종류, 본문):
    return hmac.new(_비밀, f"{지문}|{상태}|{종류}|".encode() + hashlib.sha256(본문).digest(), hashlib.sha256).hexdigest()


def _봉인(키, 상태, 종류, 본문):
    지문 = _열쇠지문(키)
    return 웹봉투(지문, 상태, 종류, 본문, _서명(지문, 상태, 종류, 본문))


# _열기(봉, 키): 봉투가 이 키의 것이고 서명이 맞으면 (상태, 종류, 본문), 아니면 None
def _열기(봉, 키):
    if not isinstance(봉, 웹봉투) or 봉.지문 != _열쇠지문(키):
        return None
    if not hmac.compare_digest(봉.서명, _서명(봉.지문, 봉.상태, 봉.종류, 봉.본문)):
        return None
    return 봉.상태, 봉.종류, 봉.본문


# ═══ 칸 ═══
# 칸표: 칸 이름 → (규칙, 칸 함수가 받는 인자). 규칙은 엔진의 것 — 사슬(차례로 변환) · 하나 · 교집합 · 모두
칸표 = {
    # ── 입구 (매개변수) ──
    "입력": ("사슬", ("요청",)),               # 날요청 → 요청 (어댑터), 경로 문법 → 길 (인터프리터)
    "정적": ("하나", ("경로", "읽기")),         # 정적 파일 바이트 (플라이웨이트 — 프로세스에 하나)
    "전역": ("하나", ("이름", "계산")),         # 전역 상수 (싱글턴 — 메타·요금제·출처·요구사항·검증)
    "캐시": ("하나", ("키", "봉투")),           # 응답 캐시 (프록시) — 봉투 None 이면 찾기, 봉투면 맡기기
    # ── for 미분연산자 ──
    "연산자": ("사슬", ("요청", "차분들")),     # 요청 → 차분 Δ (팩토리 메서드 → 컴포지트)
    # ── if 독립시행 ──
    "허용": ("교집합", ("요청", "사람")),       # 독립 검사 → None(허용) 또는 웹거부 (템플릿 메서드·상태)
    # ── try 종속변수 ──
    "저장점": ("하나", ("차수",)),              # 되돌림 범위 '요청' 또는 '없음' (메멘토)
    "처리": ("하나", ("요청", "사람")),         # 길 → 퍼사드 호출 (커맨드)
    "응답": ("하나", ("값",)),                  # 값 → (콘텐츠 종류, 본문, 머리) (브리지)
    "압축": ("하나", ("종류", "크기", "받음")),  # 'gzip' 또는 '그대로' (전략)
    "머리글": ("사슬", ("요청", "응답")),       # 응답에 머리를 덧붙임 (데코레이터)
    "관찰": ("모두", ("기록",)),                # 지표·알림 (옵저버·중재자)
    # ── except ──
    "기각처리": ("사슬", ("거부",)),            # 거부 → (상태, 값, 머리) 또는 None (책임 연쇄)
    # ── 바깥과 실행 ──
    "바깥군": ("하나", ()),                     # (결제 수단, 메일 수단) 한 군 (추상 팩토리)
    "수신": ("하나", ("사건",)),                # 사건 → 처리기 이름 (리액터)
    "일꾼": ("하나", ("차수",)),                # 차수 → 실행 길 (작업자 풀)
    "작업열": ("하나", ("대기", "용량")),       # 작업을 받을까 (생산자-소비자의 되밀기)
    "쓰기": ("하나", ("일들",)),                # 쓰기 메일함의 처리 차례 (액터)
}
결제수단들 = ("모의", "토스")
메일수단들 = ("콘솔", "SMTP")
처리기들 = ("판정", "마무리", "끄기")
길들 = ("읽기풀", "쓰기", "작업열")


# 웹패턴: 웹틀의 칸을 채우는 패턴의 부모. 엔진의 정의 검사·바이트코드 검사를 그대로 지난다.
class 웹패턴(패턴기반):
    _칸표 = 칸표
    _보조칸 = {}


_쿠키값 = re.compile(r"[A-Za-z0-9_\-]{0,200}")


def _머리쌍들(v):
    return isinstance(v, tuple) and all(isinstance(x, tuple) and len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], str)
                                         and "\n" not in x[0] + x[1] and "\r" not in x[0] + x[1] for x in v)


# 계약: 칸이 낸 값이 다음 단계로 가도 되는가. 어기면 None(→ 칸오류) — 판정틀의 칸 출력 계약과 같은 방식
class 계약:
    @staticmethod
    def 입력(v, 틀, *_):
        return v if isinstance(v, (날요청, 요청)) else None

    @staticmethod
    def 정적(v, 틀, *_):
        return v if isinstance(v, bytes) else None

    @staticmethod
    def 전역(v, 틀, *_):
        return v if isinstance(v, bytes) else None

    @staticmethod
    def 캐시(v, 틀, *_):
        return v if v is None or isinstance(v, 웹봉투) else 계약

    @staticmethod
    def 연산자(v, 틀, *_):
        if not (isinstance(v, tuple) and len(v) <= 32):
            return None
        return v if all(isinstance(d, 차분) and isinstance(d.자원, str) and 0 < len(d.자원) <= 40 and d.변화 in 변화들
                        for d in v) else None

    @staticmethod
    def 허용(v, 틀, *_):
        return v if v is None or isinstance(v, 웹거부) else 계약

    @staticmethod
    def 저장점(v, 틀, *_):
        return v if v in ("요청", "없음") else None

    @staticmethod
    def 처리(v, 틀, *_):
        if not (isinstance(v, 처리결과) and isinstance(v.상태, int) and 200 <= v.상태 <= 299):
            return None
        # 쿠키 값은 글자·숫자·-_ 만 (머리 주입 막기), 수명은 정수
        if v.쿠키 is not None and not (isinstance(v.쿠키, tuple) and len(v.쿠키) == 2 and isinstance(v.쿠키[0], str)
                                      and isinstance(v.쿠키[1], int) and _쿠키값.fullmatch(v.쿠키[0])):
            return None
        return v

    @staticmethod
    def 응답(v, 틀, *_):
        return v if (isinstance(v, tuple) and len(v) == 3 and isinstance(v[0], str) and isinstance(v[1], bytes)
                     and _머리쌍들(v[2])) else None

    @staticmethod
    def 압축(v, 틀, *_):
        return v if v in ("gzip", "그대로") else None

    @staticmethod
    def 머리글(v, 틀, *_):
        return v if (isinstance(v, 웹응답) and isinstance(v.상태, int) and 100 <= v.상태 <= 599 and _머리쌍들(v.머리)
                     and isinstance(v.본문, bytes)) else None

    @staticmethod
    def 기각처리(v, 틀, *_):
        if v is None:
            return None
        ok = (isinstance(v, tuple) and len(v) == 3 and isinstance(v[0], int) and 400 <= v[0] <= 599 and isinstance(v[1], dict)
              and _머리쌍들(v[2]))
        return v if ok else 계약

    @staticmethod
    def 바깥군(v, 틀, *_):
        return v if isinstance(v, tuple) and len(v) == 2 and v[0] in 결제수단들 and v[1] in 메일수단들 else None

    @staticmethod
    def 수신(v, 틀, *_):
        return v if v in 처리기들 else None

    @staticmethod
    def 일꾼(v, 틀, 차수, *_):
        # 상태를 바꾸는 요청(차수 ≥ 1)은 반드시 쓰기 액터나 작업열로 — 읽기풀(읽기 전용 연결)로 보내면 계약 위반
        허용 = {0: ("읽기풀", "쓰기"), 1: ("쓰기",), 2: ("작업열", "쓰기")}[차수]
        return v if v in 허용 else None

    @staticmethod
    def 작업열(v, 틀, *_):
        return v if isinstance(v, bool) else None

    @staticmethod
    def 쓰기(v, 틀, 일들, *_):
        return v if isinstance(v, list) and sorted(v) == list(range(len(일들))) else None


# _정수설정: 웹판정기마다 바꿀 수 있는 정수 설정과 범위
_정수설정 = {"최대본문": (1024, 1 << 20), "최대파일": (1 << 20, 64 << 20), "캐시바이트": (0, 1 << 30), "압축최소": (0, 1 << 20)}

# 기본보안: 틀이 마지막에 강제하는 머리 (패턴이 덮어써도 이 값으로 되돌린다)
기본보안 = (("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
                                         "form-action 'none'; frame-ancestors 'none'"),
          ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"))
쿠키이름 = "pj_sess"
안전쿠키이름 = "__Host-pj_sess"        # HTTPS 에서만: 브라우저가 하위 도메인·평문에서 이 이름의 쿠키를 심지 못하게 막아 준다


# 웹환경: 틀이 쓰는 바깥 것 (서버가 만들어 넣는다). 패턴은 이것을 볼 수 없다 — 퍼사드·중재자만 주입으로 받는다.
class 웹환경:
    def __init__(self, 토큰, 호스트들, 퍼사드, 실행기, 중재자=None, 안전쿠키=False, 정적파일=None, 모드="서버", 금고=None, 공개=False):
        self.토큰, self.호스트들, self.퍼사드, self.실행기 = 토큰, frozenset(호스트들), 퍼사드, 실행기
        self.중재자, self.안전쿠키, self.정적파일, self.모드 = 중재자, 안전쿠키, dict(정적파일 or {}), 모드
        # 금고: 예외 금고 — 500 갈래(칸오류·틀 결함)의 자세한 내용은 여기에만, 응답에는 참조 번호만
        self.금고 = 금고
        # 공개: 인터넷에 여는 서버 — 관리자 길은 이중 인증을 켠 사람만
        self.공개 = 공개


# 웹틀: 네 번째 틀
class 웹틀(칸틀):
    """웹판정기 = 웹틀 + 패턴들.  판정(날요청, 본문읽기) → 웹응답 (실패도 응답으로)"""
    칸표 = 칸표
    패턴기반 = 웹패턴
    계약 = 계약
    틀메서드 = ("판정", "차례로", "복제", "스냅샷", "복원", "패턴", "방문", "수신", "쓰기차례", "일꾼수", "작업설정")
    없음허용 = frozenset({"허용", "기각처리", "캐시"})
    # 패턴 결함은 엔진이 바로 금고에 넣지 않고, 틀이 요청 맥락(방법·길·사람)과 원래 오류를 함께 넣는다 (_금고에)
    금고미룸 = True
    최대본문 = 64 * 1024
    최대파일 = 20 * 1024 * 1024
    캐시바이트 = 64 * 1024 * 1024
    압축최소 = 1024

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        # 지문: 캐시 열쇠에 들어간다 (다른 조합의 캐시 값과 섞이지 않게)
        cls.지문 = tuple(sorted(P.이름 for P in cls.패턴들)) + tuple((k, getattr(cls, k)) for k in _정수설정)

    @classmethod
    def _도메인검사(cls):
        문제 = []
        채운칸 = {k for P in cls.패턴들 for k in P.칸구현}
        # 처리·응답·머리글 칸은 값 패턴이어야 한다 — 같은 요청의 응답이 앞 요청에 따라 달라지면 캐시가 틀린 값을 준다
        for P in cls.패턴들:
            if P.성질 == "상태적" and {"처리", "응답", "머리글"} & set(P.칸구현) and "캐시" in 채운칸:
                문제.append(f"{P.이름}: 처리·응답·머리글 칸의 상태적 패턴은 캐시와 함께 쓸 수 없음")
            if P.병렬:
                문제.append(f"{P.이름}: 웹틀에서 실제 스레드는 서버(실행기)가 맡는다 — 패턴은 병렬을 선언하지 않는다")
        for k, (lo, hi) in _정수설정.items():
            v = getattr(cls, k)
            if not (isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi):
                문제.append(f"설정 {k} 는 {lo}~{hi} 의 정수 (받은 값 {v!r})")
        return 문제

    @classmethod
    def 완전성(cls):
        """서버로 켤 수 있는가 — 조합문제 + 꼭 채울 칸(입력·처리·바깥군). 패턴 하나짜리 명세 확인용 판정기는 이것을 보지 않는다."""
        채운칸 = {k for P in cls.패턴들 for k in P.칸구현}
        return list(cls.조합문제) + [f"서버로 쓰는 웹판정기에는 '{k}' 칸이 꼭 있어야 함" for k in ("입력", "처리", "바깥군")
                                   if k not in 채운칸]

    def __init__(self, 환경=None, **주입):
        # 퍼사드·중재자를 필요로 하는 패턴에게는 환경에서 넣어 준다
        필요 = {x for P in type(self).패턴들 for x in P.필요}
        if 환경 is not None:
            for k in ("퍼사드", "중재자"):
                if k in 필요 and k not in 주입:
                    주입[k] = getattr(환경, k)
        super().__init__(**주입)
        self.환경 = 환경
        # 패턴 결함(칸오류)의 원래 오류는 엔진이 금고에 넣는다 (환경에 금고가 있을 때)
        self.금고 = getattr(환경, "금고", None)
        # 상태가 있는 패턴마다 자물쇠 하나 (값 패턴은 자물쇠 없이 동시에)
        self._자물쇠 = {P: threading.Lock() for P in type(self).패턴들 if P.상태}
        # 세대: 자원마다 쓰기 횟수. 캐시 열쇠에 들어가 쓰기가 생기면 열쇠가 바뀐다 (= 정확한 무효화)
        self._세대 = {}
        self._세대자물쇠 = threading.Lock()
        self._금고분 = [0, 0]
        # 압축표: 같은 본문을 다시 압축하지 않게 (본문 해시 → 압축본), 크기 상한
        self._압축표 = OrderedDict()
        self._압축자물쇠 = threading.Lock()

    def _부름(self, 칸, P, *인자):
        잠 = self._자물쇠.get(P)
        if 잠 is None:
            return 칸틀._부름(self, 칸, P, *인자, 칸오류=틀.칸오류, 판정예외=틀.판정예외)
        with 잠:
            return 칸틀._부름(self, 칸, P, *인자, 칸오류=틀.칸오류, 판정예외=틀.판정예외)

    def _하나부름(self, 칸, *인자, 기본=None):
        P = self._하나(칸)
        return self._부름(칸, P, *인자) if P is not None else 기본

    # ═══ 판정 한 번 ═══
    # ▶ W4 판정 한 번: 조합 문제면 500, 아니면 _한요청 → (except) → _마감 → _관찰 — README「동작 순서」
    def 판정(self, 날, 본문읽기=None):
        """날요청 하나 → 웹응답. 실패도 응답이다 (raise 없음)."""
        시작 = time.perf_counter()
        문제 = self._문제값(틀.조합거부)
        정보 = {"요청": None, "사람": None, "차수": 0, "차분": (), "캐시": False}
        if 문제 is not None:
            결과 = 문제
            응답 = 웹응답(500, (("Content-Type", "application/json; charset=utf-8"),),
                       json.dumps({"오류": "웹판정기 조합 문제: " + 문제.사유}, ensure_ascii=False).encode())
        else:
            try:
                응답, 결과 = self._한요청(날, 본문읽기, 정보)
            except 틀.판정예외 as e:
                결과 = e
                응답 = self._거부응답(e, self._금고에(e, 날, 정보))
            except Exception as e:                            # noqa: BLE001 — 끝 방어: 틀 자신의 결함도 500 으로
                결과 = 틀.칸오류("틀", type(e).__name__)
                응답 = self._거부응답(결과, self._금고에(결과, 날, 정보, 원인=e))
            응답 = self._마감(날, 정보["요청"], 응답)
        사람 = 정보["사람"]
        기록 = 웹기록(날.방법, 정보["요청"].길 if 정보["요청"] else None, 응답.상태,
                   사람요약(사람["id"], 사람["아이디"], 사람["이메일"], 사람["요금제"], 사람["역할"]) if 사람 else None,
                   정보["차수"], 정보["차분"], time.perf_counter() - 시작, 정보["캐시"], 결과)
        self._관찰(기록)
        return 응답

    # ▶ W20 관찰 칸(모두): 지표관찰(옵저버, 행동19 — 비지터로 분류) · 알림중재(중재자, 행동17) — README「동작 순서」
    def _관찰(self, 기록):
        for P in type(self)._차례["관찰"]:
            try:
                self._부름("관찰", P, 기록)
            except Exception as e:                            # noqa: BLE001 — 관찰자의 실패는 응답과 격리
                self.관찰실패.append((P.이름, type(e).__name__))

    def _한요청(self, 날, 본문읽기, 정보):
        환경 = self.환경
        머리 = _머리사전(날)
        # ── 틀: Host 와 토큰 (어떤 조합에서도 빠지지 않는다) ──
        # ▶ W5 [틀] Host 확인(421) · 바꾸는 요청의 토큰 확인(403) — 패턴이 뺄 수 없다 — README「동작 순서」
        if 머리.get("host", "") not in 환경.호스트들:
            raise 주소거부("Host", "허용되지 않은 Host")
        if 날.방법 in ("POST", "PUT", "DELETE") and not hmac.compare_digest(머리.get("x-pangjeong-token", "").encode(),
                                                                           환경.토큰.encode()):
            raise 권한없음("토큰", "토큰이 없거나 틀림 — 화면을 새로 고치세요")
        # 다른 사이트가 시킨 쓰기: 브라우저가 붙이는 Origin·Sec-Fetch-Site 로 거른다 (토큰·SameSite 쿠키와 따로 도는 세 번째 겹)
        if 날.방법 not in ("GET", "HEAD") and not _같은출처(머리, 환경.안전쿠키):
            raise 권한없음("출처", "다른 사이트에서 온 요청")
        # ── 입력 칸 (사슬): 날요청 → 요청 ──
        # ▶ W6 입력 칸(사슬): HTTP어댑터(구조06) → 경로문법(행동15) — 길·권한·본문 종류가 정해진다 — README「동작 순서」
        r = 날
        for P in type(self)._차례["입력"]:
            r = self._부름("입력", P, r)
        if not isinstance(r, 요청) or not isinstance(r.길, str) or r.종류 not in ("처리", "전역", "정적") \
                or r.권한 not in ("누구나", "로그인", "관리자") or r.본문종류 not in ("없음", "json", "파일"):
            raise 없음("경로", "없는 주소")
        if 환경.안전쿠키:                                      # __Host- 쿠키만 세션으로 친다 (평문 이름의 쿠키는 버림)
            r = r._replace(쿠키={쿠키이름: r.쿠키.get(안전쿠키이름)})
        정보["요청"] = r
        # ── 정적 (플라이웨이트) — 틀의 허용 목록에 있는 파일만 ──
        # ▶ W7 정적 길이면 정적 칸(플라이웨이트, 구조11) → 바로 응답 — README「동작 순서」
        if r.종류 == "정적":
            return self._정적(r), "정적"
        # ── 틀: 세션 → 사람 ──
        # ▶ W8 [틀] 쿠키 → 세션 → 사람 (마지막 사용 갱신은 쓰기 액터에 비동기로) — README「동작 순서」
        사람 = 환경.퍼사드.세션사용자(r.쿠키.get(쿠키이름), 환경.실행기.쓰기비동기)
        정보["사람"] = 사람
        # ── 틀: 본문 읽기 (길이 정한 종류와 한도로) ──
        # ▶ W9 [틀] 본문 읽기: 형식 415 · 크기 413 · JSON/NaN 400 (파일은 요금제 한도까지) — README「동작 순서」
        r = r._replace(본문=self._본문(r, 날, 사람, 본문읽기))
        정보["요청"] = r
        # ── 전역 (싱글턴) ──
        # ▶ W10 전역 길이면 전역 칸(싱글턴, 생성05) → 바로 응답 — README「동작 순서」
        if r.종류 == "전역":
            if r.방법 not in ("GET", "HEAD"):
                raise 방법없음("방법", "읽기 전용 자료")
            본 = self._하나부름("전역", r.길, lambda: 환경.퍼사드.전역값(r.길), 기본=None)
            본 = 본 if 본 is not None else 환경.퍼사드.전역값(r.길)
            return 웹응답(200, (("Content-Type", "application/json; charset=utf-8"),), 본), 본
        # ── for 미분연산자: 요청 → Δ ──
        # ▶ W11 for 미분연산자: 연산자 칸(사슬) 경로차분(생성01) → 차분나무(구조08) → [틀] 차수 0·1·2 — README「동작 순서」
        Δ = ()
        for P in type(self)._차례["연산자"]:
            Δ = self._부름("연산자", P, r, Δ)
        차수 = 0 if all(d.변화 == "읽기" for d in Δ) else (2 if any(d.변화 == "계산" for d in Δ) else 1)
        if 차수 == 0 and r.방법 not in ("GET", "HEAD"):
            차수 = 1                                          # 바꾸는 방법은 Δ 가 없어도 쓰기 길로 (보수적으로)
        정보["차수"], 정보["차분"] = 차수, Δ
        # ── if 독립시행: 모든 허용 검사를 따로 하고 AND ──
        # ▶ W12 if 독립시행: 허용 칸(교집합) 경로권한(행동22) · 점화식버킷(행동20) — 모두 돌리고 AND — README「동작 순서」
        거부들 = []
        if 환경.공개 and r.권한 == "관리자" and 사람 and 사람["역할"] == "관리자" and not 사람.get("이중인증"):
            거부들.append(권한없음("이중인증", "관리자는 이중 인증을 켜야 합니다 (계정 화면)"))
        for P in type(self)._차례["허용"]:
            v = self._부름("허용", P, r, 사람)
            if v is not None:
                거부들.append(v)
        if 거부들:
            raise 거부들[0]
        # ── try 종속변수 ──
        # ▶ W13 try 종속변수 ①: 차수 0 GET 이면 캐시 칸(프록시, 구조12) — 열쇠는 틀(사람·세대), 봉인 확인 — README「동작 순서」
        캐시P = self._하나("캐시")
        키 = None
        if 캐시P is not None and 차수 == 0 and r.방법 in ("GET", "HEAD"):
            with self._세대자물쇠:
                세대 = tuple((d.자원, self._세대.get(d.자원, 0)) for d in Δ)
            키 = (type(self).지문, r.길, r.인자, tuple(sorted((k, tuple(v)) for k, v in r.질의.items())),
                 사람["id"] if 사람 else None, 세대)
            봉 = self._부름("캐시", 캐시P, 키, None)
            if 봉 is not None:
                열림 = _열기(봉, 키)
                if 열림 is None:
                    raise 틀.칸오류("캐시", f"패턴 {캐시P.이름}: 봉인이 맞지 않음 (다른 열쇠의 값이거나 바뀐 값)", 패턴=캐시P.이름)
                정보["캐시"] = True
                상태, 종류, 본 = 열림
                return 웹응답(상태, (("Content-Type", 종류),), 본), "캐시"
        # 느린 비밀번호 계산은 쓰기 줄 밖에서 미리 한다 — 로그인 폭주가 모든 사람의 쓰기를 막지 않게
        if r.길 in ("로그인", "가입"):
            미리 = getattr(환경.퍼사드, "미리", None)
            r = 미리(r) if 미리 else r
        # ▶ W14 일꾼 칸(작업자 풀, 동시성26) → 길 · 저장점 칸(메멘토, 행동18) → 되돌림 범위 — README「동작 순서」
        길 = self._하나부름("일꾼", 차수, 기본={0: "읽기풀", 1: "쓰기", 2: "작업열"}[차수])
        저장점 = self._하나부름("저장점", 차수, 기본="요청")
        try:
            결과 = self._실행(r, 사람, 길, 저장점)
        finally:
            if 차수 >= 1:
                self._세대올리기(Δ)
        # ▶ W17 응답 칸(브리지, 구조07) → [틀] Set-Cookie 속성 → 캐시에 봉투로 맡기기 — README「동작 순서」
        종류, 본, 더머리 = self._하나부름("응답", 결과.값, 기본=None) or _기본응답(결과.값)
        머리들 = (("Content-Type", 종류),) + 더머리
        if 결과.쿠키 is not None:
            머리들 += (("Set-Cookie", self._쿠키글(*결과.쿠키)),)
        if 키 is not None and 결과.상태 == 200 and 결과.쿠키 is None and not 더머리:
            self._부름("캐시", 캐시P, 키, _봉인(키, 결과.상태, 종류, 본))
        return 웹응답(결과.상태, 머리들, 본), 결과

    def _세대올리기(self, Δ):
        with self._세대자물쇠:
            for d in Δ:
                if d.변화 != "읽기":
                    self._세대[d.자원] = self._세대.get(d.자원, 0) + 1

    # ▶ W15 길대로: 읽기풀(이 스레드) · 쓰기(액터 A1–A3) · 작업열(실행 R1–R6) — README「동작 순서」
    def _실행(self, r, 사람, 길, 저장점):
        실행기 = self.환경.실행기
        if 길 == "읽기풀":
            return self._처리(r, 사람)
        if 길 == "쓰기":
            결과 = 실행기.쓰기(lambda: self._처리(r, 사람), 저장점)
            if isinstance(결과.값, 일감):                    # 작업열 대신 쓰기를 고른 차수 2: 계산도 액터에서 (느리지만 맞음)
                계산 = self.환경.퍼사드.계산(결과.값)
                결과 = 실행기.쓰기(lambda: self.환경.퍼사드.마무리(결과.값, 계산), 저장점)
            return 결과
        # 작업열: 준비(읽기) → 계산(작업열 일꾼) → 마무리(쓰기 액터)
        결과 = self._처리(r, 사람)
        if not isinstance(결과.값, 일감):
            return 결과
        # ▶ R2 작업열 칸(생산자-소비자, 동시성24): 줄이 차면 503 · 아니면 계산 프로세스로 — README「동작 순서」
        받음 = self._하나부름("작업열", 실행기.대기수(), 실행기.작업용량, 기본=실행기.대기수() < 실행기.작업용량)
        if not 받음:
            raise 거부만들기(503, "계산 작업이 밀려 있습니다 — 잠시 뒤 다시 해 주세요", "작업열")
        # 계산은 작업열 일꾼에서, 끝나면 '작업완료' 사건 → 리액터가 '마무리' 처리기로 → 쓰기 액터
        일 = 결과.값
        with self.환경.퍼사드.자리(사람):                      # 한 사람이 계산 줄을 독차지하지 못하게
            return 실행기.계산후쓰기(self.환경.퍼사드.계산짝(일), lambda 계산: self.환경.퍼사드.마무리(일, 계산), 저장점)

    # ▶ W16 처리 칸(커맨드, 행동14) → 명령 → 퍼사드.부르기 → 기능_… → 도메인 모듈 — README「동작 순서」
    def _처리(self, r, 사람):
        P = self._하나("처리")
        if P is None:                                        # 처리 칸이 비면 할 수 있는 일이 없다 (서버는 완전성 검사로 아예 안 켜짐)
            raise 방법없음("처리", "처리 칸이 비어 있음")
        return self._부름("처리", P, r, 사람)

    def _정적(self, r):
        경로 = r.경로
        if 경로 not in self.환경.정적파일:
            raise 없음("경로", "없는 주소")
        파일, 종류 = self.환경.정적파일[경로]

        def 읽기(p):
            if p != 경로:                                    # 플라이웨이트가 다른 파일을 읽으려 하면 거부
                raise 틀.칸오류("정적", "허용 목록 밖의 파일")
            with open(파일, "rb") as f:
                return f.read()
        본 = self._하나부름("정적", 경로, 읽기, 기본=None)
        본 = 본 if 본 is not None else 읽기(경로)
        if 종류.startswith("text/html"):                      # 첫 화면: 서버 토큰을 틀이 넣는다 (패턴은 토큰을 모른다)
            본 = 본.replace("{{토큰}}".encode(), self.환경.토큰.encode()).replace("{{모드}}".encode(), self.환경.모드.encode())
        return 웹응답(200, (("Content-Type", 종류),), 본)

    def _본문(self, r, 날, 사람, 본문읽기):
        if r.본문종류 == "없음" or 본문읽기 is None:
            return None
        종류 = _머리사전(날).get("content-type", "").split(";")[0].strip().lower()
        if r.본문종류 == "json":
            if 종류 != "application/json":
                raise 형식거부("본문", "본문은 application/json 이어야 함")
            글 = 본문읽기(type(self).최대본문)
            try:
                v = json.loads(글.decode("utf-8"), parse_constant=_nan거부)
            except (UnicodeDecodeError, ValueError, RecursionError):   # RecursionError: 괄호만 수만 겹인 폭탄
                raise 요청거부("본문", "JSON 형식 오류") from None
            if not isinstance(v, dict):
                raise 요청거부("본문", "JSON 최상위는 객체여야 함")
            return v
        if 종류 != "application/octet-stream":
            raise 형식거부("본문", "파일은 application/octet-stream 으로 보내세요")
        한도 = min(type(self).최대파일, self.환경.퍼사드.파일한도(사람))
        return 본문읽기(한도)

    def _쿠키글(self, 값, 수명):
        c = f"{안전쿠키이름 if self.환경.안전쿠키 else 쿠키이름}={값}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max(0, 수명)}"
        return c + ("; Secure" if self.환경.안전쿠키 else "")

    # ── except ──
    # ▶ W18 except: 기각처리 칸(책임 연쇄, 행동13) → 못 받으면 [틀] 상태 번호 · 결함은 500 — README「동작 순서」
    # ▶ W18v 500 갈래(웹거부가 아닌 것)는 예외 금고에: key(상속 경로:사건)는 DB, value 는 이중 잠금·조각 — 응답엔 참조만 — README「동작 순서」
    def _금고에(self, e, 날, 정보, 원인=None):
        금 = self.금고
        if 금 is None or isinstance(e, 웹거부) or not self._금고여유():
            return None
        원인 = 원인 if 원인 is not None else getattr(e, "_원인", None)    # 엔진이 붙여 둔 패턴의 원래 오류
        사람 = 정보.get("사람")
        try:
            return 금.넣기(e, {"방법": 날.방법, "길": 정보["요청"].길 if 정보.get("요청") else None,
                             "사람": 사람["id"] if 사람 else None}, 원인=원인)
        except Exception:                                     # noqa: BLE001 — 금고가 망가져도 응답은 나가야
            return None

    def _금고여유(self):
        """금고에는 1분에 60건까지 — 같은 결함을 되풀이해 디스크를 채우는 공격을 막는다 (넘치면 응답만 500)"""
        with self._세대자물쇠:
            분 = int(time.time() // 60)
            if self._금고분[0] != 분:
                self._금고분 = [분, 0]
            self._금고분[1] += 1
            return self._금고분[1] <= 60

    def _거부응답(self, e, 참조=None):
        머리 = ()
        상태, 값 = None, None
        for P in type(self)._차례["기각처리"]:
            try:
                v = self._부름("기각처리", P, e)
            except 틀.판정예외:
                continue
            if v is not None:
                상태, 값, 머리 = v
                break
        if 상태 is None:                                      # 사슬이 처리하지 못함 → 틀이 상태 번호로 (그 밖은 500)
            if isinstance(e, 웹거부):
                상태, 값 = e.상태코드, {"오류": e.사유}
            else:
                상태, 값 = 500, {"오류": "서버 내부 오류"}
        if 상태 < 500 and not isinstance(e, 웹거부):
            상태 = 500                                        # 칸오류 등을 4xx 로 숨기지 못하게
        if 참조 is not None and 상태 >= 500 and isinstance(값, dict):
            값 = dict(값, 참조=참조.rsplit(":", 1)[1])       # 사건 번호만 (관리자는 금고에서 이 번호로 연다)
        return 웹응답(상태, (("Content-Type", "application/json; charset=utf-8"),) + 머리,
                    json.dumps(값, ensure_ascii=False, allow_nan=False).encode())

    # ── 마감: 머리글 칸(데코레이터) → 압축(전략) → 틀의 기본 보안 머리 ──
    # ▶ W19 머리글 칸(데코레이터, 구조09) → 압축 칸(전략, 행동21) + zlib → [틀] 기본 보안 머리 강제 — README「동작 순서」
    def _마감(self, 날, r, 응답):
        r = r if r is not None else 요청(날.방법, 날.경로)
        for P in type(self)._차례["머리글"]:
            try:
                응답 = self._부름("머리글", P, r, 응답)
            except 틀.판정예외:
                continue
        머리 = dict(응답.머리)
        받음 = _머리사전(날).get("accept-encoding", "")
        종류 = 머리.get("Content-Type", "")
        if 응답.본문 and len(응답.본문) >= type(self).압축최소 and 응답.상태 != 304:
            방식 = self._하나부름("압축", 종류, len(응답.본문), 받음, 기본="그대로")
            if 방식 == "gzip" and "gzip" in 받음:
                응답 = 응답._replace(본문=self._압축(응답.본문))
                머리["Content-Encoding"] = "gzip"
                머리["Vary"] = "Accept-Encoding"
        # 기본 보안 머리는 틀이 마지막에 — 패턴이 약하게 바꿔도 되돌린다. 내려받기는 CSP 를 sandbox 로.
        for k, v in 기본보안:
            머리[k] = v
        if 머리.get("Content-Disposition", "").startswith("attachment"):
            머리["Content-Security-Policy"] = "sandbox"
        if self.환경 is not None and self.환경.안전쿠키:
            머리["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        머리.setdefault("Cache-Control", "no-store")
        return 응답._replace(머리=tuple(머리.items()))

    def _압축(self, 본):
        h = hashlib.sha256(본).digest()
        with self._압축자물쇠:
            if h in self._압축표:
                self._압축표.move_to_end(h)
                return self._압축표[h]
        c = zlib.compressobj(5, zlib.DEFLATED, 31)
        z = c.compress(본) + c.flush()
        with self._압축자물쇠:
            self._압축표[h] = z
            while len(self._압축표) > 128:
                self._압축표.popitem(last=False)
        return z

    # ── 서버(실행기)가 묻는 정책: 패턴이 정하고 틀이 계약으로 확인한다 ──
    def 수신(self, 사건):
        """리액터: 사건 종류 → 처리기 이름 (수신 칸이 비면 틀의 기본표)"""
        return self._하나부름("수신", 사건, 기본={"요청": "판정", "작업완료": "마무리", "멈춤": "끄기"}.get(사건, "끄기"))

    def 쓰기차례(self, 종류들):
        """액터: 메일함의 일 종류들 → 처리 차례 (쓰기 칸이 비면 온 순서)"""
        return self._하나부름("쓰기", tuple(종류들), 기본=list(range(len(종류들))))

    def 일꾼수(self):
        P = self._하나("일꾼")
        n = vars(P).get("크기", 8) if P is not None else 8
        return min(64, max(2, n)) if isinstance(n, int) and not isinstance(n, bool) else 8

    def 작업설정(self):
        """(계산 일꾼 수, 작업열 용량, 방식 '프로세스'|'스레드')"""
        P = self._하나("작업열")
        일꾼, 용량, 방식 = ((vars(P).get("일꾼수", 2), vars(P).get("용량", 8), vars(P).get("방식", "프로세스"))
                        if P is not None else (2, 8, "프로세스"))
        ok = all(isinstance(x, int) and not isinstance(x, bool) for x in (일꾼, 용량)) and 방식 in ("프로세스", "스레드")
        return (min(16, max(1, 일꾼)), min(256, max(1, 용량)), 방식) if ok else (2, 8, "프로세스")

    # ── 이터레이터: 필요한 만큼만 판정 ──
    def 차례로(self, 날요청들, 본문들=None):
        """이터레이터: (날요청, 본문 바이트) 를 하나씩 판정해 내놓는다 (한꺼번에 다 하지 않음)"""
        for i, 날 in enumerate(날요청들):
            본 = (본문들 or {}).get(i)
            yield self.판정(날, (lambda 한도, b=본: _바이트읽기(b, 한도)) if 본 is not None else None)

    # ── 비지터: 결과 종류마다 다른 처리 ──
    def 방문(self, 결과, 방문자):
        """비지터: 결과(처리결과·웹거부·칸오류…)의 종류에 맞는 방문_<타입> 을 부른다 (틀.방문 과 같은 규칙)"""
        if isinstance(결과, 처리결과):
            return 방문자.방문_처리결과(결과)
        if isinstance(결과, str):
            return 방문자.방문_길(결과)
        return 틀.방문(결과, 방문자)

    def 복원(self, 떠둔):
        return None if self._복원(떠둔) else 틀.조합거부("스냅샷", "이 웹판정기의 스냅샷이 아님")


웹틀.지문 = ()


def _머리사전(날):
    """머리 이름은 대소문자를 가리지 않는다 (HTTP) — 소문자 사전으로"""
    return {k.lower(): v for k, v in 날.머리}


def _같은출처(머리, https):
    출처 = 머리.get("origin")
    if 출처 is not None:
        u = urlsplit(출처)
        if u.netloc != 머리.get("host") or (https and u.scheme != "https"):
            return False
    return 머리.get("sec-fetch-site", "same-origin") in ("same-origin", "none")


def _nan거부(x):
    raise ValueError(f"JSON 에 {x} 는 쓸 수 없음")


def _바이트읽기(본, 한도):
    if len(본) > 한도:
        raise 너무큼("본문", f"본문은 1 ~ {한도} 바이트")
    return 본


def _기본응답(값):
    if isinstance(값, 파일응답):
        return "application/octet-stream", 값.내용, ()
    return "application/json; charset=utf-8", json.dumps(값, ensure_ascii=False, allow_nan=False).encode(), ()


# ═══ 빌더 (틀 기능 — 생성03) ═══
class 웹빌더:
    """빌더: 웹판정기를 단계별로 조립한다. 잘못된 단계는 만든 판정기의 조합문제로 남는다 (raise 없음)."""

    def __init__(self):
        self._패턴, self._설정, self._이름, self._문제 = [], {}, None, []

    def 패턴(self, *패턴들):
        self._패턴.extend(패턴들)
        return self

    def 빼기(self, *패턴들):
        """조합에서 패턴을 뺀다 (비교 실험·시험용)"""
        self._패턴 = [P for P in self._패턴 if P not in 패턴들]
        return self

    def 설정(self, **설정):
        for k, v in 설정.items():
            if k in _정수설정:
                self._설정[k] = v
            else:
                self._문제.append(f"모르는 설정 {k!r} (설정: {', '.join(_정수설정)})")
        return self

    def 이름(self, 이름):
        self._이름 = 이름
        return self

    def 만들기(self):
        이름 = self._이름 or "웹판정기_" + "_".join(getattr(P, "이름", "?") for P in self._패턴)
        return type(이름, (웹틀,), {"패턴들": tuple(self._패턴), "_빌더문제": tuple(self._문제), **self._설정})


def 조합(*패턴들, 이름=None, **설정):
    return 웹빌더().패턴(*패턴들).설정(**설정).이름(이름).만들기()
