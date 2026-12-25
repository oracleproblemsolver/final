# [초보 안내] 요금제·사용량 한도·유료 구독·결제 기록.
#   요금제: 무료 · 프로 · 팀. 요금제마다 한 달 실행 수, 실행 한 번의 최대 주기, 저장 용량, 시나리오 수, 파일 하나 크기가 다르다.
#           (가격과 한도는 예시 값 — 실제 서비스라면 사업 쪽에서 정한다)
#   결제 흐름 (PG 결제창 방식 — 카드 번호는 우리 서버가 절대 받지 않는다):
#     1) 주문 만들기: 서버가 주문번호·금액을 '대기' 로 저장
#     2) 사용자가 PG 결제창에서 결제 → PG 가 paymentKey·orderId·amount 를 돌려줌
#     3) 승인: 서버가 저장한 금액과 같은지 확인한 뒤 PG 승인 API 를 부르고, 성공하면 '완료' + 구독 시작
#   결제 수단:
#     모의  — 개발·시험용. 승인 단계에서 PG 대신 '성공' 을 돌려준다 (돈이 오가지 않음). 기본값.
#     토스  — 토스페이먼츠 결제 승인 API. 환경 변수 판정틀_토스_시크릿키 가 있어야 켜진다 (가맹 계약 필요).
#   자동 갱신은 하지 않는다: 빌링키(정기 결제) 계약이 따로 필요해서. 기간이 끝나면 무료로 돌아가고, 다시 결제하면 이어진다.
# 출처: 토스페이먼츠 결제 승인 API — POST https://api.tosspayments.com/v1/payments/confirm, Basic 인증(시크릿 키 + ':') — 출처.md [S45]
"""웹.구독 — 요금제, 사용량·한도, 주문·승인·해지, 결제 수단(모의·토스)"""
import base64
import json
import os
import secrets
import time
import urllib.request

from 웹.저장소 import 저장소오류, 제이슨

기간 = 30 * 24 * 3600          # 한 결제 기간 (30일)

# 요금제들: 이름 → 가격(원/월)·한도.  (예시 값)
요금제들 = {
    "무료": {"가격": 0, "월실행": 30, "최대주기": 300, "저장MB": 20, "시나리오": 10, "파일MB": 2, "설명": "개인 시험용"},
    "프로": {"가격": 9900, "월실행": 1000, "최대주기": 1000, "저장MB": 500, "시나리오": 200, "파일MB": 10, "설명": "연구·개발 1인"},
    "팀": {"가격": 49000, "월실행": 10000, "최대주기": 1000, "저장MB": 5000, "시나리오": 2000, "파일MB": 20, "설명": "연구실·팀 공용 계정"},
}


def 한도(나):
    return 요금제들.get(나["요금제"], 요금제들["무료"])


# ── 사용량 크레딧 (충전형) ────────────────────────────────────────────
# 요금제의 월 한도를 다 쓴 뒤에도, 충전해 둔 크레딧이 있으면 그만큼 더 실행할 수 있다 (월 구독 + 충전형 겸용).
# 크레딧 팩: 이름 → 크레딧 수·가격(원).  큰 팩일수록 크레딧이 더 붙는다. (예시 값)
크레딧팩들 = {
    "소형": {"크레딧": 100, "가격": 1000, "설명": "실행 약 100회분"},
    "중형": {"크레딧": 600, "가격": 5000, "설명": "100 보너스 포함"},
    "대형": {"크레딧": 1500, "가격": 10000, "설명": "500 보너스 포함"},
}
실행크레딧 = 1            # 실행 한 번에 드는 기본 크레딧
주기당크레딧 = 200       # 주기 200 마다 1 크레딧 더 (긴 실행일수록 더 든다)


def 실행비용(주기수):
    """실행 한 번의 크레딧 비용 — 기본 + 주기수에 비례."""
    return 실행크레딧 + int(주기수) // 주기당크레딧


def 크레딧잔액(db, 나):
    r = db.execute("SELECT 잔액 FROM 크레딧원장 WHERE 사용자_id = ? ORDER BY id DESC LIMIT 1", (나["id"],)).fetchone()
    return r[0] if r else 0


def 크레딧기록(db, 나, 개수=50):
    return [dict(x) for x in db.execute(
        "SELECT 변화, 잔액, 사유, 시각 FROM 크레딧원장 WHERE 사용자_id = ? ORDER BY id DESC LIMIT ?", (나["id"], 개수))]


