# [초보 안내] 퍼징 — 무작위·이상한 입력을 아주 많이 넣어 프로그램이 약속을 지키는지 확인한다 (보안 확인).
# 판정 입구: 예외가 밖으로 나오면 안 되고 결과는 늘 실수 또는 판정예외 값. HTTP 입구: 500 이 나오면 안 되고 응답은 늘 JSON, 내부 정보 노출 금지.
"""퍼징 — 부수적인 보안 확인. 무작위·악의적 입력으로 두 입구를 두드린다 (seed 고정, 재현 가능)

    판정 입구  무작위 패턴 조합(주입이 필요 없는 패턴) × 경계값·틀린 타입·맞는 입력에서 한 칸만 비튼 입력
               단건 판정과 일괄 판정(사건 섞음) 모두. 약속: raise 0, 결과는 실수 또는 판정예외 값, 칸오류 0
    HTTP 입구  /판정 · /판정/일괄 · /인증 에 잘린·변형된 JSON, 잘못된 UTF-8, 깊은 중첩, 이상한 메서드·경로·길이
               약속: 500 0, 본문은 언제나 JSON 객체, 스택·경로 비노출, Content-Length 일치
결과: 퍼징_결과.json
"""
# io
import io
# json
import json
# os
import os
# random: 무작위 (씨앗 고정으로 재현)
import random
# sys
import sys
# time
import time

# numpy
import numpy as np

# 이 폴더
여기 = os.path.dirname(os.path.abspath(__file__))
# 모듈 경로
sys.path.insert(0, 여기)

# 틀 패키지
import 틀  # noqa: E402
# HTTP 로 열린 패턴
from 백엔드.모델 import 허용패턴  # noqa: E402
# 앱 만들기
from 백엔드.서버 import 앱만들기  # noqa: E402
# 표준 패턴
from 패턴들 import 표준  # noqa: E402

# 시험할 앱
앱 = 앱만들기()
# HTTP 로 쓸 수 있는 패턴들
HTTP표준 = tuple(허용패턴.values())

# 경계값: 0·음수·아주 큰 수·nan·무한·bool·None·글자·목록·바이트·numpy 값·복소수 등 문제를 일으키기 쉬운 값들
경계값 = [0, 1, -1, 2, 7, 10, 2000, 10 ** 6, 2 ** 31, 2 ** 63, -(2 ** 63), 10 ** 30, 0.5, -0.0, 1e-300, 1e300,
       float("nan"), float("inf"), float("-inf"), True, False, None, "", "7", [], [1], {}, (1, 2), b"x",
       np.array([1, 2]), np.float64("nan"), np.int64(7), 1j, complex(float("inf"), 0)]


# 값(g): 경계값이나 무작위 숫자 하나
def 값(g):
    return g.choice(경계값) if g.random() < 0.7 else (g.uniform(-10, 10) if g.random() < 0.5 else g.randrange(-50, 3000))


# 입력(g): 무작위 판정 입력 하나
def 입력(g):
    # 40% 는 완전히 엉망인 입력
    if g.random() < 0.4:
        return (g.choice(경계값 + [complex(g.uniform(-3, 3), g.uniform(-3, 3))]), 값(g), 값(g), 값(g))
    # 아니면 그럴듯한 입력을 만들고
    일 = [complex(g.uniform(-3, 3), g.uniform(-3, 3)) if g.random() < 0.7 else
         [complex(g.uniform(-3, 3), g.uniform(-3, 3)) for _ in range(g.randrange(1, 4))],
         g.choice([1, 2, 10, 100, 2000]), g.choice([0.0, 0.3, 1.0, g.random()]), g.randrange(1, 60)]
    # 절반은 한 칸만 이상한 값으로 바꾼다
    if g.random() < 0.5:
        일[g.randrange(4)] = 값(g)
    return tuple(일)


