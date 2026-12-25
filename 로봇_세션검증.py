# [초보 안내] 세션 보안 파이프라인(로봇/세션.py)의 9 단계를 하나씩 시험하고, 실제 장치·감시기에 조작 채널을 열어
# 비상정지·해제·목표 변경 명령을 보내 본다. 재전송·가짜 열쇠·위조 쿠키 같은 공격은 막혀야 한다.
"""로봇_세션검증 — 칼럼 9장 세션 보안 파이프라인(로봇.세션) 을 조작 채널에 얹고 시험 (DB 로봇세션검증)

단계별 성질 (칼럼이 적은 검증과 같은 것들)
  · 점화식: 격자 [1.0, 1.9, 2.8, 3.7, 4.6] 에서 u_(k+1) = 1·u_k + 0.9, 다음 값 사다리 구간이 4.6 + 0.9 를 품음 · e 사다리
  · 쿠키 1 비트 위조 → 3 단계 거부 · 옛 쿠키 재사용 → 4 단계 거부 · 다른 순서 → 다른 세션 ID
  · 맞는 미래값으로만 복호 (다른 순서의 키·변조된 봉인 → 6 단계 거부)
  · 콘솔 시각 패턴 밖의 명령 → 2 단계 거부
  · DB: 매개변수화 질의는 기록을 돌려주고, x' OR 1=1 -- 는 8 단계 거부, 표 이름 주입도 거부
  · RSA 스위칭 포인트: 맞는 서명 통과, 묶음 1 바이트 변조 → 9 단계 거부
그리고 HIL: C 장치 ↔ Rust 감시기에 조작 채널(--op-port/--op-key)을 열고, 콘솔 → 관문 → 감시기로
비상정지·해제·목표 바꾸기를 보낸다. 공격(다른 열쇠로 서명한 OP, 받은 OP 재전송, 위조 쿠키) 은 감시기에 닿지 않거나 버려진다.
"""
# json
import json
# os
import os
# socket: UDP
import socket
# sqlite3: SQL 주입 시험용 DB
import sqlite3
# subprocess
import subprocess
# sys
import sys
# threading: 콘솔을 따로 돌리기
import threading
# time
import time
# Fraction: 분수
from fractions import Fraction

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 세션 파이프라인
from 로봇 import 세션 as 세  # noqa: E402
# 장치 도우미
from 로봇 import 장치 as D  # noqa: E402
# 2계 모델
from 로봇.고차 import 모델2 as M  # noqa: E402
# 환경 배열
from 로봇.커널.커널2 import 환경배열  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# 감시기 경로
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")
# 결과 목록
결과 = []


# 검사: 결과 기록과 출력
def 검사(이름, 조건):
    결과.append((이름, bool(조건)))
    print(f"[{'통과' if 조건 else '실패'}] {이름}")


# 거부단계(f): f 를 실행해 관문이 거부하면 그 단계 번호, 아니면 None
def 거부단계(f):
    # 실행해 보고
    try:
        f()
    # 관문 거부면
    except 세.관문거부 as x:
        # 단계 번호
        return x.단계
    # 거부 없음
    return None


