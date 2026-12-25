"""검사 — 분할.yaml 을 AWS 계정 없이 검사한다. cfn-lint(문법 · 형식) + 설계 대조(배포/분할/compose.yml 과 같은 구역 규칙).
  python 배포/aws/검사.py
설계 대조:
  망      바깥(0.0.0.0/0)에서 들어오는 것은 ALB 의 443 · 80 뿐 / 보안 그룹 사이 흐름이 정확히 ALB→app:8765 → gateway:9443 (단방향)
          모든 보안 그룹이 나가는 규칙을 명시 (기본 '전부 허용' 없음) · 0.0.0.0/0 으로 나가는 규칙 없음
  경로    NAT 없음 · 사설 서브넷 경로표에 인터넷 경로 없음 → 훔친 것을 내보낼 길 없음
  저장소  EFS 6개 모두 암호화 · keys 는 data 와 다른 KMS 열쇠 · data/keys 는 app 만, vault/shard 는 gateway 만 (보안 그룹)
  IAM     app 역할은 data/keys 만, gateway 역할은 vault/shard 만 (접근점 조건까지) — 보안 그룹 다음의 두 번째 겹
  작업    읽기 전용 루트 · 권한 전부 버림 · uid 10001 · 전송 암호화 · app 은 금고를 입구에 맡김 · 서비스 둘 다 공인 IP 없음
"""
import os
import subprocess
import sys

여기 = os.path.dirname(os.path.abspath(__file__))
틀 = sys.argv[1] if len(sys.argv) > 1 else os.path.join(여기, "분할.yaml")
결과 = []


def 검사(이름, 조건, 설명=""):
    결과.append(bool(조건))
    print(f"[{'통과' if 조건 else '실패'}] {이름}" + (f"  ({설명})" if 설명 else ""), flush=True)


def 참조(x):
    """!Ref A / !GetAtt A.Arn → 'A'"""
    if isinstance(x, dict):
        if "Ref" in x:
            return x["Ref"]
        if "Fn::GetAtt" in x:
            v = x["Fn::GetAtt"]
            return (v[0] if isinstance(v, list) else v.split(".")[0])
    return x


