"""준비 — 처음 한 번: Rust 검증기 빌드, LeanJ 엔진 컴파일, Lean 데이터 풀기, 편집기 화면 나누기.   python 준비.py"""
import glob
import io
import os
import shutil
import subprocess
import sys
import zipfile

여기 = os.path.dirname(os.path.abspath(__file__))


def 오라클():
    폴더 = os.path.join(여기, "오라클검증기", "oracle-verifier")
    subprocess.run(["cargo", "build", "--release", "--locked"], cwd=폴더, check=True)


def 린():
    앱 = os.path.join(여기, "린", "LeanAndroid", "app", "src", "main")
    곳 = os.path.join(여기, "린", "준비됨")
    shutil.rmtree(곳, ignore_errors=True)
    subprocess.run(["javac", "-nowarn", "-encoding", "UTF-8", "-d", os.path.join(곳, "클래스"),
                    *glob.glob(os.path.join(앱, "java", "leanvm", "*.java"))], check=True, env={**os.environ, "LC_ALL": "C.UTF-8"})
    조각 = b"".join(open(p, "rb").read() for p in sorted(glob.glob(os.path.join(앱, "assets", "lean-data.zip.*"))))
    with zipfile.ZipFile(io.BytesIO(조각)) as z:
        z.extractall(os.path.join(곳, "데이터"))


def 편집기():
    subprocess.run([sys.executable, os.path.join(여기, "도구", "편집기나누기.py")], check=True)


if __name__ == "__main__":
    편집기()
    오라클()
    린()
    print("준비 끝 — python -m 웹.서버")
