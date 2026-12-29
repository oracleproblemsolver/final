"use client";
// 도감 — 포획한 신호 수집 현황(참·거짓·미결) + 최근 기록. 브릿지 저장소(앱/브라우저 공용)에서 읽는다.
import { useEffect, useState } from "react";
import { 도감불러, 도감초기화 } from "@/lib/도감";
import { 네이티브 } from "@/lib/브릿지";
import s from "./도감.module.css";

const 색 = { 참: "#16a34a", 거짓: "#dc2626", 미결: "#ca8a04" };

export default function 도감() {
  const [d, d놓기] = useState(null);
  useEffect(() => { d놓기(도감불러()); }, []);
  if (!d) return <p style={{ textAlign: "center", color: "#64748b" }}>불러오는 중…</p>;
  const 합 = d.참 + d.거짓 + d.미결;
  return (
    <div className={s.틀}>
      <div className={s.통계}>
        {["참", "거짓", "미결"].map((k) => (
          <div key={k} className={s.칸} style={{ borderColor: 색[k] }}>
            <b style={{ color: 색[k] }}>{d[k] || 0}</b><span>{k}</span>
          </div>
        ))}
        <div className={s.칸}><b>{합}</b><span>합계</span></div>
      </div>
      <div className={s.머리}>
        <span className={s.원천}>{네이티브() ? "앱 저장소(네이티브)" : "브라우저 저장소"}</span>
        <button className={s.지움} onClick={() => d놓기(도감초기화())}>도감 비우기</button>
      </div>
      <ul className={s.기록}>
        {(d.기록 || []).length === 0 && <li className={s.빔}>아직 포획한 신호가 없다. AR 레이더에서 사냥해 보라.</li>}
        {(d.기록 || []).map((r, i) => (
          <li key={i}>
            <span className={s.점} style={{ background: 색[r.종류] }} />
            <b style={{ color: 색[r.종류] }}>{r.종류}</b>
            <span className={s.때}>{new Date(r.때).toLocaleString("ko-KR")}</span>
            {r.거리 != null && <span className={s.거리}>{r.거리} m</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}
