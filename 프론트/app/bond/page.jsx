import Link from "next/link";
import 결합판정기 from "@/components/결합판정기";
import { 쌍들 } from "@/lib/화학판정";
import s from "@/components/참조.module.css";
export const metadata = { title: "결합 극성 판정 — 전자쌍의 교류 · 판정틀" };
export default function Bond(){
  const 예 = ["Na-Cl","H-O","C-H","C-O","H-F","Fe-O","K-Br","C-N","Mg-O","Si-O","Al-Cl","N-H"];
  return (<div className={s.상세}>
    <h1>결합 극성 판정 — 전자쌍의 교류</h1>
    <p className={s.설명}>화학 결합은 두 원자 사이 전자쌍의 교류입니다. 전기음성도 차 ΔEN이 그 치우침의 크기이고,
      이를 판정틀의 구간(L ≤ ΔEN &lt; U)에 넣으면 비극성·극성·이온이 판정됩니다. 전자가 아예 넘어가면 이온결합,
      금속끼리면 자유전자 바다(금속결합)로 ΔEN 구간 밖입니다.</p>
    <결합판정기 />
    <h2 style={{fontSize:"1.1rem",marginTop:"1.5rem"}}>자주 찾는 결합</h2>
    <div style={{display:"flex",flexWrap:"wrap",gap:".4rem"}}>
      {예.map(p=><Link key={p} href={`/bond/${p}/`} style={{padding:".35rem .7rem",background:"#eaf2f8",
        borderRadius:"20px",textDecoration:"none",color:"#1a5276",fontSize:".9rem"}}>{p.replace("-","–")}</Link>)}
    </div>
    <p className={s.링크줄} style={{marginTop:"1rem"}}>전체 {쌍들().length.toLocaleString()}개 결합 쌍을 데이터로 판정합니다 ·
      원소별 보기는 <Link href="/elements/">주기율표</Link>.</p>
  </div>);
}
