"use client";
// 성장계산기 — 게임 성장 곡선의 누적 경험치가 적분 구간 안인지, 어느 레벨에서 자료형이 넘치는지 계산한다.
import { useState } from "react";
import { 성장계산 } from "@/lib/성장계산";
import { 숫 } from "@/lib/보임";
import s from "./도구.module.css";
export default function 성장계산기() {
  const [v, 놓기] = useState({ 기본: "15", 지수: "2.6", 율: "6.5", 레벨: "600" }); let r; 
  try { const n = Object.fromEntries(Object.entries(v).map(([k, x]) => [k, x.trim() === "" ? NaN : Number(x)])); r = new 성장계산({ 기본: n.기본, 지수: n.지수, 율: n.율 / 100 }).돌리기(n.레벨); } catch (e) { r = { 오류: e.message }; }
  const 칸 = (a, b, c) => <div className={s.칸}><span>{a}</span><b className={c}>{b}</b></div>;
  return (
    <section className={`${s.틀} ${s.판}`}><h2>성장 곡선 직접 판정</h2><p className={s.작게}>100레벨까지는 기본 × L^지수, 그 뒤로는 레벨마다 증가율만큼 곱해집니다.</p>
      <div className={s.줄}>{[["기본", "기본값"], ["지수", "지수"], ["율", "101레벨부터 증가율 (%)"], ["레벨", "레벨 (2~600)"]].map(([k, n]) => <label key={k}>{n}<input inputMode="decimal" value={v[k]} onChange={(e) => 놓기({ ...v, [k]: e.target.value })} /></label>)}</div>
      {r.오류 ? <p className={s.오류}>{r.오류}</p> : <><p className={s.답}><b className={s[r.판정]}>{r.판정}</b> 누적 경험치가 적분 구간 {r.판정 === "참" ? "안에 있습니다" : "밖입니다"}.</p><div className={s.칸들}>{칸("누적 경험치", 숫(r.합, 6))}{칸("적분 하한", 숫(r.하한, 6))}{칸("적분 상한", 숫(r.상한, 6))}{칸("다음 레벨까지", 숫(r.다음, 6))}{칸("int32 넘침", r.int32 ? r.int32 + "레벨" : "없음", r.int32 ? s.거짓 : s.참)}{칸("double 정밀도 넘침", r.int53 ? r.int53 + "레벨" : "없음", r.int53 ? s.거짓 : s.참)}</div></>}
    </section>
  );
}
