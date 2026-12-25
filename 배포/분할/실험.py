"""실험 — 분할 배치를 Docker 로 정말 띄우고 쪼갠 효과를 잰다. 결과는 실험결과.md 로 (손으로 고치지 말 것).
  python 배포/분할/실험.py            이미지 만들기 → 띄우기 → 실험 → 내리기
  python 배포/분할/실험.py --구성만   compose.yml 의 망 · 볼륨 배치만 설계와 대조 (Docker 없이)
실험 묶음:
  바깥    공격자 컨테이너(outside 망)에서: 정상 이용 · 망 도달 · 모르는 Host · http→https · TLS 1.1 · XFF 속이기 · 폭주 · 느린 연결
  장악    app 컨테이너를 장악했다고 치고(docker exec): 열쇠 C · 조각 없음 · 밖으로 못 나감 · 이미지 못 고침 · 입구에 열기 못 시킴
  도둑    볼륨을 하나씩 훔쳤다고 치고: data 만 · data+keys · 조각 하나 — 원문이 있는가
  닫힘    입구를 멈추면 가입이 닫히고, 다시 켜면 열림
"""
import datetime
import json
import os
import subprocess
import sys
import time

여기 = os.path.dirname(os.path.abspath(__file__))
뿌리 = os.path.dirname(os.path.dirname(여기))
이름 = "pjsplit"
결과 = []


def 검사(묶음, 이름_, 조건, 설명=""):
    결과.append({"묶음": 묶음, "이름": 이름_, "통과": bool(조건), "설명": str(설명)[:220]})
    print(f"[{'통과' if 조건 else '실패'}] {묶음}: {이름_}" + (f"  ({설명})" if 설명 else ""), flush=True)


def 돌림(*명령, 입력=None, 초=600, 확인=False):
    r = subprocess.run(list(명령), input=입력, capture_output=True, text=True, timeout=초, cwd=여기)
    if 확인 and r.returncode:
        raise RuntimeError(f"{' '.join(명령[:4])} … 실패: {r.stderr[-600:]}")
    return r


def 컴포즈(*인자, **kw):
    return 돌림("docker", "compose", "-p", 이름, "-f", os.path.join(여기, "compose.yml"), *인자, **kw)


# ── 구성 대조 (Docker 없이) ──
def 구성():
    import yaml
    d = yaml.safe_load(open(os.path.join(여기, "compose.yml"), encoding="utf-8"))
    s, 망 = d["services"], d["networks"]
    망들 = {k: set(v.get("networks", {})) for k, v in s.items()}
    볼륨 = {k: {x.split(":")[0] for x in v.get("volumes", [])} for k, v in s.items()}
    검사("구성", "바깥 망(outside)에는 edge 와 공격자뿐", {k for k, v in 망들.items() if "outside" in v} == {"edge", "attacker"})
    검사("구성", "app 은 inside · vault 망에만 (바깥 없음)", 망들["app"] == {"inside", "vault"})
    검사("구성", "gateway 는 vault 망에만 (edge · 바깥과 망이 없음)", 망들["gateway"] == {"vault"})
    검사("구성", "inside · vault 망은 internal (밖으로 못 나감)", 망["inside"].get("internal") and 망["vault"].get("internal"))
    검사("구성", "조각 볼륨 shard1·2·3 과 금고 볼륨은 gateway 에만", all(
        ({"shard1", "shard2", "shard3", "vault"} & 볼륨[k]) == (({"shard1", "shard2", "shard3", "vault"}) if k == "gateway" else set()) for k in s))
    검사("구성", "열쇠 볼륨(keys)은 데이터 볼륨(data)과 따로", "keys" in 볼륨["app"] and "data" in 볼륨["app"])
    검사("구성", "포트는 edge 만 연다", [k for k, v in s.items() if v.get("ports")] == ["edge"])
    검사("구성", "모든 컨테이너: 읽기 전용 · 권한 전부 버림 · 새 권한 금지",
        all(v.get("read_only") and v.get("cap_drop") == ["ALL"] and "no-new-privileges:true" in v.get("security_opt", []) for v in s.values()))
    검사("구성", "app 은 금고를 입구에 맡김 (판정틀_금고입구)", s["app"]["environment"].get("판정틀_금고입구") == "gateway:9443")


