// 메인 — 들어오자마자 쓰는 화면. 파일 검증이 먼저 나오고, 바로 숫자가 나오는 작은 도구가 이어진다.
import Link from "next/link";
import 파일검증기 from "@/components/파일검증기";
import 빠른판정 from "@/components/빠른판정";

const 바로 = [["/robot/", "로봇 판별"], ["/problems/", "난제 계산"], ["/gamecheck/", "게임 성장 판정"], ["/bond/", "화학 결합 판정"], ["/check/", "즉석 판별"], ["/security/", "보안 돌려 보기"], ["/verifier/", "판정기 결과"], ["/play/", "미니게임"], ["/sell/", "직접 판매"], ["/collection/", "내 기록"]];
export default function 홈() {
  return (
    <>
      <파일검증기 제목="파일을 올리면 숫자로 판정합니다" />
      <section className="sec"><h2>값 하나만 바로 보기</h2><빠른판정 /></section>
      <section className="sec"><h2>판정뱅크</h2><p className="lead">이 판정 시스템의 신뢰도를 높이기 위해 만들었습니다. 1원만 틀려도 드러나는 환율·수수료·장부에 같은 판정 방식을 걸어, 계산이 맞는지 직접 확인할 수 있습니다.</p><Link className="btn ghost" href="/finance/">연습용 통장에서 확인하기</Link></section>
      <section className="sec"><h2>다른 도구</h2><div className="tools">{바로.map(([h, n]) => <Link key={h} href={h}>{n}</Link>)}</div></section>
    </>
  );
}
