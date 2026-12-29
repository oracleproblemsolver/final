#!/usr/bin/env python3
"""백엔드(오라클 검증기)를 실행해 실제 판정 결과를 프론트에 주입한다(빌드 타임).
   → 프론트/data/판정결과.json  (정적 사이트가 이 JSON을 그대로 보여준다)
   게임 판정(프론트/data/게임판정.json)은 게임/판정.py 가 따로 생성한다."""
import json, os, subprocess, sys
뿌리 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
검증기 = os.environ.get("판정틀_오라클", os.path.join(뿌리, "오라클검증기/oracle-verifier/target/release/oracle-verifier"))

def 호출(req):
    p = subprocess.run([검증기, "json"], input=json.dumps(req).encode(), capture_output=True)
    return json.loads(p.stdout.decode()) if p.returncode == 0 and p.stdout else None

def 판정(원문):
    return {"증명":"증명","—":"미결",None:"미결"}.get(원문, 원문 or "미결")

def main():
    if not os.path.isfile(검증기):
        print("검증기 미빌드 — 주입 생략", file=sys.stderr); return 1
    ov = 호출({"layer":"overview"})
    레이어 = [{
        "이름": m["layer"], "판정": 판정(m.get("original")),
        "검사": m.get("closure",""), "발견": m.get("finding",""),
        "사례수": m.get("cases",0), "검증기검출": m.get("verifier_kills",0), "기준선검출": m.get("baseline_kills",0),
    } for m in ov.get("map",[])]
    # 환율 사이클 일관(feeds) — 번호계좌 결제의 환율 게이트와 같은 판정
    feeds = 호출({"layer":"feeds","tol":50,"text":"USD/CHF 0.88\nEUR/CHF 0.95\nUSD/EUR 0.9263"})
    환율판정 = "증명" if (feeds and feeds.get("report",{}).get("verdict",{}).get("proved")) else \
             "반례" if (feeds and feeds.get("report",{}).get("verdict",{}).get("refuted")) else "미결"
    결과 = {
        "통과": ov.get("gate",{}).get("passed", False),
        "레이어": 레이어,
        "환율일관": 환율판정,
        "합계": {"레이어수": len(레이어), "총사례": sum(m["사례수"] for m in 레이어),
                "검증기총검출": sum(m["검증기검출"] for m in 레이어), "기준선총검출": sum(m["기준선검출"] for m in 레이어)},
    }
    out = os.path.join(뿌리, "프론트/data/판정결과.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f: json.dump(결과, f, ensure_ascii=False, indent=2)
    print(f"주입 완료: {out} — 레이어 {len(레이어)}, 환율 {환율판정}, gate {결과['통과']}")
    return 0

if __name__ == "__main__": sys.exit(main())