# ── 실제 실험 ──
def 인증서():
    c = os.path.join(여기, "certs")
    os.makedirs(c, exist_ok=True)
    if not os.path.exists(os.path.join(c, "fullchain.pem")):
        돌림("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes", "-days", "2",
            "-subj", "/CN=svc.example", "-keyout", os.path.join(c, "privkey.pem"), "-out", os.path.join(c, "fullchain.pem"), 확인=True)
        os.chmod(os.path.join(c, "privkey.pem"), 0o644)                  # 실험용 — nginx(10001) 가 읽게


def 안에서(서비스, 코드, 사용자=None):
    인자 = ["exec", "-T"] + (["-u", 사용자] if 사용자 else []) + [서비스, "python3", "-c", 코드]
    r = 컴포즈(*인자, 초=120)
    return r.stdout.strip(), r.returncode


def 바깥():
    r = 컴포즈("run", "--rm", "-T", "attacker", "python3", "/srv/app/배포/분할/공격자.py", 초=300)
    try:
        줄 = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        검사("바깥", "공격자 스크립트가 돎", False, r.stderr[-300:])
        return {}
    비밀 = {}
    for x in 줄:
        if "비밀" in x:
            비밀 = x["비밀"]
        else:
            검사("바깥", x["이름"], x["통과"], x["설명"])
    return 비밀


def 장악():
    찾기 = "import os;print([os.path.join(d,f) for top in ('/', ) for d,_,fs in os.walk(top) if not d.startswith(('/proc','/sys','/dev')) for f in fs if f in ('열쇠.json','조각.db','증인.json','증인머리.log','증표_처음.txt')])"
    app, _ = 안에서("app", 찾기)
    gw, _ = 안에서("gateway", 찾기)
    검사("장악", "app 안 어디에도 열쇠 C · 조각 · 증인 · 증표 파일이 없음", app == "[]", app)
    검사("장악", "gateway 에는 열쇠 C 와 조각 3곳이 있음 (구역 B · C)", "/vault/열쇠.json" in gw and all(f"/shard{i}/조각.db" in gw for i in (1, 2, 3)), gw[:200])
    밖 = "import socket\ntry:\n socket.create_connection(('1.1.1.1',443),3); print('나감')\nexcept OSError as e: print('막힘')"
    검사("장악", "app 에서 인터넷으로 못 나감 (훔친 것을 내보낼 길 없음)", 안에서("app", 밖)[0] == "막힘")
    검사("장악", "gateway 에서도 못 나감", 안에서("gateway", 밖)[0] == "막힘")
    edge = "import socket\ntry:\n socket.create_connection(('gateway',9443),3); print('닿음')\nexcept OSError: print('안 닿음')"
    검사("장악", "edge 를 장악해도 gateway 에 안 닿음", 안에서("edge", edge)[0] == "안 닿음")
    쓰기 = "\ntry:\n open('/srv/app/웹/서버.py','a').write('#'); print('고침')\nexcept OSError: print('못 고침')"
    검사("장악", "app 은 자기 코드 · 이미지를 못 고침 (read_only)", 안에서("app", 쓰기)[0] == "못 고침")
    시킴 = ("import sys;sys.path.insert(0,'/srv/app');from 보안.입구 import 보내기;"
          "print([ '오류' in 보내기('gateway:9443',{'할일':h,'key':'x'}) for h in ('열기','잊기','재봉인','풀기','보기')])")
    검사("장악", "app 이 입구에 열기 · 잊기 · 재봉인 · 풀기 · 보기를 시켜도 모두 거부", 안에서("app", 시킴)[0] == "[True, True, True, True, True]")
    권한 = "import os;print(os.getuid())"
    검사("장악", "app · gateway 는 root 가 아님 (uid 10001)", 안에서("app", 권한)[0] == "10001" and 안에서("gateway", 권한)[0] == "10001")


