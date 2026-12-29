# [초보 안내] 웹 서버 — 소켓·스레드·DB 연결처럼 '패턴이 만질 수 없는 것' 을 맡는다. 판단은 모두 웹판정기(웹틀 + 27 패턴)가 한다.
# 실행:  python -m 웹.서버            → http://127.0.0.1:8765  (이 컴퓨터에서만 열림)
# 구조 (패턴이 정책을 정하고, 서버는 그대로 따른다):
#   사건 고리 (리액터)      소켓에 연결이 오면 '요청' 사건 → 판정기.수신 이 고른 처리기('판정')로
#   요청 일꾼 (작업자 풀)    정해진 수의 스레드가 요청을 판정. 읽기(차수 0)는 일꾼마다 읽기 전용 연결로 동시에
#   쓰기 액터 (액터)         DB 쓰기는 스레드 하나의 메일함으로 — 요청 하나 = 트랜잭션 하나, 결함이면 되돌림(메멘토)
#   계산 일꾼 (생산자-소비자) 시나리오 실행의 긴 계산. 끝나면 '작업완료' 사건 → '마무리' 처리기 → 쓰기 액터
# 보안 기본값: 127.0.0.1 에 묶음 · Host 확인 · CSRF 토큰 · HttpOnly·SameSite=Strict 쿠키 · CSP — 앞의 넷은 틀이 강제한다.
# 출처: [S52] POSA2 (리액터·작업자 풀), [S53] 액터, [S54] SQLite WAL — 출처.md
"""웹.서버 — 웹틀 위의 판정틀 웹 서비스 (주소 목록은 웹/패턴/행동15_인터프리터.py 의 문법표)"""
import argparse
import os
import multiprocessing
import queue
import secrets
import sys
import threading
import time
import traceback
from concurrent.futures import Future, ProcessPoolExecutor, ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from 보안.금고 import 기본금고  # noqa: E402
from 웹 import 계정 as 계  # noqa: E402
from 웹 import 문앞, 이중인증  # noqa: E402
from 웹 import 실행 as 실  # noqa: E402
from 웹 import 저장소 as 저  # noqa: E402
from 웹.패턴 import 지표관찰, 응답캐시, 표준사이트  # noqa: E402
from 웹.서비스 import 메타, 서비스  # noqa: E402,F401  (메타: 스냅샷이 쓴다)
from 웹.웹결과 import 웹거부  # noqa: E402
from 웹.웹틀 import 웹환경  # noqa: E402

정적 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "정적")
정적파일 = {"/": (os.path.join(정적, "index.html"), "text/html; charset=utf-8"),
         "/static/app.js": (os.path.join(정적, "app.js"), "text/javascript; charset=utf-8"),
         "/static/style.css": (os.path.join(정적, "style.css"), "text/css; charset=utf-8"),
         "/static/compute.js": (os.path.join(정적, "compute.js"), "text/javascript; charset=utf-8"),
         # LeanJ 편집기 (린/…/editor.html 을 도구/편집기나누기.py 가 화면·모양·코드로 나눈 것)
         "/lean": (os.path.join(정적, "lean.html"), "text/html; charset=utf-8"),
         "/static/lean.js": (os.path.join(정적, "lean.js"), "text/javascript; charset=utf-8"),
         "/static/lean-bridge.js": (os.path.join(정적, "lean-bridge.js"), "text/javascript; charset=utf-8"),
         "/static/lean.css": (os.path.join(정적, "lean.css"), "text/css; charset=utf-8"),
         # 횡스크롤 성장 데모 (게임/규칙.py 를 JS 로 옮긴 판 — 게임/서버.py 가 서버 권위판)
         "/game": (os.path.join(정적, "game.html"), "text/html; charset=utf-8"),
         "/static/game.js": (os.path.join(정적, "game.js"), "text/javascript; charset=utf-8"),
         "/static/game.css": (os.path.join(정적, "game.css"), "text/css; charset=utf-8"),
         # 게임 판정기 결과 (게임/판정.py 가 만든 생성물 — python 게임/판정.py --json)
         "/static/게임판정.json": (os.path.join(정적, "게임판정.json"), "application/json; charset=utf-8")}


