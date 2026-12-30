"""파이썬실행기 — 코드 편집기가 브라우저 안에서 쓸 파이썬을 프론트/public/py/ 에 놓는다 (git 에는 넣지 않고 빌드할 때 만든다).

    파이썬   npm 의 pyodide (package-lock.json 이 지문을 확인)
    넘파이   PyPI 의 브라우저용 휠 (아래 SHA-256 이 맞아야 쓴다). 시험·형 선언·f2py 를 빼서 줄인다
    판정뼈대 레포의 틀/판정뼈대.py — 난제 코드가 불러 쓴다
"""
import gzip
import hashlib
import io
import pathlib
import shutil
import subprocess
import zipfile


class 파이썬실행기:
    # 전역상수
    뿌리 = pathlib.Path(__file__).resolve().parent.parent
    원천 = 뿌리 / "프론트/node_modules/pyodide"
    곳 = 뿌리 / "프론트/public/py"
    주소 = "https://files.pythonhosted.org/packages/{길}/numpy-2.6.0-cp314-cp314-pyemscripten_2026_0_wasm32.whl"
    길 = "03/bb/0b255999cbec85fd50dbfcbc231f2a4c2ad074e5684621e172ecb3740c42"
    지문 = "25d2d483a1f15de63ea4a840f2ba0995bcf6e752a51394d67d3460632022a7fc"
    뺄것 = ("/tests/", "/typing/", "/f2py/", "/_pyinstaller/", ".dist-info/licenses")
    통째 = ("pyodide.mjs", "python_stdlib.zip", "pyodide-lock.json")
    눌러 = ("pyodide.asm.mjs", "pyodide.asm.wasm")

    # 비교
    def 넣나(나, 이름):
        return not 이름.endswith((".pyi", ".a", ".h", ".pxd")) and not any(x in "/" + 이름 for x in 나.뺄것)

    # 종속변수
    def 넘파이(나):
        담은 = 나.뿌리 / "프론트/node_modules/.cache/numpy-2.6.0.whl"
        if not (담은.exists() and hashlib.sha256(담은.read_bytes()).hexdigest() == 나.지문):
            담은.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["curl", "-sSfL", "--retry", "3", "-o", str(담은), 나.주소.format(길=나.길)], check=True)
        글 = 담은.read_bytes()
        if hashlib.sha256(글).hexdigest() != 나.지문:
            담은.unlink()
            raise SystemExit("넘파이 파일의 지문이 다릅니다")
        통 = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(글)) as z, zipfile.ZipFile(통, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as w:
            for i in z.infolist():
                if 나.넣나(i.filename) and not i.is_dir():
                    w.writestr(zipfile.ZipInfo(i.filename), z.read(i), zipfile.ZIP_DEFLATED, 9)
        return 통.getvalue()

    def 놓기(나):
        shutil.rmtree(나.곳, ignore_errors=True)
        나.곳.mkdir(parents=True)
        for f in 나.통째:
            shutil.copyfile(나.원천 / f, 나.곳 / f)
        for f in 나.눌러:                                             # 응답 한도(6MB)를 넘지 않게 미리 눌러 둔다
            (나.곳 / (f + ".gz")).write_bytes(gzip.compress((나.원천 / f).read_bytes(), 9, mtime=0))
            shutil.copyfile(나.원천 / f, 나.곳 / f)
        (나.곳 / "numpy.zip").write_bytes(나.넘파이())
        shutil.copyfile(나.뿌리 / "틀/판정뼈대.py", 나.곳 / "frame.py")
        return {p.name: p.stat().st_size for p in sorted(나.곳.iterdir())}


if __name__ == "__main__":
    print(파이썬실행기().놓기())
