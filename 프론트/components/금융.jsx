"use client";
// 판정코인 — 지갑·시세 판정·수수료 면제(게임 포인트). 체결은 시세가 '증명'일 때만. 블록체인 판정기(오라클 검증기)의 화면판.
import { useEffect, useMemo, useState } from "react";
import { 코인불러, 포인트가용, 수수료미리, 송금, 초기화 } from "@/lib/코인";
import { 시세판정 } from "@/lib/시세";
import { 진동 } from "@/lib/브릿지";
import s from "./금융.module.css";

const 색 = { 증명: "#16a34a", 반례: "#dc2626", 미결: "#ca8a04" };

export default function 금융() {
  const [c, c놓기] = useState(null);
  const [글, 글놓기] = useState("ETH/USD 3000\nBTC/USD 60000\nBTC/ETH 20");
  const [금액, 금액놓기] = useState(300);
  const [면제, 면제놓기] = useState(true);
  const [알림, 알림놓기] = useState("");
  useEffect(() => { c놓기(코인불러()); }, []);
  const v = useMemo(() => 시세판정(글, 10), [글]);
  if (!c) return <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p>;
  const 포 = 포인트가용(c); const 증명 = v.판정 === "증명"; const 수수료 = 수수료미리(c, Number(금액) || 0, 면제);
  const 면제가능 = 면제 && 포 >= 50;

  function 체결() {
    const r = 송금(c, "상대-데모", Number(금액) || 0, 면제, 증명);
    if (!r.ok) { 알림놓기("✗ " + r.말); return; }
    진동(50); 알림놓기(`✓ 체결 ${금액} · 수수료 ${r.수수료}${r.면제됨 ? " (게임 포인트 면제)" : ""}`); c놓기({ ...c });
  }
  return (
    <div className={s.틀}>
      <div className={s.위}>
        <div className={s.지갑}>
          <span className={s.라벨}>판정코인 잔액</span>
          <b className={s.잔액}>{c.잔액.toLocaleString()}</b>
          <span className={s.주소}>{c.주소}</span>
          <div className={s.포인트}>게임 포인트 <b>{포}</b> <small>(도감 포획 × 20, 쿠폰 50)</small></div>
        </div>
        <div className={s.시세}>
          <div className={s.시세머리}>시세 판정 <span className={s.뱃지} style={{ background: 색[v.판정] + "22", color: 색[v.판정] }}>{v.판정}</span></div>
          <textarea className={s.피드} value={글} onChange={(e) => 글놓기(e.target.value)} rows={3} spellCheck={false} />
          <p className={s.시세설명}>{v.경로 && `${v.경로} · `}{v.설명}</p>
        </div>
      </div>

      <div className={s.송금}>
        <label>보낼 금액 <input type="number" min="1" value={금액} onChange={(e) => 금액놓기(e.target.value)} /></label>
        <label className={s.체크}><input type="checkbox" checked={면제} onChange={(e) => 면제놓기(e.target.checked)} /> 게임 포인트로 수수료 면제</label>
        <div className={s.요약}>
          수수료 <b style={{ color: 수수료 === 0 ? "#16a34a" : "#0f172a" }}>{수수료}</b>
          {면제 && !면제가능 && <small className={s.모자람}> (포인트 50 필요)</small>}
          <span className={s.합}>· 차감 {(Number(금액) || 0) + 수수료}</span>
        </div>
        <button className={s.체결버튼} onClick={체결} disabled={!증명}>{증명 ? "체결" : "시세 미증명 — 체결 불가"}</button>
      </div>
      {알림 && <div className={s.결과} style={{ color: 알림.startsWith("✓") ? "#16a34a" : "#dc2626" }}>{알림}</div>}

      <div className={s.머리}><span>최근 거래</span><button className={s.지움} onClick={() => c놓기(초기화())}>초기화</button></div>
      <ul className={s.기록}>
        {c.거래들.length === 0 && <li className={s.빔}>아직 거래가 없다. 시세가 증명일 때 체결해 보라.</li>}
        {c.거래들.map((t, i) => (
          <li key={i}><b>−{t.금액}</b> → {t.받는이} <span className={s.수수료}>수수료 {t.수수료}{t.면제 ? " (면제)" : ""}</span><span className={s.때}>{new Date(t.때).toLocaleTimeString("ko-KR")}</span></li>
        ))}
      </ul>
    </div>
  );
}