# ═══ 실행기: 쓰기 액터 · 계산 일꾼 · 사건 처리 ═══
class 실행기:
    """웹틀이 차수에 맞는 길로 일을 보낸다: 쓰기(액터) · 쓰기비동기 · 계산후쓰기(작업열 → 사건 → 액터)"""

    def __init__(self, db경로, 퍼사드, 계산일꾼=2, 작업용량=8, 방식="프로세스"):
        self.퍼사드 = 퍼사드
        self.판정기 = None                                   # 판정기가 만들어진 뒤 넣는다 (쓰기 차례·사건 배분을 묻는다)
        self.작업용량 = 작업용량
        self._쓰기연결 = 저.쓰기연결(db경로)
        self._메일함 = queue.Queue()
        if 방식 == "프로세스":
            # spawn: 스레드가 도는 프로세스를 fork 하면 잠금이 꼬일 수 있어서, 새 파이썬으로 띄운다. 미리 한 번씩 깨워 둔다.
            self._계산 = ProcessPoolExecutor(max_workers=계산일꾼, mp_context=multiprocessing.get_context("spawn"))
            for f in [self._계산.submit(실.코드지문) for _ in range(계산일꾼)]:
                f.result()
        else:
            self._계산 = ThreadPoolExecutor(max_workers=계산일꾼, thread_name_prefix="계산일꾼")
        self._대기 = 0
        self._대기자물쇠 = threading.Lock()
        self._쓰기스레드 = threading.Thread(target=self._액터, name="쓰기액터", daemon=True)
        self._쓰기스레드.start()
        self.처리기들 = {"마무리": self._마무리, "끄기": lambda _: self.끄기()}

    # ── 액터: 메일함의 일을 하나씩, 요청 하나 = 트랜잭션 하나 ──
    # ▶ A2 쓰기 액터 스레드: 메일함을 꺼내 쓰기 칸(액터, 동시성25)이 정한 차례대로 — README「동작 순서」
    def _액터(self):
        self.퍼사드.연결지정(저.묶음연결(self._쓰기연결))
        while True:
            첫 = self._메일함.get()
            if 첫 is None:
                break
            일들 = [첫]
            while True:
                try:
                    다음 = self._메일함.get_nowait()
                except queue.Empty:
                    break
                if 다음 is None:
                    self._메일함.put(None)
                    break
                일들.append(다음)
            종류들 = tuple(x[0] for x in 일들)
            try:
                차례 = self.판정기.쓰기차례(종류들) if self.판정기 is not None else list(range(len(일들)))
            except Exception:                                 # noqa: BLE001 — 차례 정책의 결함: 온 순서로
                차례 = list(range(len(일들)))
            for i in 차례:
                self._한일(*일들[i][1:])

    # ▶ A3 일 하나 = BEGIN IMMEDIATE … COMMIT. 웹거부는 COMMIT, 결함은 저장점이면 ROLLBACK (메멘토) — README「동작 순서」
    def _한일(self, 함수, 저장점, 미래):
        db = self._쓰기연결
        db.execute("BEGIN IMMEDIATE")
        try:
            r = 함수()
        except 웹거부 as e:                                  # 판정은 끝났고 답이 거부 — 남긴 기록(실패 횟수 등)은 그대로
            db.execute("COMMIT")
            if 미래 is not None:
                미래.set_exception(e)
        except BaseException as e:                           # noqa: BLE001 — 결함: 저장점이면 요청 전체를 되돌린다
            db.execute("ROLLBACK" if 저장점 == "요청" else "COMMIT")
            if 미래 is not None:
                미래.set_exception(e)
            else:
                traceback.print_exc()
        else:
            db.execute("COMMIT")
            if 미래 is not None:
                미래.set_result(r)

    # ▶ A1 쓰기: 메일함에 넣고 결과(Future)를 기다린다 — README「동작 순서」
    def 쓰기(self, 함수, 저장점="요청"):
        if threading.current_thread() is self._쓰기스레드:   # 액터 안에서 또 부르면 같은 트랜잭션 안에서 바로
            return 함수()
        미래 = Future()
        self._메일함.put(("요청", 함수, 저장점, 미래))
        return 미래.result()

    def 쓰기비동기(self, 함수):
        self._메일함.put(("비동기", 함수, "요청", None))

    # ── 생산자-소비자: 계산을 작업열로, 끝나면 '작업완료' 사건 ──
    def 대기수(self):
        return self._대기

    def 계산후쓰기(self, 계산짝, 마무리함수, 저장점="요청"):
        결과 = Future()
        with self._대기자물쇠:
            self._대기 += 1
        함수, 인자 = 계산짝
        f = self._계산.submit(함수, *인자)
        f.add_done_callback(lambda f: self.사건("작업완료", (f, 마무리함수, 저장점, 결과)))
        return 결과.result()

    def 사건(self, 종류, 자료):
        """리액터: 판정기가 고른 처리기로 사건을 보낸다"""
        처리기 = self.판정기.수신(종류) if self.판정기 is not None else {"작업완료": "마무리"}.get(종류, "끄기")
        self.처리기들[처리기](자료)

    # ▶ R5 계산 끝 = '작업완료' 사건 → 수신 칸(리액터)이 고른 '마무리' → 쓰기 액터 메일함으로 — README「동작 순서」
    def _마무리(self, 자료):
        f, 마무리함수, 저장점, 결과 = 자료
        with self._대기자물쇠:
            self._대기 -= 1
        if f.exception() is not None:
            결과.set_exception(f.exception())
            return
        self._메일함.put(("요청", lambda: 마무리함수(f.result()), 저장점, 결과))

    def 끄기(self):
        self._메일함.put(None)
        self._계산.shutdown(wait=False, cancel_futures=True)


