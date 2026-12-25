# [초보 안내] HIL(하드웨어-인-더-루프) 시험: C 로 만든 가짜 로봇 장치와 Rust 실시간 감시기를 실제 별도 프로그램으로 띄워 UDP 로 주고받게 하고, 정상·여러 고장 상황 14 가지에서 안전 위반이 없고 고장을 기대한 이유로 잡는지 본다.
"""로봇_실시간_HIL — 장치(C 시뮬레이터) ↔ 실시간 감시기(Rust) 하드웨어-인-더-루프 시험 (DB 로봇실시간)

Rust 감시기는 주기마다 장치 상태를 받아 두 채널(C 커널2 · 자체 삼각함수)로 판정하고, 인증된 속도 명령 또는 제동을 보낸다.
장치는 자기 물리 안에서 움직이고, 불변식(관절 한계·작업 공간·힘·속도·가속도·유한)을 0.25 ms 마다 참 상태로 확인한다.

이 시험이 보는 것 (정직한 범위)
  · 프로토콜: HMAC 꼬리표, seq 대응, 원점 핸드셰이크, 패킷 손실 시 제동, 이중 채널 일치, 구동 확인
  · 시간: 감시기 주기마다 처리 시간 (p50·p99·최대), 마감 넘김 횟수, mlockall 가능 여부
  · 장치 쪽 안전: 감시기가 제동만 보내도, 명령이 틀려도 장치 규칙이 가속도 한계를 지키는지
이 시험이 보지 않는 것
  · 감시기는 목표(--target)를 추종한다 (끝점 비례 + 역기구학). 목표 도달 오차를 보고한다.
  · 고장 시험은 감시기가 그 고장을 잡아 래치·제동하는지 본다 (통과 기준: 기대 사유로 래치).
  · Rust 판정과 파이썬 명세의 같은 입력 비교는 로봇_실시간_궤적비교.py 가 한다 (오차 0).
  · 실제 모터·실제 시계 (이 워크스페이스는 리눅스 가상 머신; 실시간 보장 아님, 측정만 함).
"""
# math
import math
# os
import os
# subprocess: 장치·감시기 실행
import subprocess
# sys
import sys
# time
import time

# 모듈 경로
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 장치 도우미
from 로봇 import 장치 as D  # noqa: E402
# 2계 모델
from 로봇.고차 import 모델2 as M  # noqa: E402
# DB
from 보안 import 저장소  # noqa: E402

# 이 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# Rust 감시기 실행 파일 경로
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")


# 한번: 시험 한 번. '부하' 고장이면 CPU 를 꽉 쓰는 프로그램 2 개를 함께 띄운다
def 한번(n, 고장, 씨앗, 주기수=600, 목표=(0.40, -0.10), 모드="rt"):
    # 부하 프로세스들
    부하 = [subprocess.Popen([sys.executable, "-c", "while True: pass"]) for _ in range(2)] if any(f[0] == "부하" for f in 고장) else []
    try:
        # 실제 시험
        return _한번(n, tuple(f for f in 고장 if f[0] != "부하") or (), 씨앗, 주기수, 목표, 모드, bool(부하))
    # 끝나면
    finally:
        # 부하 프로세스 끄기
        for p in 부하:
            p.kill()


