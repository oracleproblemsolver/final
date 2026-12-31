"""화면찍기 — README 의 화면 이미지를 다시 찍는다: python3 도구/화면찍기.py http://localhost:8778   (playwright 와 돌고 있는 서버가 필요. 새 계좌를 만들므로 시험 서버에만 쓴다)"""
import glob
import pathlib
import sys

from playwright.sync_api import sync_playwright


class 화면찍기:
    # 전역상수: 이름 → (주소, 연산할 버튼 순서, 맨 위에 둘 글)
    곳 = pathlib.Path(__file__).resolve().parent.parent / "문서/화면"
    연산 = ("예시 파일 넣기", "연산")
    화면들 = {"home": ("/", (), None), "data": ("/", 연산, "판정"), "robot": ("/robot/", 연산, "수치 결과"), "lab": ("/lab/", (), None), "poles": ("/lab/poles/", 연산, None),
             "problems": ("/problems/", 연산, None), "exchange": ("/exchange/", (), None), "gamecheck": ("/gamecheck/", (), None), "security": ("/security/", (), None), "bank-id": ("/finance/", (), None),
             "play": ("/play/", (), None), "credit": ("/credit/", (), None), "bond": ("/bond/", 연산, None), "convert": ("/convert/", 연산, None), "ref": ("/ref/", (), None), "elements": ("/elements/", (), None), "docs": ("/docs/", (), None)}

    # 매개변수
    def __init__(나, 뿌리):
        나.뿌리 = 뿌리

    # 종속변수
    def 누름(나, g, 이름):
        g.get_by_role("button", name=이름, exact=True).first.click()

    def 찍음(나, g, 이름, 위=None):
        if 위:
            g.evaluate("(t) => { const h = [...document.querySelectorAll('main h2')].find((x) => x.textContent.trim().startsWith(t)); scrollTo(0, h.getBoundingClientRect().top + scrollY - 84); }", 위)
        g.wait_for_timeout(700)
        g.screenshot(path=str(나.곳 / f"{이름}.png"))

    def 계좌(나, b, 별명):
        g = b.new_context(viewport={"width": 1000, "height": 680}, device_scale_factor=2).new_page()
        g.on("dialog", lambda d: d.accept())
        g.goto(나.뿌리 + "/", wait_until="networkidle")
        나.누름(g, "로그인")
        나.누름(g, "회원가입")
        나.몇 = getattr(나, "몇", 0) + 1
        g.fill("input[name=아이디]", f"screenshot_{나.몇}")
        g.fill("input[name=이메일]", "shot@example.com")
        g.check("input[name=동의]")
        for 칸 in ("비번", "비번확인"):
            g.fill(f"input[name={칸}]", "screenshot-only-" + str(len(별명)))
        나.누름(g, "가입하기")
        g.wait_for_selector("text=가입했고")
        g.keyboard.press("Escape")
        return g

    def 글(나, g, 별명, 제목, 줄수):
        글 = "값,하한,상한\n" + "\n".join(f"{3 + i / 31:.3f},0,10" for i in range(줄수))
        g.goto(나.뿌리 + "/", wait_until="networkidle")
        g.set_input_files("input[type=file]", {"name": "my.csv", "mimeType": "text/csv", "buffer": 글.encode()})
        나.누름(g, "연산")
        g.click("text=서버에서 검증하고 확인서 받기")
        g.wait_for_selector("text=서버가 서명한 확인서")
        g.goto(나.뿌리 + "/board/", wait_until="networkidle")
        g.fill("input[name=이름]", 별명)
        나.누름(g, "별명 바꾸기")
        g.wait_for_selector("text=별명을 바꿨습니다")
        나.누름(g, "글쓰기")
        g.fill("input[name=제목]", 제목)
        나.누름(g, "올리기")
        g.wait_for_selector("text=서버가 확인한 실험")

    def 돌리기(나):
        있는 = glob.glob("/opt/pw-browsers/chromium*/chrome-linux*/chrome")
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=있는[0] if 있는 else None, args=["--no-proxy-server"])
            g = b.new_context(viewport={"width": 1000, "height": 680}, device_scale_factor=2).new_page()
            for 이름, (길, 누를것, 위) in 나.화면들.items():
                g.goto(나.뿌리 + 길, wait_until="networkidle")
                for x in 누를것:
                    나.누름(g, x)
                    g.wait_for_timeout(300)
                g.wait_for_timeout(900)
                나.찍음(g, 이름, 위 or ("수치 결과" if 누를것 and 이름 != "data" else None))
            g.goto(나.뿌리 + "/strategy/", wait_until="networkidle")
            for x in 나.연산:
                나.누름(g, x)
            g.wait_for_selector("text=고른 전략:")
            g.wait_for_selector(".cm-content")
            나.찍음(g, "strategy", "고른 전략")
            나.누름(g, "실행")
            g.wait_for_selector("#편집결과", timeout=90000)
            나.찍음(g, "editor", "코드 편집기")
            g.goto(나.뿌리 + "/verifier/", wait_until="networkidle")
            g.locator("section:has(textarea) button:has-text('연산')").click()
            g.wait_for_selector("h2:has-text('판정:')")
            나.찍음(g, "verifier", "코드를 넣어")
            for 별명, 제목, 줄수 in (("예시회원1", "두께 자료 100줄을 확인했습니다 (예시 글)", 100), ("예시회원2", "온도 기록 62줄 (예시 글)", 62), ("예시회원3", "짧은 표본 24줄 (예시 글)", 24)):
                나.글(나.계좌(b, 별명), 별명, 제목, 줄수)
            g.goto(나.뿌리 + "/board/", wait_until="networkidle")
            나.찍음(g, "board")
            g.goto(나.뿌리 + "/collection/", wait_until="networkidle")
            나.찍음(g, "collection")
            d = b.new_page(viewport={"width": 1080, "height": 1600})
            d.goto("file://" + str(나.곳.parent.parent / "전체알고리즘.svg"))
            d.screenshot(path=str(나.곳 / "전체알고리즘.png"))


if __name__ == "__main__":
    화면찍기(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8778").돌리기()