class 한줄실행기:
    """서버 없이 (명령줄·시험) — 같은 스레드에서 차례로. 트랜잭션 규칙은 실행기와 같다."""

    def __init__(self, db, 퍼사드):
        self._db = db
        db.isolation_level = None
        퍼사드.기본연결(저.묶음연결(db))
        self.판정기 = None
        self.작업용량 = 8

    def 쓰기(self, 함수, 저장점="요청"):
        self._db.execute("BEGIN IMMEDIATE")
        try:
            r = 함수()
        except 웹거부:
            self._db.execute("COMMIT")
            raise
        except BaseException:
            self._db.execute("ROLLBACK" if 저장점 == "요청" else "COMMIT")
            raise
        self._db.execute("COMMIT")
        return r

    def 쓰기비동기(self, 함수):
        self.쓰기(함수)

    def 대기수(self):
        return 0

    def 계산후쓰기(self, 계산짝, 마무리함수, 저장점="요청"):
        계산 = 계산짝[0](*계산짝[1])
        return self.쓰기(lambda: 마무리함수(계산), 저장점)


# ═══ 중재자: 사건 → 메일 (결제·계정 코드는 메일을 모른다) ═══
class 웹중재자:
    제목 = {"결제완료": "판정틀 결제 영수증", "비밀번호바뀜": "판정틀 비밀번호가 바뀌었습니다", "탈퇴": "판정틀 탈퇴 확인"}

    def __init__(self, 메일):
        self.메일 = 메일
        self.받은 = []
        self._보냄 = ThreadPoolExecutor(max_workers=1, thread_name_prefix="중재자")

    def 알림(self, 사건, 사람, 자료):
        self.받은.append((사건, 사람.아이디 if 사람 else None))
        del self.받은[:-100]
        if 사람 is None or 사건 not in self.제목:
            return
        본문 = f"{사람.아이디} 님,\n\n{self.제목[사건]} ({time.strftime('%Y-%m-%d %H:%M')})\n요금제: {사람.요금제}\n"
        self._보냄.submit(self.메일.보내기, 사람.이메일, self.제목[사건], 본문)


# ═══ HTTP: 소켓은 웹/문앞.py (waitress) 가 맡는다. 여기서는 켜고 끄기만. ═══
class 웹서버:
    """켜고 끄기. 연결을 받는 일은 문앞(W1–W3)이 한다."""
    def __init__(self, 안, 실행기_):
        self._안, self._실행기 = 안, 실행기_
        self.server_address = (안.effective_host, 안.effective_port)
        self._멈춤 = threading.Event()

    def serve_forever(self):
        try:
            self._안.run()
        except OSError:
            if not self._멈춤.is_set():
                raise

    def shutdown(self):
        self.server_close()

    def server_close(self):
        if self._멈춤.is_set():
            return
        self._멈춤.set()
        self._안.task_dispatcher.shutdown(cancel_pending=True, timeout=1)
        self._안.asyncore.close_all(self._안._map, ignore_all=True)
        self._실행기.사건("멈춤", None)                        # 리액터: '멈춤' → '끄기' (쓰기 액터·계산 일꾼을 멈춤)


class 앱:
    """서버 하나의 바깥 것 (시험·명령줄이 들여다볼 때)"""

    def __init__(self, **kw):
        self.__dict__.update(kw)


