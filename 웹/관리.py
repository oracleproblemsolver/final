# [초보 안내] 웹 서비스 관리용 명령줄 도구. 첫 관리자는 화면이 아니라 여기서 정한다 (아무나 관리자가 되지 못하게).
#   python -m 웹.관리 관리자 <아이디>        이미 가입한 사용자를 관리자로
#   python -m 웹.관리 사용자                  사용자 목록
#   python -m 웹.관리 요금제 <아이디> <요금제>  요금제를 직접 바꿈 (결제 없이 — 지원·시험용)
#   python -m 웹.관리 열쇠나누기 <k> <n> [열쇠 파일]   열쇠를 n 조각으로 (아무 k 조각이면 되살아남) — 사람마다 하나씩 따로 보관
#   python -m 웹.관리 열쇠합치기 [열쇠 파일]          표준 입력의 조각 k 개로 열쇠 파일을 되살림 (이미 있으면 거부)
#     기본 열쇠 파일은 이중 인증 비밀을 여는 금고/이중인증.열쇠. 조각 나누기는 금고의 GF(256) 샤미르(보안/금고.py 나누기·합치기)를 그대로 쓴다
#     — 칼럼의 "key 는 DB 에, value 는 쪼개서 보관", 리만 7장의 비트 쪼개기와 같은 생각
"""웹.관리 — 관리자 지정·사용자 목록·요금제 변경 (명령줄)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from 웹 import 구독  # noqa: E402
from 웹 import 저장소 as 저  # noqa: E402
from 보안.금고 import 나누기, 합치기  # noqa: E402
import hashlib  # noqa: E402


# 열쇠조각: 열쇠 파일 → 조각 글 n 개, 조각 글 k 개 → 열쇠 바이트. 조각마다 지문을 달아 섞이거나 바뀐 조각을 거부한다
class 열쇠조각:
    # ── 전역상수 (default · 미분연산자) ──
    머리 = "pj1"                  # 조각 글의 판
    지문길이 = 16                 # SHA-256 앞 16 글자 (64비트)

    @staticmethod
    def _지문(바이트):
        return hashlib.sha256(바이트).hexdigest()[:열쇠조각.지문길이]

    @staticmethod
    def 나누기(경로, k, n):
        with open(경로, "rb") as f:
            열쇠 = f.read()
        지문 = 열쇠조각._지문(열쇠)
        return [f"{열쇠조각.머리}-{k}-{지문}-{x}-{y.hex()}" for x, y in 나누기(열쇠, k, n)]

    @staticmethod
    def 합치기(글들):
        조각들 = [g.strip().split("-") for g in 글들 if g.strip()]
        # 비교: 판·k·지문이 모두 같고, 조각이 k 개 이상인가
        if not 조각들 or any(len(c) != 5 or c[0] != 열쇠조각.머리 for c in 조각들):
            raise ValueError("조각 글의 모양이 아님")
        k, 지문 = int(조각들[0][1]), 조각들[0][2]
        if any(c[1] != str(k) or c[2] != 지문 for c in 조각들):
            raise ValueError("서로 다른 열쇠의 조각이 섞였음")
        if len({c[3] for c in 조각들}) < k:
            raise ValueError(f"조각이 {k}개 필요함")
        열쇠 = 합치기([(int(c[3]), bytes.fromhex(c[4])) for c in 조각들[:k]])
        if 열쇠조각._지문(열쇠) != 지문:
            raise ValueError("되살린 열쇠의 지문이 맞지 않음 — 바뀐 조각이 있음")
        return 열쇠


def main(인자=None, db경로=None):
    인자 = list(인자 if 인자 is not None else sys.argv[1:])
    if "--db" in 인자[:-1]:
        i = 인자.index("--db")
        db경로 = 인자[i + 1]
        del 인자[i:i + 2]
    db = 저.열기(db경로)
    try:
        if 인자[:1] == ["관리자"] and len(인자) == 2:
            with db:
                n = db.execute("UPDATE 사용자 SET 역할 = '관리자' WHERE 아이디 = ?", (인자[1],)).rowcount
            print("관리자로 지정했습니다" if n else "그런 아이디가 없습니다 — 먼저 화면에서 가입하세요")
            return n == 1
        if 인자[:1] == ["사용자"]:
            for r in db.execute("SELECT id, 아이디, 이메일, 이메일잠금, 역할, 상태, 요금제 FROM 사용자 ORDER BY id"):
                print({k: r[k] for k in ("id", "아이디", "이메일", "역할", "상태", "요금제")})   # 이메일은 행 공장이 풀어 줌
            return True
        if 인자[:1] == ["요금제"] and len(인자) == 3 and 인자[2] in 구독.요금제들:
            with db:
                n = db.execute("UPDATE 사용자 SET 요금제 = ? WHERE 아이디 = ?", (인자[2], 인자[1])).rowcount
            print("바꿨습니다" if n else "그런 아이디가 없습니다")
            return n == 1
        if 인자[:1] == ["열쇠나누기"] and len(인자) in (3, 4):
            경로 = 인자[3] if len(인자) == 4 else os.path.join(os.path.dirname(os.path.abspath(db경로 or 저.기본경로)), "금고", "이중인증.열쇠")
            for g in 열쇠조각.나누기(경로, int(인자[1]), int(인자[2])):
                print(g)
            return True
        if 인자[:1] == ["열쇠합치기"] and len(인자) in (1, 2):
            경로 = 인자[1] if len(인자) == 2 else os.path.join(os.path.dirname(os.path.abspath(db경로 or 저.기본경로)), "금고", "이중인증.열쇠")
            if os.path.exists(경로):
                print("열쇠 파일이 이미 있습니다 — 덮어쓰지 않습니다")
                return False
            열쇠 = 열쇠조각.합치기(sys.stdin.read().splitlines())
            os.makedirs(os.path.dirname(경로), exist_ok=True)
            fd = os.open(경로, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.write(fd, 열쇠)
            os.close(fd)
            print("열쇠를 되살렸습니다")
            return True
        print(__doc__)
        return False
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
