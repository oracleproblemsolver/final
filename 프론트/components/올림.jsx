"use client";
// 올림 — 모든 컨텐츠가 쓰는 순서: ① 파일 올리기 → ② 연산. 연산을 눌러야 계산한다.
import { useState } from "react";
import Link from "next/link";
import s from "./도구.module.css";
export default function 올림({ 제목, 열, 예시, 연산, 비우기 }) {
  const [f, 놓기] = useState(null), [오류, 오류놓기] = useState(""), [바쁨, 바쁨놓기] = useState(false), [끌림, 끌림놓기] = useState(false), [됨, 됨놓기] = useState(false);
  const 넣기 = (바이트, 이름, 셈) => { 놓기({ 바이트, 이름, 셈 }); 오류놓기(""); 됨놓기(false); 비우기?.(); };
  const 고름 = async (x) => { if (!x) return; if (x.size > 20 * 1048576) return 오류놓기("20MB 이하 파일만 볼 수 있습니다."); 넣기(new Uint8Array(await x.arrayBuffer()), x.name, true); };
  async function 하기() { 바쁨놓기(true); 오류놓기(""); await new Promise((r) => setTimeout(r, 20)); try { await 연산(f.바이트, f.이름, f.셈); 됨놓기(true); } catch (e) { 오류놓기(e?.message || "계산하지 못했습니다."); } 바쁨놓기(false); }
  return (
    <section className={`${s.틀} ${s.판}`} aria-label={제목}>
      <h2>{제목}</h2>
      <label className={`${s.드롭} ${s.낮음} ${끌림 ? s.끌림 : ""}`} style={{ marginTop: 8 }} onDragOver={(e) => { e.preventDefault(); 끌림놓기(true); }} onDragLeave={() => 끌림놓기(false)} onDrop={(e) => { e.preventDefault(); 끌림놓기(false); 고름(e.dataTransfer.files?.[0]); }}>
        <input className={s.숨김} type="file" accept=".csv,.tsv,.txt,.json,.xlsx" onChange={(e) => { 고름(e.target.files?.[0]); e.target.value = ""; }} />
        <b>{f ? f.이름 : "파일 올리기"}</b><small>{f ? `${Math.max(0.1, f.바이트.length / 1024).toFixed(1)}KB · 다른 파일로 바꾸려면 누르세요` : `필요한 열: ${열} · 엑셀, CSV, JSON`}</small></label>
      <div className={s.줄}><button className={`${s.버튼} ${s.켜짐} ${s.연산}`} disabled={!f || 바쁨} onClick={하기}>{바쁨 ? "연산 중…" : 됨 ? "다시 연산" : "연산"}</button>{예시 && <button className={s.버튼} onClick={() => 넣기(new TextEncoder().encode(예시), "예시.csv", false)}>예시 파일 넣기</button>}</div>
      {오류 && <p className={s.오류} role="alert">{오류}{/다 썼습니다|까지입니다/.test(오류) && <> <Link href="/credit/" style={{ textDecoration: "underline" }}>크레딧·요금제 보기</Link></>}</p>}
    </section>
  );
}