def 도둑(비밀):
    if not 비밀:
        검사("도둑", "바깥 실험에서 비밀 원문을 받음", False)
        return
    찾기 = ("import os,sys,json;원문=json.loads(sys.argv[1]);모음=b''\n"
          "for d,_,fs in os.walk('/훔침'):\n for f in fs: 모음+=open(os.path.join(d,f),'rb').read()\n"
          "print(json.dumps({k: v.encode() in 모음 for k,v in 원문.items()}, ensure_ascii=False))")
    원문 = json.dumps(비밀, ensure_ascii=False)

    def 훔쳐(*볼륨):
        마운트 = sum([["-v", f"{이름}_{v}:/훔침/{v}:ro"] for v in 볼륨], [])
        r = 돌림("docker", "run", "--rm", "--network", "none", *마운트, "pj-app:split", "python3", "-c", 찾기, 원문, 초=120)
        return json.loads(r.stdout.strip() or "{}")
    for 볼륨들, 말 in ((("data",), "data 볼륨만 (DB · WAL)"), (("data", "keys"), "data + keys (열쇠까지)"),
                       (("shard1",), "조각 하나"), (("vault", "shard1", "shard2", "shard3"), "입구 쪽 전부 (금고 · 조각 3곳)")):
        답 = 훔쳐(*볼륨들)
        검사("도둑", f"{말}: 비밀번호 · 쿠키 · 이메일 원문이 없음", 답 and not any(답.values()), 답)
    # data + keys 를 가진 도둑은 이메일 암호문을 풀 수 있다 — 그래서 keys 는 다른 볼륨(AWS 에서는 다른 저장소)에 둔다
    풀기 = ("import sys,sqlite3;sys.path.insert(0,'/srv/app');from 웹.이메일함 import 이메일함\n"
          "db=sqlite3.connect('file:/훔침/data/웹.db?mode=ro',uri=True);지,통=db.execute(\"SELECT 이메일,이메일잠금 FROM 사용자 WHERE 아이디='victim1'\").fetchone()\n"
          "print(이메일함('/훔침/keys/이메일.열쇠').열기(통,지))")
    r = 돌림("docker", "run", "--rm", "--network", "none", "-v", f"{이름}_data:/훔침/data:ro", "-v", f"{이름}_keys:/훔침/keys:ro",
            "pj-app:split", "python3", "-c", 풀기, 초=120)
    검사("도둑", "data + keys 를 함께 훔치면 이메일은 풀린다 — keys 를 따로 두는 까닭 (정직하게 기록)", r.stdout.strip() == 비밀["이메일"], r.stdout.strip()[:40])
    # 입구 쪽(금고 · 조각 3곳)과 서비스 data 를 다 훔친 도둑이 금고를 열어 본다 — 증표 파일이 남아 있을 때 / 지운 뒤
    열기 = ("import sys,os,json,sqlite3;sys.path.insert(0,'/srv/app');os.environ['판정틀_금고조각']='/훔침/shard1:/훔침/shard2:/훔침/shard3'\n"
          "from 보안 import 금고 as G\n"
          "key=sqlite3.connect('file:/훔침/data/웹.db?mode=ro',uri=True).execute(\"SELECT 금고key FROM 사용자 WHERE 아이디='victim1'\").fetchone()[0]\n"
          "g=G.기본금고('/훔침/vault');p='/훔침/vault/증표_처음.txt'\n"
          "증=[x for x in open(p).read().split('\\n') if x.startswith('판정틀S-')] if os.path.exists(p) else []\n"
          "try:\n r=G.금고관리(g).열기(key,증[:3],{'이름':'도둑','역할':'안전담당'},'도둑',크레딧=G.시간크레딧.발급(g,600));print(json.dumps(r,ensure_ascii=False)[:300])\n"
          "except Exception as e: print('못 엶', type(e).__name__)")

    def 열어봄():
        마 = sum([["-v", f"{이름}_{v}:/훔침/{v}"] for v in ("data", "vault", "shard1", "shard2", "shard3")], [])
        r = 돌림("docker", "run", "--rm", "--network", "none", "--user", "10001", "-e", "HOME=/tmp", *마, "pj-app:split",
                "python3", "-c", 열기, 초=180)
        return (r.stdout.strip() or r.stderr.strip()[-200:])
    남음 = 열어봄()
    검사("도둑", "입구 쪽 전부 + data 를 훔쳤고 증표_처음.txt 가 남아 있으면 금고가 열린다 (운영에서 지워야 하는 까닭)",
        비밀["이메일"] in 남음, 남음[:120])
    컴포즈("exec", "-T", "gateway", "python3", "-c", "import os; os.remove('/vault/증표_처음.txt')", 초=60)
    지운뒤 = 열어봄()
    검사("도둑", "증표 파일을 지운 뒤에는 열쇠 C · 색인 · 조각 3곳 · 코드를 다 가져도 못 엶 (증표는 사람에게)", 지운뒤.startswith("못 엶"), 지운뒤[:80])
    r = 돌림("docker", "run", "--rm", "--network", "none", "-v", f"{이름}_data:/data:ro", "pj-app:split",
            "python3", "-m", "웹.털이", "/data", "웹.db", 초=120)
    try:
        보 = json.loads(r.stdout)
        검사("도둑", "data 볼륨의 털이 보고서: 남는 것은 개인정보 칸(IP · PG 응답)과 사용자 내용뿐, 이메일은 지문 · 잠금",
            all(x["분류"] in ("개인정보", "사용자내용") for x in 보["남는것"]) and 보["분류"].get("지문", 0) >= 2, json.dumps(보["분류"], ensure_ascii=False))
    except ValueError:
        검사("도둑", "털이 보고서", False, r.stderr[-200:])