def main():
    import shutil
    린트 = shutil.which("cfn-lint")
    r = subprocess.run([린트, 틀], capture_output=True, text=True) if 린트 else None
    검사("cfn-lint: 문법 · 자원 형식 · 속성 오류 없음", r is not None and r.returncode == 0,
        "cfn-lint 없음 — pip install cfn-lint" if r is None else (r.stdout + r.stderr).strip()[-300:])
    from cfnlint.decode import decode
    t, 오류 = decode(틀)
    if 오류:
        검사("템플릿 읽기", False, str(오류)[:200])
        return
    R = t["Resources"]
    종류 = lambda k: [n for n, v in R.items() if v["Type"] == k]  # noqa: E731

    # ── 망 ──
    SG = 종류("AWS::EC2::SecurityGroup")
    들어옴, 나감 = [], []                          # (그룹, 프로토콜, 포트, 출처/목적)
    for n in SG:
        p = R[n]["Properties"]
        들어옴 += [(n, x.get("IpProtocol"), x.get("FromPort"), x.get("CidrIp") or 참조(x.get("SourceSecurityGroupId"))) for x in p.get("SecurityGroupIngress", [])]
        나감 += [(n, x.get("IpProtocol"), x.get("FromPort"), x.get("CidrIp") or 참조(x.get("DestinationSecurityGroupId")) or 참조(x.get("DestinationPrefixListId")))
               for x in p.get("SecurityGroupEgress", [])]
    for n in 종류("AWS::EC2::SecurityGroupIngress"):
        p = R[n]["Properties"]
        들어옴.append((참조(p["GroupId"]), p["IpProtocol"], p["FromPort"], p.get("CidrIp") or 참조(p.get("SourceSecurityGroupId"))))
    for n in 종류("AWS::EC2::SecurityGroupEgress"):
        p = R[n]["Properties"]
        나감.append((참조(p["GroupId"]), p["IpProtocol"], p["FromPort"], p.get("CidrIp") or 참조(p.get("DestinationSecurityGroupId")) or 참조(p.get("DestinationPrefixListId"))))
    바깥 = sorted((g, 포트) for g, _, 포트, 출 in 들어옴 if 출 == "0.0.0.0/0")
    검사("망: 인터넷에서 들어오는 것은 ALB 의 80 · 443 뿐", 바깥 == [("AlbSg", 80), ("AlbSg", 443)], 바깥)
    흐름 = sorted((출, g, 포트) for g, _, 포트, 출 in 들어옴 if 출 in SG)
    기대 = sorted([("AlbSg", "AppSg", 8765), ("AppSg", "GateSg", 9443), ("AppSg", "AppEfsSg", 2049), ("GateSg", "GateEfsSg", 2049),
                 ("AppSg", "EndpointSg", 443), ("GateSg", "EndpointSg", 443)])
    검사("망: 보안 그룹 사이 흐름이 설계와 정확히 같음 (ALB→app→gateway 단방향, gateway→app 없음)", 흐름 == 기대, 흐름)
    검사("망: gateway 에는 app 말고 아무도 못 들어옴 (ALB · 인터넷 포함)", [x for x in 들어옴 if x[0] == "GateSg"] == [("GateSg", "tcp", 9443, "AppSg")])
    명시 = {g for g, *_ in 나감}
    검사("망: 모든 보안 그룹이 나가는 규칙을 명시 (기본 전부 허용 없음)", set(SG) <= 명시, sorted(set(SG) - 명시))
    검사("망: 0.0.0.0/0 으로 나가는 규칙이 하나도 없음", not [x for x in 나감 if x[3] == "0.0.0.0/0"])
    검사("망: app 은 ALB 에서만 받으므로 --trusted-proxy '*' 가 안전",
        [x for x in 들어옴 if x[0] == "AppSg"] == [("AppSg", "tcp", 8765, "AlbSg")] and
        '"*"' in open(틀, encoding="utf-8").read().split("--trusted-proxy", 1)[1][:10])

    # ── 경로 ──
    검사("경로: NAT 게이트웨이 · NAT 인스턴스 없음", not 종류("AWS::EC2::NatGateway") and not 종류("AWS::EC2::Instance"))
    공개경로표 = {참조(R[n]["Properties"]["RouteTableId"]) for n in 종류("AWS::EC2::Route") if "GatewayId" in R[n]["Properties"]}
    사설서브넷 = {"AppA", "AppB", "GateA", "GateB"}
    사설경로표 = {참조(R[n]["Properties"]["RouteTableId"]) for n in 종류("AWS::EC2::SubnetRouteTableAssociation")
               if 참조(R[n]["Properties"]["SubnetId"]) in 사설서브넷}
    검사("경로: 사설 서브넷(app · gateway)의 경로표에 인터넷 경로가 없음", 사설경로표 and not (사설경로표 & 공개경로표), (사설경로표, 공개경로표))
    서비스 = {n: R[n]["Properties"]["NetworkConfiguration"]["AwsvpcConfiguration"] for n in 종류("AWS::ECS::Service")}
    검사("경로: app · gateway 작업은 공인 IP 없이 사설 서브넷에만",
        all(v["AssignPublicIp"] == "DISABLED" and {참조(s) for s in v["Subnets"]} <= 사설서브넷 for v in 서비스.values()))

    # ── 저장소 ──
    EFS = 종류("AWS::EFS::FileSystem")
    검사("저장소: EFS 6개 (data · keys · vault · shard1·2·3) 모두 암호화", len(EFS) == 6 and all(R[n]["Properties"].get("Encrypted") for n in EFS))
    검사("저장소: keys 는 data 와 다른 KMS 열쇠", 참조(R["KeysFs"]["Properties"].get("KmsKeyId")) == "KeysKmsKey" and "KmsKeyId" not in R["DataFs"]["Properties"])
    주인 = {}
    for n in 종류("AWS::EFS::MountTarget"):
        p = R[n]["Properties"]
        주인.setdefault(참조(p["FileSystemId"]), set()).update(참조(x) for x in p["SecurityGroups"])
    검사("저장소: data · keys 는 AppEfsSg(app 만), vault · shard 는 GateEfsSg(gateway 만)",
        주인 == {"DataFs": {"AppEfsSg"}, "KeysFs": {"AppEfsSg"}, "VaultFs": {"GateEfsSg"}, "Shard1Fs": {"GateEfsSg"}, "Shard2Fs": {"GateEfsSg"}, "Shard3Fs": {"GateEfsSg"}}, 주인)

    # ── IAM ──
    def efs권한(역할):
        자원 = set()
        for 정책 in R[역할]["Properties"].get("Policies", []):
            for st in 정책["PolicyDocument"]["Statement"]:
                if any(str(a).startswith("elasticfilesystem:") for a in st["Action"]):
                    자원 |= {참조(x) for x in st["Resource"]}
                    if "Condition" not in st:
                        자원.add("조건없음")
        return 자원
    검사("IAM: app 역할은 data · keys EFS 만 (접근점 조건 있음)", efs권한("AppRole") == {"DataFs", "KeysFs"}, efs권한("AppRole"))
    검사("IAM: gateway 역할은 vault · shard EFS 만 (접근점 조건 있음)", efs권한("GateRole") == {"VaultFs", "Shard1Fs", "Shard2Fs", "Shard3Fs"}, efs권한("GateRole"))
    검사("IAM: 작업 역할에 '*' 행동이 없음", all(a != "*" for n in ("AppRole", "GateRole") for p in R[n]["Properties"].get("Policies", [])
                                                for st in p["PolicyDocument"]["Statement"] for a in st["Action"]))

    # ── 작업 ──
    작업 = {n: R[n]["Properties"] for n in 종류("AWS::ECS::TaskDefinition")}
    컨 = [c for p in 작업.values() for c in p["ContainerDefinitions"]]
    검사("작업: 모든 컨테이너 읽기 전용 루트 · 권한 전부 버림 · uid 10001",
        all(c.get("ReadonlyRootFilesystem") and c["LinuxParameters"]["Capabilities"]["Drop"] == ["ALL"] and c.get("User") == "10001" for c in 컨))
    볼륨 = {n: {참조(v["EFSVolumeConfiguration"]["FilesystemId"]) for v in p["Volumes"]} for n, p in 작업.items()}
    검사("작업: app 은 data · keys 만, gateway 는 vault · shard 만 꽂음 (compose 와 같음)",
        볼륨 == {"AppTask": {"DataFs", "KeysFs"}, "GateTask": {"VaultFs", "Shard1Fs", "Shard2Fs", "Shard3Fs"}}, 볼륨)
    검사("작업: EFS 전송 암호화 · IAM 인가 켬", all(v["EFSVolumeConfiguration"]["TransitEncryption"] == "ENABLED" and
                                              v["EFSVolumeConfiguration"]["AuthorizationConfig"]["IAM"] == "ENABLED" for p in 작업.values() for v in p["Volumes"]))
    앱환경 = {e["Name"]: e["Value"] for e in 작업["AppTask"]["ContainerDefinitions"][0]["Environment"]}
    검사("작업: app 은 금고를 입구(gateway.pj.internal:9443)에 맡기고 열쇠는 keys 볼륨에",
        앱환경.get("판정틀_금고입구") == "gateway.pj.internal:9443" and all(v.startswith("/keys/") for k, v in 앱환경.items() if k.endswith("열쇠")))

    # ── 바깥 문 ──
    https = R["Https"]["Properties"]
    검사("문: HTTPS 는 TLS 1.2/1.3 정책 · 모르는 Host 는 404 · http 는 301", https["SslPolicy"].startswith("ELBSecurityPolicy-TLS13-1-2")
        and https["DefaultActions"][0]["Type"] == "fixed-response" and R["Http"]["Properties"]["DefaultActions"][0]["RedirectConfig"]["StatusCode"] == "HTTP_301")
    속성 = {x["Key"]: x["Value"] for x in R["Alb"]["Properties"]["LoadBalancerAttributes"]}
    검사("문: 잘못된 헤더 버림 · 요청 밀수(desync) 가장 엄격", 속성.get("routing.http.drop_invalid_header_fields.enabled") == "true"
        and 속성.get("routing.http.desync_mitigation_mode") == "strictest")
    규칙 = {x["Name"]: x for x in R["Waf"]["Properties"]["Rules"]}
    검사("문: WAF 속도 제한 — /api/auth/ 와 전체", {"auth-rate", "all-rate"} <= set(규칙) and 종류("AWS::WAFv2::WebACLAssociation"))

    print(f"{sum(결과)}/{len(결과)} 통과")
    return all(결과)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
