"use client";
import { useState } from "react";
import { 결합원소, 결합판정, 구간 } from "@/lib/화학판정";
import s from "@/components/참조.module.css";
export default function 결합판정기({ 초기a="Na", 초기b="Cl" }){
  const [a,setA]=useState(초기a), [b,setB]=useState(초기b);
  const r = 결합판정(a,b);
  const opt = 결합원소.map(e=><option key={e.기호} value={e.기호}>{e.기호} · {e.이름}</option>);
  const 색 = r?.유형==="이온결합"?"#c0392b":r?.유형==="극성 공유결합"?"#b9770e":r?.유형==="금속결합"?"#2874a6":r?.유형==="미결"?"#7f8c8d":"#1e8449";
  return (
    <div className={s.틀} style={{display:"grid",gap:"1rem"}}>
      <div style={{display:"flex",gap:".6rem",flexWrap:"wrap",alignItems:"center"}}>
        <select value={a} onChange={e=>setA(e.target.value)} style={{padding:".5rem",fontSize:"1rem"}}>{opt}</select>
        <span style={{fontSize:"1.4rem"}}>—</span>
        <select value={b} onChange={e=>setB(e.target.value)} style={{padding:".5rem",fontSize:"1rem"}}>{opt}</select>
      </div>
      {r && <div style={{display:"grid",gap:".5rem"}}>
        <div style={{fontSize:"2rem",fontWeight:800,color:색}}>{r.유형}</div>
        <div style={{fontSize:"1.05rem"}}>
          ΔEN = |{r.A.전기음성도 ?? "—"} − {r.B.전기음성도 ?? "—"}| = <b>{r.delta ?? "미정의"}</b>
          {r.delta!=null && !r.금속결합 && <> · 이온성 ≈ <b>{r.이온율}%</b></>}
        </div>
        {r.delta!=null && r.더큰쪽 && !r.금속결합 && r.유형!=="비극성 공유결합" &&
          <div>전자쌍은 <b>{r.더큰쪽}</b> 쪽으로 치우침 (δ−).</div>}
        <p className={s.설명}>{r.설명}</p>
      </div>}
      <table style={{width:"100%",borderCollapse:"collapse",fontSize:".9rem"}}>
        <thead><tr><th style={{textAlign:"left",padding:".3rem 0"}}>구간(L ≤ ΔEN &lt; U)</th><th style={{textAlign:"left"}}>판정</th></tr></thead>
        <tbody>{구간.map(g=><tr key={g.유형} style={{borderTop:"1px solid #eee"}}>
          <td style={{padding:".3rem 0"}}>{g.하한.toFixed(1)} ≤ ΔEN &lt; {g.상한.toFixed(1)}</td><td>{g.유형}</td></tr>)}</tbody>
      </table>
    </div>
  );
}