def 닫힘():
    컴포즈("stop", "gateway", 초=60)
    r = 컴포즈("run", "--rm", "-T", "attacker", "python3", "/srv/app/배포/분할/공격자.py", "가입시도", "closed01", 초=120)
    try:
        st = json.loads(r.stdout.strip().splitlines()[-1])[0]["설명"]
    except (ValueError, IndexError, KeyError):
        st = "?"
    검사("닫힘", "입구를 멈추면 가입이 실패로 닫힘 (서비스가 몰래 금고를 대신하지 않음)", st.startswith("5"), st)
    컴포즈("start", "gateway", 초=60)
    time.sleep(3)
    r = 컴포즈("run", "--rm", "-T", "attacker", "python3", "/srv/app/배포/분할/공격자.py", "가입시도", "reopen01", 초=120)
    try:
        st = json.loads(r.stdout.strip().splitlines()[-1])[0]["설명"]
    except (ValueError, IndexError, KeyError):
        st = "?"
    검사("닫힘", "입구를 다시 켜면 가입이 다시 됨", st == "201", st)


def 기다리기():
    for _ in range(120):
        r = 컴포즈("logs", "app", 초=30)
        if "회원가입·로그인을 엽니다" in r.stdout + r.stderr:
            time.sleep(2)
            return True
        if "보안 자가시험 실패" in r.stdout + r.stderr:
            break
        time.sleep(1)
    print(컴포즈("logs", 초=30).stdout[-3000:])
    return False


def 글():
    통 = sum(x["통과"] for x in 결과)
    줄 = ["# 분할 배치 실험 결과 (Docker)", "", f"`python 배포/분할/실험.py` 가 만듭니다. 마지막 실행: {datetime.date.today()} · **{통}/{len(결과)} 통과**", "",
          "배치: edge(nginx, 바깥에 열린 유일한 문) → app(웹, 열쇠 C · 조각 없음) → gateway(금고 입구, 열쇠 C · 증인) → shard1·2·3(조각, gateway 에만).",
          "망은 outside(edge · 공격자) · inside(edge ↔ app, internal) · vault(app ↔ gateway, internal) 셋. 볼륨은 data · keys · vault · shard1·2·3 여섯.", ""]
    for 묶음 in dict.fromkeys(x["묶음"] for x in 결과):
        줄 += [f"## {묶음}", "", "| 결과 | 실험 | 잰 값 |", "|---|---|---|"]
        줄 += [f"| {'통과' if x['통과'] else '**실패**'} | {x['이름']} | {x['설명'].replace('|', '/')} |" for x in 결과 if x["묶음"] == 묶음]
        줄.append("")
    return "\n".join(줄)


if __name__ == "__main__":
    구성()
    if "--구성만" in sys.argv:
        print(f"{sum(x['통과'] for x in 결과)}/{len(결과)} 통과")
        raise SystemExit(0 if all(x["통과"] for x in 결과) else 1)
    인증서()
    돌림("docker", "build", "-f", os.path.join(여기, "Dockerfile"), "-t", "pj-app:split", 뿌리, 초=1800, 확인=True)
    컴포즈("down", "-v", "--remove-orphans", 초=120)
    컴포즈("up", "-d", 초=300, 확인=True)
    try:
        검사("띄움", "app 이 입구에 기대어 자가시험을 통과하고 켜짐", 기다리기())
        비밀 = 바깥()
        장악()
        도둑(비밀)
        닫힘()
    finally:
        if "--남기기" not in sys.argv:
            컴포즈("down", "-v", "--remove-orphans", 초=120)
    open(os.path.join(여기, "실험결과.md"), "w", encoding="utf-8").write(글())
    print(f"{sum(x['통과'] for x in 결과)}/{len(결과)} 통과")
    raise SystemExit(0 if all(x["통과"] for x in 결과) else 1)
