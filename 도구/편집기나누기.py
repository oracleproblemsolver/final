"""LeanJ 편집기(editor.html) → 웹/정적/lean.html · lean.css · lean.js.   python 도구/편집기나누기.py
웹의 보안 정책(CSP)은 HTML 안의 스크립트·모양을 실행하지 않는다. 원본은 앱이 쓰므로 고치지 않고, 여기서 나눠 만든다."""
import os
import re

뿌리 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
원본 = os.path.join(뿌리, "린", "LeanAndroid", "app", "src", "main", "assets", "editor.html")
정적 = os.path.join(뿌리, "웹", "정적")


def main():
    with open(원본, encoding="utf-8") as f:
        글 = f.read()
    모양 = re.search(r"<style>(.*?)</style>", 글, re.S)
    코드 = re.search(r"<script>(.*?)</script>", 글, re.S)
    화면 = 글.replace(모양.group(0), '<link rel="stylesheet" href="/static/lean.css">\n<meta name="pangjeong-token" content="{{토큰}}">\n<link rel="icon" href="data:,">')
    화면 = 화면.replace(코드.group(0), '<script src="/static/lean-bridge.js"></script>\n<script src="/static/lean.js"></script>')
    화면 = 화면.replace("""onclick="document.getElementById('help').style.display='none'\"""", 'id="helpClose"').replace(' style="', ' data-style="')
    화면 = 화면.replace('<button id="bNew">', '<a class="btn" href="/">← 판정틀</a>\n  <button id="bNew">')
    if re.search(r'\son[a-z]+="|<script>|<style', 화면):
        raise SystemExit("HTML 안에 스크립트가 남아 있음 — 나누기 규칙을 고칠 것")
    for 이름, 내용 in (("lean.html", 화면), ("lean.css", 모양.group(1).strip() + "\n"), ("lean.js", 코드.group(1).strip().replace(' style="', ' data-style="') + "\n")):
        with open(os.path.join(정적, 이름), "w", encoding="utf-8") as f:
            f.write(내용)


if __name__ == "__main__":
    main()
