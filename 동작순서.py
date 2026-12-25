# [초보 안내] README 의 「동작 순서」 표를 코드에서 만든다. 코드에 달린 '# ▶ 번호 설명' 주석을 모두 찾아 번호 순으로 늘어놓고,
# 그 주석이 있는 파일과 줄 번호를 적는다. 그래서 README 의 위치가 코드와 어긋나지 않는다.
#   python 동작순서.py          → README.md 의 표를 새로 쓴다
#   python 동작순서.py --검사   → README 의 표가 지금 코드와 같은지만 본다 (다르면 실패 — 코드를 고친 뒤 다시 만들 것)
"""동작순서 — 코드의 '# ▶' 단계 표시 → README 「동작 순서」 표 (위치 = 파일:줄)"""
import os
import re
import sys

뿌리 = os.path.dirname(os.path.abspath(__file__))
시작표 = "<!-- 동작순서: 아래 표는 python 동작순서.py 가 코드의 '# ▶' 주석에서 만든다 — 손으로 고치지 말 것 -->"
끝표 = "<!-- 동작순서 끝 -->"
_표시 = re.compile(r"#\s*▶\s*(\S+)\s+(.*?)\s*—\s*README「동작 순서」")
묶음 = (("S", "서버 시작 (`python -m 웹.서버`)"), ("W", "웹 요청 하나 (HTTP 요청 → 응답)"),
       ("A", "쓰기 액터 (차수 1 — 상태를 바꾸는 요청)"), ("R", "시나리오 실행 (차수 2 — 계산이 새 상태를 낳음)"),
       ("P", "로봇 판정 한 주기 (실행 중 주기마다, 그리고 실제 장비에서도 같은 순서)"))
# 주석을 달 수 없는 파일 (Rust 변이 시험이 파일 해시를 기록 — 바꾸면 45분짜리 변이 시험을 다시 해야 함): 함수 머리를 찾아 위치만 적는다
고정 = (("P9c", "로봇/커널/안전커널3.c", r"^int sk3_decide\(", "C 커널의 결정 (P9c 에서 Python 결정과 비교되는 두 번째 채널)"),
      ("P9d", "로봇/실시간/src/model3.rs", r"pub fn decide<", "Rust 실시간 감시기의 같은 결정 (장치 옆에서 도는 세 번째 구현)"))


def _번호키(번호):
    # "W12" → ("W", 12, ""), "P7a" → ("P", 7, "a"), "W1·R5" → 앞 것 기준
    m = re.match(r"([A-Z])(\d+)([a-z]?)", 번호)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (번호, 0, "")


def 찾기():
    줄들 = []
    for 폴더, 하위, 파일들 in os.walk(뿌리):
        하위[:] = [d for d in 하위 if d not in ("__pycache__", "target", ".git", "_빌드", "인증자료", "실패기록", "보관", "연구", "린", "오라클검증기")]
        for f in 파일들:
            if not f.endswith(".py") or f == "동작순서.py":
                continue
            경로 = os.path.join(폴더, f)
            with open(경로, encoding="utf-8") as x:
                for i, 줄 in enumerate(x, 1):
                    m = _표시.search(줄)
                    if m:
                        상대 = os.path.relpath(경로, 뿌리)
                        # 표시 다음 줄(실제 코드)의 번호를 위치로 쓴다
                        for 번호 in m.group(1).split("·"):
                            줄들.append((번호, m.group(2), 상대, i + 1))
    for 번호, 파일, 무늬, 설명 in 고정:
        with open(os.path.join(뿌리, 파일), encoding="utf-8") as x:
            for i, 줄 in enumerate(x, 1):
                if re.search(무늬, 줄):
                    줄들.append((번호, 설명 + " (주석 없음 — 파일 해시 고정)", 파일, i))
                    break
    return sorted(줄들, key=lambda t: (_번호키(t[0]), t[2], t[3]))


def 표만들기():
    줄들 = 찾기()
    글 = [시작표, ""]
    for 머리, 제목 in 묶음:
        행 = [t for t in 줄들 if _번호키(t[0])[0] == 머리]
        if not 행:
            continue
        글 += [f"**{제목}**", "", "| 단계 | 하는 일 | 위치 |", "|---|---|---|"]
        for 번호, 설명, 파일, 줄 in 행:
            글.append(f"| {번호} | {설명.replace('|', '/')} | [`{파일}:{줄}`]({파일}#L{줄}) |")
        글.append("")
    글.append(끝표)
    return "\n".join(글)


def main(검사만=False):
    p = os.path.join(뿌리, "README.md")
    with open(p, encoding="utf-8") as f:
        글 = f.read()
    if 시작표 not in 글 or 끝표 not in 글:
        print("README 에 동작순서 자리(<!-- 동작순서 … -->)가 없음")
        return False
    a, b = 글.index(시작표), 글.index(끝표) + len(끝표)
    새 = 표만들기()
    if 검사만:
        같음 = 글[a:b] == 새
        print(f"[{'통과' if 같음 else '실패'}] README 「동작 순서」 표 {새.count('| ') // 3}칸이 코드의 '# ▶' 위치와 {'같음' if 같음 else '다름 — python 동작순서.py 로 다시 만들 것'}")
        return 같음
    with open(p, "w", encoding="utf-8") as f:
        f.write(글[:a] + 새 + 글[b:])
    print(f"README 「동작 순서」 표를 새로 씀 ({len(찾기())}단계)")
    return True


if __name__ == "__main__":
    raise SystemExit(0 if main("--검사" in sys.argv) else 1)
