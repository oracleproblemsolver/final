# [초보 안내] 퍼사드(구조10) — 웹틀의 패턴이 도메인(계정·로봇 자료·실행·게시판·저장소·구독)에 닿는 유일한 문.
# 패턴은 바이트코드 검사 때문에 파일·시각·난수·네트워크를 직접 쓸 수 없다. 그런 일은 모두 이 퍼사드가 한다.
# 커맨드 패턴(행동14)이 요청을 '명령' 으로 바꾸면, 이 퍼사드의 같은 이름 함수가 그 명령을 실행한다.
# 도메인 오류(저장소오류·검사오류)는 여기서 웹거부(판정예외)로 바꾼다 — 틀의 except 단계(책임 연쇄)가 받을 수 있게.
"""웹.서비스 — 퍼사드: 사용 사례 함수 모음 (커맨드가 이름으로 부른다)

    연결  스레드마다 하나 — 읽기풀 일꾼은 읽기 전용 연결, 쓰기 액터는 쓰기 연결(묶음연결: 요청 하나 = 트랜잭션 하나)
    오류  저장소오류(상태, 말) → 같은 상태 번호의 웹거부 · 검사오류 → 값거부(422)
"""
import json
import os
import threading
import time
import secrets
from contextlib import contextmanager
from urllib.parse import unquote

from 로봇.공간 import 모델3 as M
from 로봇.고차.안전틀2 import _실수설정
from 웹 import 검사 as 검
from 웹.계산기록 import 계산기록
from 웹.린검사 import 린검사
from 웹.연구실 import 연구실
from 웹.오라클 import 오라클
from 웹.이중인증 import 이중인증저장
from 웹 import 게시판 as 게
from 웹 import 계정 as 계
from 웹 import 구독
from 웹 import 실행 as 실
from 웹 import 자료실 as 자
from 웹 import 저장소 as 저
from 웹.웹결과 import 값거부, 거부만들기, 방법없음, 웹거부, 권한없음
from 웹.웹틀 import 일감, 처리결과, 파일응답

세션수명 = 계.세션수명
사람당계산 = 2                                              # 한 사람이 동시에 돌리는 계산 수
# 일감 이름 → (계산 함수, 기록에 남길 종류). 계산 함수는 DB 를 모른다.
계산표 = {"연구": (연구실().계산, "연구"), "오라클": (오라클().계산, "오라클"), "린": (린검사().계산, "Lean")}
기 = 계산기록()


class 본문(dict):
    """요청 본문 + 쓰기 줄 밖에서 미리 한 비밀번호 계산. 손님이 보낸 JSON 은 보통 dict 라 '미리' 를 흉내 낼 수 없다."""
    미리 = None


# 메타(): 화면이 입력 칸을 그리는 데 쓰는 설명표 (고장 종류, 한계·판정기·센서 칸의 범위와 뜻, 결제 수단)
def 메타(결제이름=None):
    return {"고장종류": list(검.고장종류), "제약이름": list(M.제약이름), "분류": list(검.분류들),
            "한계칸": {k: list(v) for k, v in 검.한계칸.items()}, "센서칸": {k: list(v) for k, v in 검.센서칸.items()},
            "판정기칸": {k: [lo, hi, 검.판정기설명.get(k, "")] for k, (lo, hi) in _실수설정.items()},
            "자동칸": list(검.자동칸), "기본안전설정": 검.기본안전설정(), "결제수단": 결제이름 or 구독.결제수단이름()}


def _정수칸(b, 칸, 없어도=False):
    x = (b or {}).get(칸)
    if x is None and 없어도:
        return None
    if isinstance(x, bool) or not isinstance(x, int):
        raise 검.검사오류(f"{칸}: 정수여야 함")
    return x


