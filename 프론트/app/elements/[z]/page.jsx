import Link from "next/link";
import { 원소들, 원소맵 } from "@/lib/원소";
import { 결합원소, 결합판정 } from "@/lib/화학판정";
import s from "@/components/참조.module.css";
export function generateStaticParams(){ return 원소들.map(e=>({ z:String(e.z) })); }
export function generateMetadata({params}){ const e=원소맵[params.z]; return { title: e?`${e.이름}(${e.기호}) — 원소 · 판정틀`:"원소" }; }
export default function ElementDetail({params}){
  const e=원소맵[params.z]; if(!e) return null;
  const 이웃 = e.전기음성도!=null ? 결합원소.filter(x=>x.기호!==e.기호).map(x=>결합판정(e.기호,x.기호))
    .filter(Boolean).sort((p,q)=>(p.delta??9)-(q.delta??9)) : [];
  const 극단 = [...이웃.slice(0,4), ...이웃.slice(-4)];
  const F=({k,v})=> <div style={{padding:".5rem .7rem",background:"#f7f9fa",borderRadius:"8px"}}>
    <div style={{fontSize:".72rem",opacity:.6}}>{k}</div><div style={{fontWeight:700}}>{v}</div></div>;
  return (<div className={s.상세}>
    <Link href="/elements/" className={s.목록링크}>← 주기율표</Link>
    <span className={s.분류뱃지}>{e.분류}</span>
    <h1>{e.이름} <span style={{opacity:.5}}>{e.기호} · Z={e.z}</span></h1>
    <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(130px,1fr))",gap:".5rem",margin:"1rem 0"}}>
      <F k="원자번호" v={e.z}/><F k="표준원자량" v={e.질량}/><F k="족" v={e.족}/><F k="주기" v={e.주기}/>
      <F k="전기음성도(폴링)" v={e.전기음성도==null?"미정의":e.전기음성도}/>
    </div>
    {극단.length>0 && <>
      <h2 style={{fontSize:"1.1rem"}}>전자쌍 교류 — 대표 결합 판정</h2>
      <p className={s.설명}>{e.기호}가 다른 원소와 이룰 결합을 ΔEN으로 판정한 예(가장 비극성 ↔ 가장 이온성).</p>
      <div style={{display:"grid",gap:".3rem"}}>
        {극단.map(r=><Link key={r.B.기호} href={`/bond/${[e.기호,r.B.기호].sort().join("-")}/`}
          style={{display:"flex",justifyContent:"space-between",padding:".45rem .7rem",background:"#fff",
          border:"1px solid #eee",borderRadius:"8px",textDecoration:"none",color:"#111"}}>
          <span>{e.기호}–{r.B.기호} <span style={{opacity:.55}}>({r.B.이름})</span></span>
          <span>ΔEN {r.delta} · <b>{r.유형}</b></span></Link>)}
      </div></>}
  </div>);
}