def _크레딧적기(db, 나, 변화, 사유, 결제_id=None):
    """원장에 한 줄 (잔액은 직전 잔액 + 변화). 음수가 되면 막는다. 같은 트랜잭션 안에서 부른다."""
    현재 = 크레딧잔액(db, 나)
    새잔액 = 현재 + 변화
    if 새잔액 < 0:
        raise 저장소오류(402, f"크레딧이 모자랍니다 (잔액 {현재}, 필요 {-변화}) — 크레딧을 충전하거나 요금제를 올리세요")
    db.execute("INSERT INTO 크레딧원장 (사용자_id, 변화, 잔액, 사유, 결제_id, 시각) VALUES (?, ?, ?, ?, ?, ?)",
               (나["id"], 변화, 새잔액, 사유, 결제_id, time.time()))
    return 새잔액


def 크레딧쓰기(db, 나, 비용, 사유):
    """크레딧을 소비한다. 모자라면 402. (쓰기 연결에서, 트랜잭션 안에서)"""
    with db:
        return _크레딧적기(db, 나, -abs(int(비용)), 사유)


# 사용량(db, 나): 이번 달 실행 수 · 저장 바이트 (실행 기록 + 파일) · 시나리오 수
def 사용량(db, 나):
    달시작 = time.mktime(time.localtime()[:2] + (1, 0, 0, 0, 0, 0, -1))
    실행수 = db.execute("SELECT COUNT(*) FROM 실행 WHERE 주인_id = ? AND 시각 >= ?", (나["id"], 달시작)).fetchone()[0]
    실행바이트 = db.execute("SELECT ifnull(SUM(크기), 0) FROM 실행 WHERE 주인_id = ?", (나["id"],)).fetchone()[0]
    파일바이트 = db.execute("SELECT ifnull(SUM(크기), 0) FROM 파일 WHERE 주인_id = ?", (나["id"],)).fetchone()[0]
    파일바이트 += db.execute("SELECT ifnull(SUM(length(CAST(결과 AS BLOB))), 0) FROM 계산기록 WHERE 주인_id = ?", (나["id"],)).fetchone()[0]
    시나리오 = db.execute("SELECT COUNT(*) FROM 시나리오 WHERE 주인_id = ?", (나["id"],)).fetchone()[0]
    return {"이번달실행": 실행수, "저장바이트": 실행바이트 + 파일바이트, "실행바이트": 실행바이트, "파일바이트": 파일바이트, "시나리오": 시나리오}


# 확인(db, 나, 종류, 더할바이트=0, 주기수=0): 한도를 넘으면 402 (결제 필요)
#   실행이 월 한도를 넘으면 → 충전해 둔 크레딧이 있으면 그만큼 소비하고 통과(쓰기=True), 없으면 402.
#   쓰기=False: 읽기 전용 연결에서 부를 때 — 크레딧을 소비하지 않고 '낼 수 있는가' 만 본다.
def 확인(db, 나, 종류, 더할바이트=0, 쓰기=True, 주기수=0):
    정리(db, 나, 쓰기)
    h, u = 한도(나), 사용량(db, 나)
    if 종류 == "실행" and u["이번달실행"] >= h["월실행"]:
        비용 = 실행비용(주기수)
        잔액 = 크레딧잔액(db, 나)
        if 잔액 < 비용:
            raise 저장소오류(402, f"이번 달 실행 {h['월실행']}회를 다 썼습니다 ({나['요금제']} 요금제) — "
                                 f"크레딧을 충전({비용} 크레딧 필요, 잔액 {잔액})하거나 요금제를 올리세요")
        if 쓰기:
            크레딧쓰기(db, 나, 비용, f"실행(요금제 월 한도 초과, 주기 {int(주기수)})")
    if 종류 == "시나리오" and u["시나리오"] >= h["시나리오"]:
        raise 저장소오류(402, f"시나리오는 {h['시나리오']}개까지 ({나['요금제']} 요금제)")
    if 더할바이트 and u["저장바이트"] + 더할바이트 > h["저장MB"] * 1024 * 1024:
        raise 저장소오류(402, f"저장 용량 {h['저장MB']}MB 를 넘습니다 — 지우거나 요금제를 올리세요")


# 정리(db, 나): 결제 기간이 끝났으면 무료로 되돌린다 (해지 예정이든 아니든 — 자동 갱신 없음)
def 정리(db, 나, 쓰기=True):
    r = db.execute("SELECT * FROM 구독 WHERE 사용자_id = ?", (나["id"],)).fetchone()
    if r and r["끝"] < time.time() and not 쓰기:
        나["요금제"] = "무료"
        return
    if r and r["끝"] < time.time():
        with db:
            db.execute("DELETE FROM 구독 WHERE 사용자_id = ?", (나["id"],))
            db.execute("UPDATE 사용자 SET 요금제 = '무료' WHERE id = ?", (나["id"],))
        나["요금제"] = "무료"


