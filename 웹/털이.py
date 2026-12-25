# [초보 안내] 이 시스템의 핵심은 '절대 방어' 가 아니라 '털려도 가져갈 게 없다' 이다. 이 파일은 도둑의 눈으로 데이터 폴더를 본다.
#   절대 방어는 약속할 수 없다 (새 취약점은 늘 나온다). 대신 뚫린 뒤에 손에 쥐는 것이 쓸모없도록 저장한다:
#     비밀번호 → scrypt 해시만 (원문 없음, 한 번 추측에 32MB · 수십 ms)
#     세션 · 재설정 토큰 · 복구 코드 → SHA-256 해시만 (256비트 무작위라 되돌릴 수 없음)
#     이중 인증 비밀 → AES-GCM 으로 잠금, 열쇠는 DB 밖 파일 (판정틀_이중인증열쇠 로 다른 마운트에)
#     개인정보 → 금고에 두 겹 잠금 · 조각, 여는 증표는 사람(관리인) 손에 — 서버 전체를 가져도 못 연다
#     카드 번호 → 받지 않음 (PG 결제창). 결제키는 PG 비밀 열쇠 없이는 쓸 수 없는 가리킴
#     로그 (IP 등) → 필요한 만큼만 두고 지움 (최소보관)
#     이메일 → 지문(찾기) + 암호문(보내기), 열쇠는 DB 밖 (웹/이메일함.py) — 평문 칸 없음
#   그래도 남는 것은 숨기지 않고 '남는 것' 으로 적는다 (사용자가 올린 내용 · 짧게 남는 IP · 가려진 PG 응답).
#   분류표에 없는 칸이 DB 에 생기면 시험이 실패한다 (fail-closed) — 새 칸을 만들 때 '털리면 무엇이 되나' 를 먼저 정하게.
# 출처: OWASP Password Storage Cheat Sheet (scrypt N=2^15 r=8 p=3), RFC 7914 (scrypt), RFC 6238 (TOTP), 개인정보 보호법 제3조(최소 수집)
# 순서: 전역상수(default) → 매개변수(초기조건) → 비교(비교자료형) → 종속변수(상속함수) → return
"""털이 — 털이분석(데이터폴더).보고() → {분류, 단계, 남는것, 배치경고} / 최소보관().정리(db) → {표: 지운 줄 수}"""
# hashlib·time: 추측 비용 재기 / os·re·sqlite3: 파일과 칸 훑기
import hashlib
import os
import re
import sqlite3
import time

try:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:                                            # 암호 꾸러미가 없으면 '열기 시도' 는 늘 실패로 본다
    AESGCM = InvalidTag = None