# 단계시험(): 9 단계 각각의 성질
def 단계시험():
    # 점화식 맞추기: a, b
    a, b = 세.fit_recurrence([1.0, 1.9, 2.8, 3.7, 4.6])
    # 다음 값 구간
    lo, hi = 세.ladder_interval([1.0, 1.9, 2.8, 3.7, 4.6], a, b, 1e-9)
    # 구간이 5.5 를 품는가
    검사(f"1·2 점화식: a = {float(a):.6f}, b = {float(b):.6f}, 다음 값 구간 ({float(lo):.6f}, {float(hi):.6f}) ∋ 5.5",
         abs(a - 1) < 1e-12 and abs(b - Fraction(9, 10)) < 1e-12 and lo <= Fraction(5.5) <= hi)
    # e 사다리 구간
    el, eh = 세.e_ladder(20)
    # math
    import math
    # e 가 구간 안에 있는가
    검사("e 사다리: Σ 1/k! ≤ e ≤ 그 + 1/(n·n!)", el <= Fraction(math.e) + Fraction(1, 10**15) and Fraction(math.e) <= eh + Fraction(1, 10**15))

    # 조작 열쇠
    열쇠 = os.urandom(32)
    # 관문 (창 3, 박동 간격 0.1)
    관 = 세.관문(열쇠, 3, 0.1)
    # 콘솔
    콘 = 세.콘솔(관)
    # 박동 6 번
    for t in range(6):
        # 관문 시계 진행
        관.박동(0.1 * t)
    # 콘솔이 비상정지 명령을 보냄
    쿠키, 요청, 봉인 = 콘.보냄("비상정지", 0.6)
    # 관문 통과 → OP 패킷
    op = 관.명령(쿠키, 요청, 봉인, 0.6)
    # OP 패킷 길이 확인
    검사("3~7 정상 명령: 관문이 OP 패킷을 냄 (조작 열쇠 HMAC)", len(op) == 32 + 4 + 4 + 8 + 4 + 16)
    # 같은 쿠키 재사용 → 4 단계 거부
    검사("4 옛 쿠키 재사용 → 4 단계 거부 (순서는 앞으로만)", 거부단계(lambda: 관.명령(쿠키, 요청, 봉인, 0.6)) == 4)
    # 새 명령
    쿠키2, 요청2, 봉인2 = 콘.보냄("해제", 0.6)
    # 쿠키 바이트
    b = bytearray(bytes.fromhex(쿠키2))
    # 1 비트 뒤집기
    b[10] ^= 1
    # 위조 쿠키 → 3 단계 거부
    검사("3 쿠키 1 비트 위조 → 3 단계 거부", 거부단계(lambda: 관.명령(bytes(b).hex(), 요청2, 봉인2, 0.6)) == 3)
    # 관문의 미래값 함수
    o = 관._oracle
    # 순서가 다르면 세션 ID 도 다르다
    검사("5 다른 순서 → 다른 세션 ID, 같은 순서 같은 요청 → 같은 세션 ID",
         세.make_session_id(o, 5, b"r") != 세.make_session_id(o, 6, b"r") and 세.make_session_id(o, 5, b"r") == 세.make_session_id(o, 5, b"r"))
    # 현재 순서
    k = 관._순서
    # 세션 ID
    s = 세.make_session_id(o, k, 요청2)
    # 다음 순서의 키 (틀린 키)
    틀린키 = 세.응답키(o, k + 1, s)
    # 그 키로는 못 연다
    검사("6 다른 순서의 미래값 키로는 복호 안 됨", 거부단계(lambda: 세.unseal(틀린키, 봉인2, 요청2)) == 6)
    # 봉인 변조
    변조 = bytearray(봉인2)
    # 마지막 비트 뒤집기
    변조[-1] ^= 1
    # → 6 단계 거부
    검사("6 봉인 1 비트 변조 → 6 단계 거부", 거부단계(lambda: 관.명령(쿠키2, 요청2, bytes(변조), 0.6)) == 6)
    # 시각 패턴 밖 → 2 단계 거부
    검사("2 콘솔 시각 패턴(점화식 사다리) 밖의 명령 → 2 단계 거부", 거부단계(lambda: 관.명령(쿠키2, 요청2, 봉인2, 5.0)) == 2)
    # 정상 명령
    op2 = 관.명령(쿠키2, 요청2, 봉인2, 0.6)
    # 조작 순번이 1 증가
    검사("7 조작 순번은 단조 (1 → 2)", int.from_bytes(op2[8:16], "little") == int.from_bytes(op[8:16], "little") + 1)

    # 메모리 DB
    db = sqlite3.connect(":memory:")
    # 표 만들기
    db.execute('CREATE TABLE "로봇실시간" (key TEXT, value TEXT)')
    # 기록 하나
    db.execute('INSERT INTO "로봇실시간" VALUES (?, ?)', ("요약", '{"모두통과": true}'))
    # 정상 질의
    검사("8 매개변수화 질의는 기록을 돌려줌", 관.묻기(db, "로봇실시간", "요약") == [("요약", '{"모두통과": true}')])
    # SQL 주입 시도 → 거부
    검사("8 x' OR 1=1 -- → 8 단계 거부 (조건문 감지)", 거부단계(lambda: 관.묻기(db, "로봇실시간", "x' OR 1=1 --")) == 8)
    # 표 이름 주입 → 거부
    검사("8 표 이름 주입 → 8 단계 거부", 거부단계(lambda: 관.묻기(db, 'x"; DROP TABLE y; --', "요약")) == 8)
    # 서명할 설정 묶음
    묶음 = json.dumps({"끝허용": 0.004, "힘잔차허용": 4.0}).encode()
    # RSA 서명
    서명 = 관.rsa.서명(묶음)
    # 맞는 서명 통과
    검사("9 RSA 스위칭 포인트: 맞는 서명 통과", 관.불투명경로(묶음, 서명))
    # 1 바이트 변조 → 9 단계 거부
    검사("9 묶음 1 바이트 변조 → 9 단계 거부", 거부단계(lambda: 관.불투명경로(묶음[:-1] + b"}", 서명) if 묶음[-1:] != b"}" else
                                                  관.불투명경로(묶음.replace(b"0.004", b"0.005"), 서명)) == 9)