# 서버만들기(호스트, 포트, db경로, 안전쿠키) → (서버, 앱)
#   공개=True: 인터넷에 여는 설정 — 안전 쿠키·HSTS·관리자 이중 인증을 강제하고 모의 결제·메일 본문 찍기를 끈다. HTTPS 프록시 뒤에서만 쓴다.
def 서버만들기(호스트="127.0.0.1", 포트=8765, db경로=None, 안전쿠키=False, 공개=False, 공개호스트=(), 믿는프록시=None):
    안전쿠키 = 안전쿠키 or 공개
    db경로 = db경로 or 저.기본경로
    # ▶ S1 DB 를 열고(표 만들기) 기본 팔·안전설정·시나리오를 채운다 — README「동작 순서」
    db = 저.열기(db경로)
    from 웹.털이 import 최소보관
    최소보관().정리(db)                                        # 켤 때 한 번: 지난 로그(IP)·쓴 토큰을 지운다 — 털려도 가져갈 게 적게
    실.기본채우기(db)
    # 바깥군(추상 팩토리): 토스 시크릿 키가 있으면 운영군(토스 + SMTP), 없으면 개발군(모의 + 콘솔)
    # ▶ S2 바깥군(추상 팩토리): 토스 키가 있으면 운영군, 없으면 개발군 — README「동작 순서」
    운영 = bool(os.environ.get("판정틀_토스_시크릿키"))
    if 운영 and not os.environ.get("판정틀_SMTP_주소"):
        raise RuntimeError("운영군은 토스 시크릿 키와 SMTP 설정(판정틀_SMTP_주소 …)이 모두 있어야 합니다")
    # ▶ S3 27 패턴을 빌더로 조합 → 완전성 검사(조합·정의 문제가 있으면 서버를 켜지 않음) — README「동작 순서」
    판정기클래스 = 표준사이트(운영=운영)
    문제 = 판정기클래스.완전성()
    if 문제:
        raise RuntimeError("웹판정기 조합 문제 — 서버를 켜지 않습니다: " + " / ".join(문제))
    메일 = 계.메일발송기()
    if 공개 and isinstance(메일, 계.콘솔메일):
        메일.본문찍기 = False
    # ▶ S4 퍼사드(서비스) — 패턴이 도메인에 닿는 유일한 문 — README「동작 순서」
    퍼사드 = 서비스(db경로, ("토스", "SMTP") if 운영 else ("모의", "콘솔"), 메일)
    시험판정기 = 판정기클래스()
    계산일꾼, 용량, 방식 = 시험판정기.작업설정()
    # ▶ S5 실행기: 쓰기 액터 스레드 + 계산 프로세스(미리 깨움) — README「동작 순서」
    실행 = 실행기(db경로, 퍼사드, 계산일꾼, 용량, 방식)
    중재자 = 웹중재자(메일)
    # 예외 금고: 웹.db 옆 '금고' 폴더 — 색인(금고/색인.db)·조각1·2·3/조각.db·열쇠.json(0600)·증인·크레딧·경보 (지도: 보안/__init__.py)
    # 색인을 웹.db 에서 떼어 금고 폴더의 별도 DB 로 둔다: 가입이 웹 쓰기 트랜잭션 안에서 돌 때 금고 넣기가 웹.db 쓰기 락과 부딪혀
    #   'database is locked' 가 나던 것을 없애고(저장소 분리), 방화벽 배치(조각·색인을 서비스 DB 에서 분리)와도 맞춘다.
    입구주소 = os.environ.get("판정틀_금고입구")
    if 입구주소:                                                # 분할 배치: 금고는 입구(구역 B)에, 서비스에는 열쇠 C · 조각이 없다
        from 웹.원격금고 import 원격금고
        금 = 원격금고(입구주소)
    else:
        금 = 기본금고(os.path.join(os.path.dirname(os.path.abspath(db경로)), "금고"))   # 색인 = 금고/색인.db (웹.db 와 분리)
    # ▶ S6b 보안 자가시험 게이트: 금고 왕복(넣기→열기)·무결성이 통과해야만 회원가입·로그인을 연다 (fail-closed) — README「동작 순서」
    from 보안.금고 import 자가시험 as _금고자가시험
    if 입구주소:                                                # 알고리즘 왕복은 여기서(임시 금고), 진짜 금고 무결성은 입구에게 묻는다
        통과, 보안문제 = _금고자가시험(None)
        원격통과, 원격문제 = 금.기다리기()
        통과, 보안문제 = 통과 and 원격통과, 보안문제 + [f"입구: {x}" for x in 원격문제]
    else:
        통과, 보안문제 = _금고자가시험(금)
    if not 통과:
        raise RuntimeError("보안 자가시험 실패 — 서버를 켜지 않습니다 (회원가입·로그인 차단): " + " / ".join(보안문제))
    print("보안 자가시험 통과 — 금고 왕복·무결성 정상, 회원가입·로그인을 엽니다")
    퍼사드.금고 = 금                                            # 가입 때 개인정보를 금고에 넣고, 세션 지문을 대조하도록
    # 이중 인증 열쇠: 기본은 데이터 폴더 안. 판정틀_이중인증열쇠 로 다른 마운트에 두면 폴더째 털려도 TOTP 비밀이 안 풀린다 (웹/털이.py)
    퍼사드.비밀함 = 이중인증.비밀함(os.environ.get("판정틀_이중인증열쇠")
                             or os.path.join(os.path.dirname(os.path.abspath(db경로)), "금고", "이중인증.열쇠"))
    퍼사드.공개 = 공개
    환경 = 웹환경(secrets.token_urlsafe(32), (), 퍼사드, 실행, 중재자, 안전쿠키, 정적파일, 금고=금, 공개=공개)
    # ▶ S7 웹판정기 객체: 패턴마다 인스턴스·자물쇠, 세대표, 압축표 — README「동작 순서」
    판정기 = 판정기클래스(환경)
    실행.판정기 = 판정기
    # ▶ S6 소켓 열기: 요청 일꾼 + 계산을 기다리는 자리만큼 스레드 (계산이 꽉 차도 읽기는 계속 받게)
    안 = 문앞.서버(판정기, 호스트, 포트, 판정기.일꾼수() + 용량, 판정기클래스.최대파일 + 1024, 믿는프록시)
    포트 = 안.effective_port
    환경.호스트들 = frozenset({f"{h}:{포트}" for h in {"127.0.0.1", "localhost", 호스트}} | set(공개호스트))
    서버 = 웹서버(안, 실행)

    def 지표():
        m = 판정기.패턴(지표관찰).지표
        c = 판정기.패턴(응답캐시)
        return {"요청": m["요청"], "상태": {str(k): v for k, v in m["상태"].items()}, "차수": {str(k): v for k, v in m["차수"].items()},
                "캐시적중": m["캐시적중"], "분류": dict(m["분류"]),
                "길": {k: {"횟수": n, "평균ms": round(1000 * 초 / n, 3)} for k, (n, 초) in m["길"].items()},
                "캐시": {"개수": len(c.표), "바이트": c.바이트[0], "적중": c.적중[0], "놓침": c.적중[1]},
                "작업열대기": 실행.대기수(), "관찰실패": len(판정기.관찰실패)}
    퍼사드.지표공급 = 지표
    return 서버, 앱(db=db, 토큰=환경.토큰, 메일=메일, 판정기=판정기, 퍼사드=퍼사드, 실행기=실행, 중재자=중재자, 포트=포트)