class 서비스:
    """퍼사드. 기능 이름 = 커맨드가 고른 명령 이름. 모든 기능은 (나, 인자) 를 받고 처리결과 또는 일감을 낸다."""

    def __init__(self, db경로, 바깥군=("모의", "콘솔"), 메일=None):
        self.db경로 = db경로
        self.결제이름, self.메일이름 = 바깥군
        self.메일 = 메일 or 계.메일발송기()
        self.금고 = None                                       # 서버가 금고를 만든 뒤 꽂아 준다 (가입 때 개인정보를 넣고, 세션 지문 대조)
        self.지표공급 = lambda: {}
        self._지역 = threading.local()
        self._기본 = None                       # 스레드에 연결이 없을 때 (명령줄·시험의 한 줄 실행기)
        self._전역 = {}
        self.비밀함 = None                                     # 이중 인증 비밀을 잠그는 열쇠 (서버가 꽂아 준다)
        self.공개 = False
        self._느린계산 = threading.BoundedSemaphore(2)         # 비밀번호 해시는 한 번에 32MB — 동시에 둘까지
        self._도는 = {}
        self._도는자물쇠 = threading.Lock()

    # ── 연결 ──
    def 연결지정(self, db):
        """이 스레드가 쓸 연결 (쓰기 액터는 묶음연결, 한 줄 실행기는 보통 연결)"""
        self._지역.db = db

    def 기본연결(self, db):
        self._기본 = db

    def _db(self):
        db = getattr(self._지역, "db", None)
        if db is None:
            if self._기본 is not None:
                return self._기본
            db = 저.읽기연결(self.db경로)       # 읽기풀 일꾼: 처음 쓸 때 읽기 전용 연결을 연다
            self._지역.db = db
        return db

    # ── 틀이 직접 부르는 것 ──
    def 세션사용자(self, 토큰, 쓰기비동기=None):
        고치기 = None
        if 쓰기비동기 is not None:
            def 고치기(h, t):
                쓰기비동기(lambda: 계.세션갱신(self._db(), h, t))
        return 계.세션사용자(self._db(), 토큰, 고치기, 금고=self.금고)

    @contextmanager
    def 자리(self, 나):
        i = 나["id"] if 나 else None
        with self._도는자물쇠:
            if self._도는.get(i, 0) >= 사람당계산:
                raise 거부만들기(429, f"계산은 한 번에 {사람당계산}개까지입니다 — 끝난 뒤 다시 해 주세요")
            self._도는[i] = self._도는.get(i, 0) + 1
        try:
            yield
        finally:
            with self._도는자물쇠:
                self._도는[i] -= 1
                if not self._도는[i]:
                    del self._도는[i]

    def 미리(self, r):
        """로그인·가입의 비밀번호 해시를 쓰기 줄에 들어가기 전에 계산한다 (맞고 틀림의 결정과 기록은 쓰기 줄에서)"""
        b = 본문(r.본문 or {})
        비번 = b.get("비밀번호")
        if isinstance(비번, str) and len(비번) <= 128 and isinstance(b.get("아이디"), str) and len(b["아이디"]) <= 40:
            if not self._느린계산.acquire(timeout=5):
                raise 거부만들기(503, "로그인이 몰렸습니다 — 잠시 뒤 다시 해 주세요")
            try:
                if r.길 == "로그인":
                    b.미리 = self._감싸기(lambda: 계.비밀번호확인(self._db(), b["아이디"].strip().lower(), 비번, r.주소))
                else:
                    self._감싸기(lambda: 검.비밀번호검사(비번, 검.아이디검사(b["아이디"])))
                    b.미리 = 계.해시(비번)
            finally:
                self._느린계산.release()
        return r._replace(본문=b)

    def 파일한도(self, 나):
        return 구독.한도(나)["파일MB"] * 1024 * 1024 if 나 else 0

    def 전역값(self, 이름):
        """전역 상수 (JSON 바이트). 싱글턴 패턴이 프로세스에 한 번만 부르고 기억한다."""
        값 = {"메타": lambda: 메타(self.결제이름), "요금제": lambda: 구독.요금제들, "검증": 실.검증요약,
             "요구사항": 실.요구사항표, "출처": 실.출처표, "계산차림": self._계산차림}[이름]()
        return json.dumps(값, ensure_ascii=False, allow_nan=False).encode()

    @staticmethod
    def _계산차림():
        return {"연구": 연구실().목록(), "오라클": {k: {p: list(v) for p, v in 칸.items()} for k, (_, 칸) in 오라클.층들.items()},
                "시세예시": 오라클.예시글, "준비": {"오라클": 오라클().있음(), "Lean": 린검사().있음()}}

    def 판정db시각(self):
        try:
            return os.path.getmtime(os.path.join(실.뿌리, "판정.db"))
        except OSError:
            return 0.0

    def 계산(self, 일):
        return 계산표[일.기능][0](일.자료["자료"]) if 일.기능 in 계산표 else 실.실행계산(일.자료)

    def 계산짝(self, 일):
        """(함수, 인자) — 다른 프로세스로 보낼 수 있게 (람다가 아닌 모듈 함수)"""
        if 일.기능 in 계산표:
            return 계산표[일.기능][0], (일.자료["자료"],)
        return 실.실행계산, (일.자료,)

    def 마무리(self, 일, 계산):
        return self._감싸기(lambda: self._실행마무리(일, 계산))

    def _실행마무리(self, 일, 계산):
        if 일.기능 in 계산표:
            i = 기.저장(self._db(), 일.자료["나"], 계산표[일.기능][1], 일.자료["자료"], 계산)
            return 처리결과(201, {"id": i, **계산})
        i, 요약 = 실.실행마무리(self._db(), 일.자료, 계산)
        return 처리결과(201, {"id": i, "요약": 요약})

    # ── 커맨드가 부르는 문 ──
    def 부르기(self, 명령):
        """명령(기능, 나, 인자) 를 실행한다. 도메인 오류는 웹거부로."""
        f = getattr(self, "기능_" + 명령.기능, None)
        if f is None:
            raise 방법없음("기능", f"모르는 명령 {명령.기능}")
        return self._감싸기(lambda: f(명령.나, 명령.인자))

    @staticmethod
    def _감싸기(f):
        try:
            return f()
        except 웹거부:
            raise
        except 저.저장소오류 as e:
            raise 거부만들기(e.상태, e.말) from None
        except 검.검사오류 as e:
            raise 값거부("입력", str(e)) from None

    # ═══ 기능들 (이름은 '기능_' + 명령 이름) ═══
    # ── 계정 ──
    def 기능_가입(self, 나, a):
        b, db = a["본문"], self._db()
        아이디 = 검.아이디검사(b.get("아이디"))
        계.가입(db, 아이디, 검.이메일검사(b.get("이메일")), 검.비밀번호검사(b.get("비밀번호"), 아이디), a["주소"], 금고=self.금고, 계산된=getattr(b, "미리", None))
        저장값 = db.execute("SELECT 비밀번호 FROM 사용자 WHERE 아이디 = ?", (아이디,)).fetchone()[0]
        토큰, 사용자 = 계.로그인(db, 아이디, b["비밀번호"], a["주소"], 확인된=(저장값, True))
        return 처리결과(201, {"사용자": 사용자}, (토큰, 세션수명))

    def 기능_로그인(self, 나, a):
        b = a["본문"]
        아이디, 비번 = b.get("아이디"), b.get("비밀번호")
        if not isinstance(아이디, str) or not isinstance(비번, str) or len(아이디) > 40 or len(비번) > 128:
            raise 거부만들기(400, "아이디와 비밀번호를 넣으세요")
        토큰, 사용자 = 계.로그인(self._db(), 아이디.strip().lower(), 비번, a["주소"], getattr(b, "미리", None), self._둘째(b.get("코드")))
        return 처리결과(200, {"사용자": 사용자}, (토큰, 세션수명))

    def _둘째(self, 코드):
        return None if self.비밀함 is None else (lambda db, i: 이중인증저장(self.비밀함).확인(db, i, 코드))

    def _비밀번호다시(self, 나, a):
        """위험한 일 앞에서 비밀번호를 다시 확인한다 (열어 둔 화면을 남이 쓰는 경우)"""
        비번 = a["본문"].get("비밀번호")
        r = self._db().execute("SELECT 비밀번호 FROM 사용자 WHERE id = ?", (나["id"],)).fetchone()
        if not isinstance(비번, str) or len(비번) > 128 or not 계.맞나(비번, r[0]):
            raise 거부만들기(403, "비밀번호가 맞지 않습니다")

    def 기능_이중인증시작(self, 나, a):
        self._비밀번호다시(나, a)
        return 처리결과(200, 이중인증저장(self.비밀함).시작(self._db(), 나))

    def 기능_이중인증켜기(self, 나, a):
        return 처리결과(200, 이중인증저장(self.비밀함).켜기(self._db(), 나, a["본문"].get("코드")))

    def 기능_이중인증끄기(self, 나, a):
        self._비밀번호다시(나, a)
        if not 이중인증저장(self.비밀함).확인(self._db(), 나["id"], a["본문"].get("코드")):
            raise 거부만들기(403, "이중 인증 코드가 맞지 않습니다")
        이중인증저장(self.비밀함).끄기(self._db(), 나)
        return 처리결과(200, {"안내": "이중 인증을 껐습니다"})

    # ── 계산 서비스: 준비(입력 검사) → 일감 → 작업열(가둠 안에서) → 기록 ──
    def _계산일감(self, 기능, 나, 자료):
        기.한도확인(self._db(), 나, 계산표[기능][1])
        return 처리결과(202, 일감(기능, {"나": 나, "자료": 자료}))

    def 기능_연구읽기(self, 나, a):
        return 처리결과(200, 연구실().문서(a["번호"]))

    def 기능_연구실행(self, 나, a):
        return self._계산일감("연구", 나, 연구실().준비(a["번호"], a["본문"].get("실행")))

    def 기능_오라클실행(self, 나, a):
        return self._계산일감("오라클", 나, 오라클().준비(a["본문"]))

    def 기능_린검사(self, 나, a):
        return self._계산일감("린", 나, 린검사().준비(a["본문"]))

    def 기능_연구지도(self, 나, a):
        return 처리결과(200, 연구실().지도())

    def 기능_계산목록(self, 나, a):
        return 처리결과(200, 기.목록(self._db(), 나))

    def 기능_계산읽기(self, 나, a):
        return 처리결과(200, 기.읽기(self._db(), a["번호"], 나))

    def 기능_계산지우기(self, 나, a):
        기.지우기(self._db(), a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    def 기능_로그아웃(self, 나, a):
        계.로그아웃(self._db(), a["토큰"])
        return 처리결과(200, {"로그아웃": True}, ("", 0))

    def 기능_재설정요청(self, 나, a):
        이메일 = a["본문"].get("이메일")
        if isinstance(이메일, str) and len(이메일) <= 254:
            계.재설정요청(self._db(), 이메일.strip(), self.메일, f"{'https' if self.공개 else 'http'}://{a['호스트']}")
        # 있는 이메일이든 없든 같은 대답 (가입 여부를 알아내지 못하게)
        return 처리결과(200, {"안내": "가입된 이메일이면 재설정 토큰을 보냈습니다"})

    def 기능_재설정(self, 나, a):
        계.재설정(self._db(), a["본문"].get("토큰"), a["본문"].get("새비밀번호"))
        return 처리결과(200, {"안내": "비밀번호를 바꿨습니다 — 새 비밀번호로 로그인하세요"})

    def 기능_내정보(self, 나, a):
        if 나 is None:
            return 처리결과(200, {"사용자": None})
        return 처리결과(200, {"사용자": 나, "구독": 구독.내구독(self._db(), 나)})

    def 기능_비밀번호바꾸기(self, 나, a):
        저.로그인필요(나)
        b = a["본문"]
        계.비밀번호바꾸기(self._db(), 나, b.get("지금비밀번호") or "", 검.비밀번호검사(b.get("새비밀번호"), 나["아이디"]), a["토큰"])
        return 처리결과(200, {"안내": "비밀번호를 바꿨습니다 — 다른 기기의 로그인은 끊었습니다"})

    def 기능_탈퇴(self, 나, a):
        저.로그인필요(나)
        계.탈퇴(self._db(), 나, a["본문"].get("비밀번호") or "")
        return 처리결과(200, {"안내": "탈퇴했습니다. 내 자료는 모두 지웠습니다"}, ("", 0))

    # ── 팔 · 안전설정 ──
    def _자원응답(self, 표, i, 나):
        r = 저.읽기(self._db(), 표, i, 나)
        if 표 == "안전설정":
            r["경고"] = 검.안전설정정의검사(r["정의"])[1]
        return r

    def _자원만들기(self, 표, 나, b):
        검사 = 검.팔정의검사 if 표 == "팔" else (lambda d: 검.안전설정정의검사(d)[0])
        i = 저.만들기(self._db(), 표, 나, 검.이름검사(b.get("이름")), 검.글검사(b.get("설명"), "설명"), 검사(b.get("정의")))
        return 처리결과(201, self._자원응답(표, i, 나))

    def _자원고치기(self, 표, 나, i, b):
        검사 = 검.팔정의검사 if 표 == "팔" else (lambda d: 검.안전설정정의검사(d)[0])
        저.고치기(self._db(), 표, i, 나, 검.이름검사(b.get("이름")), 검.글검사(b.get("설명"), "설명"), 검사(b.get("정의")))
        return 처리결과(200, self._자원응답(표, i, 나))

    def 기능_팔목록(self, 나, a):
        return 처리결과(200, 저.목록(self._db(), "팔", 나))

    def 기능_팔만들기(self, 나, a):
        return self._자원만들기("팔", 나, a["본문"])

    def 기능_팔읽기(self, 나, a):
        return 처리결과(200, self._자원응답("팔", a["번호"], 나))

    def 기능_팔고치기(self, 나, a):
        return self._자원고치기("팔", 나, a["번호"], a["본문"])

    def 기능_팔지우기(self, 나, a):
        저.지우기(self._db(), "팔", a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    def 기능_설정목록(self, 나, a):
        return 처리결과(200, 저.목록(self._db(), "안전설정", 나))

    def 기능_설정만들기(self, 나, a):
        return self._자원만들기("안전설정", 나, a["본문"])

    def 기능_설정읽기(self, 나, a):
        return 처리결과(200, self._자원응답("안전설정", a["번호"], 나))

    def 기능_설정고치기(self, 나, a):
        return self._자원고치기("안전설정", 나, a["번호"], a["본문"])

    def 기능_설정지우기(self, 나, a):
        저.지우기(self._db(), "안전설정", a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    # ── 시나리오 · 실행 ──
    def 기능_시나리오목록(self, 나, a):
        return 처리결과(200, 저.시나리오목록(self._db(), 나))

    def _시나리오인자(self, 나, b):
        db = self._db()
        팔 = 저.읽기(db, "팔", _정수칸(b, "팔_id"), 나)
        설정 = 저.읽기(db, "안전설정", _정수칸(b, "안전설정_id"), 나)
        정의 = 검.시나리오정의검사(b.get("정의"), 팔["정의"], 설정["정의"], 구독.한도(나)["최대주기"])
        return (검.이름검사(b.get("이름")), 팔["id"], 설정["id"], 정의, 검.글검사(b.get("메모"), "메모"))

    def 기능_시나리오만들기(self, 나, a):
        저.로그인필요(나)
        인자 = self._시나리오인자(나, a["본문"])
        구독.확인(self._db(), 나, "시나리오")
        i = 저.시나리오만들기(self._db(), 나, *인자)
        return 처리결과(201, 저.시나리오읽기(self._db(), i, 나))

    def 기능_시나리오읽기(self, 나, a):
        return 처리결과(200, 저.시나리오읽기(self._db(), a["번호"], 나))

    def 기능_시나리오고치기(self, 나, a):
        저.로그인필요(나)
        저.시나리오고치기(self._db(), a["번호"], 나, *self._시나리오인자(나, a["본문"]))
        return 처리결과(200, 저.시나리오읽기(self._db(), a["번호"], 나))

    def 기능_시나리오지우기(self, 나, a):
        저.시나리오지우기(self._db(), a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    # ▶ R1 실행 준비(읽기 연결): 시나리오·팔·안전설정 읽기, 요금제 한도 → 일감 — README「동작 순서」
    def 기능_실행(self, 나, a):
        """차수 2: 여기서는 준비만 하고 일감을 낸다 → 틀이 작업열(계산) → 쓰기 액터(마무리) 로 보낸다"""
        return 처리결과(202, 일감("실행", 실.실행준비(self._db(), 나, a["번호"])))

    def 기능_실행목록(self, 나, a):
        s = a["질의"].get("scenario", [None])[0]
        if s is not None and not (s.isdigit() and len(s) <= 12):
            raise 거부만들기(404, "없는 주소")
        return 처리결과(200, 저.실행목록(self._db(), 나, int(s) if s is not None else None))

    def 기능_실행읽기(self, 나, a):
        return 처리결과(200, 저.실행읽기(self._db(), a["번호"], 나))

    def 기능_실행지우기(self, 나, a):
        저.실행지우기(self._db(), a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    def 기능_내보내기(self, 나, a):
        return 처리결과(201, {"파일_id": 자.실행내보내기(self._db(), 나, a["번호"])})

    # ── 게시판 ──
    def 기능_글목록(self, 나, a):
        q = a["질의"]
        try:
            쪽 = int(q.get("page", ["1"])[0])
        except ValueError:
            쪽 = 1
        찾기 = (q.get("q", [""])[0] or "")[:100]
        분류 = q.get("cat", [None])[0]
        if 분류 is not None and 분류 not in 검.분류들:
            분류 = None
        return 처리결과(200, 게.글목록(self._db(), max(1, min(쪽, 100000)), 찾기, 분류))

    def _관리자(self, 나):
        return bool(나 and 나["역할"] == "관리자")

    def 기능_글쓰기(self, 나, a):
        저.로그인필요(나)
        b = a["본문"]
        i = 게.글쓰기(self._db(), 나, 검.글내용검사(b, self._관리자(나)), _정수칸(b, "실행_id", 없어도=True))
        return 처리결과(201, 게.글읽기(self._db(), i, 나, 세기=False))

    def 기능_글읽기(self, 나, a):
        return 처리결과(200, 게.글읽기(self._db(), a["번호"], 나))

    def 기능_글고치기(self, 나, a):
        저.로그인필요(나)
        b = a["본문"]
        게.글고치기(self._db(), a["번호"], 나, 검.글내용검사(b, self._관리자(나)), _정수칸(b, "실행_id", 없어도=True))
        return 처리결과(200, 게.글읽기(self._db(), a["번호"], 나, 세기=False))

    def 기능_글지우기(self, 나, a):
        게.글지우기(self._db(), a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    def 기능_댓글쓰기(self, 나, a):
        저.로그인필요(나)
        게.댓글쓰기(self._db(), a["번호"], 나, 검.글검사(a["본문"].get("본문"), "댓글", 2000, 1))
        return 처리결과(201, 게.글읽기(self._db(), a["번호"], 나, 세기=False))

    def 기능_공유실행(self, 나, a):
        return 처리결과(200, 게.공유실행(self._db(), a["번호"]))

    def 기능_댓글고치기(self, 나, a):
        저.로그인필요(나)
        게.댓글고치기(self._db(), a["번호"], 나, 검.글검사(a["본문"].get("본문"), "댓글", 2000, 1))
        return 처리결과(200, {"고침": a["번호"]})

    def 기능_댓글지우기(self, 나, a):
        게.댓글지우기(self._db(), a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    # ── 저장소 ──
    def 기능_파일목록(self, 나, a):
        저.로그인필요(나)
        db = self._db()
        return 처리결과(200, {"파일들": 자.목록(db, 나), "사용량": 구독.사용량(db, 나), "한도": 구독.한도(나)})

    def 기능_파일올리기(self, 나, a):
        저.로그인필요(나)
        이름 = unquote(a["파일이름"] or "")
        설명 = unquote(a["파일설명"] or "")[:300]
        return 처리결과(201, {"id": 자.올리기(self._db(), 나, 이름, a["본문"] or b"", 설명)})

    def 기능_내려받기(self, 나, a):
        저.로그인필요(나)
        f = 자.읽기(self._db(), a["번호"], 나)
        return 처리결과(200, 파일응답(f["이름"], f["내용"], f["해시"]))

    def 기능_파일지우기(self, 나, a):
        저.로그인필요(나)
        자.지우기(self._db(), a["번호"], 나)
        return 처리결과(200, {"지움": a["번호"]})

    def 기능_가져오기(self, 나, a):
        저.로그인필요(나)
        db = self._db()
        팔정, 설정정, 시정, 이름 = 자.시나리오자료(db, 나, a["번호"])
        팔정 = 검.팔정의검사(팔정)
        설정정, _ = 검.안전설정정의검사(설정정)
        시정 = 검.시나리오정의검사(시정, 팔정, 설정정, 구독.한도(나)["최대주기"])
        구독.확인(db, 나, "시나리오")
        꼬리 = time.strftime("%m%d-%H%M%S") + f"-{secrets.randbelow(1000):03d}"
        팔id = 저.만들기(db, "팔", 나, f"가져온 팔 {꼬리}", f"파일 {이름} 에서", 팔정)
        설정id = 저.만들기(db, "안전설정", 나, f"가져온 설정 {꼬리}", f"파일 {이름} 에서", 설정정)
        시id = 저.시나리오만들기(db, 나, f"가져옴 {꼬리}", 팔id, 설정id, 시정, f"파일 {이름} 에서 가져옴")
        return 처리결과(201, 저.시나리오읽기(db, 시id, 나))

    # ── 구독 ──
    def 기능_구독정보(self, 나, a):
        저.로그인필요(나)
        return 처리결과(200, 구독.내구독(self._db(), 나))

    def 기능_주문(self, 나, a):
        저.로그인필요(나)
        return 처리결과(201, 구독.주문(self._db(), 나, a["본문"].get("요금제")))

    def 기능_크레딧주문(self, 나, a):
        저.로그인필요(나)
        return 처리결과(201, 구독.크레딧주문(self._db(), 나, a["본문"].get("팩")))

    def 기능_승인(self, 나, a):
        저.로그인필요(나)
        self._결제열림()
        b = a["본문"]
        return 처리결과(200, 구독.승인(self._db(), 나, b.get("paymentKey"), b.get("orderId"), b.get("amount")))

    def _결제열림(self):
        # 공개 서버에 PG 계약(토스 키)이 없으면 결제를 닫는다 — 모의 승인은 늘 성공이라 열어 두면 공짜 승급이 된다
        if self.공개 and self.결제이름 == "모의":
            raise 권한없음("결제", "아직 결제를 받지 않습니다")

    def 기능_모의결제(self, 나, a):
        저.로그인필요(나)
        self._결제열림()
        # 모의 결제는 개발군(바깥군 칸이 '모의' 를 고른 조합)에서만 — 운영군이면 막는다
        if self.결제이름 != "모의":
            raise 권한없음("결제", "실제 결제가 켜져 있어 모의 결제를 쓸 수 없습니다")
        b = a["본문"]
        return 처리결과(200, 구독.승인(self._db(), 나, "mock_" + secrets.token_hex(8), b.get("orderId"), b.get("amount"),
                                     구독.모의결제()))

    def 기능_해지(self, 나, a):
        저.로그인필요(나)
        return 처리결과(200, 구독.해지(self._db(), 나))

    def 기능_해지취소(self, 나, a):
        저.로그인필요(나)
        return 처리결과(200, 구독.해지취소(self._db(), 나))

    # ── 관리자 ──
    def 기능_사용자목록(self, 나, a):
        return 처리결과(200, 계.사용자목록(self._db(), 나))

    def 기능_사용자고치기(self, 나, a):
        b = a["본문"]
        return 처리결과(200, 계.사용자고치기(self._db(), 나, a["번호"], b.get("역할"), b.get("상태"), b.get("요금제")))

    def 기능_지표(self, 나, a):
        if not self._관리자(나):
            raise 권한없음("관리", "관리자만 볼 수 있습니다")
        return 처리결과(200, self.지표공급())