# 내구독(db, 나): 요금제·구독·사용량·한도·결제 기록
def 내구독(db, 나):
    정리(db, 나)
    r = db.execute("SELECT * FROM 구독 WHERE 사용자_id = ?", (나["id"],)).fetchone()
    결제 = [dict(x) for x in db.execute("SELECT id, 주문번호, 요금제, 금액, 상태, 수단, 만든때, 완료때 FROM 결제 WHERE 사용자_id = ? ORDER BY 만든때 DESC LIMIT 50",
                                       (나["id"],))]
    return {"요금제": 나["요금제"], "한도": 한도(나), "사용량": 사용량(db, 나), "구독": dict(r) if r else None, "결제": 결제,
            "결제수단": 결제수단이름(), "요금제들": 요금제들,
            "크레딧": 크레딧잔액(db, 나), "크레딧팩들": 크레딧팩들, "크레딧기록": 크레딧기록(db, 나)}


# ── 결제 수단 ───────────────────────────────────────────────────────
class 모의결제:
    """개발·시험용: 승인을 늘 성공으로 돌려준다. 돈이 오가지 않는다."""
    이름 = "모의"

    def 승인(self, 결제키, 주문번호, 금액):
        return {"status": "DONE", "paymentKey": 결제키, "orderId": 주문번호, "totalAmount": 금액, "method": "모의"}