# 판정퍼징: 판정 입구를 횟수만큼 두드린다
def 판정퍼징(g, 횟수):
    # 문제 목록, 결과 종류별 수
    문제, 종류 = [], {}
    # 매번
    for i in range(횟수):
        # 무작위 패턴 0~4 개
        묶음 = g.sample(HTTP표준, g.randrange(0, 5))
        # 10 번에 한 번은 일괄 판정
        일괄 = i % 10 == 0
        # 일괄이면 입력 여러 개 (사건 섞음), 아니면 하나
        일 = [입력(g) if g.random() < 0.9 else 틀.사건(g.choice(["기준변경", "기준복원", "모름"]), g.randrange(1, 9))
             for _ in range(g.randrange(1, 8))] if 일괄 else 입력(g)
        # 판정해 본다
        try:
            rs = 틀.조합(*묶음)().일괄판정(일) if 일괄 else [틀.조합(*묶음)().판정(*일)]
        # 예외가 밖으로 나오면 문제
        except Exception as e:                              # noqa: BLE001 — 약속 위반을 모은다
            문제.append({"입구": "판정", "패턴": [P.이름 for P in 묶음], "입력": repr(일)[:150], "문제": f"raise {type(e).__name__}"})
            continue
        # 결과마다
        for r in rs:
            # 실수·판정예외가 아니거나 칸오류(틀 결함 신호)면 문제
            if not (r is None or isinstance(r, (float, 틀.판정예외))) or isinstance(r, 틀.칸오류):
                문제.append({"입구": "판정", "패턴": [P.이름 for P in 묶음], "입력": repr(일)[:150], "문제": repr(r)[:100]})
            # 종류 세기
            종류[type(r).__name__] = 종류.get(type(r).__name__, 0) + 1
    # 결과
    return 문제, 종류


# _본문(g): 무작위 HTTP 본문 (정상·잘림·바이트 변조·깊은 중첩·이상한 값)
def _본문(g):
    # 자료
    자료 = {}
    # 패턴 칸 (85%)
    if g.random() < 0.85:
        자료["패턴"] = g.choice([[], ["최빈"], ["최빈", "중앙값"], ["완화", "켤레평균"], ["리액터"], ["작업자풀", "적응차수"],
                              ["DB캐시"], "최빈", [1], ["없는"], ["홀수", "홀수"]])
    # 일들 칸 (30%)
    if g.random() < 0.3:
        자료["일들"] = [g.choice([[[0, 2], 50, 0.3, 7], [2, 10, 1.0, 10], {"사건": "기준변경", "값": 3}, {"사건": 1}, None, [1, 2]])
                      for _ in range(g.choice([0, 1, 5, 1001]))]
    # 허용범위 칸 (20%)
    if g.random() < 0.2:
        자료["허용범위"] = g.choice([[0, 1], [1, 0], [0.8, 0.9], ["a", 1], [0, 1, 2]])
    # 입력 칸 (90%)
    if g.random() < 0.9:
        자료["입력"] = g.choice([[[0, 2], 2000, 0.3, 7], [[g.uniform(-2, 2), g.uniform(-2, 2)], g.choice([10, 500]), g.random(), 7],
                              [2, 10, 1.0, 10], [None, 1, 1, 1], [[[0, 2], [1, 1]], 100, 0.5, 6], [1, 2, 3], "x",
                              [[0, 2], 10 ** 9, 0.5, 7], [[0, 2], 10, [0.5], 7], [{"a": 1}, 10, 0.5, 7]])
    # JSON 바이트
    b = json.dumps(자료, ensure_ascii=g.random() < 0.5).encode()
    # 변형 고르기
    r = g.random()
    # 60% 그대로
    if r < 0.6:
        return b
    # 10% 잘라내기
    if r < 0.7 and b:
        return b[:g.randrange(len(b))]
    # 10% 바이트 몇 개 바꾸기
    if r < 0.8 and b:
        b = bytearray(b)
        for _ in range(g.randrange(1, 5)):
            b[g.randrange(len(b))] = g.randrange(256)
        return bytes(b)
    # 7% 깊은 중첩
    if r < 0.87:
        return b"[" * g.choice([100, 5000, 60000])
    # 나머지: 이상한 짧은 본문들
    return g.choice([b"NaN", b"", b"null", b'"s"', b"\xff\xfe", b'{"\xed\xa0\x80": 1}', b'{"x": 1e999}'])