# HIL(): 실제 장치·감시기에 조작 채널을 열고 콘솔로 명령을 보낸다
def HIL():
    # 환경
    env = M.기본환경2(3)
    # 시작 자세
    q0 = (-0.3, 0.9, 0.6)
    # 링크 열쇠와 조작 열쇠
    링크, 조작 = os.urandom(32), os.urandom(32)
    # 포트들
    장치p, 감시p, 조작p = D.빈포트(), D.빈포트(), D.빈포트()
    # 감시기 요약 파일
    요약 = "/tmp/rt_세션.json"
    # 장치 실행
    dev = subprocess.Popen(D.장치인자(env, q0, 장치p, 감시p, 링크, 500, 3, "rt", None, ()), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
    # 뜰 시간
    time.sleep(0.05)
    # 감시기 실행 (조작 포트·열쇠 포함)
    mon = subprocess.Popen([RT, "--port", str(감시p), "--device", f"127.0.0.1:{장치p}", "--key", 링크.hex(),
                            "--env", ",".join(map(repr, 환경배열(env))), "--q0", ",".join(map(repr, q0)),
                            "--target", "0.40,-0.10", "--cycles", "500", "--out", 요약,
                            "--op-port", str(조작p), "--op-key", 조작.hex()], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    # 관문
    관 = 세.관문(조작, 3, 0.05)
    # 콘솔
    콘 = 세.콘솔(관)
    # 보낼 소켓
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # 진짜 관문이 거부한 단계들
    거부들 = []
    # 보낸 OP 들
    보낸 = []

    # 콘솔일: 정해진 시각에 명령을 보내고, 2.5 초에 공격을 해 본다
    def 콘솔일():
        # 시작 시각
        t0 = time.monotonic()
        # 0.8 초 비상정지, 1.6 초 해제, 2.0 초 목표 바꾸기
        일정 = {0.8: ("비상정지", 0, 0), 1.6: ("해제", 0, 0), 2.0: ("목표", 0.45, 0.10)}
        # 이미 보낸 것
        했음 = set()
        # 4.2 초 동안
        while time.monotonic() - t0 < 4.2:
            # 경과 시간
            t = time.monotonic() - t0
            # 박동
            관.박동(t)
            # 일정마다
            for 때, (종류, x, y) in 일정.items():
                # 때가 됐고 아직 안 보냈으면
                if t >= 때 and 때 not in 했음:
                    # 표시
                    했음.add(때)
                    # 콘솔 → 쿠키·요청·봉인
                    쿠키, 요청, 봉인 = 콘.보냄(종류, t, x, y)
                    # 관문 → OP
                    op = 관.명령(쿠키, 요청, 봉인, t)
                    # 감시기로 전송
                    s.sendto(op, ("127.0.0.1", 조작p))
                    # 기록
                    보낸.append(op)
            # 2.5 초에 공격
            if t >= 2.5 and "공격" not in 했음:
                # 한 번만
                했음.add("공격")
                # 재전송 공격
                s.sendto(보낸[0], ("127.0.0.1", 조작p))                   # 받은 비상정지 OP 재전송 (재생)
                # 가짜 관문 (열쇠 모름)
                가짜 = 세.관문(os.urandom(32), 3, 0.05)                   # 다른 열쇠의 관문 (열쇠 모름)
                # 가짜 콘솔
                가콘 = 세.콘솔(가짜)
                # 박동
                for tt in range(6):
                    가짜.박동(t - 0.05 * (5 - tt))
                # 가짜 명령
                k, r, b = 가콘.보냄("비상정지", t)
                # 감시기로 전송 (버려져야)
                s.sendto(가짜.명령(k, r, b, t), ("127.0.0.1", 조작p))
                # 진짜 관문에 위조 쿠키
                try:                                                   # 진짜 관문에 위조 쿠키
                    # 시도
                    관.명령(k, r, b, t)
                # 거부되면
                except 세.관문거부 as x:
                    # 단계 기록
                    거부들.append(x.단계)
            # 잠깐 쉬기
            time.sleep(0.05)

    # 콘솔 스레드
    th = threading.Thread(target=콘솔일)
    # 시작
    th.start()
    # 끝날 때까지
    th.join()
    # 감시기 끝
    mon.communicate(timeout=60)
    # 장치 요약
    d = D.요약(dev.communicate(timeout=60)[0])
    # 감시기 요약
    m = json.loads(open(요약).read()) if os.path.exists(요약) else None
    # 최종 끝 위치
    x, y = M.끝위치(env, tuple(m["최종q"])) if m and m.get("최종q") else (9, 9)
    # 조작 3 개 받고 공격 2 개 버렸는가
    검사(f"HIL 세션 관문 → 감시기: 조작 받음 {m and m['조작받음']} (비상정지·해제·목표), 버림 {m and m['조작버림']} (재전송·남의 열쇠)",
         m is not None and m["조작받음"] == 3 and m["조작버림"] == 2)
    # 비상정지 동안 제동, 해제 뒤 새 목표 도달
    검사(f"HIL 비상정지 동안 제동 {m and m['제동사유'].get('비상정지:비상', 0)} 주기, 해제 뒤 새 목표 (0.45, 0.10) 로 — 끝 ({x:.3f}, {y:.3f})",
         m is not None and m["제동사유"].get("비상정지:비상", 0) >= 50 and abs(x - 0.45) < 0.02 and abs(y - 0.10) < 0.02
         and m["래치"] is None)
    # 위조 쿠키는 3 단계에서 막히고 장치 위반 0
    검사(f"HIL 위조 쿠키는 진짜 관문에서 {거부들} 단계로 막힘 · 장치 위반 {d and sum(d['위반'].values())}",
         거부들 == [3] and d is not None and sum(d["위반"].values()) == 0)


# main
def main():
    # 감시기가 없으면 빌드
    if not os.path.exists(RT):
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.join(루트, "로봇", "실시간"), timeout=600)
    # 단계 시험
    단계시험()
    # HIL 시험
    HIL()
    # 통과 수
    통과 = sum(ok for _, ok in 결과)
    # DB 저장
    저장소.기록("로봇세션검증", [(f"세션.{i:02d}", {"이름": n, "통과": ok}) for i, (n, ok) in enumerate(결과)]
              + [("요약", {"통과": 통과 == len(결과), "시험": len(결과)})])
    # 출력
    print(f"\n{통과}/{len(결과)} 통과")
    # 모두 통과면 성공
    return 통과 == len(결과)


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
