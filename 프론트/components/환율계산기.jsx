"use client";
// 환율 계산기 — 백엔드 환율표(CHF 기준) + 오라클 검증기의 '사이클 일관' 판정을 응용한 실용 도구.
import { useMemo, useState } from "react";
import { 통화들, 환율값 } from "@/lib/환율";
import 결과 from "@/data/판정결과.json";
import s from "./환율계산기.module.css";

// 계산기는 소수까지 보인다. (은행의 변환()은 정수 단위로 반올림하므로 1 USD = 1 EUR 처럼 보이게 된다)
const 보임 = (n) => n.toLocaleString(undefined, { maximumFractionDigits: Math.abs(n) >= 100 ? 2 : Math.abs(n) >= 1 ? 4 : 6 });

export default function 환율계산기() {
  const [from, fromSet] = useState("USD");
  const [to, toSet] = useState("KRW");
  const [금액, 금액Set] = useState(100);
  const v = Number(금액) || 0;
  const 환산 = v * 환율값(from, to);
  const 표 = useMemo(() => 통화들.filter((t) => t !== from).map((t) => ({ 통화: t, 값: 환율값(from, t) })), [from]);
  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>환율 계산기</h1>
        <p>CHF(스위스프랑) 기준 다통화 환산. 판정뱅크 결제에 쓰는 바로 그 환율표입니다.</p>
        <span className={s.뱃지} data-ok={결과.환율일관 === "증명"}>환율 사이클 일관: {결과.환율일관}
          <small> — 오라클 검증기가 A→B→C→A 곱이 1에 모이는지 판정</small></span>
      </header>

      <div className={s.카드}>
        <div className={s.입력줄}>
          <input type="number" value={금액} onChange={(e) => 금액Set(e.target.value)} />
          <select value={from} onChange={(e) => fromSet(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
          <button className={s.바꿈} onClick={() => { fromSet(to); toSet(from); }} title="통화 바꾸기">⇅</button>
          <select value={to} onChange={(e) => toSet(e.target.value)}>{통화들.map((t) => <option key={t}>{t}</option>)}</select>
        </div>
        <div className={s.결과}>{v.toLocaleString()} {from} = <b>{보임(환산)}</b> {to}</div>
        <div className={s.비율}>1 {from} = {환율값(from, to).toLocaleString(undefined, { maximumFractionDigits: 6 })} {to}</div>
      </div>

      <div className={s.표}>
        <div className={s.표머리}>1 {from} 기준</div>
        {표.map((r) => <div key={r.통화} className={s.행}><span>{r.통화}</span><b>{보임(r.값)}</b></div>)}
      </div>
      <p className={s.주}>예시용 고정 환율표입니다(실시간 시세 아님). 결제 체결은 이 환율의 사이클 일관이 ‘증명’일 때만 됩니다.</p>
    </div>
  );
}
