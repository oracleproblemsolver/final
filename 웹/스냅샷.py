# [초보 안내] 웹 화면을 'HTML 한 파일' 로 굳혀 내보낸다 (서버 없이 열어 볼 수 있는 읽기 전용판).
# 임시 DB 에 기본 팔·예시 시나리오를 채우고, 예시를 모두 실제로 돌린 뒤, 화면이 읽는 API 응답을 전부 파일 안에 넣는다.
# CSS·JS 도 파일 안에 넣으므로 인터넷이 없어도 열린다. 바꾸기(CRUD) 단추는 숨겨진다.
#   python -m 웹.스냅샷            → 웹/판정틀_스냅샷.html
"""웹.스냅샷 — 읽기 전용 HTML 한 파일 만들기 (예시 시나리오를 실제로 돌린 결과 포함)"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from 웹 import 서비스 as 서  # noqa: E402
from 웹 import 실행 as 실  # noqa: E402
from 웹 import 저장소 as 저  # noqa: E402

여기 = os.path.dirname(os.path.abspath(__file__))


# 만들기(출력): 스냅샷 HTML 을 쓰고 경로를 돌려준다
def 만들기(출력=None):
    출력 = 출력 or os.path.join(여기, "판정틀_스냅샷.html")
    db = 저.열기(os.path.join(tempfile.mkdtemp(prefix="스냅샷_"), "웹.db"))
    실.기본채우기(db)
    # 예시 시나리오를 모두 돌린다 (오래된 것부터 — 실행 번호가 시나리오 순서를 따르게)
    #   나=None, 공용=True: 주인 없는 '기본' 실행으로 남긴다 (스냅샷에는 계정이 없다)
    for s in reversed(저.시나리오목록(db, None)):
        실.돌리기(db, None, s["id"], 공용=True)
    자료 = {"/api/meta": 서.메타(), "/api/me": {"사용자": None},
          "/api/arms": 저.목록(db, "팔", None), "/api/profiles": 저.목록(db, "안전설정", None),
          "/api/scenarios": 저.시나리오목록(db, None), "/api/runs": 저.실행목록(db, None),
          "/api/verification": 실.검증요약(), "/api/requirements": 실.요구사항표(), "/api/sources": 실.출처표()}
    for r in 자료["/api/runs"]:
        자료[f"/api/runs/{r['id']}"] = 저.실행읽기(db, r["id"], None)
    db.close()
    with open(os.path.join(여기, "정적", "index.html"), encoding="utf-8") as f:
        글 = f.read()
    with open(os.path.join(여기, "정적", "style.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(여기, "정적", "app.js"), encoding="utf-8") as f:
        js = f.read()
    # JSON 안의 '</' 는 '<\/' 로 (자료가 <script> 블록을 일찍 닫지 못하게)
    자료글 = json.dumps(자료, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("</", "<\\/")
    글 = (글.replace("{{토큰}}", "").replace("{{모드}}", "스냅샷")
           .replace('<link rel="stylesheet" href="/static/style.css">', "<style>\n" + css + "\n</style>")
           .replace('<script src="/static/compute.js"></script>', "")
           .replace('<script src="/static/app.js"></script>',
                    '<script type="application/json" id="snapshot-data">' + 자료글 + "</script>\n<script>\n" + js.replace("</script", "<\\/script") + "\n</script>"))
    with open(출력, "w", encoding="utf-8") as f:
        f.write(글)
    return 출력


if __name__ == "__main__":
    p = 만들기(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"스냅샷: {p} ({os.path.getsize(p) / 1e6:.2f} MB)")
