import Link from "next/link";
import { 쌍들, 결합판정, 구간 } from "@/lib/화학판정";
import 결합판정기 from "@/components/결합판정기";
import s from "@/components/참조.module.css";
export function generateStaticParams(){ return 쌍들().map(p=>({ pair:p.slug })); }
export function generateMetadata({params}){ const [a,b]=params.pair.split("-"); const r=결합판정(a,b);
  return { title: r?`${a}–${b} 결합 — ${r.유형} · 판정틀`:"결합 판정" }; }
export default function BondDetail({params}){
  const [a,b]=params.pair.split("-"); const r=결합판정(a,b); if(!r) return null;
  const 색 = r.유형==="이온결합"?"#c0392b":r.유형==="극성 공유결합"?"#b9770e":r.유형==="금속결합"?"#2874a6":"#1e8449";
  const 판정 = r.delta==null?"미결":"참";
  return (<div className={s.상세}>
    <Link href="/bond/" className={s.목록링크}>← 결합 극성 판정</Link>
    <span className={s.분류뱃지}>전자쌍의 교류</span>
    <h1>{r.A.기호}–{r.B.기호} 결합</h1>
    <p className={s.설명}>{r.A.이름}({r.A.기호})과 {r.B.이름}({r.B.기호}) 사이 전자쌍 교류의 판정.</p>
    <div style={{fontSize:"2rem",fontWeight:800,color:색,margin:".3rem 0"}}>{r.유형}</div>
    <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(130px,1fr))",gap:".5rem",margin:".8rem 0"}}>
      <div style={{padding:".5rem .7rem",background:"#f7f9fa",borderRadius:"8px"}}><div style={{fontSize:".72rem",opacity:.6}}>ΔEN</div><div style={{fontWeight:700}}>{r.delta ?? "미정의"}</div></div>
      <div style={{padding:".5rem .7rem",background:"#f7f9fa",borderRadius:"8px"}}><div style={{fontSize:".72rem",opacity:.6}}>{r.A.기호} 전기음성도</div><div style={{fontWeight:700}}>{r.A.전기음성도 ?? "—"}</div></div>
      <div style={{padding:".5rem .7rem",background:"#f7f9fa",borderRadius:"8px"}}><div style={{fontSize:".72rem",opacity:.6}}>{r.B.기호} 전기음성도</div><div style={{fontWeight:700}}>{r.B.전기음성도 ?? "—"}</div></div>
      {r.delta!=null && !r.금속결합 && <div style={{padding:".5rem .7rem",background:"#f7f9fa",borderRadius:"8px"}}><div style={{fontSize:".72rem",opacity:.6}}>이온성(근사)</div><div style={{fontWeight:700}}>{r.이온율}%</div></div>}
    </div>
    <p className={s.설명}>{r.설명}{r.delta!=null && r.더큰쪽 && !r.금속결합 && r.유형!=="비극성 공유결합" && <> 전자쌍은 {r.더큰쪽} 쪽으로 치우쳐 δ− 를 띱니다.</>}</p>
    <div className={s.틀} style={{margin:"1rem 0",padding:".8rem 1rem"}}>
      <div style={{fontSize:".85rem",opacity:.7}}>판정틀 적용</div>
      <div style={{fontFamily:"monospace",marginTop:".3rem"}}>
        Q = ΔEN = {r.delta ?? "미정의"} {r.delta!=null && <>→ 구간 판정 → <b style={{color:색}}>{r.유형}</b> (판정값: {판정})</>}
      </div>
    </div>
    <h2 style={{fontSize:"1.05rem"}}>다른 조합 바로 판정</h2>
    <결합판정기 초기a={a} 초기b={b} />
  </div>);
}
