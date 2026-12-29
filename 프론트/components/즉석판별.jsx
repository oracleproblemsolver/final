"use client";
// 즉석 판별 — 파일 없이 값 하나와 범위를 넣으면 바로 참·거짓·미결. 슬라이더로 실시간.
import { useState } from "react";
import Link from "next/link";
import { 기록추가 } from "@/lib/기록";
import s from "./즉석판별.module.css";

const 색 = { 참: "#15803d", 거짓: "#b91c1c", 미결: "#a16207" };
function 판정값(q, l, u, tol = 1e-9) {
  if (![q, l, u].every(Number.isFinite) || l > u) return "기각";
  if (Math.abs(q - l) <= tol || Math.abs(q - u) <= tol) return "미결";
  return q < l || q > u ? "거짓" : "참";
}

export default function 즉석판별() {
  const [값, 값놓기] = useState(50);
  const [하한, 하한놓기] = useState(30);
  const [상한, 상한놓기] = useState(70);
  const [담음, 담음놓기] = useState("");
  const 식글 = `${하한} ≤ ${값} ≤ ${상한}`;
  const q = Number(값), l = Number(하한), u = Number(상한);
  const 판정 = 판정값(q, l, u);
  const 범위 = Math.max(u - l, 1);
  const pos = Math.min(100, Math.max(0, ((q - l) / 범위) * 100));

  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>즉석 판별</h1>
        <p>값 하나와 범위를 넣으면 바로 가려 줍니다. 파일은 필요 없어요.</p>
      </header>

      <div className={s.카드}>
        <div className={s.결과} style={{ color: 색[판정] || "#64748b" }}>{판정}</div>
        <p className={s.식}>{Number.isFinite(l) && Number.isFinite(u) ? `${l} ≤ ${Number.isFinite(q) ? q : "?"} ≤ ${u}` : "범위를 확인하세요"}</p>

        <div className={s.바틀}>
          <div className={s.바}>
            <div className={s.구간} style={{ left: "0%", right: "0%" }} />
            <div className={s.점} style={{ left: pos + "%", background: 색[판정] || "#64748b" }} />
          </div>
          <div className={s.눈금}><span>{l}</span><span>{u}</span></div>
        </div>

        <div className={s.입력들}>
          <label>값<input type="number" value={값} onChange={(e) => 값놓기(e.target.value)} /></label>
          <label>하한<input type="number" value={하한} onChange={(e) => 하한놓기(e.target.value)} /></label>
          <label>상한<input type="number" value={상한} onChange={(e) => 상한놓기(e.target.value)} /></label>
        </div>
        <input className={s.슬라이더} type="range" min={l - 범위} max={u + 범위} step={범위 / 100} value={q} onChange={(e) => 값놓기(e.target.value)} />

        <button className={s.저장} disabled={판정 === "기각"} onClick={() => { 기록추가({ 종류: "즉석", 제목: `${l} ≤ ${q} ≤ ${u}`, 판정, 참: 판정 === "참" ? 1 : 0, 거짓: 판정 === "거짓" ? 1 : 0, 미결: 판정 === "미결" ? 1 : 0, 전체: 1 }); 담음놓기(식글); }}>{담음 === 식글 ? "기록에 담았습니다 ✓" : "이 판정 기록에 담기"}</button>
        {담음 === 식글 && <p><Link href="/collection/">기록 보기</Link></p>}
      </div>

      <p className={s.도움}>범위 안이면 <b style={{ color: 색.참 }}>참</b>, 벗어나면 <b style={{ color: 색.거짓 }}>거짓</b>, 경계에 딱 걸치면 <b style={{ color: 색.미결 }}>미결</b>입니다.</p>
    </div>
  );
}