# _한번: 장치와 감시기를 띄우고 결과를 모은다
def _한번(n, 고장, 씨앗, 주기수, 목표, 모드, 부하):
    # 감시기 추가 옵션
    선택 = []
    # '패턴' 시험이면
    if any(f[0] == "패턴" for f in 고장):
        # 접촉감속 + 금지원 두 개
        선택 = ["--contact", "--circle", "0.45,-0.20,0.03", "--circle", "0.25,-0.22,0.025"]
        # 표면 쪽 목표
        목표 = (0.30, -0.26)                     # 표면 쪽 — 두 금지원 사이로 내려가며 접촉
    # 환경
    env = M.기본환경2(n)
    # 시작 자세 (관절 수별)
    q0 = {2: (-0.6, 1.2), 3: (-0.3, 0.9, 0.6)}.get(n, tuple(0.2 * (-1) ** j for j in range(n)))
    # 공유 열쇠
    열쇠 = os.urandom(32)
    # 16 진수로 (감시기 인자)
    열쇠hex = 열쇠.hex()
    # 장치 포트
    장치p = D.빈포트()
    # 감시기 포트
    감시p = D.빈포트()
    # 감시기 요약 파일
    요약파일 = f"/tmp/rt_{n}_{씨앗}.json"
    # '기록' 이면 참 상태 CSV 남기기
    기록 = f"/tmp/rt_장치기록_{n}_{씨앗}.csv" if any(f[0] == "기록" for f in 고장) else None
    # 장치에 넘길 진짜 고장만 남기기
    고장 = tuple(f for f in 고장 if f[0] not in ("패턴", "기록"))
    # 장치 실행 (백그라운드)
    dev = subprocess.Popen(D.장치인자(env, q0, 장치p, 감시p, 열쇠, 주기수, 씨앗, 모드, 기록, 고장),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    # 장치가 뜰 시간
    time.sleep(0.05)
    # 환경 배열을 글자로
    env_arg = ",".join(repr(float(x)) for x in __import__("로봇.커널.커널2", fromlist=["x"]).환경배열(env))
    # 감시기 실행 (끝날 때까지)
    mon = subprocess.run([RT, "--port", str(감시p), "--device", f"127.0.0.1:{장치p}", "--key", 열쇠hex,
                          "--env", env_arg, "--q0", ",".join(repr(float(x)) for x in q0),
                          "--target", f"{목표[0]},{목표[1]}", "--cycles", str(주기수), "--out", 요약파일,
                          "--tip-tol", repr(max(0.004, M.립(env) * 0.002 + 0.0011)), *선택],
                         capture_output=True, text=True, timeout=120)
    # 장치 종료 기다리기
    dout, derr = dev.communicate(timeout=120)
    # 장치 요약
    dj = D.요약(dout)
    # json
    import json
    # 감시기 요약 읽기
    mj = json.loads(open(요약파일).read()) if os.path.exists(요약파일) else None
    # 임시 파일 지우기
    if os.path.exists(요약파일):
        os.unlink(요약파일)
    # 목표 도달 오차
    도달 = None
    # 최종 자세가 있으면
    if mj is not None and mj.get("최종q"):
        # 끝 위치
        x, y = M.끝위치(env, tuple(mj["최종q"]))
        # 목표와의 거리
        도달 = math.hypot(x - 목표[0], y - 목표[1])
    # 결과
    return {"n": n, "고장": (("부하", 0, 0),) + 고장 if 부하 else 고장, "장치": dj, "감시기": mj, "도달오차": 도달,
            "감시오류": mon.stderr[-300:] if mon.returncode else ""}


# main
def main():
    # 감시기가 없으면
    if not os.path.exists(RT):
        # cargo 로 빌드
        subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.dirname(os.path.dirname(os.path.dirname(RT))),
                       timeout=600)
    # 그래도 없으면
    if not os.path.exists(RT):
        # 실패
        print("[실패] rt_monitor 가 빌드되지 않음: cargo build --release")
        return False
    # 시험 목록: (관절 수, 고장들, 씨앗)
    시험 = [
        # 정상
        (3, (), 1),
        # 엔코더 공통 고착
        (3, (("공통고착", 40, 200),), 2),
        # 통신 끊김
        (2, (("끊김", 60, 75),), 3),
        # 한 채널 고착
        (2, (("고착", 50, 120),), 4),
        # 타코 고착
        (3, (("타코고착", 30, 150),), 5),
        # 중복 패킷
        (3, (("중복", 20, 90),), 6),
        # 재원점
        (2, (("재원점", 200, 200),), 7),
        # 비상정지
        (2, (("비상정지", 100, 150),), 8),
        # 이중 고장
        (3, (("이중", 40, 600), ("공통고착", 40, 600), ("타코고착", 40, 600)), 9),
        (3, (("부하", 0, 0),), 10),             # CPU 두 개를 다 쓰는 부하 아래에서 정상 추종
        (3, (("패턴", 0, 0),), 11),             # 금지원 두 개 + 접촉감속 — 표면 쪽 목표
        (3, (("구동이상", 60, 600),), 12),       # 장치가 명령과 다른 설정 속도를 보고
        (3, (("걸림", 60, 600, 1),), 13),        # 관절 1 이 물리적으로 걸림 (명령을 못 따름)
        (2, (("타코편향", 30, 600), ("기록", 0, 0)), 14),   # 타코 드리프트 + 참 기록(CSV) 남기기
    ]
    # 결과
    결과 = []
    # 전체 통과 여부
    좋음 = True
    # 시험마다
    for n, 고장, 씨앗 in 시험:
        # 실행
        r = 한번(n, 고장, 씨앗)
        # 기록
        결과.append(r)
        # 장치·감시기 요약
        dj, mj = r["장치"], r["감시기"]
        # 실행 오류면
        if dj is None or mj is None:
            # 실패
            print(f"[실패] n={n} {고장}: 실행 오류 {r['감시오류']}")
            좋음 = False
            continue
        # 장치 위반 수 (참 상태 기준)
        위반 = sum(dj["위반"].values())
        # 고장별로 기대하는 래치 이유
        기대래치 = {"공통고착": "적분불일치:적분", "고착": "센서고장:채널", "타코고착": "적분불일치:적분",
                  "구동이상": "센서고장:구동", "타코편향": "적분불일치:적분"}
        # 고장 종류들
        종류 = [f[0] for f in 고장]
        # 걸림 시험
        if 종류 and 종류[0] == "걸림":
            # 걸린 관절: 측정은 정직하지만 장치 참조와 어긋남 → 명령적분(또는 타코·누적)이 잡아 래치, 위반 0
            # 위반 0 이고 래치됐으면 통과
            ok = 위반 == 0 and mj["래치"] is not None
        # 패턴 시험
        elif 종류 and 종류[0] == "패턴":
            # 금지원 사이·표면 근처 목표: 위반 0 이면 통과 (목표가 금지원 경계 근처라 도달은 보고만)
            # 위반 0, 래치 없음, 마감 넘김 0
            ok = 위반 == 0 and mj["래치"] is None and mj["마감넘김"] == 0
        # 이중 고장
        elif 종류 and 종류[0] == "이중":
            # 이중 고장: 세 번째 위치원(명령 적분)이 잡아야 한다
            # 명령 적분 검사로 래치되어야
            ok = 위반 == 0 and mj["래치"] == "센서고장:명령적분"
        # 재원점
        elif 종류 and 종류[0] == "재원점":
            # 재원점 1 번, 래치 없음, 목표 도달
            ok = 위반 == 0 and mj["재원점"] == 1 and mj["래치"] is None and (r["도달오차"] or 1.0) < 0.02
        # 비상정지
        elif 종류 and 종류[0] == "비상정지":
            # 비상정지 동안 제동이 계속 나가고, 해제 뒤 추종을 되찾는다
            # 비상정지 동안 제동 45 번 이상, 해제 뒤 도달
            ok = 위반 == 0 and mj["제동사유"].get("비상정지:비상", 0) >= 45 and mj["래치"] is None and (r["도달오차"] or 1.0) < 0.02
        # 단일 고장
        elif 종류 and 종류[0] in 기대래치:
            # 고장 시험: 감시기가 그 고장을 잡아 제동하면 통과 (목표 추종은 하지 않음)
            # 기대 이유로 래치·제동
            ok = 위반 == 0 and mj["래치"] == 기대래치[종류[0]] and mj["제동사유"].get(기대래치[종류[0]], 0) > 0
        # 정상·부하
        else:
            # 위반 0, 마감 넘김 0, 처리 시간 p99 < 1ms, 래치 없음, 목표 2cm 안
            ok = 위반 == 0 and mj["마감넘김"] == 0 and mj["처리us"]["p99"] < 1000.0 and mj["래치"] is None \
                and (r["도달오차"] or 1.0) < 0.02
        # 전체에 반영
        좋음 &= ok
        # 결과 출력
        print(f"[{'통과' if ok else '실패'}] n={n} 고장 {[f[0] for f in 고장] or '없음'}: 장치 위반 {위반} · "
              f"명령 {dj['명령']} · 제동신호 {dj['제동신호']} · 응답없음 {dj['응답없음']} · 거부 {dj['거부']} · "
              f"패킷없음(감시) {mj['패킷없음']} · 불일치 {mj['계산불일치']} · "
              f"도달오차 {r['도달오차'] or -1:.4f} · 래치 {mj['래치']} · 제동 {mj['제동사유']} · 마감넘김 {mj['마감넘김']} · 처리 p50 {mj['처리us']['p50']:.0f}us p99 {mj['처리us']['p99']:.0f}us 최대 {mj['처리us']['최대']:.0f}us · "
              f"메모리잠금 {mj['메모리잠금']}")
    # DB 저장
    저장소.기록("로봇실시간", [(f"n{r['n']}_{r['고장'] and r['고장'][0][0] or '정상'}", {"장치": r["장치"], "감시기": r["감시기"]}) for r in 결과]
                + [("요약", {"모두통과": bool(좋음), "회수": len(결과),
                             "장치위반": sum(sum((r["장치"] or {}).get("위반", {}).values()) for r in 결과),
                             "처리p99최대us": max(((r["감시기"] or {}).get("처리us", {}).get("p99", 1e9) for r in 결과), default=1e9)})])
    # 요약 출력
    print(f"실시간 HIL {len(결과)}회: {'모두 통과' if 좋음 else '실패 있음'}")
    # 모두 통과면 성공
    return 좋음


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
