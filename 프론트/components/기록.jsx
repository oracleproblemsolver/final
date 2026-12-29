"use client";
// 기록(도감) — 그동안 한 데이터 판별·즉석 판별·게임을 모아 보고 통계를 낸다. 브라우저에 쌓인다.
import { useEffect, useState } from "react";
import { 기록목록, 기록비우기, 통계 } from "@/lib/기록";
import s from "./기록.module.css";

const 색 = { 참: "#15803d", 거짓: "#b91c1c", 미결: "#a16207", 기각: "#64748b" };

export default function 기록() {
  const [목록, 목록놓기] = useState([]);
  const [t, t놓기] = useState({ 전체: 0, 데이터판별: 0, 참: 0, 거짓: 0, 미결: 0, 게임: 0 });
  useEffect(() => { 목록놓기(기록목록()); t놓기(통계()); }, []);
  function 비우기() { if (!confirm("기록을 모두 지울까요?")) return; 기록비우기(); 목록놓기([]); t놓기(통계()); }

  const 합 = t.참 + t.거짓 + t.미결 || 1;
  return (
    <div className={s.틀}>
      <header className={s.머리}>
        <h1>기록</h1>
        <p>데이터 판별·즉석 판별·게임 활동이 여기 쌓입니다. (이 브라우저에만 저장)</p>
      </header>

      <div className={s.칸들}>
        <div className={s.칸}><b>{t.전체}</b><span>전체 활동</span></div>
        <div className={s.칸}><b>{t.데이터판별}</b><span>데이터 판별</span></div>
        <div className={s.칸}><b>{t.게임}</b><span>게임</span></div>
      </div>

      <div className={s.분포}>
        <div className={s.분포머리}>판정 분포 <small>(참·거짓·미결 합 {t.참 + t.거짓 + t.미결})</small></div>
        <div className={s.바}>
          <div style={{ width: (t.참 / 합) * 100 + "%", background: 색.참 }} />
          <div style={{ width: (t.거짓 / 합) * 100 + "%", background: 색.거짓 }} />
          <div style={{ width: (t.미결 / 합) * 100 + "%", background: 색.미결 }} />
        </div>
        <div className={s.범례}>
          <span><i style={{ background: 색.참 }} />참 {t.참}</span>
          <span><i style={{ background: 색.거짓 }} />거짓 {t.거짓}</span>
          <span><i style={{ background: 색.미결 }} />미결 {t.미결}</span>
        </div>
      </div>

      <div className={s.목록틀}>
        <div className={s.목록머리}><h2>최근 기록</h2>{목록.length > 0 && <button className={s.비우기} onClick={비우기}>기록 비우기</button>}</div>
        {목록.length === 0 ? (
          <p className={s.빈}>아직 기록이 없어요. 데이터 판별이나 즉석 판별을 해보세요.</p>
        ) : (
          <ul className={s.목록}>
            {목록.slice(0, 50).map((r, i) => (
              <li key={i}>
                <span className={s.종류} data-k={r.종류}>{r.종류}</span>
                <span className={s.제목}>{r.제목}</span>
                {r.판정 && <span className={s.뱃지} style={{ background: (색[r.판정] || "#64748b") + "22", color: 색[r.판정] || "#64748b" }}>{r.판정}</span>}
                <span className={s.때}>{r.때}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
