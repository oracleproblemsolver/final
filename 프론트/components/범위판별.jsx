"use client";
// 참조 범위 판별 위젯 — 값을 넣으면 그 범위에 대해 참·거짓·미결.
import { useState } from "react";
import { 기록추가 } from "@/lib/기록";
import s from "./범위판별.module.css";
const 색 = { 참:"#15803d", 거짓:"#b91c1c", 미결:"#a16207" };
export default function 범위판별({ 이름, 하한, 상한, 단위 }) {
  const [값, 값Set] = useState("");
  const [담음, 담음Set] = useState(null);
  const q = Number(값);
  let 판정 = null;
  if (값 !== "" && Number.isFinite(q)) 판정 = (Math.abs(q-하한)<=1e-9 || Math.abs(q-상한)<=1e-9) ? "미결" : (q<하한||q>상한) ? "거짓" : "참";
  return (
    <div className={s.틀}>
      <div className={s.입력줄}>
        <input type="number" placeholder={`값 (${단위})`} value={값} onChange={(e)=>값Set(e.target.value)} />
        <span className={s.범위}>정상 {하한}–{상한} {단위}</span>
      </div>
      {판정 && <div className={s.결과} style={{color:색[판정]}}>{판정}
        <small> {판정==="참"?"범위 안입니다":판정==="거짓"?(q<하한?"범위보다 낮음":"범위보다 높음"):"경계에 걸침"}</small>
        <button className={s.담기} onClick={()=>{ 기록추가({종류:"즉석",제목:`${이름} ${q}${단위}`,판정,참:판정==="참"?1:0,거짓:판정==="거짓"?1:0,미결:판정==="미결"?1:0,전체:1}); 담음Set(값); }}>{담음===값?"담았습니다 ✓":"기록에 담기"}</button>
      </div>}
    </div>
  );
}
