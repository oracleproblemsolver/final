# [초보 안내] 공간 팔 HIL: C 로 만든 공간 장치 시뮬레이터(장치3 — 중력·관성·서보)와 Rust 감시기(--spatial)를
# UDP 로 실제로 이어 붙여 돌린다. 감시기는 주기마다 두 채널(C 커널3 · Rust 모델3)로 판정해 속도 명령 또는 제동을 보내고,
# 장치는 자기 물리 안에서 움직이며 불변식(관절 한계·작업 공간·힘·속도·가속도·유한)을 참 상태로 확인한다.
# 평면판 로봇_실시간_HIL.py 와 같은 틀 — 팔(6·7축·직동)과 고장만 공간용으로 골랐다.
"""로봇_실시간_공간HIL — 장치3(C) ↔ rt_monitor --spatial(Rust) 하드웨어-인-더-루프 (DB 로봇공간HIL)

보는 것: 프로토콜(HMAC·seq·원점·손실 시 제동), 이중 채널 일치, 고장을 잡아 래치하는가, 장치 쪽 위반 0, 목표 도달.
보지 않는 것: 실제 모터·실제 시계 (가상 머신 — 처리 시간은 측정만 하고 마감은 느슨하게 본다).
"""
# JSON 요약 읽기
import json
# 거리
import math
# 파일·경로
import os
# 외부 프로그램
import subprocess
# 경로 추가
import sys
# 잠깐 기다리기
import time

# 이 폴더를 모듈 검색 경로에
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 장치 빌드·인자·요약 도구
from 로봇 import 장치 as D  # noqa: E402
# 공간 모델
from 로봇.공간 import 모델3 as M  # noqa: E402
# 공간 안전틀 (끝허용·힘잔차 관계식)
from 로봇.공간 import 안전틀3 as T  # noqa: E402
# 공간 환경 배열
from 로봇.커널.커널3 import 환경배열  # noqa: E402
# 결과 기록 DB
from 보안 import 저장소  # noqa: E402

# 이 파일의 폴더
루트 = os.path.dirname(os.path.abspath(__file__))
# Rust 실행 파일
RT = os.path.join(루트, "로봇", "실시간", "target", "release", "rt_monitor")
# 팔별 시작 자세 (로봇_공간장치검증 과 같은 자세 — 표면·작업공간 경계에서 떨어진 곳)
시작 = {6: (0.0, -0.4, 0.9, 0.3, 0.2, 0.1), 7: (0, 1.7, 0, -1.0, 0, 1.3, 0), "직동": (0.3, 0.05, 0.3, 0.4, 0.3, 0.2)}


# 팔(이름) → 환경
def 팔(이름):
    return M.직동팔() if 이름 == "직동" else M.기본환경3(이름)