class 털이분석:
    # ── 전역상수 (default) ──
    분류들 = {
        "한방향": "해시만 남음 — 원문으로 되돌릴 수 없음",
        "잠금": "암호문 — 열쇠는 DB 밖",
        "지문": "HMAC 블라인드 지문 — 열쇠 없이는 대조도 못 함",
        "가리킴": "다른 곳(금고 · PG)을 가리키는 번호 — 그곳의 열쇠 없이는 빈 가리킴",
        "운영": "시각 · 개수 · 상태 · 번호 — 사람을 드러내지 않음",
        "공개": "원래 남에게 보이는 값 (게시판 글 · 아이디 · 요금제 이름)",
        "개인정보": "평문 개인정보 — 남는 것 (보관 규칙으로 줄임)",
        "사용자내용": "사용자가 올린 내용 — 주인에게만 가치, 남는 것",
    }
    털어갈분류 = {"개인정보", "사용자내용"}
    _운영 = ("id", "주인_id", "사용자_id", "작성자_id", "글_id", "팔_id", "안전설정_id", "시나리오_id", "실행_id", "결제_id",
           "만든때", "고친때", "마지막", "만료", "시각", "시작", "끝", "완료때", "마지막로그인", "성공", "씀", "고정", "조회수",
           "크기", "판본", "켬", "마지막칸", "역할", "상태", "변화", "잔액", "크레딧", "금액")
    # 표 → {칸: (분류, 까닭)}. 여기 없는 칸은 미분류 → 시험 실패
    분류표 = {
        "판본정보": {},
        "사용자": {"아이디": ("공개", "게시판에 보이는 이름"), "이메일": ("지문", "e1$HMAC(이메일) — 중복 확인 · 재설정 찾기 (웹/이메일함.py)"),
                 "이메일잠금": ("잠금", "AES-GCM(이메일), 덧붙임 = 지문, 열쇠는 DB 밖 — 메일 보내기 · 화면 표시"),
                 "비밀번호": ("한방향", "scrypt$N$r$p$소금$해시"), "요금제": ("공개", "요금제 이름"),
                 "금고key": ("가리킴", "금고 기록 번호 — 증표 없이는 못 엶"), "개인지문": ("지문", "HMAC(열쇠 C, 아이디|이메일)")},
        "세션": {"토큰해시": ("한방향", "쿠키 값의 SHA-256")},
        "로그인시도": {"아이디": ("공개", "로그인에 쓴 이름"), "주소": ("개인정보", "IP — 실패는 하루, 성공은 아는 주소 기간만 (계정.py)")},
        "재설정": {"토큰해시": ("한방향", "재설정 토큰의 SHA-256")},
        "가입시도": {"주소": ("개인정보", "IP — 한 시간 뒤 지움 (최소보관)")},
        "팔": {"이름": ("사용자내용", "주인이 지은 이름"), "설명": ("사용자내용", "주인 메모"), "정의": ("사용자내용", "팔 모양 JSON")},
        "안전설정": {"이름": ("사용자내용", "주인이 지은 이름"), "설명": ("사용자내용", "주인 메모"), "정의": ("사용자내용", "한계 JSON")},
        "시나리오": {"이름": ("사용자내용", "주인이 지은 이름"), "정의": ("사용자내용", "시나리오 JSON"), "메모": ("사용자내용", "주인 메모")},
        "실행": {"입력": ("사용자내용", "실행 입력 JSON"), "요약": ("사용자내용", "결과 요약"), "궤적": ("사용자내용", "모의 궤적")},
        "게시글": {"분류": ("공개", "게시판 분류"), "제목": ("공개", "게시판에 공개"), "본문": ("공개", "게시판에 공개")},
        "댓글": {"본문": ("공개", "게시판에 공개")},
        "글쓰기시도": {},
        "파일": {"이름": ("사용자내용", "올린 파일 이름"), "종류": ("운영", "MIME 종류"), "해시": ("한방향", "내용의 SHA-256 (무결성)"),
               "내용": ("사용자내용", "올린 파일 — 주인 몫, 탈퇴하면 함께 지움"), "설명": ("사용자내용", "주인 메모")},
        "구독": {"요금제": ("공개", "요금제 이름")},
        "결제": {"주문번호": ("운영", "우리가 만든 무작위 번호"), "종류": ("운영", "요금제 · 크레딧"), "요금제": ("공개", "상품 이름"),
               "수단": ("운영", "결제 수단 이름"), "결제키": ("가리킴", "PG 결제키 — PG 비밀 열쇠(환경변수, DB 밖) 없이는 승인 · 취소 불가"),
               "응답": ("개인정보", "PG 응답 JSON — 카드 번호는 가려져 옴 (전체 번호는 우리 서버가 받지 않음). 회계 보관 의무 기간")},
        "크레딧원장": {"사유": ("운영", "충전 · 소비 사유")},
        "계산기록": {"종류": ("운영", "연구 · 오라클 · Lean"), "요청": ("사용자내용", "계산 요청"), "결과": ("사용자내용", "계산 결과")},
        "이중인증": {"비밀": ("잠금", "AES-GCM(열쇠 파일), 덧붙임 = 사용자 id")},
        "복구코드": {"해시": ("한방향", "복구 코드의 SHA-256")},
    }
    # 위험 무늬: 이런 것이 DB 바이트에 보이면 '가져갈 게 있다'
    _카드 = re.compile(rb"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
    _주민 = re.compile(rb"(?<!\d)\d{6}-[1-4]\d{6}(?!\d)")
    _개인열쇠 = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")

    # ── 매개변수 (초기조건) ──
    def __init__(나, 폴더, db이름="w.db", 이중인증열쇠=None):
        나.폴더 = os.path.abspath(폴더)
        나.db경로 = os.path.join(나.폴더, db이름)
        나.이중인증열쇠 = 이중인증열쇠 or os.environ.get("판정틀_이중인증열쇠") or os.path.join(나.폴더, "금고", "이중인증.열쇠")

    # ── 칸 대조 (비교자료형) ──
    def 칸목록(나):
        with sqlite3.connect(f"file:{나.db경로}?mode=ro", uri=True) as db:
            표들 = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            return [(t, r[1]) for t in 표들 for r in db.execute(f'PRAGMA table_info("{t}")')]

    @classmethod
    def 분류(cls, 표, 칸):
        if 칸 in cls.분류표.get(표, {}):
            return cls.분류표[표][칸]
        if 표 in cls.분류표 and 칸 in cls._운영:
            return ("운영", "시각 · 번호 · 상태")
        return None

    def 미분류(나):
        return [(t, c) for t, c in 나.칸목록() if 나.분류(t, c) is None]

    def 없는칸(나):
        있음 = set(나.칸목록())
        return [(t, c) for t, 칸들 in 나.분류표.items() for c in 칸들 if (t, c) not in 있음]

    def 분류값(나):
        return {나.분류(t, c)[0] for t, c in 나.칸목록() if 나.분류(t, c)}

    def 남는것(나):
        답 = []
        for t, c in 나.칸목록():
            분 = 나.분류(t, c)
            if 분 and 분[0] in 나.털어갈분류:
                답.append({"표": t, "칸": c, "분류": 분[0], "까닭": 분[1]})
        return 답

    # ── 바이트 훑기 ──
    def db파일들(나):
        return [p for p in (나.db경로, 나.db경로 + "-wal", 나.db경로 + "-shm", 나.db경로 + "-journal") if os.path.exists(p)]

    def 금고파일들(나):
        금고 = os.path.join(나.폴더, "금고")
        return [p for p in 나._훑기(금고) if not p.endswith((".열쇠", ".json", ".txt"))]

    def 모든파일(나):
        return list(나._훑기(나.폴더))

    @staticmethod
    def _훑기(뿌리):
        for 길, _, 이름들 in os.walk(뿌리):
            for 이름 in 이름들:
                yield os.path.join(길, 이름)

    @staticmethod
    def 바이트(파일들):
        모음 = bytearray()
        for p in 파일들:
            with open(p, "rb") as f:
                모음 += f.read() + b"\0"
        return bytes(모음)

    @staticmethod
    def _룬(숫자):
        합, 짝 = 0, False
        for d in reversed(숫자):
            d = int(d) * (2 if 짝 else 1)
            합 += d - 9 if d > 9 else d
            짝 = not 짝
        return 합 % 10 == 0

    def 위험무늬(나, 바이트):
        답 = []
        for m in 나._카드.finditer(바이트):
            숫자 = re.sub(rb"\D", b"", m.group()).decode()
            if 13 <= len(숫자) <= 19 and len(set(숫자)) > 2 and 나._룬(숫자) and 숫자[0] in "3456":
                답.append(("카드 번호 무늬", 숫자[:4] + "…"))
        답 += [("주민등록번호 무늬", m.group()[:6].decode() + "…") for m in 나._주민.finditer(바이트)]
        답 += [("개인 열쇠", "PEM")] if 나._개인열쇠.search(바이트) else []
        return 답

    # ── 열어 보기 (도둑이 해 보는 것) ──
    @staticmethod
    def 열쇠없이열기(통, 사용자id):
        """DB 만 가진 도둑: 열쇠를 모르니 아무 열쇠로 해 본다 (늘 실패해야 함)"""
        if AESGCM is None:
            return None
        for 열쇠 in (bytes(32), hashlib.sha256(통).digest(), AESGCM.generate_key(256)):
            try:
                return AESGCM(열쇠).decrypt(통[:12], 통[12:], str(사용자id).encode()).decode()
            except (InvalidTag, ValueError):
                continue
        return None

    @staticmethod
    def 열쇠파일로열기(통, 사용자id, 경로):
        """폴더를 가진 도둑: 폴더 안의 파일을 열쇠로 써 본다"""
        if AESGCM is None or not os.path.isfile(경로):
            return None
        with open(경로, "rb") as f:
            열쇠 = f.read()
        if len(열쇠) not in (16, 24, 32):
            return None
        try:
            return AESGCM(열쇠).decrypt(통[:12], 통[12:], str(사용자id).encode()).decode()
        except (InvalidTag, ValueError):
            return None

    @staticmethod
    def 추측비용(해시글):
        """scrypt 해시 하나를 추측으로 깨는 비용 — 이 컴퓨터 코어 하나에서 실제로 한 번 재어 본다"""
        종류, N, r, p, 소금, _ = 해시글.split("$")
        if 종류 != "scrypt":
            return {"메모리MB": 0, "초": 0, "무작위10년": 0}
        N, r, p = int(N), int(r), int(p)
        t = time.perf_counter()
        hashlib.scrypt(b"guess", salt=b"0" * 16, n=N, r=r, p=p, maxmem=256 * 1024 * 1024, dklen=32)
        초 = time.perf_counter() - t
        경우 = 94 ** 10                                         # 출력 가능한 ASCII 94 글자 × 10 자리
        return {"메모리MB": 128 * N * r / 2 ** 20, "초": 초, "무작위10년": 경우 / 2 * 초 / (365.25 * 86400)}

    # ── 종속변수: 배치 경고 · 단계 표 → return ──
    def 배치경고(나):
        경고 = []
        if os.path.isfile(나.이중인증열쇠) and os.path.abspath(나.이중인증열쇠).startswith(나.폴더 + os.sep):
            경고.append(f"이중인증.열쇠 가 데이터 폴더 안({os.path.relpath(나.이중인증열쇠, 나.폴더)})에 있음 — 폴더째 털리면 TOTP 비밀이 풀림. "
                      "판정틀_이중인증열쇠 로 다른 마운트(읽기 전용 비밀 볼륨)에 둘 것")
        메일열쇠 = os.environ.get("판정틀_이메일열쇠") or os.path.join(나.폴더, "금고", "이메일.열쇠")
        if os.path.isfile(메일열쇠) and os.path.abspath(메일열쇠).startswith(나.폴더 + os.sep):
            경고.append("이메일.열쇠 가 데이터 폴더 안에 있음 — 폴더째 털리면 이메일 암호문이 풀림. 판정틀_이메일열쇠 로 다른 마운트에 둘 것")
        증표 = os.path.join(나.폴더, "금고", "증표_처음.txt")
        if os.path.isfile(증표):
            경고.append("금고/증표_처음.txt 가 남아 있음 — 관리인에게 나눠 주고 지울 것 (남아 있으면 폴더째 털릴 때 금고가 열림)")
        열쇠 = os.environ.get("판정틀_금고열쇠") or os.path.join(나.폴더, "금고", "열쇠.json")
        if os.path.isfile(열쇠) and os.path.abspath(열쇠).startswith(나.폴더 + os.sep):
            경고.append("금고/열쇠.json 이 데이터 폴더 안에 있음 — 비밀열쇠는 증표로 감싸여 있어 그것만으로는 못 열지만, "
                      "열쇠 C(지문)로 아이디|이메일 추측을 대조할 수 있음. 판정틀_금고열쇠 로 옮기면 더 좋음")
        return 경고

    def 보고(나):
        칸 = 나.칸목록()
        분류수 = {}
        for t, c in 칸:
            분 = (나.분류(t, c) or ("미분류",))[0]
            분류수[분] = 분류수.get(분, 0) + 1
        남 = 나.남는것()
        단계 = [
            {"단계": "1단 DB 파일만 (SQL 인젝션 · 백업 유출)",
             "가져가는 것": "비밀번호 scrypt 해시 · 토큰 해시 · 잠긴 TOTP 비밀 · 금고 가리킴",
             "쓸 수 있는 것": "남는 것 칸(짧게 남는 IP · 사용자 내용 · 가려진 PG 응답). 이메일은 지문 · 암호문뿐. 로그인 · 세션 · 이중 인증은 못 씀"},
            {"단계": "2단 데이터 폴더 통째 (디스크 · 볼륨 탈취)",
             "가져가는 것": "1단 + 폴더 안 열쇠 파일",
             "쓸 수 있는 것": "열쇠를 따로 두면 1단과 같음. 기본 배치면 TOTP 비밀 · 이메일도 (배치 경고 참고). 금고는 증표(사람) 없이는 못 엶"},
            {"단계": "3단 실행 중인 서버 장악",
             "가져가는 것": "그때부터 들어오는 요청 (비밀번호 입력 등)",
             "쓸 수 있는 것": "장악한 동안의 것. 지난 비밀번호 원문 · 금고 개인정보 · 카드 번호는 여전히 없음 — 그래서 장악 시간을 줄이는 것(가둠 · 감시 · 짧은 세션)이 나머지 방어"},
        ]
        return {"분류": 분류수, "단계": 단계, "남는것": 남, "배치경고": 나.배치경고()}


class 최소보관:
    # ── 전역상수 (default): 표 → (지우는 조건 SQL, 매개변수를 만드는 함수) ──
    규칙 = {
        "가입시도": ("시각 < ?", lambda 지금: (지금 - 3600,)),                      # 가입 한도(한 시간)를 셀 만큼만
        "재설정": ("만료 < ? OR 씀 = 1", lambda 지금: (지금,)),                     # 쓴 토큰 · 만료된 토큰
        "세션": ("만료 < ?", lambda 지금: (지금,)),
        "글쓰기시도": ("시각 < ?", lambda 지금: (지금 - 3600,)),
        "로그인시도": ("시각 < ? AND 성공 = 0", lambda 지금: (지금 - 86400,)),       # 계정.py 의 규칙과 같음 (성공은 아는 주소 기간 — 계정.py)
    }
    # 남는 것이지만 보관 규칙이 아니라 '까닭' 으로 남는 칸 (주인이 지우거나 탈퇴하면 함께 지워짐 · 회계 의무)
    까닭으로남음 = {("결제", "응답")}

    # 정리(db): 규칙마다 지우고 지운 줄 수를 return
    def 정리(나, db, 지금=None):
        지금 = time.time() if 지금 is None else 지금
        지운 = {}
        with db:
            for 표, (조건, 값) in 나.규칙.items():
                지운[표] = db.execute(f"DELETE FROM {표} WHERE {조건}", 값(지금)).rowcount
        return 지운

    @classmethod
    def 덮지못한(cls, 분류표):
        """개인정보 칸이 있는 표는 보관 규칙이 있거나, 까닭으로 남는 칸이어야 한다"""
        return [(t, c) for t, 칸들 in 분류표.items() for c, (분, _) in 칸들.items()
                if 분 == "개인정보" and t not in cls.규칙 and (t, c) not in cls.까닭으로남음]


if __name__ == "__main__":
    # python -m 웹.털이 <데이터 폴더> — 도둑이 이 폴더를 가져가면 무엇을 쥐는지 보고 (읽기만 함)
    import json
    import sys
    print(json.dumps(털이분석(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__)) + "/..",
                          sys.argv[2] if len(sys.argv) > 2 else "w.db").보고(),
                     ensure_ascii=False, indent=1))