class 토스결제:
    """토스페이먼츠 결제 승인. 시크릿 키는 환경 변수로만 받는다 (코드·DB 에 두지 않음)."""
    이름 = "토스"
    주소 = "https://api.tosspayments.com/v1/payments/confirm"

    def __init__(self, 시크릿키):
        self._인증 = "Basic " + base64.b64encode((시크릿키 + ":").encode()).decode()

    def 승인(self, 결제키, 주문번호, 금액):
        본문 = json.dumps({"paymentKey": 결제키, "orderId": 주문번호, "amount": 금액}).encode()
        요청 = urllib.request.Request(self.주소, data=본문, method="POST",
                                    headers={"Authorization": self._인증, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(요청, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                return {"status": "FAILED", **json.loads(e.read())}
            except ValueError:
                return {"status": "FAILED", "code": e.code}
        except OSError as e:
            return {"status": "FAILED", "message": f"PG 연결 실패: {type(e).__name__}"}


def 결제수단():
    키 = os.environ.get("판정틀_토스_시크릿키")
    return 토스결제(키) if 키 else 모의결제()


def 결제수단이름():
    return "토스" if os.environ.get("판정틀_토스_시크릿키") else "모의"


# ── 주문 · 승인 · 해지 ─────────────────────────────────────────────
# 주문(db, 나, 요금제) → 주문 정보 (PG 결제창에 넘길 값). 구독 요금제 결제.
def 주문(db, 나, 요금제):
    if 요금제 not in 요금제들 or 요금제 == "무료":
        raise 저장소오류(422, "유료 요금제(프로·팀)만 주문할 수 있습니다")
    return _주문넣기(db, 나, "요금제", 요금제, 요금제들[요금제]["가격"], 0,
                   f"판정틀 {요금제} 요금제 30일")


# 크레딧주문(db, 나, 팩) → 주문 정보. 사용량 크레딧 충전.
def 크레딧주문(db, 나, 팩):
    if 팩 not in 크레딧팩들:
        raise 저장소오류(422, "모르는 크레딧 팩입니다 (소형·중형·대형)")
    p = 크레딧팩들[팩]
    return _주문넣기(db, 나, "크레딧", 팩, p["가격"], p["크레딧"],
                   f"판정틀 크레딧 {p['크레딧']}개 ({팩})")


def _주문넣기(db, 나, 종류, 대상, 금액, 크레딧, 주문명):
    주문번호 = "PJ" + time.strftime("%Y%m%d") + secrets.token_hex(8)
    with db:
        # 한 사람이 쌓아 둔 대기 주문은 하나만 남긴다
        db.execute("UPDATE 결제 SET 상태 = '취소' WHERE 사용자_id = ? AND 상태 = '대기'", (나["id"],))
        db.execute("INSERT INTO 결제 (사용자_id, 주문번호, 종류, 요금제, 크레딧, 금액, 상태, 수단, 만든때) "
                   "VALUES (?, ?, ?, ?, ?, ?, '대기', ?, ?)",
                   (나["id"], 주문번호, 종류, 대상, 크레딧, 금액, 결제수단이름(), time.time()))
    return {"주문번호": 주문번호, "금액": 금액, "종류": 종류, "대상": 대상, "크레딧": 크레딧, "주문명": 주문명, "수단": 결제수단이름()}


# 승인(db, 나, 결제키, 주문번호, 금액): 금액 위조를 막으려고 '저장해 둔 금액' 과 비교한 뒤 PG 승인
def 승인(db, 나, 결제키, 주문번호, 금액, 수단=None):
    r = db.execute("SELECT * FROM 결제 WHERE 주문번호 = ?", (주문번호,)).fetchone()
    if r is None or r["사용자_id"] != 나["id"]:
        raise 저장소오류(404, "주문을 찾을 수 없습니다")
    if r["상태"] != "대기":
        raise 저장소오류(409, f"이미 처리된 주문입니다 ({r['상태']})")
    if not isinstance(금액, int) or isinstance(금액, bool) or 금액 != r["금액"]:
        with db:
            db.execute("UPDATE 결제 SET 상태 = '실패', 응답 = ? WHERE id = ?", (제이슨({"이유": "금액 불일치", "받은금액": str(금액)}), r["id"]))
        raise 저장소오류(400, "결제 금액이 주문 금액과 다릅니다 — 주문을 취소했습니다")
    if not isinstance(결제키, str) or not 1 <= len(결제키) <= 200:
        raise 저장소오류(400, "결제키가 올바르지 않습니다")
    응답 = (수단 or 결제수단()).승인(결제키, 주문번호, 금액)
    지금 = time.time()
    if 응답.get("status") != "DONE" or 응답.get("totalAmount", 금액) != 금액:
        with db:
            db.execute("UPDATE 결제 SET 상태 = '실패', 결제키 = ?, 응답 = ? WHERE id = ?", (결제키, 제이슨(응답), r["id"]))
        raise 저장소오류(402, "결제 승인 실패: " + str(응답.get("message") or 응답.get("code") or "알 수 없는 이유"))
    with db:
        db.execute("UPDATE 결제 SET 상태 = '완료', 결제키 = ?, 응답 = ?, 완료때 = ? WHERE id = ?", (결제키, 제이슨(응답), 지금, r["id"]))
        if r["종류"] == "크레딧":
            # 크레딧 충전: 원장에 + 한 줄 (구독 기간·요금제는 그대로)
            _크레딧적기(db, 나, int(r["크레딧"]), f"충전({r['요금제']} 팩, 주문 {r['주문번호']})", 결제_id=r["id"])
        else:
            지금구독 = db.execute("SELECT * FROM 구독 WHERE 사용자_id = ?", (나["id"],)).fetchone()
            # 같은 요금제를 기간 안에 다시 결제하면 기간을 이어 붙이고, 다른 요금제면 지금부터 새 기간
            if 지금구독 and 지금구독["요금제"] == r["요금제"] and 지금구독["끝"] > 지금:
                끝 = 지금구독["끝"] + 기간
            else:
                끝 = 지금 + 기간
            db.execute("INSERT OR REPLACE INTO 구독 (사용자_id, 요금제, 상태, 시작, 끝) VALUES (?, ?, '활성', ?, ?)", (나["id"], r["요금제"], 지금, 끝))
            db.execute("UPDATE 사용자 SET 요금제 = ? WHERE id = ?", (r["요금제"], 나["id"]))
            나["요금제"] = r["요금제"]
    return 내구독(db, 나)


# 해지(db, 나): 남은 기간은 그대로 쓰고, 기간이 끝나면 무료로 (환불 정책은 사업 쪽 결정이라 여기서는 다루지 않음)
def 해지(db, 나):
    r = db.execute("SELECT * FROM 구독 WHERE 사용자_id = ?", (나["id"],)).fetchone()
    if r is None:
        raise 저장소오류(409, "구독 중이 아닙니다")
    with db:
        db.execute("UPDATE 구독 SET 상태 = '해지예정' WHERE 사용자_id = ?", (나["id"],))
    return 내구독(db, 나)


def 해지취소(db, 나):
    r = db.execute("SELECT * FROM 구독 WHERE 사용자_id = ?", (나["id"],)).fetchone()
    if r is None or r["상태"] != "해지예정":
        raise 저장소오류(409, "해지 예정인 구독이 없습니다")
    with db:
        db.execute("UPDATE 구독 SET 상태 = '활성' WHERE 사용자_id = ?", (나["id"],))
    return 내구독(db, 나)
