import Link from "next/link";
import { 원소들 } from "@/lib/원소";
import s from "@/components/참조.module.css";
export const metadata = { title: "주기율표 118원소 — 판정틀" };
const 색 = { "비금속":"#eafaf1","할로젠":"#fef9e7","비활성기체":"#f4ecf7","알칼리금속":"#fdedec","알칼리토금속":"#fdebd0",
  "전이금속":"#eaf2f8","전이후금속":"#ebedef","준금속":"#e8f8f5","란타넘족":"#f9ebea","악티늄족":"#f6ddcc","미상":"#f2f3f4" };
export default function Elements(){
  return (<div className={s.상세}>
    <h1>주기율표 — 118원소</h1>
    <p className={s.설명}>화학의 물리적 의미는 전자쌍의 교류입니다. 각 원소의 전기음성도가 그 교류의 방향을 정합니다.
      원소를 눌러 상세를, <Link href="/bond/">결합 극성 판정</Link>에서 두 원소의 ΔEN 판정을 확인하세요.</p>
    <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(90px,1fr))",gap:".4rem",marginTop:"1rem"}}>
      {원소들.map(e=>(
        <Link key={e.z} href={`/elements/${e.z}/`} style={{display:"block",padding:".5rem",borderRadius:"8px",
          background:색[e.분류]||"#f2f3f4",textDecoration:"none",color:"#111",border:"1px solid rgba(0,0,0,.06)"}}>
          <div style={{fontSize:".7rem",opacity:.6}}>{e.z}</div>
          <div style={{fontSize:"1.3rem",fontWeight:800}}>{e.기호}</div>
          <div style={{fontSize:".72rem"}}>{e.이름}</div>
          <div style={{fontSize:".68rem",opacity:.7}}>{e.전기음성도==null?"EN —":`EN ${e.전기음성도}`}</div>
        </Link>))}
    </div>
  </div>);
}