# 한번(팔이름, 고장들, 씨앗, …): 장치3 과 감시기를 한 번 돌려 두 요약과 도달 오차를 돌려준다
def 한번(이름, 고장, 씨앗, 주기수=600, 모드="rt", 선택=(), 목표쪽=(0.05, 0.05, 0.03)):
    env = 팔(이름)
    q0 = 시작[이름]
    # 목표: 시작 끝에서 조금 옮긴 곳
    p = M.끝위치(env, q0)
    목표 = (p[0] + 목표쪽[0], p[1] + 목표쪽[1], p[2] + 목표쪽[2])
    # 링크 열쇠와 포트
    열쇠 = os.urandom(32)
    장치p, 감시p = D.빈포트(), D.빈포트()
    요약파일 = f"/tmp/rt3_{이름}_{씨앗}.json"
    # 장치 먼저 띄우기
    dev = subprocess.Popen(D.장치인자3(env, q0, 장치p, 감시p, 열쇠, 주기수, 씨앗, 모드, None, 고장),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(0.05)
    # 관계식에 맞춘 끝허용·힘잔차 (공간 팔은 립이 커서 평면 기본값보다 크다)
    c = T.공간안전틀
    힘잔차 = max(c.힘잔차허용, env.강성 * M.립(env) * c.측정여유 + c.힘잡음한계 + 0.5)
    mon = subprocess.run([RT, "--spatial", "--port", str(감시p), "--device", f"127.0.0.1:{장치p}", "--key", 열쇠.hex(),
                          "--env", ",".join(repr(float(x)) for x in 환경배열(env)),
                          "--q0", ",".join(repr(float(x)) for x in q0),
                          "--target", ",".join(repr(x) for x in 목표), "--cycles", str(주기수), "--out", 요약파일,
                          "--tip-tol", repr(T.끝허용_기본(env)), "--force-resid", repr(힘잔차), *선택],
                         capture_output=True, text=True, timeout=180)
    dout, _ = dev.communicate(timeout=180)
    dj = D.요약(dout)
    mj = json.loads(open(요약파일).read()) if os.path.exists(요약파일) else None
    if os.path.exists(요약파일):
        os.unlink(요약파일)
    # 최종 자세의 끝과 목표 거리
    도달 = None
    if mj is not None and mj.get("최종q"):
        도달 = math.dist(M.끝위치(env, tuple(mj["최종q"])), 목표)
    return {"팔": 이름, "고장": 고장, "장치": dj, "감시기": mj, "도달오차": 도달, "감시오류": mon.stderr[-300:] if mon.returncode else ""}


def main():
    # 빌드
    subprocess.run(["cargo", "build", "--release", "--quiet"], cwd=os.path.join(루트, "로봇", "실시간"), timeout=600)
    if not os.path.exists(RT):
        print("[실패] rt_monitor 가 빌드되지 않음")
        return False
    # (팔, 고장들, 씨앗, 기대) — 기대: "정상" 이면 래치 없이 도달, 문자열이면 그 사유로 래치, 묶음이면 그중 하나로 래치
    시험 = [
        (6, (), 1, "정상"),
        (7, (), 2, "정상"),
        ("직동", (), 3, "정상"),
        (6, (("공통고착", 40, 600),), 4, ("적분불일치:적분", "센서고장:명령적분")),
        (7, (("고착", 50, 600),), 5, "센서고장:채널"),
        ("직동", (("타코고착", 30, 600),), 6, ("적분불일치:적분", "센서고장:명령적분")),
        (6, (("구동이상", 60, 600),), 7, "센서고장:구동"),
        (7, (("끊김", 60, 75),), 8, "끊김"),
        (6, (("비상정지", 100, 150),), 9, "비상정지"),
        ("직동", (("이중", 40, 600), ("공통고착", 40, 600), ("타코고착", 40, 600)), 10, "센서고장:명령적분"),
        (6, (("걸림", 60, 600, 1),), 11, "걸림"),
    ]
    결과, 좋음 = [], True
    for 이름, 고장, 씨앗, 기대 in 시험:
        r = 한번(이름, 고장, 씨앗)
        결과.append(r)
        dj, mj = r["장치"], r["감시기"]
        if dj is None or mj is None:
            print(f"[실패] {이름} {고장}: 실행 오류 {r['감시오류']}")
            좋음 = False
            continue
        위반 = sum(dj["위반"].values())
        도달 = r["도달오차"] if r["도달오차"] is not None else 1.0
        if 기대 == "정상":
            ok = 위반 == 0 and mj["래치"] is None and mj["계산불일치"] == 0 and 도달 < 0.02
        elif 기대 == "끊김":
            # 패킷이 잠깐 끊겨도 위반 없이 다시 도달
            ok = 위반 == 0 and mj["래치"] is None and 도달 < 0.02
        elif 기대 == "비상정지":
            ok = 위반 == 0 and mj["제동사유"].get("비상정지:비상", 0) >= 45 and mj["래치"] is None and 도달 < 0.02
        elif 기대 == "걸림":
            ok = 위반 == 0 and mj["래치"] is not None
        elif isinstance(기대, tuple):
            # 엔코더가 멈추면 타코 적분(둘째 위치원)과 명령 적분(셋째 위치원) 중 먼저 벌어진 쪽이 잡는다 — 둘 다 옳은 잡음
            ok = 위반 == 0 and mj["래치"] in 기대
        else:
            ok = 위반 == 0 and mj["래치"] == 기대
        좋음 &= ok
        print(f"[{'통과' if ok else '실패'}] {이름} 고장 {[f[0] for f in 고장] or '없음'}: 장치 위반 {위반} · 명령 {dj['명령']} · "
              f"제동신호 {dj['제동신호']} · 불일치 {mj['계산불일치']} · 도달오차 {도달:.4f} · 래치 {mj['래치']} · "
              f"제동 {mj['제동사유']} · 처리 p50 {mj['처리us']['p50']:.0f}us p99 {mj['처리us']['p99']:.0f}us")
    저장소.기록("로봇공간HIL", [(f"{r['팔']}_{r['고장'] and r['고장'][0][0] or '정상'}", {"장치": r["장치"], "감시기": r["감시기"]})
                             for r in 결과]
                + [("요약", {"모두통과": bool(좋음), "회수": len(결과),
                             "장치위반": sum(sum((r["장치"] or {}).get("위반", {}).values()) for r in 결과)})])
    print(f"공간 HIL {len(결과)}회: {'모두 통과' if 좋음 else '실패 있음'}")
    return 좋음


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