def main():
    p = argparse.ArgumentParser(description="판정틀 웹 서비스 — 웹틀(4단 구조) + 디자인 패턴 27개")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--db", default=None, help="웹 DB 파일 (기본 웹/웹.db)")
    p.add_argument("--secure-cookie", action="store_true", help="쿠키에 Secure (--public 이면 자동)")
    p.add_argument("--public", metavar="도메인", action="append", default=[], help="인터넷에 여는 서버 (HTTPS 프록시 뒤). 여러 번 줄 수 있음")
    p.add_argument("--trusted-proxy", default=None, help="X-Forwarded-For 를 믿을 프록시 주소 하나 (예: 127.0.0.1)")
    a = p.parse_args()
    if a.public and not a.trusted_proxy:
        p.error("--public 은 HTTPS 프록시 뒤에서만 씁니다: --trusted-proxy 로 프록시 주소를 주세요")
    if a.host not in ("127.0.0.1", "localhost", "::1") and not a.public:
        p.error("이 컴퓨터 밖에 열려면 --public 도메인 --trusted-proxy 주소 가 필요합니다")
    서버, 앱_ = 서버만들기(a.host, a.port, a.db, a.secure_cookie, bool(a.public), tuple(a.public), a.trusted_proxy)
    print(f"판정틀 웹: http://{a.host}:{앱_.포트}  (바깥군: {앱_.퍼사드.결제이름}+{앱_.퍼사드.메일이름} · "
          f"요청 일꾼 {앱_.판정기.일꾼수()} · 끄려면 Ctrl+C)")
    try:
        서버.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        서버.server_close()


if __name__ == "__main__":
    main()
