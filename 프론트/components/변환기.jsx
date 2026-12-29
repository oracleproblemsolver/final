"use client";
import { useState } from "react";
import s from "./변환기.module.css";
export default function 변환기({ from, to, factor, offset }) {
  const [왼, 왼Set] = useState("1");
  const [방향, 방향Set] = useState(true); // true: from→to
  const v = Number(왼);
  const 결과 = !Number.isFinite(v) ? "" : (방향 ? v*factor+offset : (v-offset)/factor);
  const 왼단위 = 방향?from:to, 오른단위 = 방향?to:from;
  return (
    <div className={s.틀}>
      <div className={s.줄}>
        <input type="number" value={왼} onChange={(e)=>왼Set(e.target.value)} />
        <span className={s.단위}>{왼단위}</span>
        <button className={s.바꿈} onClick={()=>방향Set(!방향)} title="방향 바꾸기">⇄</button>
        <b className={s.결과}>{결과===""?"—":Number(결과.toFixed(6)).toLocaleString()}</b>
        <span className={s.단위}>{오른단위}</span>
      </div>
      <p className={s.식}>{왼단위} × {factor}{offset?` ${offset>0?"+":"−"} ${Math.abs(offset)}`:""} = {오른단위}</p>
    </div>
  );
}