# HTTP퍼징: HTTP 입구를 횟수만큼 두드린다
def HTTP퍼징(g, 횟수):
    # 문제, 상태별 수
    문제, 상태수 = [], {}
    # 요청할 경로들 (없는 경로·깨진 글자·아주 긴 경로 포함)
    경로들 = ["/판정"] * 6 + ["/판정/일괄"] * 3 + ["/인증"] * 2 + ["/패턴", "/예외목록", "/건강", "/", "/판정/", "/%ED%8C%90",
                                                      "/\udcff", "/" + "a" * 3000]
    # 매번
    for _ in range(횟수):
        # 본문
        본문 = _본문(g)
        # 요청 환경 (메서드·경로·길이도 무작위)
        environ = {"REQUEST_METHOD": g.choice(["POST"] * 6 + ["GET", "PUT", "", "post"]), "PATH_INFO": g.choice(경로들),
                   "CONTENT_LENGTH": g.choice([str(len(본문))] * 6 + ["", "-1", "abc", "99999999", " 5", "0"]),
                   "wsgi.input": io.BytesIO(본문)}
        # 받은 상태·헤더
        받은 = {}
        try:
            # 앱 호출
            바이트 = b"".join(앱(environ, lambda s, h, 받은=받은: 받은.update(상태=int(s.split()[0]), 헤더=dict(h))))
        # 앱 밖으로 예외가 나오면 문제
        except Exception as e:                              # noqa: BLE001
            문제.append({"입구": "HTTP", "입력": repr(본문[:80]), "문제": f"앱 밖으로 raise {type(e).__name__}"})
            continue
        # 상태 세기
        상태수[받은["상태"]] = 상태수.get(받은["상태"], 0) + 1
        # 문제 사유
        사유 = []
        # 500 이상이면 문제
        if 받은["상태"] >= 500:
            사유.append(f"상태 {받은['상태']}")
        # 본문이 JSON 객체인지
        try:
            if not isinstance(json.loads(바이트), dict):
                사유.append("JSON 객체 아님")
        # JSON 이 아니면 문제
        except ValueError:
            사유.append("JSON 아님")
        # 스택이나 경로가 보이면 문제
        if b"Traceback" in 바이트 or 여기.encode() in 바이트:
            사유.append("스택·경로 노출")
        # Content-Length 가 실제 길이와 다르면 문제
        if 받은["헤더"]["Content-Length"] != str(len(바이트)):
            사유.append("Content-Length 불일치")
        # 사유가 있으면 기록
        if 사유:
            문제.append({"입구": "HTTP", "입력": repr(본문[:80]), "문제": ", ".join(사유)})
    # 결과
    return 문제, {str(k): v for k, v in sorted(상태수.items())}


# main(횟수, seed)
def main(횟수=10000, seed=20261210):
    # 난수 (씨앗 고정)
    g = random.Random(seed)
    # 시작 시각
    시작 = time.perf_counter()
    # 판정 퍼징
    p1, 종류 = 판정퍼징(g, 횟수)
    # HTTP 퍼징
    p2, 상태 = HTTP퍼징(g, 횟수)
    # 요약
    요약 = {"판정": 횟수, "결과 종류": 종류, "HTTP": 횟수, "상태": 상태, "문제": len(p1) + len(p2),
          "시간_s": round(time.perf_counter() - 시작, 1), "seed": seed}
    # 결과 파일
    with open(os.path.join(여기, "퍼징_결과.json"), "w", encoding="utf-8") as f:
        json.dump({"요약": 요약, "문제": (p1 + p2)[:200]}, f, ensure_ascii=False, indent=1)
    # 문제 예시 출력
    for x in (p1 + p2)[:10]:
        print(" ", x)
    # 요약 출력
    print(f"판정 {횟수}회 {종류} / HTTP {횟수}회 {상태} / 문제 {요약['문제']}개 ({요약['시간_s']} s)")
    # DB
    from 보안 import 저장소
    # 저장
    저장소.기록("퍼징", [("요약", 요약)] + [(f"문제{i}", x) for i, x in enumerate((p1 + p2)[:100])])
    # 문제 0 이고 경계 오류 0 이면 성공
    return 요약["문제"] == 0 and not 앱.경계기록


# 종료 코드
if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
