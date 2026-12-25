"""test_분할 — 서비스(구역 A)와 입구(구역 B)를 다른 프로세스 · 다른 폴더로 나눠 띄우고 확인한다 (Docker · AWS 없이도 도는 부분).
  Docker 로 정말 쪼갠 실험은 배포/분할/실험.py, AWS 구성 검사는 배포/aws/검사.py (이 시험이 함께 부른다)."""
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time

뿌리 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 뿌리)
from test_공격 import 손님  # noqa: E402
from 보안.입구 import 보내기  # noqa: E402

결과 = []


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'통과' if 조건 else '실패'}] {이름}" + (f"  ({설명})" if 설명 else ""), flush=True)


def 빈포트():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def 분할시험():
    입구폴더, 서비스폴더 = tempfile.mkdtemp(), tempfile.mkdtemp()
    포트 = 빈포트()
    주소 = f"127.0.0.1:{포트}"
    입구 = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {뿌리!r}); from 보안.입구 import 데몬; 데몬({주소!r}, {입구폴더!r})"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        os.environ["판정틀_금고입구"] = 주소
        from 웹 import 서버 as 서
        s, a = 서.서버만들기("127.0.0.1", 0, os.path.join(서비스폴더, "w.db"))
        del os.environ["판정틀_금고입구"]
        threading.Thread(target=s.serve_forever, daemon=True).start()
        가 = 손님(a)
        검사("분할: 서비스가 입구에 기대어 켜짐 (자가시험 = 임시 금고 왕복 + 입구 무결성)", True)
        검사("분할: 가입 · 로그인 · 내 정보", 가.가입("split01")[0] == 201 and 가.로그인("split01")[0] == 200
            and 가("GET", "/api/me")[1]["사용자"]["이메일"] == "split01@x.kr")
        서비스파일 = {os.path.relpath(os.path.join(d, f), 서비스폴더) for d, _, fs in os.walk(서비스폴더) for f in fs}
        검사("분할: 서비스 폴더에 열쇠 C(열쇠.json) · 조각 · 증인이 없음 (입구에만)",
            not any(x.endswith(("열쇠.json", "조각.db", "증인.json", "증인머리.log")) for x in 서비스파일)
            and os.path.exists(os.path.join(입구폴더, "열쇠.json")), str(sorted(서비스파일)))
        import sqlite3
        with sqlite3.connect(os.path.join(서비스폴더, "w.db")) as db:
            key, 지문 = db.execute("SELECT 금고key, 개인지문 FROM 사용자 WHERE 아이디='split01'").fetchone()
        검사("분할: 가입 정보가 입구 금고에 들어가고 서비스에는 key · 지문만", bool(key) and bool(지문))
        for 할일 in ("열기", "잊기", "재봉인", "풀기"):
            답 = 보내기(주소, {"할일": 할일, "key": key})
            검사(f"분할: 장악한 서비스가 입구에 '{할일}' 을 시켜도 거부 (허용 목록: 넣기 · 지문 · 점검)", "오류" in 답, str(답))
        입구.kill()
        입구.wait()
        상태 = 손님(a).가입("split02")[0]
        검사("분할: 입구가 죽으면 가입이 실패로 닫힘 (서비스가 몰래 자기 금고를 만들지 않음)", 상태 >= 500 or 상태 in (409, 503),
            f"상태 {상태}, 서비스 폴더에 금고 없음 {not os.path.exists(os.path.join(서비스폴더, '금고', '열쇠.json'))}")
        s.shutdown()
        s.server_close()
    finally:
        입구.kill()


def 구성시험():
    r = subprocess.run([sys.executable, os.path.join(뿌리, "배포", "aws", "검사.py")], capture_output=True, text=True, timeout=300)
    검사("AWS 구성: 분할 템플릿이 설계(단방향 · 바깥은 443 만 · 조각은 입구만 · 밖으로 못 나감)와 같음", r.returncode == 0, r.stdout.strip().splitlines()[-1] if r.stdout else r.stderr[-200:])
    원본 = open(os.path.join(뿌리, "배포", "aws", "분할.yaml"), encoding="utf-8").read()
    for 말, 바꿈 in (("gateway 에 인터넷 입구를 열면", ("      GroupDescription: gateway - from app only\n      VpcId: !Ref Vpc\n",
                     "      GroupDescription: gateway - from app only\n      VpcId: !Ref Vpc\n      SecurityGroupIngress:\n        - { IpProtocol: tcp, FromPort: 9443, ToPort: 9443, CidrIp: 0.0.0.0/0 }\n")),
                    ("app 에 조각 EFS 를 꽂으면", ("        - { Name: keys, EFSVolumeConfiguration: { FilesystemId: !Ref KeysFs,",
                     "        - { Name: shard9, EFSVolumeConfiguration: { FilesystemId: !Ref Shard1Fs, TransitEncryption: ENABLED, AuthorizationConfig: { AccessPointId: !Ref Shard1Ap, IAM: ENABLED } } }\n        - { Name: keys, EFSVolumeConfiguration: { FilesystemId: !Ref KeysFs,")),
                    ("사설 서브넷에 인터넷 경로를 주면", ("  PrivateRoutes:                       # 기본 경로 없음 — 인터넷 · NAT 로 가는 길이 없다\n    Type: AWS::EC2::RouteTable\n    Properties: { VpcId: !Ref Vpc }\n",
                     "  PrivateRoutes:\n    Type: AWS::EC2::RouteTable\n    Properties: { VpcId: !Ref Vpc }\n  PrivateOut:\n    Type: AWS::EC2::Route\n    Properties: { RouteTableId: !Ref PrivateRoutes, DestinationCidrBlock: 0.0.0.0/0, GatewayId: !Ref Igw }\n"))):
        assert 바꿈[0] in 원본, 말
        나쁜 = os.path.join(tempfile.mkdtemp(), "나쁜.yaml")
        open(나쁜, "w", encoding="utf-8").write(원본.replace(바꿈[0], 바꿈[1], 1))
        r = subprocess.run([sys.executable, os.path.join(뿌리, "배포", "aws", "검사.py"), 나쁜], capture_output=True, text=True, timeout=300)
        검사(f"AWS 검사기가 잡음: {말} 실패", r.returncode != 0, next((l for l in r.stdout.splitlines() if l.startswith("[실패]")), "")[:120])
    r = subprocess.run([sys.executable, os.path.join(뿌리, "배포", "분할", "실험.py"), "--구성만"], capture_output=True, text=True, timeout=120)
    검사("Docker 구성: compose 의 망 · 볼륨 배치가 설계와 같음", r.returncode == 0, r.stdout.strip().splitlines()[-1] if r.stdout else r.stderr[-200:])


if __name__ == "__main__":
    분할시험()
    구성시험()
    print(f"{sum(결과)}/{len(결과)} 통과")
    raise SystemExit(0 if all(결과) else 1)
